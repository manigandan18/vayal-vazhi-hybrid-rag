# WEB SEARCH: the last step of Corrective RAG, only if the user switched it on
#
#   our schemes -> nothing useful -> ask in other words -> still nothing -> search the web
#
# INPUT : an English question
# OUTPUT: an answer and its links, or None
#
# Only government sites are allowed (WEB_SITES in config.py), because wrong amounts can hurt a farmer.
# gpt-4o-mini cannot limit its search to some websites ("filters not supported"). So:
#   1. the prompt asks for government sites
#   2. Python checks every link. One link from another site, and the answer is not shown
#
# Try it from the backend folder:  python3.12 -m retrieval.web_search

import re
from urllib.parse import urlparse                         # takes a web address apart

from openai import OpenAI, OpenAIError

from config import CHAT_MODEL, PROJECT_DIR, WEB_SITES
from flow_log import add_warning, log_step

prompt = (PROJECT_DIR / "backend" / "prompts" / "web_search.txt").read_text(encoding="utf-8")


def read_links(reply):
    """Take the links out of OpenAI's reply, each one only once."""
    links = {}
    for item in reply.output:
        if item.type != "message":                            # the other items only say what was searched
            continue
        for part in item.content:
            for note in getattr(part, "annotations", None) or []:
                if note.type == "url_citation":
                    address = note.url.split("?utm_source=")[0]
                    links[address] = {"title": note.title or address, "url": address}
    return list(links.values())


def is_allowed_site(address):
    """True for gov.in and everything under it, like pmkisan.gov.in. False for "gov.in.fake.com"."""
    site = urlparse(address).hostname or ""
    return any(site == allowed or site.endswith("." + allowed) for allowed in WEB_SITES)


@log_step("Corrective RAG: search the web (government sites)", "Search")
def web_search(question):
    """Return {"answer": ..., "links": [...]}, or None if nothing was found."""
    try:
        # Wait at most 60 seconds, and do not try again: the farmer is waiting
        reply = OpenAI(timeout=60, max_retries=0).responses.create(
            model=CHAT_MODEL,
            input=prompt.replace("{sites}", ", ".join(WEB_SITES)).replace("{question}", question),
            tools=[{"type": "web_search"}],
            tool_choice="required",                           # it must search, not answer from memory
        )
    except OpenAIError as error:
        print("Web search error:", error)
        add_warning("The web search did not work, so only the TNAU data was used.")
        return None

    links = read_links(reply)
    # The links are shown as a list, so we take them out of the text: "... Rs.6000 ([pmkisan.gov.in](https://...))"
    answer = re.sub(r"\s*\(?\[[^\]]*\]\([^)]*\)\)?", "", reply.output_text).strip()

    if not links or not answer or "NOT FOUND" in answer:
        return None

    other_sites = [link["url"] for link in links if not is_allowed_site(link["url"])]
    if other_sites:
        print("Not shown, because these are not government sites:", other_sites)
        add_warning("The web had an answer, but not only from government websites, so it is not shown.")
        return None
    return {"answer": answer, "links": links}


if __name__ == "__main__":
    print(web_search("How much money does PM Kisan give every year?"))
