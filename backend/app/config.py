"""Settings shared by the API and the ingestion scripts, read from the .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load the settings from the .env file at the repository root.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Connection string for the Postgres container started by docker-compose.yml.
DATABASE_URL = "postgresql://{user}:{password}@localhost:{port}/{db}".format(
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    port=os.environ.get("DB_HOST_PORT", "5433"),
    db=os.environ["POSTGRES_DB"],
)

# The open source project whose issues act as the ticket history.
GITHUB_REPO = os.environ.get("GITHUB_REPO", "langchain-ai/langgraph")

# Where the documentation lives. The LangGraph docs are in the unified LangChain docs repo.
DOCS_REPO = os.environ.get("DOCS_REPO", "langchain-ai/docs")
DOCS_BRANCH = os.environ.get("DOCS_BRANCH", "main")
DOCS_PATH = os.environ.get("DOCS_PATH", "src/oss/langgraph")
# Public site, used to build the link that replies cite for each page.
DOCS_SITE_URL = os.environ.get("DOCS_SITE_URL", "https://docs.langchain.com/oss/python/langgraph")

# Which closed issues are used, and how they are split. Dates are YYYY-MM-DD.
#   created before ISSUES_FROM          -> not downloaded (the window is 12 months)
#   created before ISSUES_CUTOFF        -> indexed for retrieval (the ticket history)
#   created on or after ISSUES_CUTOFF   -> held out as the evaluation set, never indexed
# The split uses the creation date, i.e. when the ticket arrived. The closing date is a bad
# choice here: 185 old issues were closed in bulk on 2026-10-16/19, which would have filled
# the evaluation set with stale tickets that never got a real answer.
# This cutoff leaves about 15% of the issues (77 of 512) for evaluation.
ISSUES_FROM = os.environ.get("ISSUES_FROM", "2025-09-01")
ISSUES_CUTOFF = os.environ.get("ISSUES_CUTOFF", "2026-09-01")

# Local embedding model (runs on this machine, no API key). Its output size must match
# the vector column in the chunks table, so change both together.
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_DIM = 384

# Optional. Without a token GitHub allows only 60 requests per hour; with one, 5000.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN") or None
