"""Turn text into vectors with a local model. No API key and no per-token cost."""

from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import EMBEDDING_MODEL

# bge models work best when a search query starts with this instruction.
# Documents are embedded as they are, without it.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    """Load the model once. The first run downloads it (about 130 MB) and caches it."""
    return SentenceTransformer(EMBEDDING_MODEL)


def embed_documents(texts: list[str]) -> np.ndarray:
    """Embed many chunks at once. Vectors are normalized, so cosine similarity = dot product."""
    return _model().encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=True)


def embed_query(text: str) -> np.ndarray:
    """Embed one search query."""
    return _model().encode(QUERY_PREFIX + text, normalize_embeddings=True)
