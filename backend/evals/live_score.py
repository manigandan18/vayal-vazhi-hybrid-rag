# THE SCORE OF ONE ANSWER (DeepEval)
#
# INPUT : the question, the answer, and the texts of the schemes it was written from
# OUTPUT: two scores from 0 to 1, each with a reason
#
#   Faithfulness     -> is every fact in the answer written in our schemes? (nothing made up)
#   Answer relevancy -> does the answer give what the farmer asked?
#
# An LLM gives these scores, so they are a good hint, not a proof

import os

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")       # don't send usage data to DeepEval

from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric
from deepeval.test_case import LLMTestCase

from config import CHAT_MODEL, PASS_SCORE


def score_answer(question, answer, texts, with_reason=True):
    """Return a list with one line for each metric."""
    test_case = LLMTestCase(input=question, actual_output=answer, retrieval_context=texts)

    scores = []
    for name, Metric in [("Faithfulness", FaithfulnessMetric), ("Answer relevancy", AnswerRelevancyMetric)]:
        metric = Metric(threshold=PASS_SCORE, model=CHAT_MODEL, include_reason=with_reason, async_mode=False)
        metric.measure(test_case, _show_indicator=False)
        scores.append({
            "name": name,
            "score": round(metric.score, 2),
            "passed": metric.score >= PASS_SCORE,
            "reason": metric.reason or "",
        })
    return scores
