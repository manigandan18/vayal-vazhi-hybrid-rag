# STEP 16 OF THE PROJECT: Self RAG (check the answer before showing it)
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, and whether it passed the check
#
# Try it from the backend folder:  python3.12 -m rag_modes.self_rag

import re

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from config import DEFAULT_K, DEFAULT_TEMPERATURE, PROJECT_DIR
from flow_log import log_step
from llm import make_model
from rag_modes.officer_check import asks_about_its_officer, missing_schemes
from rag_modes.reply_language import change_language, find_numbers
from rag_modes.write_answer import NOT_FOUND, write_answer
from retrieval.hybrid_merge import hybrid_search
from retrieval.translate import translate_to_english


# ================= PART 1: THE CHECKER'S FORM =================
# We ask for proof (two lists), not only "good or bad".
# Empty lists mean the answer is fine

class Check(BaseModel):
    wrong_facts: list[str]
    unrelated_schemes: list[str]


prompt_file = PROJECT_DIR / "backend" / "prompts" / "check_answer.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))
chain = prompt | make_model(form=Check)


# ================= PART 2: CHECK AN ANSWER =================

@log_step("Self RAG: check the answer", "LLM")
def check_answer(question, schemes, answer):
    """Return two lists: the wrong facts, and the names of unrelated schemes."""
    if answer == NOT_FOUND:
        return [], []                                # it claims nothing, so there is nothing to check

    all_text = "\n\n".join(scheme["text"] for scheme in schemes)

    # Check 1, by Python, free: is there a number that is not in the schemes or the question?
    # First remove list numbers like "1. " at the start of a line, they are not facts
    answer_without_list = re.sub(r"(?m)^\s*\d+\.\s", "", answer)
    invented = find_numbers(answer_without_list) - find_numbers(all_text) - find_numbers(question)
    if invented:
        return ["Numbers not in the scheme details: " + ", ".join(sorted(invented))], []

    # Check 2, by Python, free: is a scheme missing?
    missing = missing_schemes(question, schemes, answer)
    if missing:
        return ["These schemes are missing in the answer: " + ", ".join(missing)], []

    # Check 3, by the LLM: wrong facts and unrelated schemes
    check = chain.invoke({"question": question, "schemes": all_text, "answer": answer})

    # Keep only real scheme names, and never drop a scheme whose officer was asked about
    unrelated = []
    for scheme in schemes:
        if scheme["scheme"] in check.unrelated_schemes and not asks_about_its_officer(question, scheme):
            unrelated.append(scheme["scheme"])
    return check.wrong_facts, unrelated


# ================= PART 3: CHECK, AND FIX ONCE =================

def check_and_fix(question, schemes, answer, temperature=DEFAULT_TEMPERATURE):
    """Check the answer. If there is a problem, write it again once and check again."""
    wrong_facts, unrelated = check_answer(question, schemes, answer)
    if not wrong_facts and not unrelated:
        return answer, True, ""                      # passed the first time

    problem = "; ".join(wrong_facts)
    if unrelated:
        problem += " Unrelated schemes: " + ", ".join(unrelated)

    # Take the unrelated schemes away, so the LLM cannot write about them again.
    # (If that would leave nothing, keep them all)
    remaining = [scheme for scheme in schemes if scheme["scheme"] not in unrelated] or schemes

    # Tell the LLM what was wrong, so it does not repeat the mistake
    note = "\n(Your last answer had this problem. Fix it: " + problem.strip() + ")"
    new_answer = write_answer(question + note, remaining, temperature)

    wrong_facts, unrelated = check_answer(question, remaining, new_answer)
    passed = not wrong_facts and not unrelated
    return new_answer, passed, problem.strip()


# ================= PART 4: THE SELF RAG FUNCTION =================

def self_rag(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
             language="English", use_vector=True, use_graph=True, use_keyword=True):
    """Hybrid RAG, and then a check of the answer."""

    # 1. The same as Hybrid RAG
    english_question = translate_to_english(question)
    schemes = hybrid_search(english_question, states, k, use_vector, use_graph, use_keyword)
    first_answer = write_answer(english_question, schemes, temperature)

    # 2. Check the answer, and fix it once if needed
    english_answer, passed, problem = check_and_fix(english_question, schemes, first_answer, temperature)
    answer = change_language(english_answer, language)

    return {
        "answer": answer,
        "english_answer": english_answer,
        "english_question": english_question,
        "sources": schemes,
        "first_answer": first_answer,
        "problem": problem,                          # what was wrong with the first answer
        "passed": passed,                            # False = show a warning on the screen
    }


# ================= PART 5: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "nel payir kadan venum",
        "How much money does PM Kisan give every year?",
    ]

    for question in questions:
        result = self_rag(question, states)

        print("\n==================================================")
        print("Question:", question)
        print("\nFirst answer:", result["first_answer"])
        print("\nProblem found:", result["problem"] or "None")
        if result["problem"]:
            print("\nNew answer:", result["english_answer"])
        print("\nPassed the check:", result["passed"])

    # A test of the checker itself: we give it a wrong answer on purpose
    schemes = hybrid_search("Subsidy for a 5 HP pumpset", states)
    wrong = "An SC farmer gets Rs.9000 for a 5 HP pumpset."
    print("\n==================================================")
    print("Wrong answer on purpose:", wrong)
    print("Problem found:", check_answer("Subsidy for a 5 HP pumpset", schemes, wrong)[0])
