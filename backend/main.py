# THE API: the screen (Streamlit) talks to the chatbot through these addresses
#
# Run from the backend folder:  uvicorn main:app --reload --port 8000
# Test page: http://localhost:8000/docs

import json
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from openai import OpenAIError
from pydantic import BaseModel, Field

import config
from cache import cache_numbers, clear_cache
from chatbot import MODES, WEB_MODES, ask, read_all_logs, read_log, score
from retrieval.graph_search import run
from voice import voice_to_text

app = FastAPI(title="Paddy Schemes Hybrid RAG")


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    state: str = config.STATES[0]
    include_central: bool = True
    mode: str = list(MODES)[0]
    k: int = Field(default=config.DEFAULT_K, ge=config.MIN_K, le=config.MAX_K)
    temperature: float = Field(default=config.DEFAULT_TEMPERATURE, ge=config.MIN_TEMPERATURE, le=config.MAX_TEMPERATURE)
    language: str = config.LANGUAGES[0]
    use_vector: bool = True
    use_keyword: bool = True                                 # BM25
    use_graph: bool = True
    use_web: bool = False                                    # only if nothing is found in our data
    use_guard: bool = True
    use_cache: bool = True
    spoken: bool = False                                     # True if it came from the microphone
    fallback: str | None = None                              # a name from config.FALLBACK_LLMS


@app.get("/health")
def health():
    """Tell the caller that the API is running."""
    return {"status": "ok"}


@app.get("/status")
def status():
    """Which parts are ready? The screen shows these as green or red."""
    try:
        graph_ready = run("MATCH (s:PaddyScheme) RETURN count(s) AS total")[0]["total"] > 0
    except Exception:
        graph_ready = False
    return {
        "OpenAI key": bool(os.getenv("OPENAI_API_KEY")),
        "FAISS": (config.FAISS_DIR / "index.faiss").exists(),
        "Neo4j graph": graph_ready,
    }


@app.get("/options")
def options():
    """The values for the dropdowns and sliders, so the screen never has its own copy."""
    return {
        "states": config.STATES, "modes": list(MODES), "web_modes": WEB_MODES, "languages": config.LANGUAGES,
        "k": [config.MIN_K, config.MAX_K, config.DEFAULT_K],
        "temperature": [config.MIN_TEMPERATURE, config.MAX_TEMPERATURE, config.DEFAULT_TEMPERATURE],
        "pass_score": config.PASS_SCORE,
        "chat_model": config.CHAT_MODEL,
        # name -> True if its key is in .env
        "fallbacks": {name: bool(os.getenv(llm["key_name"])) for name, llm in config.FALLBACK_LLMS.items()},
    }


@app.post("/ask")
def ask_question(request: AskRequest):
    """Answer a question. The reply also has the log of every step."""
    if request.mode not in MODES or request.state not in config.STATES or request.language not in config.LANGUAGES:
        raise HTTPException(status_code=400, detail="Unknown RAG type, state or language.")
    other_search = request.mode != "Basic RAG" and (request.use_graph or request.use_keyword)
    if not request.use_vector and not other_search:
        raise HTTPException(status_code=400, detail="Turn on at least one search. Basic RAG needs vector search.")
    if request.fallback is not None:
        if request.fallback not in config.FALLBACK_LLMS:
            raise HTTPException(status_code=400, detail="Unknown fallback LLM.")
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Please type a question.")

    # With FAISS alone a fallback LLM cannot help: the FAISS search itself needs OpenAI
    fallback = request.fallback if other_search else None

    # No key for the fallback LLM? OpenAI still answers as usual. We only tell it if OpenAI fails
    missing_key = ""
    if fallback is not None:
        key_name = config.FALLBACK_LLMS[fallback]["key_name"]
        if not os.getenv(key_name):
            missing_key = f" {fallback} could not take over, because {key_name} is not in the .env file."
            fallback = None

    states = [request.state] + (["Central"] if request.include_central else [])
    try:
        return ask(request.question.strip(), states, request.mode, request.k, request.temperature,
                   request.language, request.use_vector, request.use_graph, request.use_guard,
                   request.use_cache, fallback, request.spoken, request.use_keyword, request.use_web)
    except OpenAIError as error:
        raise HTTPException(status_code=502, detail=f"The LLM did not answer: {error}.{missing_key}")


@app.post("/voice")
async def voice(request: Request):
    """Turn a recording into text. The body of the request is the WAV file itself."""
    sound = await request.body()
    if not sound:
        raise HTTPException(status_code=400, detail="The recording is empty.")
    if len(sound) > config.MAX_VOICE_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too long. Please ask a shorter question.")
    try:
        text = await run_in_threadpool(voice_to_text, sound)     # so other users don't have to wait
    except OpenAIError as error:
        raise HTTPException(status_code=502, detail=f"Could not turn the voice into text: {error}")
    return {"text": text}


@app.post("/score/{log_id}")
def score_question(log_id: str):
    """Score an answer with DeepEval."""
    try:
        log = score(log_id)
    except Exception as error:                               # a scoring problem must not break the chat
        raise HTTPException(status_code=502, detail=f"Could not score this answer: {error}")
    if log is None:
        raise HTTPException(status_code=404, detail="This question is not in the logs.")
    return log


@app.get("/logs")
def logs(limit: int = 50):
    """The last questions, newest first."""
    return {"logs": read_all_logs(limit)}


@app.get("/logs/{log_id}")
def one_log(log_id: str):
    """The full log of one question."""
    log = read_log(log_id)
    if log is None:
        raise HTTPException(status_code=404, detail="This question is not in the logs.")
    return log


@app.get("/cache")
def cache():
    """How many answers are saved, and the tokens they saved."""
    return cache_numbers()


@app.delete("/cache")
def empty_cache():
    """Delete all saved answers."""
    clear_cache()
    return cache_numbers()


@app.get("/scorecard")
def scorecard():
    """The results of the 15 test questions, if evaluation/run_evals.py was run."""
    if not config.SCORECARD_FILE.exists():
        return {"results": []}
    return json.loads(config.SCORECARD_FILE.read_text(encoding="utf-8"))
