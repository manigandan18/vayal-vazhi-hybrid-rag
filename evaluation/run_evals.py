# THE SCORECARD: asks our 15 test questions to every RAG type and gives marks
#
# Five marks for each answer:
#   Right scheme  -> Python: did we find the scheme we expected?          (free)
#   Right facts   -> Python: are the expected numbers in the answer?      (free)
#   No extra      -> Python: does it leave out schemes that don't fit?    (free)
#   Faithfulness  -> DeepEval: is every fact from our schemes?            (uses OpenAI)
#   Relevancy     -> DeepEval: does the answer give what was asked?       (uses OpenAI)
#
# Run from the project folder:
#   python3.12 evaluation/run_evals.py --limit 2          a quick try with 2 questions
#   python3.12 evaluation/run_evals.py                    3 RAG types, all 15 questions
#   python3.12 evaluation/run_evals.py --all              all 6 RAG types
#   python3.12 evaluation/run_evals.py --no-deepeval      only the three free marks

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "backend"))             # so Python finds our backend files

from chatbot import MODES, ask
from config import CHAT_MODEL, DEFAULT_K, SCORECARD_FILE, STATES
from evals.live_score import score_answer
from rag_modes.reply_language import find_numbers
from scheme_list import list_schemes


# ================= PART 1: THE THREE FREE MARKS =================

def right_scheme(test, log):
    """1 if the expected schemes were found, 0 if not."""
    if test["need"] == "none":                               # the right answer is "could not find"
        return int(log["status"] == "not found")
    found = [source["scheme"] for source in log["sources"]]
    hits = [name in found for name in test["schemes"]]
    return int(any(hits) if test["need"] == "any" else all(hits))


def right_facts(test, log):
    """1 if the answer has all the expected numbers. No numbers expected? Then it must name the schemes."""
    if test["need"] == "none":
        return int(log["status"] == "not found")
    if test["facts"]:
        return int(set(test["facts"]) <= find_numbers(log["english_answer"]))
    return int(all(name in log["english_answer"] for name in test["schemes"]))


def no_extra(test, answer):
    """1 if the answer names no other scheme than the expected ones.

    Example: "nel payir kadan venum" is about Crop Loan. An answer that also talks about
    the paddy price has the right fact, but it confuses the farmer.
    """
    names = sorted({name for state in list_schemes(STATES + ["Central"]).values() for name in state}, key=len, reverse=True)
    text = answer.lower()
    for name in names:                                       # long names first, so "Crop Loan" is not found inside another name
        if name.lower() in text:
            if name not in test["schemes"]:
                return 0
            text = text.replace(name.lower(), "")
    return 1


# ================= PART 2: RUN THE TESTS =================

def average(values):
    """The average, or None if there is nothing to count."""
    values = [value for value in values if value is not None]
    return round(sum(values) / len(values), 2) if values else None


def save(results, modes):
    """Save after every question, so nothing is lost if we stop in the middle."""
    summary = []
    for mode in modes:
        rows = [row for row in results if row["mode"] == mode]
        if rows:
            summary.append({
                "mode": mode, "questions": len(rows),
                "right_scheme": average([row["right_scheme"] for row in rows]),
                "right_facts": average([row["right_facts"] for row in rows]),
                "no_extra": average([row["no_extra"] for row in rows]),
                "faithfulness": average([row["faithfulness"] for row in rows]),
                "relevancy": average([row["relevancy"] for row in rows]),
                "seconds": average([row["seconds"] for row in rows]),
                "tokens": round(average([row["tokens"] for row in rows])),
            })
    SCORECARD_FILE.parent.mkdir(parents=True, exist_ok=True)
    card = {"time": datetime.now().strftime("%d %b %Y, %I:%M %p"), "model": CHAT_MODEL, "k": DEFAULT_K,
            "summary": summary, "results": results}
    SCORECARD_FILE.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=15, help="how many questions")
    parser.add_argument("--all", action="store_true", help="test all 6 RAG types")
    parser.add_argument("--no-deepeval", action="store_true", help="only the free marks")
    args = parser.parse_args()

    tests = json.loads((PROJECT_DIR / "evaluation" / "questions.json").read_text(encoding="utf-8"))[:args.limit]
    modes = list(MODES) if args.all else ["Basic RAG", "Hybrid RAG", "Full pipeline"]

    results = []
    for mode in modes:
        print("\n" + mode)
        for test in tests:
            row = {"mode": mode, "id": test["id"], "question": test["question"], "tests": test["tests"],
                   "faithfulness": None, "relevancy": None, "error": ""}
            try:
                # The guardrail is off: here we test the RAG, not the guard
                log = ask(test["question"], [test["state"], "Central"], mode, DEFAULT_K, 0.0, "English",
                          True, True, use_guard=False)
                row.update({"answer": log["english_answer"], "right_scheme": right_scheme(test, log),
                            "right_facts": right_facts(test, log),
                            "no_extra": no_extra(test, log["english_answer"]), "seconds": log["seconds"],
                            "tokens": log["tokens_in"] + log["tokens_out"]})

                # "Could not find" has no facts to check, so DeepEval would give a strange score
                if not args.no_deepeval and log["status"] == "answered":
                    texts = [source["text"] for source in log["sources"]]
                    scores = score_answer(log["english_question"], log["english_answer"], texts, with_reason=False)
                    row["faithfulness"], row["relevancy"] = scores[0]["score"], scores[1]["score"]
            except Exception as error:                       # one failed question must not stop the test
                row["error"] = str(error)[:300]
                for name in ["right_scheme", "right_facts", "no_extra"]:
                    row.setdefault(name, 0)
                row.setdefault("seconds", 0)
                row.setdefault("tokens", 0)
                row.setdefault("answer", "")

            results.append(row)
            summary = save(results, modes)
            mark = "OK  " if row["right_scheme"] and row["right_facts"] and row["no_extra"] else "MISS"
            print(f"  {mark} {test['id']:>2}. {test['question'][:50]:<50} faithful {row['faithfulness']}  relevant {row['relevancy']} {row['error'][:60]}")

    print(f"\n{'RAG type':<16}{'Scheme':>8}{'Facts':>8}{'No extra':>10}{'Faithful':>10}{'Relevant':>10}{'Seconds':>9}{'Tokens':>8}")
    for line in summary:
        print(f"{line['mode']:<16}{line['right_scheme']:>8}{line['right_facts']:>8}{line['no_extra']:>10}{str(line['faithfulness']):>10}"
              f"{str(line['relevancy']):>10}{line['seconds']:>9}{line['tokens']:>8}")
    print("\nSaved. Open the Scorecard tab on the screen to see it.")


if __name__ == "__main__":
    main()
