# STEP 8 OF THE PROJECT: give the finished English answer in Tamil or Tanglish
#
# INPUT : an English answer, and the language the user chose
# OUTPUT: the same answer in that language
#
# Try it from the backend folder:  python3.12 -m rag_modes.reply_language

import re                                                     # finds patterns, like numbers, in a text

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from config import PROJECT_DIR
from flow_log import log_step
from llm import make_model


# ================= PART 1: PROMPT AND MODEL =================

prompt_file = PROJECT_DIR / "backend" / "prompts" / "reply_language.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))
model = make_model(temperature=0)
chain = prompt | model | StrOutputParser()


# ================= PART 2: FIND ALL THE NUMBERS IN A TEXT =================

def find_numbers(text):
    """Example: "Rs.6,000 or 50%" gives {"6000", "50"}"""
    text = text.replace(",", "")                 # 6,000 and 6000 are the same amount
    return set(re.findall(r"\d+", text))         # \d+ means one or more digits together


# ================= PART 3: CHANGE THE LANGUAGE, THEN CHECK =================

@log_step("Give the answer in the chosen language", "LLM")
def change_language(answer, language):
    """Return the answer in the chosen language."""
    if language == "English":
        return answer                            # nothing to do, so no LLM call and no cost

    new_answer = chain.invoke({"answer": answer, "language": language}).strip()

    # Safety check: both answers must have exactly the same numbers.
    # If an amount was changed, added or lost, we show the safe English answer
    if find_numbers(new_answer) != find_numbers(answer):
        return "(Shown in English to keep the amounts correct)\n" + answer

    return new_answer


# ================= PART 4: TRY IT =================

if __name__ == "__main__":
    answer = ("Replacement of Old Pumpsets with New Pumpsets (Tamil Nadu): an SC farmer gets "
              "Rs.6000 or 50% of the cost of the pump set, whichever is less.")

    for language in ["English", "Tamil", "Tanglish"]:
        print("\n" + language + ":")
        print(change_language(answer, language))
