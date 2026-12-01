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

Closed issues are split by date. The older ones are indexed as history for retrieval. The most recent ones stay out of the index and form the evaluation set, with the accepted answer as the reference. This way the system never finds the answer to the very ticket being evaluated, and the setup resembles production: answering new tickets with what already existed. The cutoff date depends on how many closed issues with a useful answer fall on each side.

## Retrieval

- Chunking that respects document structure, with metadata (version, section, source URL).
- **Hybrid search:** pgvector for semantic similarity and Postgres full-text search for lexical matching. The two rankings are combined with Reciprocal Rank Fusion. Native full-text search is not strict BM25, so whether an extension is worth using remains to be evaluated.
- Optional reranking over the top results.
- Verifiable citations in every reply.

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
- [x] Closed issues fetched from the GitHub API and stored in Postgres (`python -m app.ingest_issues`, run from `backend/`).
- [ ] Issue comments, which hold the accepted answers.
- [x] LangGraph documentation downloaded from GitHub and stored in its own Postgres table (`python -m app.ingest_docs`, run from `backend/`).
- [ ] The date split between indexed and evaluation issues.
- [ ] LangGraph graph connected to `/api/chat`.
- [ ] Hybrid search and reranking.
- [ ] Dataset and evals for retrieval, generation, agent, and security.
- [ ] Human approval, observability, and state persistence.
