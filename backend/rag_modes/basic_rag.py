# STEP 7 OF THE PROJECT: Basic RAG (FAISS only, then the answer)
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, and the schemes it was taken from
#
# Try it from the backend folder:  python3.12 -m rag_modes.basic_rag

from config import DEFAULT_K, DEFAULT_TEMPERATURE
from rag_modes.reply_language import change_language
from rag_modes.write_answer import write_answer
from retrieval.translate import translate_to_english
from retrieval.vector_search import vector_search


# ================= PART 1: THE BASIC RAG FUNCTION =================

def basic_rag(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
              language="English", use_vector=True, use_graph=False, use_keyword=False):
    """Answer a question using FAISS only. BM25 and the graph are never used here."""

    # 1. Tamil or Tanglish -> English
    english_question = translate_to_english(question)

    # 2. R = RETRIEVAL: find the k best schemes
    schemes = vector_search(english_question, states, k)

    # 3. A + G = AUGMENTED GENERATION: write the answer in English
    english_answer = write_answer(english_question, schemes, temperature)

    # 4. English answer -> the language the user chose
    answer = change_language(english_answer, language)

    return {
        "answer": answer,
        "english_answer": english_answer,
        "english_question": english_question,
        "sources": schemes,
    }


# ================= PART 2: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "nel payir kadan venum",
        "How much money does PM Kisan give every year?",      # not in our file
    ]

    for question in questions:
        result = basic_rag(question, states)

        print("\n==================================================")
        print("Question:", question)
        print("\nAnswer:", result["english_answer"])
        print("\nSources:")
        for source in result["sources"]:
            print("  ", source["score"], "|", source["state"], "|", source["scheme"])
