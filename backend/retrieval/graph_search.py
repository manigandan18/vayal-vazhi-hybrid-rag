# STEP 12 OF THE PROJECT: find exact facts in the Knowledge Graph
#
# INPUT : an English question, and the states to search in
# OUTPUT: the matching schemes with their benefits and officers
#
# Try it from the backend folder:  python3.12 -m retrieval.graph_search

import os
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from neo4j import GraphDatabase
from neo4j.exceptions import DriverError, Neo4jError
from pydantic import BaseModel

from config import PROJECT_DIR
from flow_log import add_warning, log_step
from llm import make_model


# ================= PART 1: CONNECT TO NEO4J =================

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD")),
    connection_timeout=10,                       # seconds. Don't keep the farmer waiting too long
    max_transaction_retry_time=5,
)
database = os.getenv("NEO4J_DATABASE")


def run(query, **values):
    """Send one Cypher query to Neo4j"""
    return driver.execute_query(query, database_=database, **values).records


# ================= PART 2: THE FORM THE LLM FILLS =================
# The LLM only chooses WHAT to look up. It never writes Cypher

class LookUp(BaseModel):
    schemes: list[str]
    farmer_group: Literal["Any", "SC/ST farmers", "Small and marginal farmers", "Women farmers", "Other farmers"]
    officer: str


prompt_file = PROJECT_DIR / "backend" / "prompts" / "graph_search.txt"
prompt = ChatPromptTemplate.from_template(prompt_file.read_text(encoding="utf-8"))
chain = prompt | make_model(form=LookUp)

# Some schemes mention a group only in the eligibility text, like "30% flow to SC/ST".
# So we also look for these words there
GROUP_WORDS = {
    "SC/ST farmers": "SC",
    "Women farmers": "omen",                     # finds both "Women" and "women"
    "Small and marginal farmers": "arginal",     # finds both "Marginal" and "marginal"
    "Other farmers": "Other farmers",
    "Any": "",
}


# ================= PART 3: THE CYPHER QUERY =================
# Always the same query. Only the $values change

QUERY = """
    // 1. Find the schemes. An empty filter means "do not filter"
    MATCH (s:PaddyScheme)
    WHERE s.state IN $states
      AND (size($schemes) = 0 OR s.name IN $schemes)
      AND ($officer = "" OR (s)-[:CONTACT]->(:Officer {name: $officer}))

    // 2. Their benefits, for this farmer group
    OPTIONAL MATCH (s)-[:GIVES]->(b:SchemeBenefit)-[:FOR]->(g:FarmerGroup)
    WHERE $group = "Any" OR g.name IN [$group, "All farmers"]
    WITH s, collect({item: b.item, amount: b.amount, group: g.name}) AS benefits

    // 3. Their officers
    OPTIONAL MATCH (s)-[:CONTACT]->(o:Officer)
    RETURN s.state AS state, s.name AS scheme, s.eligibility AS eligibility,
           benefits, collect(o.name) AS officers
    ORDER BY state DESC, scheme
"""


# ================= PART 4: THE SEARCH FUNCTION =================

@log_step("Choose what to look up in the graph", "LLM")
def choose_look_up(question, scheme_names, officer_names):
    """The LLM fills the form. Python keeps only names that really exist."""
    look_up = chain.invoke({
        "question": question,
        "schemes": "\n".join(scheme_names),
        "officers": "\n".join(officer_names),
    })
    schemes = [name for name in look_up.schemes if name in scheme_names]
    officer = look_up.officer if look_up.officer in officer_names else ""

    # Asked about an officer? Then we want ALL the schemes of that officer,
    # so we don't let the LLM's own list make the result smaller
    if officer:
        schemes = []
    return {"schemes": schemes, "farmer_group": look_up.farmer_group, "officer": officer}


@log_step("Search the Knowledge Graph (Neo4j)", "Search")
def look_up_facts(states, schemes, farmer_group, officer):
    """Run our fixed Cypher query and turn the records into simple dictionaries."""
    records = run(QUERY, states=states, schemes=schemes, officer=officer, group=farmer_group)

    results = []
    for record in records:
        lines = ["State: " + record["state"], "Scheme: " + record["scheme"],
                 "Eligibility: " + record["eligibility"]]
        special = GROUP_WORDS[farmer_group] in record["eligibility"]     # is the group in the text?

        for benefit in record["benefits"]:
            if benefit["item"] is None:                           # the scheme had no matching benefit
                continue
            lines.append(f"Benefit: {benefit['item']} -> {benefit['amount']} (for {benefit['group']})")
            if benefit["group"] == farmer_group:
                special = True

        # Only a group was asked, like "schemes for SC/ST farmers":
        # keep the schemes that do something special for that group
        if not schemes and not officer and not special:
            continue

        for name in record["officers"]:
            lines.append("Officer to contact: " + name)

        results.append({"state": record["state"], "scheme": record["scheme"], "text": "\n".join(lines)})

    # Neo4j gives alphabetical order. Put the LLM's best match first
    if schemes:
        results.sort(key=lambda result: schemes.index(result["scheme"]))
    return results


def graph_search(question, states):
    """Return the matching schemes, with exact facts from the graph."""
    try:
        # The names that really exist in the graph, for the chosen states
        records = run("MATCH (s:PaddyScheme) WHERE s.state IN $states RETURN DISTINCT s.name AS name", states=states)
        scheme_names = [record["name"] for record in records]
        records = run("MATCH (o:Officer) RETURN o.name AS name")
        officer_names = [record["name"] for record in records]

        look_up = choose_look_up(question, scheme_names, officer_names)

        # Nothing to look up? Then the graph has no answer
        if not look_up["schemes"] and not look_up["officer"] and look_up["farmer_group"] == "Any":
            return []
        return look_up_facts(states, look_up["schemes"], look_up["farmer_group"], look_up["officer"])

    except (DriverError, Neo4jError) as error:
        # Neo4j is asleep or not reachable. FAISS can still answer, so we warn and go on
        print("Neo4j error:", error)
        add_warning("The Knowledge Graph is not reachable, so the graph search was skipped.")
        return []


# ================= PART 5: TRY IT =================

if __name__ == "__main__":
    states = ["Tamil Nadu", "Central"]
    questions = [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "I need a loan for paddy crop",
        "Which schemes are special for SC/ST farmers?",
        "Which schemes does the Assistant Executive Engineer handle?",
        "How much money does PM Kisan give every year?",       # not in our data
    ]

    for question in questions:
        results = graph_search(question, states)
        print("\n==================================================")
        print("Question:", question)
        print("Schemes found:", len(results))
        for result in results:
            print("  -", result["state"], "|", result["scheme"])
        if results:
            print("\nFacts of the first one:")
            print(results[0]["text"])

    driver.close()
