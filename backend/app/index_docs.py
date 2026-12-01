"""Split the stored documentation into chunks, embed them, and store them for search.

Run from the backend folder, after app.ingest_docs:
    .venv/bin/python -m app.index_docs
"""

import psycopg
from pgvector.psycopg import register_vector

from app.chunking import chunk_page
from app.chunks_table import CREATE_CHUNKS_TABLE
from app.config import DATABASE_URL
from app.embeddings import embed_documents


def main() -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        register_vector(conn)  # lets psycopg send numpy arrays as pgvector values
        conn.execute(CREATE_CHUNKS_TABLE)

        # Step 1: split every Python page into chunks. The frontend/ pages (React and
        # TypeScript) and the JavaScript changelog are skipped: tickets are about Python.
        pages = conn.execute(
            "SELECT path, title, content, url FROM docs "
            "WHERE path NOT LIKE 'frontend/%' AND path NOT LIKE '%-js.%' ORDER BY path"
        ).fetchall()
        rows = []
        for path, title, content, url in pages:
            for index, chunk in enumerate(chunk_page(content)):
                rows.append((path, index, title, chunk, url))
        print(f"Split {len(pages)} pages into {len(rows)} chunks")

        # Step 2: embed them. The page title goes in front so a chunk that says "it" or
        # "this method" still carries the topic of its page. Only the vector sees the title;
        # the stored content stays as written.
        vectors = embed_documents([f"{title}\n\n{chunk}" for _, _, title, chunk, _ in rows])

        # Step 3: replace the old chunks. Rebuilding everything is simple and takes seconds.
        conn.execute("DELETE FROM chunks WHERE source_type = 'doc'")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (source_type, source_id, chunk_index, title, content, url, embedding)"
                " VALUES ('doc', %s, %s, %s, %s, %s, %s)",
                [
                    (path, index, title, chunk, url, vector)
                    for (path, index, title, chunk, url), vector in zip(rows, vectors)
                ],
            )
    print(f"Stored {len(rows)} embedded chunks")


if __name__ == "__main__":
    main()
