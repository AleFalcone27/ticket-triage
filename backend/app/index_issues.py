"""Chunk and embed the closed issues that make up the ticket history.

Only issues created BEFORE ISSUES_CUTOFF are indexed. Later ones are the evaluation set, so
the system must never be able to retrieve them (otherwise it could just look up the answer).

Run from the backend folder, after app.ingest_issues:
    .venv/bin/python -m app.index_issues
"""

import psycopg
from pgvector.psycopg import register_vector

from app.chunking import chunk_issue
from app.chunks_table import CREATE_CHUNKS_TABLE
from app.config import DATABASE_URL, GITHUB_REPO, ISSUES_CUTOFF
from app.embeddings import embed_documents


def main() -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        register_vector(conn)
        conn.execute(CREATE_CHUNKS_TABLE)

        # Step 1: pick the ticket history. This WHERE clause is the guard that keeps the
        # evaluation issues out of the index. Each issue comes with the replies of the
        # maintainers, oldest first. Other users' comments are left out: many are
        # promotional or off-topic, and a ticket's answer is what the maintainers said.
        issues = conn.execute(
            "SELECT i.number, i.title, i.body, i.url, "
            "  coalesce(array_agg(c.body ORDER BY c.created_at) FILTER (WHERE c.is_maintainer), '{}') "
            "FROM issues i LEFT JOIN issue_comments c ON c.repo = i.repo AND c.issue_number = i.number "
            "WHERE i.repo = %s AND i.created_at < %s GROUP BY i.number, i.title, i.body, i.url "
            "ORDER BY i.number",
            (GITHUB_REPO, ISSUES_CUTOFF),
        ).fetchall()

        # Step 2: split each issue, with its replies appended, into chunks.
        rows = []
        for number, title, body, url, replies in issues:
            text = body + "".join(f"\n\nMaintainer reply:\n{reply}" for reply in replies)
            for index, chunk in enumerate(chunk_issue(title, text)):
                rows.append((f"{GITHUB_REPO}#{number}", index, title, chunk, url))
        print(f"Split {len(issues)} issues (created before {ISSUES_CUTOFF}) into {len(rows)} chunks")

        # Step 3: embed. As with the docs, the title goes in front of every chunk.
        vectors = embed_documents([f"{title}\n\n{chunk}" for _, _, title, chunk, _ in rows])

        # Step 4: replace the old issue chunks with the new ones.
        conn.execute("DELETE FROM chunks WHERE source_type = 'issue'")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (source_type, source_id, chunk_index, title, content, url, embedding)"
                " VALUES ('issue', %s, %s, %s, %s, %s, %s)",
                [
                    (source_id, index, title, chunk, url, vector)
                    for (source_id, index, title, chunk, url), vector in zip(rows, vectors)
                ],
            )
    print(f"Stored {len(rows)} embedded issue chunks")


if __name__ == "__main__":
    main()
