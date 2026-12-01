"""Download closed issues from GitHub and store them in Postgres.

Run from the backend folder:
    .venv/bin/python -m app.ingest_issues              # fetch and store
    .venv/bin/python -m app.ingest_issues --limit 50   # fetch fewer issues
    .venv/bin/python -m app.ingest_issues --dry-run    # fetch and print, store nothing
"""

import argparse

import psycopg

from app.config import DATABASE_URL, GITHUB_REPO, GITHUB_TOKEN
from app.github_issues import fetch_closed_issues

# One row per issue. The primary key lets us re-run the script without duplicates.
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS issues (
    repo        text        NOT NULL,
    number      integer     NOT NULL,
    title       text        NOT NULL,
    body        text        NOT NULL,
    labels      text[]      NOT NULL,
    comments    integer     NOT NULL,
    created_at  timestamptz NOT NULL,
    closed_at   timestamptz,
    url         text        NOT NULL,
    PRIMARY KEY (repo, number)
)
"""

# If the issue already exists, refresh it instead of failing.
UPSERT = """
INSERT INTO issues (repo, number, title, body, labels, comments, created_at, closed_at, url)
VALUES (%(repo)s, %(number)s, %(title)s, %(body)s, %(labels)s, %(comments)s,
        %(created_at)s, %(closed_at)s, %(url)s)
ON CONFLICT (repo, number) DO UPDATE SET
    title = EXCLUDED.title,
    body = EXCLUDED.body,
    labels = EXCLUDED.labels,
    comments = EXCLUDED.comments,
    closed_at = EXCLUDED.closed_at
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=200, help="maximum issues to fetch")
    parser.add_argument("--dry-run", action="store_true", help="print issues, do not store them")
    args = parser.parse_args()

    # Step 1: call the GitHub API.
    issues = list(fetch_closed_issues(GITHUB_REPO, GITHUB_TOKEN, args.limit))
    print(f"Fetched {len(issues)} closed issues from {GITHUB_REPO}")

    if args.dry_run:
        for issue in issues[:5]:
            print(f"  #{issue['number']} {issue['title']} ({issue['closed_at']})")
        return

    # Step 2: store them in Postgres.
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(CREATE_TABLE)
        for issue in issues:
            conn.execute(UPSERT, {"repo": GITHUB_REPO, **issue})
    print(f"Stored {len(issues)} issues in the database")


if __name__ == "__main__":
    main()
