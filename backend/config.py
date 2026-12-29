# SETTINGS FOR THE WHOLE PROJECT
# Change a value here, and every file uses the new value

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # reads the keys in .env (OpenAI, LangSmith, Neo4j)


# ================= FOLDERS =================

PROJECT_DIR = Path(__file__).resolve().parent.parent     # Hybrid_RAG_agri_schemes
DATA_DIR = PROJECT_DIR / "data"


# ================= SCRAPING =================

SOURCE_URL = "https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html"
RAW_FILE = DATA_DIR / "raw" / "schemes.html"             # saved copy of the web page
SCHEMES_FILE = DATA_DIR / "processed" / "schemes.md"     # clean Markdown (deliverable 1)


# ================= VECTOR SEARCH =================

FAISS_DIR = DATA_DIR / "faiss_index"
EMBEDDING_MODEL = "text-embedding-3-small"

# How many schemes to retrieve. The user can change it in the UI
DEFAULT_K = 4
MIN_K = 1
MAX_K = 10


# ================= ANSWER WRITING =================

CHAT_MODEL = "gpt-4o-mini"
REASONING_EFFORT = None         # temperature works only when this is "none"

# If OpenAI does not answer, one of these can take over. The user chooses it on the screen.
# Each one works only if its key is in .env. Model names change often, so check their websites
FALLBACK_LLMS = {
    "Groq (gpt-oss)": {
        "model": "openai/gpt-oss-120b",
        "address": "https://api.groq.com/openai/v1",
        "key_name": "GROQ_API_KEY",
    },
    "Google Gemini": {
        "model": "gemini-3.8-flash",
        "address": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_name": "GEMINI_API_KEY",
    },
}

# Web search is only for Corrective RAG and the full pipeline, and it is off by default.
# It searches only these sites (and everything under them, like pmkisan.gov.in)
WEB_SITES = ["gov.in", "nic.in", "tnau.ac.in"]

VOICE_MODEL = "gpt-transcribe"                           # turns a spoken question into text
MAX_VOICE_BYTES = 10_000_000                             # about 5 minutes of speech

# How freely the LLM writes. 0 = factual and steady. The user can change it in the UI
DEFAULT_TEMPERATURE = 0.0
MIN_TEMPERATURE = 0.0
MAX_TEMPERATURE = 1.0


# ================= SCREEN, LOGS AND SCORES =================

STATES = ["Tamil Nadu", "Kerala", "Karnataka"]           # the first one is the default
LANGUAGES = ["English", "Tamil", "Tanglish"]

LOGS_DIR = DATA_DIR / "logs"                             # one file for every question asked
CACHE_DIR = DATA_DIR / "cache"                           # finished answers, to use again without tokens
SCORECARD_FILE = PROJECT_DIR / "evaluation" / "results" / "scorecard.json"
PASS_SCORE = 0.7                                         # a DeepEval score below this is a fail

# Price of gpt-4o-mini in dollars for 10 lakh (1 million) tokens, to estimate the cost.
# Check OpenAI's pricing page if you change the model
PRICE_INPUT = 0.15
PRICE_OUTPUT = 0.60
