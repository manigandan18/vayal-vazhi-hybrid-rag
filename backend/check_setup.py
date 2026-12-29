# Checks that everything is ready (it never prints your keys)
# Run from the backend folder:  python3.12 check_setup.py

import os

import config  # loads .env

print("Settings:")
for name in ["OPENAI_API_KEY", "NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE", "LANGSMITH_TRACING"]:
    print("  ", name, ":", "FOUND" if os.getenv(name) else "MISSING")

print("Files:")
for file in [config.SCHEMES_FILE, config.DATA_DIR / "processed" / "scheme_facts.json", config.FAISS_DIR / "index.faiss"]:
    print("  ", file.name, ":", "FOUND" if file.exists() else "MISSING")

print("Neo4j:")
try:
    from retrieval.graph_search import run
    print("   schemes in the graph:", run("MATCH (s:PaddyScheme) RETURN count(s) AS total")[0]["total"])
except Exception as error:
    print("   NOT REACHABLE:", str(error)[:120])
