# STEP 6 OF THE PROJECT: turn a Tamil or Tanglish question into English
#
# INPUT : "nel payir kadan venum"
# OUTPUT: "I need a paddy crop loan"
#
# Try it from the backend folder:  python3.12 -m retrieval.translate

from langchain_core.output_parsers import StrOutputParser     # takes only the text from the reply
from langchain_core.prompts import ChatPromptTemplate         # fills the question into our prompt

from config import PROJECT_DIR
from flow_log import log_step
from llm import make_model


# ================= PART 1: READ THE PROMPT FROM ITS FILE =================

prompt_file = PROJECT_DIR / "backend" / "prompts" / "translate.txt"
prompt_text = prompt_file.read_text(encoding="utf-8")
prompt = ChatPromptTemplate.from_template(prompt_text)        # {question} is the empty place to fill


# ================= PART 2: PREPARE THE CHAT MODEL =================
# Temperature is always 0 here: we want the same translation every time.
# The temperature slider in the UI is only for the final answer

model = make_model(temperature=0)


# ================= PART 3: JOIN THEM INTO A CHAIN =================
# fill the prompt  ->  send it to the model  ->  take out the text

chain = prompt | model | StrOutputParser()


@log_step("Translate the question to English", "LLM")
def translate_to_english(question):
    """Return the question in English."""
    return chain.invoke({"question": question}).strip()


# ================= PART 4: TRY IT, BEFORE AND AFTER =================

if __name__ == "__main__":
    from retrieval.vector_search import vector_search

    states = ["Tamil Nadu", "Central"]
    questions = [
        "I need a loan to grow paddy",           # English
        "நெல் பயிர் கடன் வேண்டும்",                  # Tamil
        "nel payir kadan venum",                 # Tanglish
        "vidhai ku maniyam iruka",               # Tanglish: is there a subsidy for seed?
    ]

    for question in questions:
        english = translate_to_english(question)

        before = vector_search(question, states, k=1)[0]      # search with the original words
        after = vector_search(english, states, k=1)[0]        # search with the English words

        print("\nQuestion:", question)
        print("English :", english)
        print("  Before:", before["score"], "|", before["scheme"])
        print("  After :", after["score"], "|", after["scheme"])
