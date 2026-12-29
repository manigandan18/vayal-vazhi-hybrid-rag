# STEP 10 OF THE PROJECT: the LLM reads each scheme and picks out the facts
#
# INPUT : data/processed/schemes.md
# OUTPUT: data/processed/scheme_facts.json   (we check this file before using it)
#
# Run from the backend folder:  python3.12 -m ingestion.extract_facts

import json                                      # saves Python data in a file
import re                                        # finds numbers in a text
from typing import Literal                       # "only these values are allowed"

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_text_splitters import MarkdownHeaderTextSplitter
from pydantic import BaseModel, Field            # describes the shape of the reply we want

from config import CHAT_MODEL, DATA_DIR, PROJECT_DIR, REASONING_EFFORT, SCHEMES_FILE

FACTS_FILE = DATA_DIR / "processed" / "scheme_facts.json"

# An empty list means: read all 33 schemes.
# To test only a few, write their names here, like:  ONLY_THESE = ["Crop Loan"]
ONLY_THESE = []


# ================= PART 1: THE FORM THE LLM MUST FILL =================
# Without a form, the LLM can reply in any style. With a form, we always get the same fields

class Benefit(BaseModel):
    item: str = Field(description="What the benefit is for, like 'Pump sets below 5 HP'")
    amount: str = Field(description="The amount or main terms, copied exactly")
    # The LLM must choose from this list, so we never get both "SC/ST" and "Scheduled Caste"
    farmer_groups: list[Literal[
        "All farmers", "SC/ST farmers", "Small and marginal farmers", "Women farmers", "Other farmers"
    ]] = Field(description="Who gets this benefit")


class SchemeFacts(BaseModel):
    eligibility: str = Field(description="Who can apply, with all limits and shares")
    benefits: list[Benefit]
    officers: list[str]


# ================= PART 2: PROMPT AND MODEL =================

prompt_file = PROJECT_DIR / "backend" / "prompts" / "extract_facts.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))
model = ChatOpenAI(model=CHAT_MODEL, temperature=0, reasoning_effort=REASONING_EFFORT)
chain = prompt | model.with_structured_output(SchemeFacts)       # the reply comes back as our form


# ================= PART 3: SMALL HELPERS =================

def find_numbers(text):
    """Example: "Rs.6,000 or 50%" gives {"6000", "50"}"""
    return set(re.findall(r"\d+", text.replace(",", "")))


def tidy_officer(name):
    """The page writes the same officer in different ways. Make them all look the same"""
    name = name.replace("officer", "Officer").replace("seed", "Seed")
    name = name.replace(" ,", ",")
    name = re.sub(r"\s*/\s*", " / ", name)       # exactly one space on each side of /
    name = name.removeprefix("The ")             # "The Joint Director" -> "Joint Director"
    return name.strip(" .")


# ================= PART 4: READ EACH SCHEME =================

splitter = MarkdownHeaderTextSplitter([("#", "state"), ("##", "scheme")])
chunks = splitter.split_text(SCHEMES_FILE.read_text(encoding="utf-8"))

all_facts = []
for chunk in chunks:
    state = chunk.metadata["state"]              # we already know these two,
    scheme = chunk.metadata["scheme"]            # so we don't ask the LLM for them
    if ONLY_THESE and scheme not in ONLY_THESE:
        continue

    facts = chain.invoke({"text": chunk.page_content})
    facts = facts.model_dump()                   # form -> simple Python dictionary

    # Rule in Python: "All farmers" already includes every other group
    for benefit in facts["benefits"]:
        if "All farmers" in benefit["farmer_groups"]:
            benefit["farmer_groups"] = ["All farmers"]

    facts["officers"] = [tidy_officer(name) for name in facts["officers"]]
    all_facts.append({"state": state, "scheme": scheme, **facts})

    # Show what the LLM found
    print("\n" + state, "|", scheme)
    print("  Eligibility:", facts["eligibility"])
    for benefit in facts["benefits"]:
        print("  Benefit:", benefit["item"], "->", benefit["amount"], "->", benefit["farmer_groups"])
    for officer in facts["officers"]:
        print("  Officer:", officer)

    # Check 1: did the LLM write a number that is not in the scheme?
    written = ""
    for benefit in facts["benefits"]:
        written += " " + benefit["item"] + " " + benefit["amount"]
    invented = find_numbers(written) - find_numbers(chunk.page_content)
    if invented:
        print("  CHECK: numbers not in the scheme:", invented)

    # Check 2: did the LLM miss any "Rs." amount?
    rupees = set(re.findall(r"Rs\.?\s*(\d+)", chunk.page_content.replace(",", "")))
    missed = rupees - find_numbers(written)
    if missed:
        print("  CHECK: amounts the LLM missed:", missed)


# ================= PART 5: SAVE =================

with open(FACTS_FILE, "w", encoding="utf-8") as file:
    json.dump(all_facts, file, indent=2, ensure_ascii=False)
print("\nSaved", len(all_facts), "schemes to scheme_facts.json")