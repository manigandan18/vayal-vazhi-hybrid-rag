# Free tests: no OpenAI call and no Neo4j needed
# Run from the project folder:  python3.12 -m pytest tests

import json
import os
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "backend"))
sys.path.insert(0, str(PROJECT_DIR / "evaluation"))
os.environ.setdefault("OPENAI_API_KEY", "not-a-real-key")        # the files only need it to load

from cache import make_key
from rag_modes.officer_check import missing_schemes
from rag_modes.reply_language import find_numbers
from retrieval.keyword_search import keyword_search
from retrieval.web_search import is_allowed_site
from scheme_list import list_schemes, wants_full_list

MARKDOWN = (PROJECT_DIR / "data" / "processed" / "schemes.md").read_text(encoding="utf-8")
QUESTIONS = json.loads((PROJECT_DIR / "evaluation" / "questions.json").read_text(encoding="utf-8"))


def scheme_text(state, name):
    """The part of schemes.md that belongs to one scheme."""
    state_part = MARKDOWN.split(f"# {state}\n", 1)[1].split("\n# ")[0]
    return state_part.split(f"## {name}\n", 1)[1].split("\n## ")[0]


def test_all_33_schemes_are_in_the_file():
    assert MARKDOWN.count("\n## ") == 33


def test_merged_cell_is_repeated():
    line = next(line for line in MARKDOWN.split("\n") if line.startswith("Cost of renewal"))
    assert line.count("Rs.1500") == 2


def test_find_numbers():
    assert find_numbers("Rs.6,000 or 50%") == {"6000", "50"}


def test_there_are_15_questions():
    assert len(QUESTIONS) == 15


def test_expected_answers_are_really_on_the_page():
    """Every scheme and number we expect must be in schemes.md, or the test question itself is wrong."""
    for question in QUESTIONS:
        texts = []
        for name in question["schemes"]:
            state = question["state"] if f"## {name}\n" in MARKDOWN.split(f"# {question['state']}\n", 1)[1].split("\n# ")[0] else "Central"
            texts.append(scheme_text(state, name))
        for number in question["facts"]:
            places = [number in find_numbers(text) for text in texts]
            assert any(places) if question["need"] == "any" else all(places), (question["id"], number)


def test_cache_key_is_for_the_same_question_and_settings():
    settings = {"k": 4, "states": ["Tamil Nadu"]}
    key = make_key("nel payir kadan venum", settings)
    assert key == make_key("  Nel payir  kadan venum? ", settings)               # only the typing is different
    assert key != make_key("nel payir kadan venum", {**settings, "k": 5})        # another setting
    assert key != make_key("subsidy for an SC farmer", settings)                 # another question


def test_full_list_is_only_for_plain_questions():
    assert wants_full_list("What are all the schemes?")
    assert wants_full_list("ella thittangal sollu")
    assert not wants_full_list("Which schemes are special for SC/ST farmers?")
    assert not wants_full_list("Which schemes does the Assistant Executive Engineer handle?")


def test_full_list_is_complete():
    found = list_schemes(["Tamil Nadu", "Kerala", "Karnataka", "Central"])
    assert sum(len(names) for names in found.values()) == 33


def test_bm25_finds_the_farm_pond_scheme_first():
    found = keyword_search("How much subsidy is there for a farm pond on my own patta land?", ["Tamil Nadu", "Central"])
    assert found[0]["scheme"] == "Rain Water Harvesting and Runoff Management Programme"


def test_bm25_keeps_to_the_chosen_state():
    found = keyword_search("National Agricultural Insurance Scheme", ["Kerala"])
    assert found and all(scheme["state"] == "Kerala" for scheme in found)


def test_a_missing_scheme_is_noticed():
    question = "Which schemes does the Assistant Executive Engineer handle?"
    schemes = [{"scheme": name, "text": "Officer to contact: Assistant Executive Engineer, AED in the Revenue Division"}
               for name in ["Land Development Scheme", "Agricultural Mechanisation Programme"]]
    assert missing_schemes(question, schemes, "Land Development Scheme (Tamil Nadu)") == ["Agricultural Mechanisation Programme"]
    assert missing_schemes("I need a loan", schemes, "Crop Loan") == []                  # no officer in the question


def test_the_officer_check_also_reads_the_tnau_text():
    question = "Which schemes does the Assistant Executive Engineer handle?"
    found = keyword_search(question, ["Tamil Nadu", "Central"])              # no graph text in these results
    assert len(missing_schemes(question, found, "")) == 4


def test_only_government_sites_are_allowed():
    assert is_allowed_site("https://pmkisan.gov.in/page")
    assert is_allowed_site("https://agritech.tnau.ac.in/")
    assert not is_allowed_site("https://en.wikipedia.org/wiki/PM-KISAN")
    assert not is_allowed_site("https://pmkisan.gov.in.fake.com/")               # looks real, but is not
    assert not is_allowed_site("https://notgov.in/")
