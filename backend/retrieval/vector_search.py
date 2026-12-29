# STEP 5 OF THE PROJECT: find the schemes closest in meaning to a question
#
# INPUT : a question, and the states to search in
# OUTPUT: the best 4 schemes, each with a score
#
# Try it from the backend folder:  python3.12 -m retrieval.vector_search

from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from openai import OpenAIError

from config import DEFAULT_K, EMBEDDING_MODEL, FAISS_DIR
from flow_log import add_warning, flow, log_step


# ================= PART 1: OPEN THE SAVED FAISS STORE =================
# We must use the same embedding model that we used to build it

embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)
store = FAISS.load_local(str(FAISS_DIR), embeddings, allow_dangerous_deserialization=True)


# ================= PART 2: THE SEARCH FUNCTION =================

@log_step("Search FAISS by meaning", "Search")
def vector_search(question, states, k=DEFAULT_K):
    """Return the k best schemes from the chosen states."""

    # FAISS turns the question into numbers and finds the closest chunks
    try:
        results = store.similarity_search_with_score(
            question,
            k=k,                                 # how many schemes we want
            filter={"state": {"$in": states}},   # keep a chunk only if its state is in our list
            fetch_k=store.index.ntotal,          # look at all 33 chunks before filtering
        )
    except OpenAIError:
        # Our vectors are made by OpenAI, so another LLM cannot replace this step.
        # If a fallback LLM was chosen, BM25 and the graph can still find the schemes
        if not (flow.get() or {}).get("fallback"):
            raise
        add_warning("FAISS search needs OpenAI, so it was skipped.")
        return []

    # Put each result in a simple dictionary
    schemes = []
    for chunk, distance in results:
        # FAISS gives a distance: smaller means closer.
        # We turn it into a score: bigger means closer, and 1 is a perfect match
        score = 1 - distance / 2

        schemes.append({
            "state": chunk.metadata["state"],
            "scheme": chunk.metadata["scheme"],
            "text": chunk.page_content,
            "score": round(float(score), 3),
        })
    return schemes


# ================= PART 3: TRY IT =================
# This part runs only when we start this file ourselves,
# not when another file imports vector_search

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "I need a loan to grow paddy",           # English
        "நெல் பயிர் கடன் வேண்டும்",                  # Tamil
        "nel payir kadan venum",                 # Tanglish
        "crop insurance",                        # Kerala must not come here
    ]

    for question in questions:
        print("\nQuestion:", question)
        for result in vector_search(question, states):
            print("  ", result["score"], "|", result["state"], "|", result["scheme"])
