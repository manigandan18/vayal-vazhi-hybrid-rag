# THE FLOW LOG: writes down what happens at every step, from the question to the answer
#
# How it works:
#   1. start_flow() begins an empty list for one question
#   2. every function marked with @log_step adds one line to that list:
#      what went in, what came out, how long it took, and how many tokens it used
#   3. the screen shows the list, so we can see the whole journey of a question
#
# The same steps are also sent to LangSmith, if LANGSMITH_TRACING=true in .env

import functools
import inspect
import time
from contextvars import ContextVar           # keeps the flows of two users apart

from langsmith import traceable

flow = ContextVar("flow", default=None)      # the flow of the question we are answering now


# ================= PART 1: START AND READ A FLOW =================

def start_flow(usage, fallback=None):
    """Begin a new flow. "usage" counts the tokens of every LLM call. "fallback" is the spare LLM."""
    flow.set({"steps": [], "warnings": [], "usage": usage, "fallback": fallback})
    return flow.get()


def add_warning(text):
    """Write a warning that the user should see, like "the graph is not reachable"."""
    if flow.get() is not None and text not in flow.get()["warnings"]:
        flow.get()["warnings"].append(text)


def count_tokens(usage):
    """Add up the tokens of all models used so far."""
    tokens_in = sum(model["input_tokens"] for model in usage.usage_metadata.values())
    tokens_out = sum(model["output_tokens"] for model in usage.usage_metadata.values())
    return tokens_in, tokens_out


# ================= PART 2: MAKE A VALUE SHORT ENOUGH TO SHOW =================

def short(value):
    """Schemes become small lines (name, state, score). Long texts are cut."""
    if isinstance(value, dict) and "scheme" in value:
        keep = ["scheme", "state", "score", "found_by", "ranks", "reason"]
        small = {name: value[name] for name in keep if name in value}
        if "score" in small:
            small["score"] = round(small["score"], 4)
        return small
    if isinstance(value, dict):
        return {name: short(item) for name, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [short(item) for item in value]
    if isinstance(value, str) and len(value) > 1500:
        return value[:1500] + " ..."
    return value


# ================= PART 3: THE @log_step MARK =================

def log_step(title, kind):
    """Put this above a function to log it. kind is "LLM", "Search" or "Python"."""

    def decorate(function):
        traced = traceable(name=title)(function)             # the same step for LangSmith

        @functools.wraps(function)
        def run_and_log(*args, **kwargs):
            now = flow.get()
            if now is None:                                  # started from the terminal: no log needed
                return traced(*args, **kwargs)

            tokens_before = count_tokens(now["usage"])
            started = time.time()
            result = traced(*args, **kwargs)
            seconds = time.time() - started
            tokens_after = count_tokens(now["usage"])

            # The names of the inputs, like question="...", k=4
            went_in = inspect.signature(function).bind(*args, **kwargs).arguments
            now["steps"].append({
                "title": title,
                "kind": kind,
                "input": short(dict(went_in)),
                "output": short(result),
                "seconds": round(seconds, 2),
                "tokens": sum(tokens_after) - sum(tokens_before),
            })
            return result

        return run_and_log

    return decorate
