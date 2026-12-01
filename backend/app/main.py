import psycopg
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import DATABASE_URL

app = FastAPI(title="Ticket Triage")

# Allow the Vite dev server to call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    """What the frontend sends: the ticket text or question."""

    question: str


class ChatResponse(BaseModel):
    """What the frontend receives: the reply and the sources it cites."""

    answer: str
    sources: list[str]


@app.get("/api/health")
def health() -> dict:
    """Check that the API can reach Postgres and that pgvector is enabled."""
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            row = conn.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
    except psycopg.Error as exc:
        return {"api": "ok", "database": "error", "detail": str(exc).splitlines()[0]}
    return {
        "api": "ok",
        "database": "ok",
        "pgvector": row[0] if row else None,
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    # Placeholder: the LangGraph graph will be invoked here.
    return ChatResponse(
        answer=f'Received your question: "{request.question}". The graph is not connected yet.',
        sources=[],
    )
