"""Ask for a question in the console and show the most similar documentation chunks.

Press the Run button in VS Code, or from the backend folder:
    .venv/bin/python search.py
Type a question (in English, like the docs) and press Enter. Press Enter on an empty line to quit.
"""

import psycopg
from pgvector.psycopg import register_vector

from app.config import DATABASE_URL
from app.embeddings import embed_query

TOP_K = 3  # how many chunks to show per question


def search(conn: psycopg.Connection, question: str) -> list[tuple]:
    """Return the TOP_K chunks closest in meaning to the question."""
    # <=> is cosine distance in pgvector: the closer to 0, the more similar the chunk is.
    return conn.execute(
        "SELECT title, url, left(replace(content, E'\n', ' '), 110), embedding <=> %s AS distance "
        "FROM chunks ORDER BY distance LIMIT %s",
        (embed_query(question), TOP_K),
    ).fetchall()


def main() -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        register_vector(conn)  # lets psycopg send numpy arrays as pgvector values
        while True:
            question = input("\nQuestion (empty to quit): ").strip()
            if not question:
                break
            for title, url, snippet, distance in search(conn, question):
                print(f"{distance:.3f}  [{title}]  {url}\n         {snippet}...")


if __name__ == "__main__":
    main()
