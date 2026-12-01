"""The table that holds every searchable chunk, shared by the docs and issues indexers."""

from app.config import EMBEDDING_DIM

# One row per chunk. `source_type` and `source_id` say where it came from ('doc' with the
# page path, or 'issue' with "owner/repo#number"), so one table serves both kinds of
# search. `embedding` is the vector used for similarity search.
CREATE_CHUNKS_TABLE = f"""
CREATE TABLE IF NOT EXISTS chunks (
    id           bigserial PRIMARY KEY,
    source_type  text    NOT NULL,   -- 'doc' or 'issue'
    source_id    text    NOT NULL,
    chunk_index  integer NOT NULL,   -- position of the chunk inside its page or issue
    title        text    NOT NULL,
    content      text    NOT NULL,
    url          text    NOT NULL,   -- where replies link to when they cite this chunk
    embedding    vector({EMBEDDING_DIM}) NOT NULL,
    UNIQUE (source_type, source_id, chunk_index)
)
"""
# With only a few thousand chunks an exact scan is fast, so there is no vector index yet.
