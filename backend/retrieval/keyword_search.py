# BM25: find the schemes that have the same WORDS as the question
#
# INPUT : an English question, and the states to search in
# OUTPUT: the best schemes, each with a score
#
# FAISS looks for the same MEANING, BM25 looks for the same WORDS:
#   - a rare word like "pumpset" gives many points, because few schemes have it
#   - a common word like "farmer" gives very few points, because almost all have it
# It runs on our own computer, so it is free and works even if OpenAI is down
#
# Try it from the backend folder:  python3.12 -m retrieval.keyword_search

import re

from langchain_text_splitters import MarkdownHeaderTextSplitter
from rank_bm25 import BM25Okapi

from config import DEFAULT_K, SCHEMES_FILE
from flow_log import log_step

# A scheme needs at least half the points of the best one. This keeps weak matches out
MIN_SHARE = 0.5

# These words say nothing about the topic, so we don't count them
SMALL_WORDS = set("""
a an and are be by can do does for from get give how i in is it many me much my need of on or our own
that the there this to under want what when which who will with you your
""".split())


# ================= PART 1: CUT A TEXT INTO WORDS =================

def words_of(text):
    """Example: "Subsidy for 5 HP pumpsets" gives ["subsidy", "5", "hp", "pumpset"]"""
    words = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in SMALL_WORDS:
            continue
        if len(word) > 3 and word.endswith("s"):              # pumpsets and pumpset are the same word
            word = word[:-1]
        words.append(word)
    return words


# ================= PART 2: PREPARE THE 33 SCHEMES =================
# The same chunks as for FAISS: one scheme = one chunk

splitter = MarkdownHeaderTextSplitter([("#", "state"), ("##", "scheme")])
schemes = []
for chunk in splitter.split_text(SCHEMES_FILE.read_text(encoding="utf-8")):
    state, scheme = chunk.metadata["state"], chunk.metadata["scheme"]
    schemes.append({"state": state, "scheme": scheme,
                    "text": "State: " + state + "\nScheme: " + scheme + "\n" + chunk.page_content})

bm25 = BM25Okapi([words_of(scheme["text"]) for scheme in schemes])


# ================= PART 3: THE SEARCH FUNCTION =================

@log_step("Search BM25 by words", "Search")
def keyword_search(question, states, k=DEFAULT_K):
    """Return the k best schemes from the chosen states."""
    points = bm25.get_scores(words_of(question))              # one score for each of the 33 schemes

    found = []
    for scheme, score in zip(schemes, points):
        if scheme["state"] in states and score > 0:
            found.append({**scheme, "score": round(float(score), 3)})
    found.sort(key=lambda result: result["score"], reverse=True)

    # Keep only the strong matches
    return [result for result in found[:k] if result["score"] >= found[0]["score"] * MIN_SHARE]


# ================= PART 4: TRY IT =================

if __name__ == "__main__":
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "I need a loan for paddy crop.",
        "How much subsidy is there for a farm pond on my own patta land?",
        "Which schemes does the Assistant Executive Engineer handle?",
    ]
    for question in questions:
        print("\nQuestion:", question)
        for result in keyword_search(question, ["Tamil Nadu", "Central"]):
            print("  ", result["score"], "|", result["state"], "|", result["scheme"])
