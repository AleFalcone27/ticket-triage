# Ticket Triage

Support ticket triage with assisted replies and human approval. The system classifies each ticket, retrieves evidence from the documentation and from previously resolved tickets, drafts a reply with cited sources, and holds it for approval before it is sent. When there is not enough evidence, it escalates the case to a person with a summary of what was searched.

It is built with LangGraph for orchestration, Postgres with pgvector for retrieval, FastAPI on the backend, and React with TypeScript on the frontend.

## Problem

In any product with users, a large share of tickets repeat: questions the documentation already answers, duplicates of known problems, and reports missing the version or the minimal code needed to reproduce the error. Someone has to read each ticket, search the documentation and older tickets, and write the reply.

The system reduces that work without letting a model answer on its own. A wrong reply to a customer costs more than a slow one, so the flow stops at human approval and discards drafts that the sources do not support.

## Flow

1. **Classify** the ticket: bug, usage question, feature request, or insufficient information.
2. **Ask for missing data** (version, minimal reproduction code). In that case the graph ends with a reply that requests exactly that.
3. **Retrieve** in parallel from the documentation and from similar closed tickets.
4. **Draft** a reply that cites the passages and tickets it used.
5. **Judge** whether the reply is supported by what was retrieved. If not, rewrite the query and retrieve again, up to two retries.
6. **Decide.** With no evidence, escalate to a person with a summary of the ticket and the search. With evidence, LangGraph's `interrupt` pauses the flow until someone approves the draft.

## Data

- **Knowledge base:** the documentation of a large open source project (such as LangChain).
- **Ticket history:** the closed GitHub issues of that same project.
- **Incoming tickets:** open or recent issues that the system has to resolve. These are not indexed.

Closed issues are split by the date the ticket was created. The older ones are indexed as history for retrieval. The most recent ones stay out of the index and form the evaluation set, with the accepted answer as the reference. This way the system never finds the answer to the very ticket being evaluated, and the setup resembles production: answering new tickets with what already existed.

- **Window:** issues created from 2025-09-01 (12 months, 512 issues).
- **Cutoff:** 2026-09-01. 435 issues created before it are indexed as history. 77 created on or after it (72 with a discussion) are the evaluation set and are never indexed. The indexer filters on this date, and a query checks that no evaluation issue reached the index.
- **Why the creation date and not the closing date:** 185 old issues were closed in bulk on 2026-10-16 and 2026-10-19. Splitting by closing date would have filled the evaluation set with stale tickets that never got a real answer.
- **Python only:** the documentation mixes Python and JavaScript. JavaScript blocks, the `frontend/` pages, and the JavaScript changelog are left out before chunking.
- **Maintainer replies are the answers.** A person counts as a maintainer if GitHub marks them as owner, member, or collaborator, or if they have at least 20 commits in the repository (25 people were identified). The commit rule is needed because GitHub's label misses people whose organisation membership is private. Of the 2,243 comments downloaded, 309 come from 12 maintainers; the rest come from users, and many of those are promotional or off-topic.
- **What goes into the index:** for each history issue, its description followed by the maintainers' replies, oldest first. Comments from other users are not indexed.
- **What the evaluation set contains:** 77 issues, of which 40 have a maintainer reply that serves as the reference answer and 37 have none (see Evaluation).

Both settings can be overridden with `ISSUES_FROM` and `ISSUES_CUTOFF` in `.env`.

## Retrieval

- **Chunking:** documentation pages are cleaned of MDX noise and split with a markdown-aware splitter (1000 characters, 100 of overlap), so chunks follow headings, paragraphs, and code blocks. Each chunk keeps its page title and source URL.
- **Embeddings:** a local `BAAI/bge-small-en-v1.5` model (384 dimensions, runs on the machine with no API key), stored in a pgvector column next to the chunk. The page title is embedded together with each chunk.
- **Hybrid search:** pgvector for semantic similarity and Postgres full-text search for lexical matching. The two rankings are combined with Reciprocal Rank Fusion. Native full-text search is not strict BM25, so whether an extension is worth using remains to be evaluated.
- Optional reranking over the top results.
- Verifiable citations in every reply.
- **Similar past tickets:** `search_similar_issues` (in `backend/app/search.py`) embeds the new ticket, takes the 30 closest chunks of the ticket history, keeps the best chunk of each issue, and returns the closest few issues. Each result carries the title, link, distance, labels, the reason GitHub gave for closing it (`completed`, `not_planned`, or `duplicate`), and the maintainers' replies. Try it with `python -m app.search "your ticket text"` from `backend/`.

**What the first measurements show.** Using the 77 held-out issues as new tickets and the history as the index, the distance to the closest past issue ranges from 0.05 to 0.28 (cosine distance, lower is closer). The closest matches are real duplicates with near-identical titles, and the farthest are off-topic posts. But duplicates do not separate cleanly by distance. Of the 13 held-out issues that GitHub marked as duplicates, 3 fall under 0.10, 8 under 0.15, and 11 under 0.20, and below 0.15 only 8 of 27 issues are marked duplicates. A fixed distance threshold is therefore a weak duplicate detector on its own, so the draft step treats distance as a hint and a judge decides whether a past ticket really covers the new one. The figures are a lower bound on recall, because the duplicate's original may fall outside the 12-month window.

Hybrid search fits the shape of tickets, which mix natural language with exact technical text:

| Case | What works best |
| --- | --- |
| Error messages and exceptions (`ValidationError: ...`, `GraphRecursionError`) | Lexical |
| Code identifiers (`add_conditional_edges`, `StateGraph`), versions, and issue numbers | Lexical |
| Descriptions that share no words with the documentation ("my agent keeps going in circles" versus "recursion limit") | Semantic |
| Detecting duplicates described in different words | Semantic |
| Tickets with both a description and a stack trace, or questions that need the explanatory paragraph and the passage naming the exact parameter | Hybrid |

## Tool calling

- Tools with typed schemas (Pydantic): `search_docs`, `search_similar_issues`, `get_issue`, `draft_reply`, `escalate_to_human`.
- Structured outputs for the classifier and the judge, with validation and a retry when the format is invalid.
- Tool error handling: timeouts, empty results, and invalid arguments.
- The tools are also exposed as an MCP server.

## Evaluation

The reference dataset comes from the closed issues held out for evaluation: ticket, correct category, accepted answer, and expected sources.

Two kinds of cases, because not every ticket received an answer:

- **With a reference answer (40 issues):** a maintainer replied, so the draft can be compared with what the project actually said.
- **Without a reference answer (37 issues):** no maintainer replied, or the issue was closed in bulk. These are evaluated without a gold answer: a judge checks that the draft is supported by the retrieved sources, and classification and retrieval are measured against the issue's own labels and duplicate links.

- **Retrieval:** recall@k and MRR, comparing three variants (vector only, lexical only, and hybrid) and splitting tickets by type (with stack trace, text only, with identifiers).
- **Generation:** faithfulness to the sources (groundedness) and correctness, using an LLM-as-judge calibrated against human labels.
- **Agent:** whether it chose the right tool, with the right arguments, and in how many steps.
- **Classification and escalation decision:** precision, recall, and confusion matrix.
- **Security (red teaming):** a set of malicious tickets (prompt injection, requests to leak data) evaluated like the rest.
- **Regressions:** everything runs automatically in CI whenever prompts, model, or chunking change.

## Production

- **Observability:** traces for every node and tool (LangSmith, Langfuse, or OpenTelemetry), with cost, latency, and tokens per ticket.
- **State:** checkpointing and persistence, required for `interrupt` with human approval.
- **Experience:** streaming replies to the frontend.
- **Resilience:** retries, fallbacks between models, and caching.
- **Model routing:** a small, cheap model for classification and a more capable one for drafting and judging, with the quality and cost tradeoff measured by the evals. Prompt caching complements it for long context that repeats.
- **Security:** the ticket is untrusted input. Tool permissions are limited, sensitive data is redacted, and the system defends against prompt injection.
- **Confidence thresholds:** the system abstains and escalates based on a threshold calibrated with the evals, not on the model's own judgment.
- **Versioning and monitoring:** every reply stores the prompt and model version that produced it, and quality is monitored on real traffic to detect degradation.
- **Deployment:** Docker and CI.

## Continuous improvement and business metrics

- **Human feedback loop:** when a person edits or rejects a draft at the approval step, the change is stored and becomes a new case in the evaluation dataset or a few-shot case for the prompt.
- **Business metrics:** besides recall and groundedness, track the rate of tickets resolved without a human, the escalation rate, time saved per ticket, and cost per resolved ticket.

## Structure

```
.
├── docker-compose.yml   Postgres with pgvector
├── db/                  initialization scripts
├── backend/             FastAPI API and the LangGraph graph
└── frontend/            React and TypeScript interface built with Vite
```

## Status

- [x] Base infrastructure: Postgres with pgvector, API with a health endpoint, and a frontend with chat.
- [x] Closed issues from the last 12 months fetched from the GitHub API and stored in Postgres (`python -m app.ingest_issues`, run from `backend/`).
- [x] Comments of the issues that have a discussion, stored in their own table (`python -m app.ingest_comments`, run from `backend/`).
- [x] Maintainers identified, and only their replies indexed with the history (3,035 issue chunks, 227 of the 435 issues carry a reply).
- [x] Similar-issue search with one result per issue, plus the close reason of each issue stored.
- [x] LangGraph documentation downloaded from GitHub and stored in its own Postgres table (`python -m app.ingest_docs`, run from `backend/`).
- [x] Python documentation chunked, embedded, and stored for vector search (`python -m app.index_docs`, run from `backend/`).
- [x] Date split between history and evaluation issues, and the history chunked and embedded (`python -m app.index_issues`).
- [ ] LangGraph graph connected to `/api/chat`.
- [ ] Hybrid search and reranking.
- [ ] Dataset and evals for retrieval, generation, agent, and security.
- [ ] Human approval, observability, and state persistence.
