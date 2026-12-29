# STEP 14 OF THE PROJECT: Hybrid RAG (FAISS + BM25 + Knowledge Graph, then the answer)
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, and the schemes it was taken from
#
# Try it from the backend folder:  python3.12 -m rag_modes.hybrid_rag

from config import DEFAULT_K, DEFAULT_TEMPERATURE
from rag_modes.reply_language import change_language
from rag_modes.write_answer import write_answer
from retrieval.hybrid_merge import hybrid_search
from retrieval.translate import translate_to_english


# ================= PART 1: THE HYBRID RAG FUNCTION =================

def hybrid_rag(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
               language="English", use_vector=True, use_graph=True, use_keyword=True):
    """Answer a question using FAISS, BM25 and the Knowledge Graph."""

    # 1. Tamil or Tanglish -> English
    english_question = translate_to_english(question)

    # 2. R = RETRIEVAL: search FAISS, BM25 and Neo4j, and join the results
    schemes = hybrid_search(english_question, states, k, use_vector, use_graph, use_keyword)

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
        "nel payir kadan venum",                       # Basic RAG got this wrong
        "நெல் பயிர் கடன் வேண்டும்",                        # Basic RAG got this wrong
        "Which schemes does the Assistant Executive Engineer handle?",
        "How much money does PM Kisan give every year?",
    ]

    for question in questions:
        result = hybrid_rag(question, states)

        print("\n==================================================")
        print("Question:", question)
        print("\nAnswer:", result["english_answer"])
        print("\nSources:")
        for source in result["sources"]:
            print("  ", round(source["score"], 4), "|", " + ".join(source["found_by"]), "|", source["scheme"])