# THE SCREEN (Streamlit)
# It only shows things. All the work is done by the backend (FastAPI)
#
#   app.py    -> the pages, buttons and settings (this file)
#   samples.py -> the sample questions
#   pieces.py -> makes the HTML pieces
#   style.css -> colours and sizes
#
# Run from the frontend folder:  streamlit run app.py

import json
import os

import pandas as pd
import requests
import streamlit as st
from streamlit import config as streamlit_settings

import pieces
from samples import SAMPLES

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
PAGES = ["Home", "Chat", "Flow", "Compare", "Scorecard", "Logs"]

# The buttons on the Home page: page, icon, what it is for
PAGE_CARDS = [
    ("Chat", "chat", "Ask a question and get the answer with its sources and scores."),
    ("Flow", "conversion_path", "Follow one question through every step, with time and tokens."),
    ("Compare", "compare_arrows", "Give the same question to two RAG types, side by side."),
    ("Scorecard", "trophy", "See the marks of the RAG types on our test questions."),
    ("Logs", "history", "Open earlier questions, and see the tokens the cache saved."),
]

# The buttons on the Chat page: title, icon, question
TOPICS = [
    ("Crop loan", "payments", "nel payir kadan venum"),
    ("Pumpset subsidy", "water_pump", "How much subsidy will an SC farmer get for a 5 HP pumpset?"),
    ("Crop damage", "thunderstorm", "payir azhinja kaasu kidaikuma"),
    ("Seeds", "grass", "விதைக்கு மானியம் உள்ளதா?"),
    ("Officers", "badge", "Which schemes does the Assistant Executive Engineer handle?"),
    ("Every scheme", "list_alt", "What are all the schemes?"),
]

MODE_HELP = {
    "Hybrid RAG": "FAISS, BM25 and the Knowledge Graph together.",
    "Basic RAG": "FAISS only.",
    "Fusion RAG": "Hybrid, and asks the question in 4 ways.",
    "Corrective RAG": "Hybrid, and removes schemes that don't help.",
    "Self RAG": "Hybrid, and checks its own answer.",
    "Full pipeline": "Fusion, Corrective and Self RAG together. Uses the most tokens.",
}

st.set_page_config(page_title="Vayal Vazhi, paddy schemes", page_icon="🌾", layout="wide")


# ================= PART 1: TALK TO THE BACKEND =================

def call_api(method, path, **kwargs):
    """Call the backend. Show an error and return None if it fails."""
    try:
        response = requests.request(method, API_URL + path, timeout=300, **kwargs)
    except requests.RequestException:
        st.error("Cannot reach the backend. Start FastAPI, then try again.")
        return None
    if not response.ok:
        try:
            message = response.json()["detail"]
            if isinstance(message, list):                    # FastAPI's own checks give a list
                message = message[0]["msg"]
        except (ValueError, KeyError):
            message = response.text
        st.error(message)
        return None
    return response.json()


@st.cache_data(show_spinner=False)
def get_options():
    """The dropdown and slider values. Asked once, then remembered."""
    return requests.get(API_URL + "/options", timeout=30).json()


@st.cache_data(ttl=60, show_spinner=False)
def get_status():
    """Which parts are ready? Asked at most once a minute."""
    return requests.get(API_URL + "/status", timeout=30).json()


# ================= PART 2: LIGHT OR DARK =================

def use_theme(theme):
    """Give the colours of this theme to Streamlit.

    Streamlit has no public command for this, so we change its settings directly.
    The settings belong to the whole app: if two people use it, both see the same theme.
    """
    for name, colour in pieces.THEMES[theme]["streamlit"].items():
        streamlit_settings.set_option("theme." + name, colour)


def change_theme():
    """The switch on the left side was clicked."""
    use_theme("dark" if st.session_state.dark else "light")
    st.session_state.theme_changed = True


# Streamlit reads the colours at the start of a run, just before our switch changes them.
# So we start one more run, and that one has the new colours
if st.session_state.pop("theme_changed", False):
    st.rerun()

theme = "dark" if st.get_option("theme.base") == "dark" else "light"
st.session_state.dark = theme == "dark"                      # keep the switch right, also if another tab changed it
st.html(pieces.page_style(theme))
st.html(pieces.hero(theme))

try:
    options = get_options()
except (requests.RequestException, ValueError):
    st.error("Cannot reach the backend. Start FastAPI first, then refresh this page.")
    st.stop()

# Things to remember between two clicks
st.session_state.setdefault("messages", [])                  # the chat: one log for each question
st.session_state.setdefault("page", "Home")
st.session_state.setdefault("menu_number", 0)                # a new number draws the menu again
st.session_state.setdefault("open_log", None)                # the id of the question shown on the Flow page
st.session_state.setdefault("compared", [])


# ================= PART 3: SETTINGS (LEFT SIDE) =================

with st.sidebar:
    st.toggle("Dark theme", key="dark", on_change=change_theme)
    state = st.selectbox("State", options["states"])
    include_central = st.toggle("Include Central schemes", True)

    st.divider()
    mode = st.selectbox("RAG type", options["modes"])
    st.caption(MODE_HELP.get(mode, ""))
    use_vector = st.toggle("Vector search (FAISS)", True, disabled=mode == "Basic RAG")
    use_keyword = st.toggle("Keyword search (BM25)", True, disabled=mode == "Basic RAG")
    use_graph = st.toggle("Knowledge Graph (Neo4j)", True, disabled=mode == "Basic RAG")
    use_web = st.toggle("Web search if nothing is found", False, disabled=mode not in options["web_modes"],
                        help="Only for Corrective RAG and Full pipeline. Searches government sites and costs extra.")
    show_sources = st.toggle("Show sources", True)

    st.divider()
    language = st.segmented_control("Answer language", options["languages"], default=options["languages"][0]) \
        or options["languages"][0]
    use_cache = st.toggle("Reuse saved answers", True, help="The same question with the same settings costs 0 tokens.")
    use_score = st.toggle("Score every answer", True, help="DeepEval. Uses a few extra OpenAI calls for a new answer.")

    with st.expander("More settings"):
        low, high, default = options["k"]
        k = st.slider("K (schemes from FAISS and from BM25)", low, high, default)
        low, high, default = options["temperature"]
        temperature = st.slider("Temperature", low, high, default, 0.1)
        use_guard = st.toggle("Block other topics", True, help="NeMo Guardrails checks every new question.")
        fallback = st.selectbox(
            "If OpenAI fails, use", ["None"] + list(options["fallbacks"]),
            help=f"Main LLM: {options['chat_model']}. The other LLM needs its own key in the .env file.")

    if st.button("Clear chat", icon=":material/delete:", width="stretch"):
        st.session_state.messages = []
        st.rerun()
    if st.button("Clear cache", icon=":material/cached:", width="stretch",
                 help="Deletes the saved answers. The next question is answered fresh and uses tokens."):
        if call_api("DELETE", "/cache"):
            st.toast("The cache is empty now.", icon=":material/check:")

    try:
        st.caption("  \n".join(f":{'green' if is_ready else 'red'}[●] {name} {'ready' if is_ready else 'not ready'}"
                                for name, is_ready in get_status().items()))          # two spaces + \n = a new line
    except (requests.RequestException, ValueError):
        st.caption(":red[●] Backend not reachable")


def hear(recording):
    """Send a recording to the backend and return the text, or None."""
    with st.spinner("Turning your voice into text"):
        reply = call_api("POST", "/voice", data=recording.getvalue())
    if reply is None:
        return None
    if not reply["text"]:
        st.warning("I could not hear a question. Please speak a little closer to the microphone and try again.")
        return None
    return reply["text"]


def send_question(question, chosen_mode, spoken=False):
    """Send one question with the settings of the left side. Score the answer if wanted."""
    with st.spinner(f"{chosen_mode} is working on it"):
        log = call_api("POST", "/ask", json={
            "question": question, "state": state, "include_central": include_central, "mode": chosen_mode,
            "k": k, "temperature": temperature, "language": language,
            "use_vector": True if chosen_mode == "Basic RAG" else use_vector,
            "use_keyword": use_keyword, "use_graph": use_graph, "use_web": use_web, "use_guard": use_guard, "use_cache": use_cache, "spoken": spoken,
            "fallback": None if fallback == "None" else fallback,
        })
    if log and use_score and log["status"] == "answered" and not log["scores"]:
        place = st.empty()
        place.markdown(log["answer"])                        # show the answer first, the score takes longer
        with st.spinner("DeepEval is checking the answer"):
            log = call_api("POST", "/score/" + log["id"]) or log
        place.empty()
    return log


# ================= PART 4: SHOW ONE ANSWER, SHOW ONE FLOW =================

def go_to(new_page):
    """Open another page from a button."""
    st.session_state.page = new_page
    st.session_state.menu_number += 1                        # so the menu also moves to the new page


def open_flow(log_id):
    """The button under an answer: go to the Flow page and open this question."""
    go_to("Flow")
    st.session_state.open_log = log_id


def show_answer(log, place):
    """One answer, with its scores and sources."""
    for warning in log["warnings"]:
        st.warning(warning)
    if log["status"] == "from the web":
        st.warning("Not from the TNAU page. This answer is from government websites, so open the links and check it.")
    st.markdown(log["answer"])
    if log.get("links"):
        st.html(pieces.links(log))
    if log.get("passed") is False:
        st.warning("Self RAG still found a problem in this answer. Please check the sources.")
    st.html(pieces.badges(log, options["pass_score"]))
    if log["scores"]:
        st.html(pieces.score_reasons(log))
    if show_sources and log["sources"]:
        st.html(pieces.sources(log))
    st.button("See every step", icon=":material/conversion_path:", key=f"flow-{place}-{log['id']}",
              on_click=open_flow, args=[log["id"]])


def replace_log(new_log):
    """Put a scored log in the chat, in place of the old one."""
    st.session_state.messages = [new_log if log["id"] == new_log["id"] else log for log in st.session_state.messages]


def show_flow(log):
    """The way of one question, from the first word to the answer."""
    st.subheader(log["question"], anchor=False)
    st.html(pieces.badges(log, options["pass_score"]))
    st.markdown("**How your question changed on the way**")
    st.html(pieces.journey(log))

    if log["from_cache"]:
        st.info(f"This answer came from the cache, so no LLM was called. Below is how it was made the first time, "
                f"on {log['first_time']}.")
        st.html(pieces.channel(log["first_steps"]))
    else:
        st.markdown(f"**All {len(log['steps'])} steps**")
        st.html(pieces.channel(log["steps"]))

    st.markdown("**Final answer**")
    st.success(log["answer"])
    if log["scores"]:
        st.html(pieces.score_reasons(log))
    left, right = st.columns([1, 1])
    if log["status"] == "answered" and not log["scores"]:
        if left.button("Score this answer", icon=":material/fact_check:", key="score" + log["id"]):
            with st.spinner("DeepEval is checking the answer"):
                scored = call_api("POST", "/score/" + log["id"])
            if scored:
                replace_log(scored)
                st.rerun()
    right.download_button("Download this log", json.dumps(log, indent=2, ensure_ascii=False), icon=":material/download:",
                          file_name=f"flow-{log['id']}.json", key="download" + log["id"])


# ================= PART 5: THE PAGES =================

page = st.segmented_control("Page", PAGES, default=st.session_state.page, label_visibility="collapsed",
                            key=f"menu{st.session_state.menu_number}") or st.session_state.page
st.session_state.page = page


def home_page():
    st.markdown("This chatbot reads 33 paddy schemes from the TNAU Agritech Portal. It finds the scheme that fits, the amount, "
                "who can apply and which officer to meet.")
    columns = st.columns(3) + st.columns(3)
    for column, (name, icon, text) in zip(columns, PAGE_CARDS):
        column.button(f"**{name}** {text}", icon=f":material/{icon}:", key=f"topic-{name}", width="stretch",
                      on_click=go_to, args=[name])

    st.subheader("What happens to a question", anchor=False)
    st.html(pieces.how_it_works())

    st.subheader("What each RAG type does", anchor=False)
    st.html(pieces.mode_table())
    st.caption("Student project, not an official TNAU site. Some of the data is old, so check with the officer before you apply.")


def ask_sample(text):
    """A sample question was clicked: remember it, and the Chat page asks it."""
    st.session_state.sample = text


def sample_questions():
    """The foldable area with ready questions, one tab for each group."""
    with st.expander("Sample questions", icon=":material/lightbulb:"):
        st.caption("Click a question to ask it.")
        for tab, (group, questions) in zip(st.tabs(list(SAMPLES)), SAMPLES.items()):
            for number, text in enumerate(questions):
                tab.button(text, key=f"sample-{group}-{number}", width="stretch", on_click=ask_sample, args=[text])


def chat_page():
    hint = "Type or speak in English, தமிழ் or Tanglish"
    typed = None                                             # what came from the box: text or a recording
    question = st.session_state.pop("sample", None)          # a sample question that was just clicked

    # First screen: a question box, and six topics to click
    first_screen = st.empty()
    if not st.session_state.messages:
        with first_screen.container():
            st.subheader("What do you want to know?", anchor=False)
            typed = st.chat_input(hint, max_chars=500, accept_audio=True, key="first_question")
            columns = st.columns(3) + st.columns(3)
            for number, (title, icon, text) in enumerate(TOPICS):
                if columns[number].button(f"**{title}** {text}", icon=f":material/{icon}:", key=f"topic{number}",
                                          width="stretch"):
                    question = text
            sample_questions()
            st.caption("Student project, not an official TNAU site. The data is from the TNAU Agritech Portal and some of it "
                       "is old, so check with the officer before you apply.")

    else:
        typed = st.chat_input(hint, max_chars=500, accept_audio=True)        # later the box stays at the bottom

    spoken = bool(typed and typed.audio and not typed.text)
    if spoken:
        question = hear(typed.audio)
    elif typed:
        question = typed.text

    if question:
        first_screen.empty()
    for log in st.session_state.messages:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(log["question"])
        with st.chat_message("assistant", avatar=":material/grass:"):
            show_answer(log, "chat")

    if st.session_state.messages and not question:
        sample_questions()                                   # below the last answer, for the next question

    if question:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(question)
        with st.chat_message("assistant", avatar=":material/grass:"):
            log = send_question(question, mode, spoken)
        if log:
            st.session_state.messages.append(log)
            st.rerun()


def flow_page():
    messages = st.session_state.messages
    known = {log["id"]: log for log in messages + st.session_state.compared}
    if not known:
        st.info("Ask a question on the Chat page first. Every step of it is shown here.")
        return
    ids = list(known)
    chosen = st.session_state.open_log if st.session_state.open_log in known else ids[-1]
    chosen = st.selectbox("Question", ids, index=ids.index(chosen),
                          format_func=lambda log_id: f"{known[log_id]['question']} ({known[log_id]['settings']['mode']})")
    st.session_state.open_log = chosen
    show_flow(known[chosen])


def compare_page():
    st.subheader("One question, two RAG types", anchor=False)
    text = st.text_input("Question", "nel payir kadan venum", max_chars=500)
    left, right = st.columns(2)
    first = left.selectbox("First", options["modes"], index=options["modes"].index("Basic RAG"))
    second = right.selectbox("Second", options["modes"], index=options["modes"].index("Hybrid RAG"))
    if st.button("Compare", type="primary") and text.strip():
        st.session_state.compared = []
        for column, one_mode in zip(st.columns(2), [first, second]):
            with column:
                log = send_question(text, one_mode)
                if log:
                    st.session_state.compared.append(log)
        if len(st.session_state.compared) == 2:
            st.rerun()

    for number, (column, log) in enumerate(zip(st.columns(2), st.session_state.compared)):
        with column.container(border=True):
            st.markdown("#### " + log["settings"]["mode"])
            show_answer(log, f"compare{number}")


def scorecard_page():
    card = call_api("GET", "/scorecard")
    if not card:
        return
    if not card["results"]:
        st.info("There is no scorecard yet. Run this from the project folder, then open this page again:")
        st.code("python3.12 evaluation/run_evals.py", language="bash")
        return

    summary = card["summary"]
    st.subheader(f"{summary[0]['questions']} test questions, answered by {len(summary)} RAG types", anchor=False)
    st.caption(f"Last run {card['time']}, {card['model']}, K = {card['k']}. 1.00 is the best mark.")
    st.html(pieces.score_bars(summary))
    names = {"mode": "RAG type", "questions": "Questions", "right_scheme": "Right scheme", "right_facts": "Right facts",
             "no_extra": "No extra schemes", "faithfulness": "Faithfulness", "relevancy": "Answer relevancy", "seconds": "Seconds", "tokens": "Tokens"}
    st.dataframe(pd.DataFrame(summary).rename(columns=names), hide_index=True)
    st.caption("DeepEval uses an LLM as the judge, so its scores are a good hint and not a proof. "
               "Seconds and tokens are for one question, on average.")

    st.subheader("Every question", anchor=False)
    chosen_mode = st.selectbox("RAG type to look at", [line["mode"] for line in summary])
    rows = [row for row in card["results"] if row["mode"] == chosen_mode]
    table = pd.DataFrame(rows).reindex(columns=["id", "question", "tests", "right_scheme", "right_facts", "no_extra", "faithfulness",
                                                "relevancy", "answer", "error"])
    for column in ["right_scheme", "right_facts", "no_extra"]:
        table[column] = table[column].map({1: "✅ yes", 0: "❌ no"})
    st.dataframe(table.rename(columns={**names, "id": "No.", "question": "Question", "tests": "What it tests",
                                       "answer": "Answer", "error": "Error"}), hide_index=True)


def logs_page():
    saved = call_api("GET", "/cache")
    if saved:
        a, b, c = st.columns(3)
        a.metric("Saved answers", saved["answers"])
        b.metric("Times reused", saved["reused"])
        c.metric("Tokens saved", f"{saved['tokens_saved']:,}")

    data = call_api("GET", "/logs")
    if not data:
        return
    if not data["logs"]:
        st.info("No questions yet. Every question you ask is saved here.")
        return
    all_logs = {log["id"]: log for log in data["logs"]}
    st.dataframe(pd.DataFrame([{
        "Time": log["time"], "Question": log["question"], "RAG type": log["settings"]["mode"], "Result": log["status"],
        "From cache": "yes" if log["from_cache"] else "no", "Steps": len(log["steps"]), "Seconds": log["seconds"],
        "Tokens": log["tokens_in"] + log["tokens_out"], **{score["name"]: score["score"] for score in log["scores"]},
    } for log in all_logs.values()]), hide_index=True)

    chosen = st.selectbox("Open a question", list(all_logs), index=None, placeholder="Choose one to see its flow",
                          format_func=lambda log_id: f"{all_logs[log_id]['time']}: {all_logs[log_id]['question']}")
    if chosen:
        show_flow(all_logs[chosen])


{"Home": home_page, "Chat": chat_page, "Flow": flow_page, "Compare": compare_page, "Scorecard": scorecard_page, "Logs": logs_page}[page]()
