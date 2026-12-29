# STEP 11 OF THE PROJECT: put the facts of all 33 schemes into Neo4j
#
# INPUT : data/processed/scheme_facts.json  +  our corrections
# OUTPUT: the Knowledge Graph in Neo4j
#
# Run from the backend folder:  python3.12 -m ingestion.build_graph

import json
import os

from neo4j import GraphDatabase

from config import DATA_DIR
from ingestion.fact_corrections import BENEFITS, ELIGIBILITY, OFFICER_WORDS, OFFICERS


# ================= PART 1: READ THE FACTS =================

facts_file = DATA_DIR / "processed" / "scheme_facts.json"
all_facts = json.loads(facts_file.read_text(encoding="utf-8"))


# ================= PART 2: APPLY OUR CORRECTIONS =================

def correct_benefits(facts):
    """Change, add or remove the benefits listed in fact_corrections.py"""
    for state, scheme, item, amount in BENEFITS:
        if state != facts["state"] or scheme != facts["scheme"]:
            continue                                      # this correction is for another scheme

        found = False
        for benefit in facts["benefits"]:
            if benefit["item"] == item:
                benefit["amount"] = amount                # change it
                found = True
        if not found:                                     # add it
            facts["benefits"].append({"item": item, "amount": amount, "farmer_groups": ["All farmers"]})

    # Keep only the benefits that have an amount. None means "remove"
    facts["benefits"] = [benefit for benefit in facts["benefits"] if benefit["amount"] is not None]


def correct_officers(facts):
    """Use one name for each officer, and drop departments"""
    names = []
    for name in facts["officers"]:
        name = OFFICERS.get(name, name)                   # the corrected name, or the same name
        is_a_person = any(word in name for word in OFFICER_WORDS)
        if is_a_person and name not in names:
            names.append(name)
    facts["officers"] = names


for facts in all_facts:
    correct_benefits(facts)
    correct_officers(facts)
    extra = ELIGIBILITY.get((facts["state"], facts["scheme"]), "")
    facts["eligibility"] = extra + facts["eligibility"]


# ================= PART 3: CONNECT TO NEO4J =================

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD")),
)
database = os.getenv("NEO4J_DATABASE")


def run(query, **values):
    """Send one Cypher query to Neo4j"""
    return driver.execute_query(query, database_=database, **values).records


# ================= PART 4: CLEAR OUR OLD NODES =================
# Only the node types of THIS project. The Week 3 nodes have other names, so they stay

for node_type in ["PaddyScheme", "SchemeBenefit", "Subsidy", "FarmerGroup", "State", "Officer"]:
    run(f"MATCH (n:{node_type}) DETACH DELETE n")         # DETACH = remove its arrows too


# ================= PART 5: ADD ALL THE SCHEMES =================

for facts in all_facts:
    state = facts["state"]
    scheme = facts["scheme"]

    # The scheme and its state
    run("""
        MERGE (s:PaddyScheme {name: $scheme, state: $state})
        SET s.eligibility = $eligibility
        MERGE (t:State {name: $state})
        MERGE (s)-[:IN_STATE]->(t)
    """, scheme=scheme, state=state, eligibility=facts["eligibility"])

    # Its benefits, and who gets them
    for benefit in facts["benefits"]:
        for group in benefit["farmer_groups"]:
            run("""
                MATCH (s:PaddyScheme {name: $scheme, state: $state})
                MERGE (s)-[:GIVES]->(b:SchemeBenefit {item: $item, amount: $amount})
                MERGE (g:FarmerGroup {name: $group})
                MERGE (b)-[:FOR]->(g)
            """, scheme=scheme, state=state, item=benefit["item"], amount=benefit["amount"], group=group)

    # Its officers
    for officer in facts["officers"]:
        run("""
            MATCH (s:PaddyScheme {name: $scheme, state: $state})
            MERGE (o:Officer {name: $officer})
            MERGE (s)-[:CONTACT]->(o)
        """, scheme=scheme, state=state, officer=officer)

    print("Added:", state, "|", scheme)


# ================= PART 6: COUNT WHAT WE BUILT =================

print()
for node_type in ["PaddyScheme", "State", "SchemeBenefit", "FarmerGroup", "Officer"]:
    records = run(f"MATCH (n:{node_type}) RETURN count(n) AS total")
    print(node_type, ":", records[0]["total"])

driver.close()