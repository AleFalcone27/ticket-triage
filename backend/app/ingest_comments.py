"""Download the comments of the stored issues and save them in Postgres.

Run from the backend folder, after app.ingest_issues:
    .venv/bin/python -m app.ingest_comments              # fetch and store
    .venv/bin/python -m app.ingest_comments --limit 10   # only the first 10 issues, for a quick try
"""

import argparse

import psycopg

from app.config import DATABASE_URL, GITHUB_REPO, GITHUB_TOKEN
from app.github_comments import fetch_issue_comments, fetch_maintainers, is_maintainer

# One row per comment. The primary key lets us re-run the script without duplicates.
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS issue_comments (
    repo                text        NOT NULL,
    issue_number        integer     NOT NULL,
    comment_id          bigint      NOT NULL,
    author              text        NOT NULL,
    author_association  text        NOT NULL,   -- OWNER, MEMBER, COLLABORATOR, CONTRIBUTOR, NONE...
    is_bot              boolean     NOT NULL,
    is_maintainer       boolean     NOT NULL,   -- works on the project; see github_comments.py
    body                text        NOT NULL,
    created_at          timestamptz NOT NULL,
    PRIMARY KEY (repo, comment_id)
)
"""

# If the comment already exists, refresh its text (comments can be edited).
UPSERT = """
INSERT INTO issue_comments
    (repo, issue_number, comment_id, author, author_association, is_bot, is_maintainer,
     body, created_at)
VALUES (%(repo)s, %(issue_number)s, %(comment_id)s, %(author)s, %(author_association)s,
        %(is_bot)s, %(is_maintainer)s, %(body)s, %(created_at)s)
ON CONFLICT (repo, comment_id) DO UPDATE SET
    body = EXCLUDED.body, is_maintainer = EXCLUDED.is_maintainer
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, help="only process this many issues")
    args = parser.parse_args()

    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(CREATE_TABLE)

        # Only issues that have comments are worth a request. Both the history and the
        # evaluation issues are included: evaluation needs the accepted answer too.
        numbers = [
            row[0]
            for row in conn.execute(
                "SELECT number FROM issues WHERE repo = %s AND comments > 0 ORDER BY number",
                (GITHUB_REPO,),
            )
        ]
        if args.limit:
            numbers = numbers[: args.limit]
        maintainers = fetch_maintainers(GITHUB_REPO, GITHUB_TOKEN)
        print(f"Fetching comments for {len(numbers)} issues of {GITHUB_REPO} "
              f"({len(maintainers)} maintainers identified)")

        total = 0
        for done, (number, comments) in enumerate(
            fetch_issue_comments(GITHUB_REPO, numbers, GITHUB_TOKEN), start=1
        ):
            for comment in comments:
                row = {
                    "repo": GITHUB_REPO,
                    "issue_number": number,
                    "is_maintainer": is_maintainer(comment, maintainers),
                    **comment,
                }
                conn.execute(UPSERT, row)
            total += len(comments)
            conn.commit()  # save as we go, so an interruption does not lose the work so far
            if done % 50 == 0:
                print(f"  {done}/{len(numbers)} issues, {total} comments")
    print(f"Stored {total} comments from {len(numbers)} issues")


if __name__ == "__main__":
    main()
