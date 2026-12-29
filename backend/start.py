# DOCKER STARTS HERE: prepares the data if needed, then starts the API
#
#   1. wait until Neo4j is ready
#   2. FAISS store missing?  -> build it   (a few small OpenAI calls, only the first time)
#   3. graph empty?          -> build it   (from scheme_facts.json, no OpenAI call)
#   4. start the API

import subprocess
import sys
import time

from config import FAISS_DIR
from retrieval.graph_search import driver, run


def wait_for_neo4j():
    """Try every 3 seconds, for about 2 minutes."""
    for attempt in range(40):
        try:
            driver.verify_connectivity()
            return True
        except Exception:
            print("Waiting for Neo4j...")
            time.sleep(3)
    return False


def main():
    if (FAISS_DIR / "index.faiss").exists():
        print("FAISS store: ready")
    else:
        print("FAISS store: building")
        subprocess.run([sys.executable, "-m", "ingestion.build_vectors"], check=True)

    if not wait_for_neo4j():
        print("Neo4j is not reachable. The app will answer with FAISS only")
    elif run("MATCH (s:PaddyScheme) RETURN count(s) AS total")[0]["total"] > 0:
        print("Knowledge Graph: ready")
    else:
        print("Knowledge Graph: building")
        subprocess.run([sys.executable, "-m", "ingestion.build_graph"], check=True)

    subprocess.run(["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"], check=True)


if __name__ == "__main__":
    main()
