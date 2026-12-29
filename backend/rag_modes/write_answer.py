# THE "AUGMENTED" AND "GENERATION" PARTS OF RAG
# Every RAG type uses this file, so we write this code only once
#
# INPUT : an English question, and the schemes that were found
# OUTPUT: an English answer, written only from those schemes

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from config import DEFAULT_TEMPERATURE, PROJECT_DIR
from flow_log import log_step
from llm import make_model

NOT_FOUND = "I could not find this in the TNAU scheme page."

prompt_file = PROJECT_DIR / "backend" / "prompts" / "answer.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))


@log_step("Write the answer", "LLM")
def write_answer(english_question, schemes, temperature=DEFAULT_TEMPERATURE):
    """Write the answer from the given schemes."""

    # No schemes? Then there is nothing to read, and no need to pay for an LLM call
    if len(schemes) == 0:
        return NOT_FOUND

    # A = AUGMENTED: join the scheme texts, best match first, with a line between them
    texts = []
    for scheme in schemes:
        texts.append(scheme["text"])
    context = "\n\n----------\n\n".join(texts)

    # G = GENERATION: the LLM writes the answer
    chain = prompt | make_model(temperature) | StrOutputParser()
    return chain.invoke({"context": context, "question": english_question})
