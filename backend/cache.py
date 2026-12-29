# THE CACHE: the same question is answered from a file, without any LLM call
#
#   first time : question -> RAG -> answer -> saved in data/cache/<key>.json
#   second time: question -> file -> answer      (0 tokens)
#
# "Same" means: the same words AND the same settings (state, RAG type, K, language...).
# We do not reuse an answer for a SIMILAR question. "Subsidy for an SC farmer" and
# "subsidy for other farmers" look alike, but the amounts are different

import hashlib
import json

from config import CACHE_DIR, CHAT_MODEL, DATA_DIR, EMBEDDING_MODEL, PROJECT_DIR
from flow_log import log_step


# ================= PART 1: THE KEY =================

def fingerprint():
    """A short code made from our data and prompts. If one of them changes, old answers are not used."""
    files = sorted((DATA_DIR / "processed").glob("*.*")) + sorted((PROJECT_DIR / "backend" / "prompts").glob("*.txt"))
    all_bytes = b"".join(file.read_bytes() for file in files)
    return hashlib.sha256(all_bytes).hexdigest()


FINGERPRINT = fingerprint()


def make_key(question, settings):
    """The same question with the same settings always gives the same key."""
    words = " ".join(question.lower().split())       # capital letters and extra spaces don't matter
    words = words.rstrip(" ?.!")                     # "loan venum" and "loan venum?" are the same
    everything = json.dumps([words, settings, CHAT_MODEL, EMBEDDING_MODEL, FINGERPRINT], sort_keys=True)
    return hashlib.sha256(everything.encode("utf-8")).hexdigest()[:24]


# ================= PART 2: READ AND WRITE =================

def write_entry(key, entry):
    """Write to a second file first, then rename it. So nobody can read a half-written file."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    draft = CACHE_DIR / (key + ".tmp")
    draft.write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
    draft.replace(CACHE_DIR / (key + ".json"))


def read_entry(key):
    """Return the saved entry, or None."""
    try:
        return json.loads((CACHE_DIR / (key + ".json")).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):          # not there, or damaged: just answer it again
        return None


def save_answer(key, log):
    """Keep a finished answer. "used" counts how many times it was reused."""
    write_entry(key, {"used": 0, "log": log})


def save_scores(key, answer, scores):
    """Keep the DeepEval scores too, so they are not paid for twice."""
    entry = read_entry(key)
    if entry is not None and entry["log"]["english_answer"] == answer:      # the scores belong to this answer
        entry["log"]["scores"] = scores
        write_entry(key, entry)


@log_step("Cache: was the same question asked before?", "Python")
def look_in_cache(question, key):
    """Return "Found" or "Not found"."""
    return "Found" if read_entry(key) else "Not found"


def use_answer(key):
    """Return the saved answer, and count this use."""
    entry = read_entry(key)
    entry["used"] += 1
    write_entry(key, entry)
    return entry["log"]


# ================= PART 3: FOR THE SCREEN =================

def cache_numbers():
    """How many answers are saved, how often they were reused, and the tokens that saved."""
    entries = [read_entry(file.stem) for file in CACHE_DIR.glob("*.json")]
    entries = [entry for entry in entries if entry]
    return {
        "answers": len(entries),
        "reused": sum(entry["used"] for entry in entries),
        "tokens_saved": sum(entry["used"] * (entry["log"]["tokens_in"] + entry["log"]["tokens_out"]) for entry in entries),
    }


def clear_cache():
    """Delete the saved answers. The logs stay."""
    for file in CACHE_DIR.glob("*.json"):
        file.unlink(missing_ok=True)
