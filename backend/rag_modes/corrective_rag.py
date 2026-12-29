# STEP 15 OF THE PROJECT: Corrective RAG (check the schemes before writing the answer)
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, the useful schemes, and the schemes we removed
#
# Try it from the backend folder:  python3.12 -m rag_modes.corrective_rag

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from config import DEFAULT_K, DEFAULT_TEMPERATURE, PROJECT_DIR
from flow_log import log_step
from llm import make_model
from rag_modes.officer_check import asks_about_its_officer
from rag_modes.reply_language import change_language
from rag_modes.write_answer import write_answer
from retrieval.hybrid_merge import hybrid_search
from retrieval.translate import translate_to_english

PROMPTS = PROJECT_DIR / "backend" / "prompts"


# ================= PART 1: THE GRADER =================
# The LLM fills one line of this form for every scheme.
# "reason" comes before "useful", so the LLM thinks first and decides after

class Grade(BaseModel):
    number: int
    reason: str
    useful: bool


class GradeSheet(BaseModel):
    grades: list[Grade]


grade_prompt = ChatPromptTemplate.from_template((PROMPTS / "grade_schemes.txt").read_text(encoding="utf-8"))
grade_chain = grade_prompt | make_model(form=GradeSheet)


@log_step("Corrective RAG: remove schemes that are not useful", "LLM")
def grade_schemes(question, schemes):
    """Split the schemes into useful and removed ones."""
    if len(schemes) == 0:
        return [], []

    # Give every scheme a number, so the LLM can point to it
    texts = []
    for number, scheme in enumerate(schemes, start=1):
        texts.append(f"Scheme number {number}:\n{scheme['text']}")
    sheet = grade_chain.invoke({"question": question, "schemes": "\n\n".join(texts)})

    # number -> its grade, so we can look it up easily
    grades = {grade.number: grade for grade in sheet.grades}

    useful, removed = [], []
    for number, scheme in enumerate(schemes, start=1):
        grade = grades.get(number)
        if asks_about_its_officer(question, scheme):  # Python can prove this one, so ignore the LLM
            useful.append(scheme)
        elif grade is None:                          # the LLM forgot this one: keep it, to be safe
            useful.append(scheme)
        elif grade.useful:
            useful.append(scheme)
        else:
            removed.append({"state": scheme["state"], "scheme": scheme["scheme"], "reason": grade.reason})
    return useful, removed


# ================= PART 2: THE REWRITER =================

rewrite_prompt = ChatPromptTemplate.from_template((PROMPTS / "rewrite_question.txt").read_text(encoding="utf-8"))
rewrite_chain = rewrite_prompt | make_model() | StrOutputParser()


@log_step("Corrective RAG: ask in other words", "LLM")
def rewrite_question(question):
    """Return the same question in other words."""
    return rewrite_chain.invoke({"question": question}).strip()


# ================= PART 3: THE CORRECTIVE RAG FUNCTION =================

def corrective_rag(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
                   language="English", use_vector=True, use_graph=True, use_keyword=True):
    """Search, check the schemes, and answer only from the useful ones."""

    # 1. Translate and search, the same as Hybrid RAG
    english_question = translate_to_english(question)
    schemes = hybrid_search(english_question, states, k, use_vector, use_graph, use_keyword)

    # 2. CHECK: keep only the useful schemes
    useful, removed = grade_schemes(english_question, schemes)

    # 3. CORRECT: nothing useful? Ask in other words and try once more. Only once, to save tokens
    retried = False
    if len(useful) == 0:
        retried = True
        new_question = rewrite_question(english_question)
        schemes = hybrid_search(new_question, states, k, use_vector, use_graph, use_keyword)
        useful, removed = grade_schemes(english_question, schemes)      # check against the ORIGINAL question

    # 4. Answer from the useful schemes. If there are none, write_answer says "could not find"
    english_answer = write_answer(english_question, useful, temperature)
    answer = change_language(english_answer, language)

    return {
        "answer": answer,
        "english_answer": english_answer,
        "english_question": english_question,
        "sources": useful,
        "removed": removed,
        "retried": retried,
    }


# ================= PART 4: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "nel payir kadan venum",
        "Which schemes does the Assistant Executive Engineer handle?",
        "How much money does PM Kisan give every year?",
    ]

    for question in questions:
        result = corrective_rag(question, states)

        print("\n==================================================")
        print("Question:", question)
        print("Tried again:", result["retried"])
        print("\nUseful:")
        for source in result["sources"]:
            print("  +", source["scheme"])
        print("Removed:")
        for scheme in result["removed"]:
            print("  -", scheme["scheme"], "->", scheme["reason"])
        print("\nAnswer:", result["english_answer"])
