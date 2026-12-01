"""Download the documentation from GitHub and store it in Postgres.

Run from the backend folder:
    .venv/bin/python -m app.ingest_docs              # fetch and store
    .venv/bin/python -m app.ingest_docs --dry-run    # fetch and print, store nothing
"""

import argparse

import psycopg

from app.config import DATABASE_URL, DOCS_BRANCH, DOCS_PATH, DOCS_REPO, DOCS_SITE_URL, GITHUB_TOKEN
from app.github_docs import fetch_docs

# One row per documentation page. Pages are stored whole; splitting them into
# chunks for retrieval is a separate, later step.
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS docs (
    repo     text NOT NULL,
    path     text NOT NULL,
    title    text NOT NULL,
    content  text NOT NULL,
    sha      text NOT NULL,
    url      text NOT NULL,
    PRIMARY KEY (repo, path)
)
"""

# If the page already exists, refresh it instead of failing.
UPSERT = """
INSERT INTO docs (repo, path, title, content, sha, url)
VALUES (%(repo)s, %(path)s, %(title)s, %(content)s, %(sha)s, %(url)s)
ON CONFLICT (repo, path) DO UPDATE SET
    title = EXCLUDED.title,
    content = EXCLUDED.content,
    sha = EXCLUDED.sha,
    url = EXCLUDED.url
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print pages, do not store them")
    args = parser.parse_args()

    # Step 1: download every page from GitHub.
    pages = list(fetch_docs(DOCS_REPO, DOCS_BRANCH, DOCS_PATH, DOCS_SITE_URL, GITHUB_TOKEN))
    characters = sum(len(page["content"]) for page in pages)
    print(f"Fetched {len(pages)} pages ({characters:,} characters) from {DOCS_REPO}/{DOCS_PATH}")

    if args.dry_run:
        for page in pages[:5]:
            print(f"  {page['title']} -> {page['url']}")
        return

    # Step 2: store them in Postgres.
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(CREATE_TABLE)
        for page in pages:
            conn.execute(UPSERT, {"repo": DOCS_REPO, **page})
    print(f"Stored {len(pages)} pages in the database")


if __name__ == "__main__":
    main()
