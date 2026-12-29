# STEP 18 OF THE PROJECT: the full pipeline (all the RAG types together)
#
#   Fusion RAG     -> finds the schemes with many questions
#   Corrective RAG -> removes the schemes that are not useful
#   Self RAG       -> checks the answer before showing it
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, and what happened at every step
#
# Try it from the backend folder:  python3.12 -m rag_modes.full_pipeline

from config import DEFAULT_K, DEFAULT_TEMPERATURE
from rag_modes.corrective_rag import grade_schemes, rewrite_question
from rag_modes.fusion_rag import fusion_search
from rag_modes.reply_language import change_language
from rag_modes.self_rag import check_and_fix
from rag_modes.write_answer import write_answer
from retrieval.translate import translate_to_english


# ================= PART 1: THE FULL PIPELINE =================

def full_pipeline(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
                  language="English", use_vector=True, use_graph=True, use_keyword=True):
    """Fusion finds, Corrective cleans, Self checks."""

    # 1. Tamil or Tanglish -> English
    english_question = translate_to_english(question)

    # 2. FUSION: search with many questions, in FAISS and in the graph
    schemes, questions = fusion_search(english_question, states, k, use_vector, use_graph, use_keyword)

    # 3. CORRECTIVE: keep only the useful schemes
    useful, removed = grade_schemes(english_question, schemes)

    # Nothing useful? Ask in other words and search once more
    retried = False
    if len(useful) == 0:
        retried = True
        new_question = rewrite_question(english_question)
        schemes, questions = fusion_search(new_question, states, k, use_vector, use_graph, use_keyword)
        useful, removed = grade_schemes(english_question, schemes)

    # 4. Write the answer in English
    first_answer = write_answer(english_question, useful, temperature)

    # 5. SELF: check the answer, and fix it once if needed
    english_answer, passed, problem = check_and_fix(english_question, useful, first_answer, temperature)

    # 6. English -> the language the user chose
    answer = change_language(english_answer, language)

    return {
        "answer": answer,
        "english_answer": english_answer,
        "english_question": english_question,
        "questions": questions,
        "sources": useful,
        "removed": removed,
        "retried": retried,
        "first_answer": first_answer,
        "problem": problem,
        "passed": passed,
    }


# ================= PART 2: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "nel payir kadan venum",
        "payir azhinja kaasu kidaikuma",
        "Which schemes does the Assistant Executive Engineer handle?",
        "How much money does PM Kisan give every year?",
    ]

    for question in questions:
        result = full_pipeline(question, states)

        print("\n==================================================")
        print("Question   :", question)
        print("Useful     :", [scheme["scheme"] for scheme in result["sources"]])
        print("Removed    :", len(result["removed"]), "schemes")
        print("Tried again:", result["retried"])
        print("Problem    :", result["problem"] or "None")
        print("Passed     :", result["passed"])
        print("\nAnswer:", result["english_answer"])
