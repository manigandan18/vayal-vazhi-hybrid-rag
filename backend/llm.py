# THE LLM: every file that needs an LLM gets it from here
#
#   1. First we ask OpenAI (gpt-4o-mini)
#   2. If OpenAI fails, and the user chose a fallback LLM on the screen, we ask that one
#
# Gemini and Groq understand the same messages as OpenAI.
# So we use the same ChatOpenAI class, and only change the address, the key and the model name

import os

from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI
from openai import OpenAIError

from config import CHAT_MODEL, FALLBACK_LLMS, REASONING_EFFORT
from flow_log import add_warning, flow


def connect(name, temperature):
    """Return a chat model. name = None means OpenAI."""
    if name is None:
        return ChatOpenAI(model=CHAT_MODEL, temperature=temperature, reasoning_effort=REASONING_EFFORT)

    settings = FALLBACK_LLMS[name]
    return ChatOpenAI(model=settings["model"], base_url=settings["address"],
                      api_key=os.getenv(settings["key_name"]), temperature=temperature)


def make_model(temperature=0, form=None):
    """Return a model for a chain. form = a Pydantic class, if the reply must fill a form."""

    def ask(messages):
        now = flow.get() or {}                       # the question we are answering now
        fallback = now.get("fallback")               # the LLM chosen in the dropdown, or None

        def send(name):
            model = connect(name, temperature)
            if form is not None:
                # OpenAI uses its default way to fill a form. "function_calling" works with the others too
                model = model.with_structured_output(form) if name is None else \
                        model.with_structured_output(form, method="function_calling")
            reply = model.invoke(messages)
            if reply is None:                        # the model wrote text, but did not fill the form
                raise OpenAIError("The LLM did not fill the form.")
            return reply

        # OpenAI already failed for this question? Then don't wait for it again
        if now.get("openai_failed"):
            return send(fallback)

        try:
            return send(None)
        except OpenAIError as error:
            if fallback is None:
                raise                                # no fallback chosen: show the error
            print("OpenAI error, using the fallback:", error)
            now["openai_failed"] = True
            add_warning(f"OpenAI did not answer, so {fallback} was used.")
            return send(fallback)

    return RunnableLambda(ask)
