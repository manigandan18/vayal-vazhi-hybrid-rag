# THE PIECES OF THE SCREEN: each function returns a piece of HTML
# app.py decides where to show them. The colours and sizes are in style.css

import base64
from html import escape                      # makes any text safe to put inside HTML
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ================= PART 1: THE COLOURS, THE STYLE AND THE PICTURE ON TOP =================

# "streamlit" = colours for Streamlit's own buttons and boxes. "css" = colours for our style.css
THEMES = {
    "light": {
        "streamlit": {"base": "light", "primaryColor": "#3F7A26", "backgroundColor": "#FFFFFF",
                      "secondaryBackgroundColor": "#EEF4F1", "textColor": "#18332C", "borderColor": "#D3E0DA"},
        "css": {"page": "#FFFFFF", "panel": "#EEF4F1", "text": "#18332C", "quiet": "#4B625A", "line": "#D3E0DA",
                "good": "#EAF4DD", "good-line": "#BAD69A", "bad": "#FBE9E4", "bad-line": "#E5B3A5",
                "saved": "#E2F1F4", "saved-line": "#A6CFD8", "channel": "#9CCAD4", "link": "#2A7485", "bar": "#3F7A26"},
        "hero": "rgba(255,255,255,0), rgba(255,255,255,0)",
    },
    "dark": {
        "streamlit": {"base": "dark", "primaryColor": "#8CC152", "backgroundColor": "#10211D",
                      "secondaryBackgroundColor": "#1B332C", "textColor": "#E8F1EC", "borderColor": "#35524A"},
        "css": {"page": "#10211D", "panel": "#1B332C", "text": "#E8F1EC", "quiet": "#AFC4BB", "line": "#35524A",
                "good": "#24401C", "good-line": "#4F7A35", "bad": "#4A251C", "bad-line": "#8A4A3A",
                "saved": "#163E48", "saved-line": "#2F6C7B", "channel": "#2F5F6B", "link": "#8CCBDA", "bar": "#8CC152"},
        "hero": "rgba(8,22,38,.80), rgba(8,30,36,.55)",               # the same picture, at night
    },
}


def as_text(file):
    """A file as text, so it can be put inside the page itself."""
    return base64.b64encode((HERE / file).read_bytes()).decode()


def page_style(theme):
    """Our font (Latin and Tamil letters), the colours of the theme, and style.css."""
    style = ":root {" + " ".join(f"--{name}: {colour};" for name, colour in THEMES[theme]["css"].items()) + "}\n"
    for file, letters in [("latin", "U+0000-024F, U+2000-20CF"), ("tamil", "U+0B80-0BFF, U+200C-200D, U+25CC")]:
        style += (f'@font-face {{font-family: "Anek Tamil"; font-weight: 100 800; unicode-range: {letters}; '
                  f'src: url(data:font/woff2;base64,{as_text(f"static/anek-tamil-{file}-wght-normal.woff2")}) format("woff2");}}\n')
    return "<style>" + style + (HERE / "style.css").read_text(encoding="utf-8") + "</style>"


def hero(theme):
    return (f'<div class="hero" style="background-image: linear-gradient({THEMES[theme]["hero"]}), url(data:image/svg+xml;base64,{as_text("hero.svg")})">'
            '<h1>வயல் வழி Vayal Vazhi</h1>'
            '<p>Find the right paddy scheme. Ask in English, Tamil or Tanglish.</p></div>')


# ================= PART 2: TURN ANY VALUE INTO ONE READABLE LINE =================

# These steps give back two lists. These are the names of the lists
TWO_LISTS = {
    "Corrective RAG: remove schemes that are not useful": ["Useful", "Removed"],
    "Self RAG: check the answer": ["Wrong facts", "Unrelated schemes"],
}


def one_line(value, details=False):
    """A scheme becomes its name, a list becomes "a, b, c", and True becomes "Yes"."""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, dict) and "scheme" in value:
        parts = [f"{value['scheme']} ({value['state']})"]
        if details and "score" in value:
            parts.append(f"score {value['score']}")
        if details and "found_by" in value:
            parts.append("found by " + " and ".join(value["found_by"]))
        if details and "reason" in value:
            parts.append(value["reason"])
        return ", ".join(parts)
    if isinstance(value, dict):
        return "; ".join(f"{name.replace('_', ' ')}: {one_line(item)}" for name, item in value.items())
    if isinstance(value, (list, tuple)):
        return ", ".join(one_line(item) for item in value) or "none"
    return str(value) or "none"


def cut(text, size=260):
    return text if len(text) <= size else text[:size].rstrip() + " ..."


def full_value(name, value):
    """A value with its name. A list gets one line for each item."""
    if isinstance(value, list) and value:
        text = "\n".join(f"{number}. {one_line(item, details=True)}" for number, item in enumerate(value, start=1))
    else:
        text = one_line(value, details=True)
    return f'<small>{escape(name.replace("_", " "))}</small><div class="plain">{escape(text)}</div>'


# ================= PART 3: UNDER AN ANSWER =================

def badge(text, kind=""):
    return f'<span class="badge {kind}">{text}</span>'


def badges(log, pass_score):
    """Scores, RAG type, time and tokens in small boxes."""
    items = []
    for score in log["scores"]:
        kind = "good" if score["passed"] else "bad"
        word = "pass" if score["passed"] else f"below {pass_score}"
        items.append(badge(f"{escape(score['name'])} <b>{score['score']:.2f}</b> {word}", kind))

    if log["from_cache"]:
        items.append(badge(f"From cache, <b>{log['tokens_saved']:,}</b> tokens saved", "saved"))
    else:
        items.append(badge(f"<b>{log['tokens_in'] + log['tokens_out']:,}</b> tokens"))
        if log["cost_dollars"]:
            items.append(badge(f"about <b>${log['cost_dollars']:.4f}</b>"))
    items.append(badge(f"<b>{log['seconds']}</b> s"))
    if log["status"] == "from the web":
        items.append(badge("<b>From the web</b>, extra cost not counted", "bad"))
    items.append(badge("Full list" if log["status"] == "full list" else escape(log["settings"]["mode"])))
    return '<div class="badges">' + "".join(items) + "</div>"


def links(log):
    """The web pages of an answer from the web."""
    lines = "".join(f'<p><a href="{escape(link["url"])}" target="_blank" rel="noopener noreferrer">{escape(link["title"])}</a></p>'
                    for link in log["links"] if link["url"].startswith("https://"))
    return f'<div class="weblinks"><b>Web pages</b>{lines}</div>'


# What each score means, in one line
MEANINGS = {
    "Faithfulness": "Is everything in the answer written in our schemes?",
    "Answer relevancy": "Does the answer give only what was asked?",
}


def score_reasons(log):
    """What do the scores mean, and why did DeepEval give them?"""
    lines = "".join(f"<p><b>{escape(score['name'])} {score['score']:.2f}</b><br>"
                    f"<small>{MEANINGS.get(score['name'], '')}</small><br>{escape(score['reason'])}</p>"
                    for score in log["scores"])
    return f'<details class="box"><summary>What these scores mean</summary><div>{lines}</div></details>'


def sources(log):
    """The ranking table, and the text of every scheme the answer was written from."""
    rows, texts = "", ""
    for number, source in enumerate(log["sources"], start=1):
        ranks = source.get("ranks", {"vector": number})              # Basic RAG has only the FAISS order
        rows += (f"<tr><td>{number}</td><td>{escape(source['scheme'])}</td><td>{escape(source['state'])}</td>"
                 + "".join(f"<td class='number'>{ranks.get(name, '–')}</td>" for name in ["vector", "keyword", "graph"]) +
                 f"<td class='number'>{source['score']:.4f}</td></tr>")
        texts += (f'<details class="box"><summary>{number}. {escape(source["scheme"])} ({escape(source["state"])})</summary>'
                  f'<div class="plain">{escape(source["text"].strip())}</div></details>')
    table = ("<table class='clean'><tr><th>No.</th><th>Scheme</th><th>State</th><th class='number'>Place in FAISS</th>"
             f"<th class='number'>Place in BM25</th><th class='number'>Place in graph</th><th class='number'>Final score</th></tr>{rows}</table>")
    return (f'<details class="box"><summary>Sources and their ranking ({len(log["sources"])})</summary>'
            f"<div>{table}{texts}</div></details>")


# ================= PART 4: THE FLOW =================

def journey(log):
    """How the words of the question changed on the way."""
    rows = [("You said" if log.get("spoken") else "You typed", log["question"])]
    if log["status"] in ["answered", "not found"]:
        rows.append(("In English", log["english_question"]))
    if len(log.get("questions", [])) > 1:
        rows.append(("Also searched as", "\n".join(log["questions"][1:])))
    for step in log.get("first_steps", []) + log["steps"]:
        if step["title"] == "Choose what to look up in the graph":
            rows.append(("Looked up in graph", one_line(step["output"])))
            break
    rows.append(("Reply", {"blocked": "Stopped by the guardrail", "not found": "Not in our data",
                           "full list": "The full list, without an LLM"}.get(log["status"], cut(log["answer"], 200))))
    cells = "".join(f'<div>{escape(name)}</div><div class="plain">{escape(text)}</div>' for name, text in rows)
    return f'<div class="journey">{cells}</div>'


def step_result(step):
    """What came out of a step, in one line."""
    if step["title"] in TWO_LISTS:
        return ". ".join(f"{name}: {one_line(items)}" for name, items in zip(TWO_LISTS[step["title"]], step["output"]))
    return one_line(step["output"])


# What the colours of the steps mean
KINDS = ('<div class="kinds"><span><i style="background:#94600A"></i>LLM, uses tokens</span>'
         '<span><i style="background:#2A7485"></i>Search</span>'
         '<span><i style="background:#3F7A26"></i>Python, free</span></div>')


def channel(steps):
    """All steps, one below the other, joined by a water channel."""
    stops = ""
    for number, step in enumerate(steps, start=1):
        cost = f"{step['seconds']} s" + (f", {step['tokens']:,} tokens" if step["tokens"] else "")
        first_input = next(iter(step["input"].values()), "")

        went_in = "".join(full_value(name, value) for name, value in step["input"].items())
        if step["title"] in TWO_LISTS:
            came_out = "".join(full_value(name, items) for name, items in zip(TWO_LISTS[step["title"]], step["output"]))
        else:
            came_out = full_value("result", step["output"])

        stops += f"""<div class="stop {escape(step['kind'])}"><span class="dot">{number}</span>
<span class="name">{escape(step['title'])}</span><span class="cost">{cost}</span>
<div class="line"><span>In</span><span>{escape(cut(one_line(first_input), 160))}</span></div>
<div class="line"><span>Out</span><span>{escape(cut(step_result(step)))}</span></div>
<details class="box"><summary>Show everything</summary>
<div><p><b>Went in</b></p>{went_in}<p><b>Came out</b></p>{came_out}</div></details></div>"""

    return KINDS + f'<div class="channel">{stops}</div>'


# ================= PART 5: THE HOME PAGE =================

# kind (gives the colour), name of the step, what it does
STEPS = [
    ("Python", "Cache", "Same question and settings as before? Then the saved answer is shown and no LLM is called."),
    ("LLM", "Guardrail", "Stops questions that have nothing to do with farming."),
    ("LLM", "Translate", "Tamil and Tanglish become English, because the scheme data is in English."),
    ("Search", "Search in 3 ways", "FAISS finds the same meaning, BM25 finds the same words, and the Knowledge Graph finds exact facts and links."),
    ("Python", "Join", "The lists become one. A scheme found by more than one search moves up."),
    ("LLM", "Write", "The answer is written only from the schemes that were found."),
    ("LLM", "Score", "DeepEval checks if the answer keeps to the facts and to the question."),
]

# name -> FAISS, BM25, the graph, asks in 4 ways, removes schemes that don't help, checks its own answer, can search the web
MODE_PARTS = {
    "Basic RAG": [1, 0, 0, 0, 0, 0, 0],
    "Hybrid RAG": [1, 1, 1, 0, 0, 0, 0],
    "Fusion RAG": [1, 1, 1, 1, 0, 0, 0],
    "Corrective RAG": [1, 1, 1, 0, 1, 0, 1],
    "Self RAG": [1, 1, 1, 0, 0, 1, 0],
    "Full pipeline": [1, 1, 1, 1, 1, 1, 1],
}


def how_it_works():
    """The usual steps of a question, in short. The Flow page shows the real ones."""
    stops = "".join(f'<div class="stop {kind}"><span class="dot">{number}</span><span class="name">{name}</span>'
                    f'<div class="line one"><span>{text}</span></div></div>'
                    for number, (kind, name, text) in enumerate(STEPS, start=1))
    return KINDS + f'<div class="channel">{stops}</div>'


def mode_table():
    """Which parts does each RAG type use?"""
    heads = ["FAISS", "BM25", "Graph", "Asks in 4 ways", "Removes schemes that don't help", "Checks its answer", "Can search the web"]
    rows = "".join(f"<tr><td><b>{name}</b></td>" + "".join(f"<td>{'✓ yes' if part else '–'}</td>" for part in parts) + "</tr>"
                   for name, parts in MODE_PARTS.items())
    return ('<div style="overflow-x:auto"><table class="clean"><tr><th>RAG type</th>'
            + "".join(f"<th>{escape(head)}</th>" for head in heads) + f"</tr>{rows}</table></div>")


# ================= PART 6: THE SCORECARD =================

MARKS = {
    "right_scheme": ("Right scheme", "Checked by Python"),
    "right_facts": ("Right facts", "Checked by Python"),
    "no_extra": ("No extra schemes", "Checked by Python"),
    "faithfulness": ("Faithfulness", "Scored by DeepEval"),
    "relevancy": ("Answer relevancy", "Scored by DeepEval"),
}


def score_bars(summary):
    """One small chart for each mark. The longest bar is the best RAG type."""
    charts = ""
    for mark, (name, checked_by) in MARKS.items():
        bars = ""
        for line in summary:
            value = line.get(mark)
            if value is None:                                         # run_evals.py --no-deepeval gives no score
                bars += f'<div class="bar"><span>{escape(line["mode"])}</span><span>not run</span><b></b></div>'
            else:
                bars += (f'<div class="bar" title="{escape(line["mode"])}: {value:.2f}"><span>{escape(line["mode"])}</span>'
                         f'<div class="track"><div class="fill" style="width:{value * 100:.0f}%"></div></div><b>{value:.2f}</b></div>')
        charts += f"<div><h4>{name}</h4><small>{checked_by}</small>{bars}</div>"
    return f'<div class="bars">{charts}</div>'
