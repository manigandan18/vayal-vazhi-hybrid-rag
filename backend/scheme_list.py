# THE FULL LIST: "what are all the schemes?"
#
# A search gives only the K best schemes, so it can never answer this question completely.
# Python reads the names straight from schemes.md: always complete, and no LLM call

import re

from config import SCHEMES_FILE
from flow_log import log_step

# The question must have one of these words ...
SCHEME_WORDS = {"schemes", "thittangal", "திட்டங்கள்", "திட்டங்களும்"}

# ... and every other word must be one of these. "All schemes for SC farmers" has the extra word
# "SC", so it is not a question for the full list, and it goes to the normal search
OTHER_WORDS = set("""
what which are is there the all list show give tell me please available of names name every full complete how many
do you have can i see get about government govt in your this to paddy farmer farmers for
ella ellaa enna iruku irukku iruka sollu sollunga kaattu
எல்லா அனைத்து என்ன உள்ளன இருக்கு சொல்லுங்கள் காட்டு
""".split())


def wants_full_list(question):
    """True only for a plain question like "what are all the schemes?"."""
    words = set(re.sub(r"[?.!,]", " ", question.lower()).split())
    return bool(words & SCHEME_WORDS) and words <= SCHEME_WORDS | OTHER_WORDS


@log_step("Read all scheme names from schemes.md", "Python")
def list_schemes(states):
    """Return {state: [scheme names]} for the chosen states."""
    found = {}
    state = ""
    for line in SCHEMES_FILE.read_text(encoding="utf-8").split("\n"):
        if line.startswith("# "):
            state = line[2:].strip()
        elif line.startswith("## ") and state in states:
            found.setdefault(state, []).append(line[3:].strip())
    return found


def full_list_answer(question, states):
    """The same kind of result as the RAG types give."""
    found = list_schemes(states)
    total = sum(len(names) for names in found.values())

    lines = [f"There are {total} schemes for {' and '.join(states)}."]
    for state in states:
        lines.append(f"\n**{state}**\n")
        lines += [f"{number}. {name}" for number, name in enumerate(found.get(state, []), start=1)]
    answer = "\n".join(lines)
    return {"answer": answer, "english_answer": answer, "english_question": question, "sources": []}
