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

# Optional. Without a token GitHub allows only 60 requests per hour; with one, 5000.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN") or None
