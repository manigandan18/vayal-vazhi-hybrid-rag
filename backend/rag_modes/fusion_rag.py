# STEP 17 OF THE PROJECT: Fusion RAG (ask the same question in many ways)
#
# INPUT : a question, the states, and the settings from the screen
# OUTPUT: the answer, the schemes, and the questions we searched with
#
# Try it from the backend folder:  python3.12 -m rag_modes.fusion_rag

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from config import DEFAULT_K, DEFAULT_TEMPERATURE, PROJECT_DIR
from flow_log import log_step
from llm import make_model
from rag_modes.reply_language import change_language
from rag_modes.write_answer import write_answer
from retrieval.graph_search import graph_search
from retrieval.keyword_search import keyword_search
from retrieval.hybrid_merge import RRF_NUMBER, merge_results
from retrieval.translate import translate_to_english
from retrieval.vector_search import vector_search


# ================= PART 1: WRITE THE QUESTION IN OTHER WAYS =================

class Questions(BaseModel):
    questions: list[str]


prompt_file = PROJECT_DIR / "backend" / "prompts" / "fusion_questions.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))
chain = prompt | make_model(form=Questions)


@log_step("Fusion RAG: ask the question in 3 other ways", "LLM")
def make_questions(question):
    """Return the question itself, and 3 other ways to ask it."""
    others = chain.invoke({"question": question}).questions
    return [question] + others[:3]


# ================= PART 2: SEARCH WITH ALL OF THEM, THEN JOIN =================

@log_step("Fusion RAG: join the lists of all questions (RRF)", "Python")
def join_lists(result_lists, k):
    """RRF again: a scheme gets points from every list it is in."""
    points = {}                                      # (state, scheme) -> its points
    found = {}                                       # (state, scheme) -> the result itself
    for results in result_lists:
        for rank, result in enumerate(results, start=1):
            key = (result["state"], result["scheme"])
            points[key] = points.get(key, 0) + 1 / (RRF_NUMBER + rank)
            found[key] = result

    best_keys = sorted(points, key=points.get, reverse=True)[:k]         # the k best ones
    return [found[key] for key in best_keys]


def fusion_search(question, states, k=DEFAULT_K, use_vector=True, use_graph=True, use_keyword=True):
    """Search FAISS and BM25 with every question, join the lists, then add the graph results."""
    questions = [question]
    vector_results, keyword_results = [], []

    if use_vector or use_keyword:
        questions = make_questions(question)
    if use_vector:
        vector_results = join_lists([vector_search(one_question, states, k) for one_question in questions], k)
    if use_keyword:
        keyword_results = join_lists([keyword_search(one_question, states, k) for one_question in questions], k)

    # The graph is searched only once, with the original question, to save LLM calls
    graph_results = graph_search(question, states) if use_graph else []
    return merge_results(vector_results, keyword_results, graph_results), questions


# ================= PART 3: THE FUSION RAG FUNCTION =================

def fusion_rag(question, states, k=DEFAULT_K, temperature=DEFAULT_TEMPERATURE,
               language="English", use_vector=True, use_graph=True, use_keyword=True):
    """Search with many questions, and answer from the joined results."""
    english_question = translate_to_english(question)
    schemes, questions = fusion_search(english_question, states, k, use_vector, use_graph, use_keyword)
    english_answer = write_answer(english_question, schemes, temperature)
    answer = change_language(english_answer, language)

    return {
        "answer": answer,
        "english_answer": english_answer,
        "english_question": english_question,
        "questions": questions,
        "sources": schemes,
    }


# ================= PART 4: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "nel payir kadan venum",
        "payir azhinja kaasu kidaikuma",             # will I get money if my crop is destroyed?
    ]

    for question in questions:
        result = fusion_rag(question, states)

        print("\n==================================================")
        print("Question:", question)
        print("\nSearched with:")
        for one_question in result["questions"]:
            print("  ?", one_question)
        print("\nSources:")
        for source in result["sources"]:
            print("  ", round(source["score"], 4), "|", " + ".join(source["found_by"]), "|", source["scheme"])
        print("\nAnswer:", result["english_answer"])
