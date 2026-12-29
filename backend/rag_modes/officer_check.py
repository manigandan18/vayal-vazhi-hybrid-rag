# CHECKS ABOUT OFFICERS: done by Python, so they are free and always right
#
# Corrective RAG uses the first one: never remove a scheme if the question asks about its officer
# Self RAG uses the second one: the answer must name every scheme of that officer


def asks_about_its_officer(question, scheme):
    """True if the question names an officer of this scheme."""
    for line in scheme["text"].split("\n"):
        # The TNAU page writes "Officer to be approached: ...", our graph writes "Officer to contact: ..."
        if line.startswith("Officer to ") and ": " in line:
            # "Officer to contact: Executive Engineer, AED in the District" -> "Executive Engineer"
            title = line.split(": ", 1)[1].split(",")[0].split(" at the")[0].strip()
            if title and title.lower() in question.lower():
                return True
    return False


def missing_schemes(question, schemes, answer):
    """The question names an officer: which schemes of this officer are not in the answer?

    The search found all 4 schemes of the Assistant Executive Engineer, but the LLM once wrote only 3.
    """
    return [scheme["scheme"] for scheme in schemes
            if asks_about_its_officer(question, scheme) and scheme["scheme"].lower() not in answer.lower()]
