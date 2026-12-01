"""Search the ticket history for issues similar to a new ticket.

Try it from the backend folder:
    .venv/bin/python -m app.search "PostgresSaver fails when thread_id is too long"
"""

import sys

import psycopg
from pgvector.psycopg import register_vector
from pydantic import BaseModel

from app.config import DATABASE_URL, GITHUB_REPO
from app.embeddings import embed_query

# How many nearest chunks to look at before grouping them by issue. An issue is split into
# several chunks, so this must be well above the number of issues we want back.
CANDIDATE_CHUNKS = 30


class SimilarIssue(BaseModel):
    """A past ticket that resembles the new one, with what the project answered."""

    number: int
    title: str
    url: str
    # Cosine distance of the closest chunk: 0 means identical, larger means less similar.
    distance: float
    labels: list[str]
    state_reason: str | None  # "completed", "not_planned" or "duplicate"
    maintainer_replies: list[str]  # oldest first; empty when nobody from the project replied


def search_similar_issues(question: str, k: int = 3) -> list[SimilarIssue]:
    """Return the `k` closest past issues to `question`, each one once, closest first."""
    vector = embed_query(question)
    with psycopg.connect(DATABASE_URL) as conn:
        register_vector(conn)

        # Step 1: find the closest chunks, then keep only the best chunk of each issue.
        # Without this, one long issue would fill every result with its own chunks.
        nearest = conn.execute(
            """
            WITH closest AS (
                SELECT source_id, embedding <=> %(vector)s AS distance
                FROM chunks WHERE source_type = 'issue'
                ORDER BY embedding <=> %(vector)s LIMIT %(candidates)s
            )
            SELECT source_id, min(distance) AS distance
            FROM closest GROUP BY source_id ORDER BY distance LIMIT %(k)s
            """,
            {"vector": vector, "candidates": CANDIDATE_CHUNKS, "k": k},
        ).fetchall()
        if not nearest:
            return []

        # Step 2: load the full issue and the maintainers' replies for those issues.
        # A source_id looks like "owner/repo#123", so the issue number follows the "#".
        numbers = [int(source_id.split("#")[1]) for source_id, _ in nearest]
        details = {
            row[0]: row
            for row in conn.execute(
                "SELECT number, title, url, labels, state_reason FROM issues "
                "WHERE repo = %s AND number = ANY(%s)",
                (GITHUB_REPO, numbers),
            )
        }
        replies: dict[int, list[str]] = {number: [] for number in numbers}
        for number, body in conn.execute(
            "SELECT issue_number, body FROM issue_comments "
            "WHERE repo = %s AND issue_number = ANY(%s) AND is_maintainer ORDER BY created_at",
            (GITHUB_REPO, numbers),
        ):
            replies[number].append(body)

    return [
        SimilarIssue(
            number=number,
            title=details[number][1],
            url=details[number][2],
            distance=distance,
            labels=details[number][3],
            state_reason=details[number][4],
            maintainer_replies=replies[number],
        )
        for number, (_, distance) in zip(numbers, nearest)
    ]


if __name__ == "__main__":
    for issue in search_similar_issues(" ".join(sys.argv[1:]) or "thread_id too long"):
        answered = f"{len(issue.maintainer_replies)} maintainer repl(ies)" if issue.maintainer_replies else "no maintainer reply"
        print(f"{issue.distance:.3f}  #{issue.number} {issue.title}")
        print(f"       {issue.state_reason}, {answered}, {issue.url}")
