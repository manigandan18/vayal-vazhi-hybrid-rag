# THE CHATBOT: runs one question from start to end, and keeps a log of it
#
#   question -> cache -> guardrail -> chosen RAG type -> answer
#   and everything that happened is saved in data/logs/<id>.json

import json
import re
import time
import uuid
from datetime import datetime

from langchain_core.callbacks import get_usage_metadata_callback

from cache import look_in_cache, make_key, save_answer, save_scores, use_answer
from config import CHAT_MODEL, LOGS_DIR, PRICE_INPUT, PRICE_OUTPUT
from evals.live_score import score_answer
from flow_log import count_tokens, start_flow
from guardrails.input_guard import REFUSAL, is_allowed
from rag_modes.basic_rag import basic_rag
from rag_modes.corrective_rag import corrective_rag
from rag_modes.full_pipeline import full_pipeline
from rag_modes.fusion_rag import fusion_rag
from rag_modes.hybrid_rag import hybrid_rag
from rag_modes.self_rag import self_rag
from rag_modes.write_answer import NOT_FOUND
from rag_modes.reply_language import change_language
from retrieval.web_search import web_search
from scheme_list import full_list_answer, wants_full_list

# The name on the screen -> the function that runs. The first one is the default:
# it was the only one with 15 of 15 in our test (see README)
MODES = {
    "Full pipeline": full_pipeline,
    "Hybrid RAG": hybrid_rag,
    "Basic RAG": basic_rag,
    "Fusion RAG": fusion_rag,
    "Corrective RAG": corrective_rag,
    "Self RAG": self_rag,
}

# These two check the schemes first, so they know when our data has no answer
WEB_MODES = ["Corrective RAG", "Full pipeline"]


# ================= PART 1: SAVE AND READ THE LOGS =================

def save_log(log):
    """One question = one file."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(log, indent=2, ensure_ascii=False)
    (LOGS_DIR / (log["id"] + ".json")).write_text(text, encoding="utf-8")


def read_log(log_id):
    """Return one log, or None if it does not exist."""
    if not re.fullmatch(r"[0-9a-f-]+", log_id):          # only our own ids, never a file path
        return None
    file = LOGS_DIR / (log_id + ".json")
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None


def read_all_logs(limit=50):
    """The newest logs first. The id starts with the time, so sorting by name sorts by time."""
    files = sorted(LOGS_DIR.glob("*.json"), reverse=True)[:limit]
    return [json.loads(file.read_text(encoding="utf-8")) for file in files]


# ================= PART 2: ANSWER ONE QUESTION =================

def run_question(question, states, mode, k, temperature, language, use_vector, use_graph, use_guard,
                 use_keyword, use_web):
    """Guardrail first, then the full list or a RAG type. Returns the result and its status."""
    if use_guard and not is_allowed(question):
        result = {"answer": REFUSAL, "english_answer": REFUSAL, "english_question": question, "sources": []}
        return result, "blocked"

    if wants_full_list(question):
        return full_list_answer(question, states), "full list"

    result = MODES[mode](question, states, k=k, temperature=temperature, language=language,
                         use_vector=use_vector, use_graph=use_graph, use_keyword=use_keyword)
    not_found = result["english_answer"].strip().startswith(NOT_FOUND[:16])      # "I could not find"

    # The web is asked only if our own data has no answer, and only if the user switched it on
    if not_found and use_web and mode in WEB_MODES:
        found = web_search(result["english_question"])
        if found:
            result.update({"english_answer": found["answer"], "answer": change_language(found["answer"], language),
                           "links": found["links"], "sources": []})
            return result, "from the web"

    return result, "not found" if not_found else "answered"


def cost_in_dollars(usage):
    """The cost of the OpenAI calls. We only know the price of CHAT_MODEL, not of a fallback LLM."""
    dollars = 0
    for name, tokens in usage.usage_metadata.items():
        if name.startswith(CHAT_MODEL):
            dollars += (tokens["input_tokens"] * PRICE_INPUT + tokens["output_tokens"] * PRICE_OUTPUT) / 1_000_000
    return round(dollars, 6)


def ask(question, states, mode, k, temperature, language, use_vector, use_graph,
        use_guard=True, use_cache=False, fallback=None, spoken=False, use_keyword=True, use_web=False):
    """Answer a question and return its log."""
    started = time.time()
    settings = {
        "mode": mode, "states": states, "k": k, "temperature": temperature, "language": language,
        "vector search": use_vector, "keyword search": use_keyword and mode != "Basic RAG",
        "knowledge graph": use_graph and mode != "Basic RAG",
        "web search": use_web and mode in WEB_MODES, "guardrail": use_guard,
    }
    key = make_key(question, settings)

    log = {
        "id": datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6],
        "time": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "question": question,
        "spoken": spoken,
        "settings": settings,
        "cache_key": key,
        "from_cache": False,
        "scores": [],
    }

    with get_usage_metadata_callback() as usage:             # counts the tokens of every LLM call
        flow = start_flow(usage, fallback)

        if use_cache and look_in_cache(question, key) == "Found":
            old = use_answer(key)
            # Take the old answer, but keep the id, time and question of today
            log = {**old, **log, "scores": old["scores"], "from_cache": True, "first_time": old["time"],
                   "first_steps": old["steps"], "tokens_saved": old["tokens_in"] + old["tokens_out"]}
        else:
            result, status = run_question(question, states, mode, k, temperature, language,
                                          use_vector, use_graph, use_guard, use_keyword, use_web)
            log.update({**result, "status": status})

        tokens_in, tokens_out = count_tokens(usage)

    log.update({
        "seconds": round(time.time() - started, 1),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_dollars": cost_in_dollars(usage),
        "models": list(usage.usage_metadata),
        "steps": flow["steps"],
        "warnings": flow["warnings"],
    })
    save_log(log)

    # Keep only good answers. If something went wrong, the next try should be a fresh one.
    # Web pages change, so an answer from the web is not kept either
    good = not log["warnings"] and log.get("passed") is not False and log["status"] != "from the web"
    if use_cache and not log["from_cache"] and good:
        save_answer(key, log)
    return log


# ================= PART 3: SCORE AN ANSWER THAT WAS ALREADY GIVEN =================

def score(log_id):
    """Score the answer with DeepEval, and save the scores in its log and in the cache."""
    log = read_log(log_id)
    if log is None:
        return None
    if log["status"] == "answered" and not log["scores"]:
        texts = [source["text"] for source in log["sources"]]
        log["scores"] = score_answer(log["english_question"], log["english_answer"], texts)
        save_log(log)
        if not log["warnings"]:
            save_scores(log["cache_key"], log["english_answer"], log["scores"])
    return log
