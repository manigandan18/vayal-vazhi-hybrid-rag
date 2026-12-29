# STEP 13 OF THE PROJECT: join the results of FAISS, BM25 and the graph
#
# INPUT : three lists of schemes, each with the best one first
# OUTPUT: one list, with the best one first and no repeats
#
# Try it from the backend folder:  python3.12 -m retrieval.hybrid_merge

from config import DEFAULT_K
from flow_log import log_step
from retrieval.graph_search import graph_search
from retrieval.keyword_search import keyword_search
from retrieval.vector_search import vector_search

RRF_NUMBER = 60        # the usual value for RRF. It keeps rank 1 from winning too easily


# ================= PART 1: JOIN THE LISTS WITH RRF =================
# RRF = Reciprocal Rank Fusion. Every scheme gets points for its position:
#   rank 1 -> 1 / (60 + 1),   rank 2 -> 1 / (60 + 2),   and so on.
# A scheme that is in two or three lists gets points from each of them, so it moves up

@log_step("Join the search results (RRF)", "Python")
def merge_results(vector_results, keyword_results, graph_results):
    """Join the lists into one ranked list."""
    merged = {}                                      # (state, scheme) -> the joined result
    lists = [("vector", vector_results), ("keyword", keyword_results), ("graph", graph_results)]

    for source, results in lists:
        for rank, result in enumerate(results, start=1):      # rank counts 1, 2, 3...
            key = (result["state"], result["scheme"])         # NAIS exists in 3 places, so use both

            if key not in merged:                             # first time we see this scheme
                merged[key] = {
                    "state": result["state"],
                    "scheme": result["scheme"],
                    "score": 0,
                    "found_by": [],
                    "ranks": {},                      # its place in each list, to show on the screen
                    "text": "",
                }

            merged[key]["score"] += 1 / (RRF_NUMBER + rank)
            merged[key]["found_by"].append(source)
            merged[key]["ranks"][source] = rank

            # FAISS and BM25 have the same text of a scheme. Add it only once, to save tokens
            if result["text"] not in merged[key]["text"]:
                merged[key]["text"] += "[From " + source + " search]\n" + result["text"] + "\n\n"

    # Biggest score first
    return sorted(merged.values(), key=lambda result: result["score"], reverse=True)


# ================= PART 2: RUN THE SEARCHES, THEN JOIN =================
# use_vector, use_keyword and use_graph are the three on/off switches of our screen

def hybrid_search(question, states, k=DEFAULT_K, use_vector=True, use_graph=True, use_keyword=True):
    """Search FAISS (meaning), BM25 (words) and Neo4j (facts), and return one ranked list."""
    vector_results = vector_search(question, states, k) if use_vector else []
    keyword_results = keyword_search(question, states, k) if use_keyword else []
    graph_results = graph_search(question, states) if use_graph else []
    return merge_results(vector_results, keyword_results, graph_results)


# ================= PART 3: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "I need a loan for paddy crop",
        "How much subsidy is there for a farm pond on my own patta land?",
        "How much money does PM Kisan give every year?",
    ]

    for question in questions:
        print("\nQuestion:", question)
        for result in hybrid_search(question, states):
            found_by = " + ".join(result["found_by"])
            print("  ", round(result["score"], 4), "|", found_by, "|", result["scheme"])
