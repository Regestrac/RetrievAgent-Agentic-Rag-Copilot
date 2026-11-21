# RetrievAgent – Agentic RAG Copilot

An IT support copilot that answers questions from a private company knowledge
base. When the private data is not enough, it searches the web and says that
the answer comes from outside sources.

![Project status](https://img.shields.io/badge/status-in%20progress-orange)
![Python](https://img.shields.io/badge/python-3.15%2B-blue)
![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-green)

![Chat answer screenshot](docs/screenshots/chat-answer.png)

> Placeholder: replace this image with a screenshot of the chat answer.

## Table of contents

1. [Overview](#overview)
2. [Architecture at a glance](#architecture-at-a-glance)
3. [Agent flow](#agent-flow)
4. [Project structure](#project-structure)
5. [What is done so far](#what-is-done-so-far)
6. [API reference](#api-reference)
7. [Configuration](#configuration)
8. [How to run](#how-to-run)
9. [Screenshots](#screenshots)
10. [Not done yet](#not-done-yet)

## Overview

The app answers IT support questions in four ways:

| Source           | When it is used                                          |
| ---------------- | -------------------------------------------------------- |
| Private KB       | The company knowledge base has good evidence.            |
| Web search       | The KB is weak, so the app searches the web with Tavily. |
| Direct reply     | The question is a greeting or small talk.                |
| Insufficient     | No good evidence is found after all retries.             |

Every answer carries a `trace`. The trace is a list of steps that shows how
the answer was made. Every question is also saved to an audit table.

**Tech stack**

- **LangGraph** – runs the agent steps and the conditional branches.
- **LangChain** – loads, splits, and embeds documents.
- **Pinecone** – stores and searches the vectors.
- **OpenAI** – creates the embeddings and writes the answers.
- **Tavily** – searches the web as a fallback.
- **FastAPI** – serves the API.
- **SQLite** – keeps the audit log.
- **uv** – manages the Python environment.

## Architecture at a glance

The diagram goes from top to bottom. If your viewer draws it small, zoom the
preview. On GitHub, open the image to see it at full size.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px"}, "flowchart": {"nodeSpacing": 60, "rankSpacing": 60}}}%%
flowchart TD
    U([User question])
    U --> API[FastAPI routes]
    API --> WF[LangGraph agent]
    WF --> RT{Router}

    RT -->|IT question| KB[(Private KB<br/>Pinecone)]
    RT -->|small talk| DA[Direct answer]

    KB --> G1{KB good?}
    G1 -->|yes| A1[Answer from KB]
    G1 -->|no| WS[Web search<br/>Tavily]

    WS --> G2{Web good?}
    G2 -->|yes| A2[Answer from web]
    G2 -->|no, retries left| RW[Rewrite query]
    RW --> KB
    G2 -->|no more retries| INS[Insufficient message]

    A1 --> OUT[Answer + trace + citations]
    A2 --> OUT
    DA --> OUT
    INS --> OUT

    OUT --> DB[(SQLite audit log)]
    OUT --> U

    ING([Upload file]) --> API
    API --> CHK[Load and chunk]
    CHK --> KB
```

**Layers**

| Layer    | Folder     | Job                                                   |
| -------- | ---------- | ----------------------------------------------------- |
| API      | `api/`     | HTTP routes for chat, ingest, and health.             |
| Workflow | `rag/`     | Agent graph, state models, and vector store access.   |
| Services | `services/`| File loading, chunking, and audit logging.            |
| Core     | `core/`    | Settings and logging.                                 |

## Agent flow

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px"}, "flowchart": {"nodeSpacing": 60, "rankSpacing": 60}}}%%
flowchart TD
    START([START]) --> ROUTE[route_question]

    ROUTE -->|kb| RETRIEVE[retrieve_kb]
    ROUTE -->|direct| DIRECT[direct_answer]

    RETRIEVE --> GRADE_KB[grade_kb]
    GRADE_KB -->|good| GEN_KB[generate_from_kb]
    GRADE_KB -->|weak| SEARCH[search_web]

    SEARCH --> GRADE_WEB[grade_web]
    GRADE_WEB -->|good| GEN_WEB[generate_from_web]
    GRADE_WEB -->|weak, retries left| REWRITE[rewrite_query]
    GRADE_WEB -->|weak, no retries| INSUFFICIENT[insufficient]
    REWRITE --> RETRIEVE

    GEN_KB --> END([END])
    GEN_WEB --> END
    DIRECT --> END
    INSUFFICIENT --> END
```

**Steps**

1. **Route** – one small LLM call picks `kb` or `direct`.
2. **Retrieve** – search the private KB with the current query.
3. **Grade KB** – the LLM rates the chunks as `good` or `weak`.
4. **Web search** – if the grade is weak, search the web with Tavily.
5. **Grade web** – rate the web results the same way.
6. **Rewrite** – if the web grade is weak, rewrite the query and try again,
   up to `MAX_RETRIES` times.
7. **Answer** – write the answer from the KB or from the web, with citations.
   If no good evidence is found, return a safe message.

## Project structure

```text
.
├── data/
│   └── sample_kb/          # Sample company documents
├── docs/
│   └── screenshots/        # Images for this README
├── src/retrievagent_agentic_rag_copilot/
│   ├── api/routes.py       # FastAPI router
│   ├── core/config.py      # Settings from .env
│   ├── core/loggin.py      # Logging setup
│   ├── rag/state.py        # Agent state and decision models
│   ├── rag/vectorstore.py  # Pinecone index and retriever
│   ├── rag/workflow.py     # LangGraph agent
│   └── services/
│       ├── audit.py        # SQLite audit log
│       └── ingestion.py    # File loading and chunking
├── ingest_sample_kb.py     # Load all sample files into Pinecone
├── run.py                  # Small ingest test script
├── pyproject.toml
└── README.md
```

## What is done so far

### Settings and logging

- Settings come from `.env` with `pydantic-settings`. The app reads them once
  and caches the result.
- `core/loggin.py` sets one log format for the app.

### Document loading and chunking

- `load_file` reads `.pdf`, `.txt`, `.md`, and `.docx` files.
- `chunk_document` splits the text into 900-character chunks with a 120
  character overlap.

### Vector store

- The Pinecone index is created on first use. If the vector size does not
  match the embedding model, the old index is deleted and made again.
- The embeddings and the vector store are created once and then reused.
- `get_retriever` returns a retriever that returns the top-k chunks.
- `add_documents` adds chunks to Pinecone.

### Agent workflow

- The LangGraph agent is described in [Agent flow](#agent-flow).
- `rag/state.py` holds the shared state and two small models: `RouteDecision`
  and `EvidenceGrade`.
- `ask(question)` runs the graph and returns the final state.

### Audit log

- Each question is saved to the SQLite table `query_audit` with the time, the
  question, the source used, and the trace as JSON.

### API routes

- Health, chat, and ingest endpoints. See [API reference](#api-reference).

### Sample data and scripts

- `data/sample_kb/` has an IT handbook and a service desk runbook.
- `ingest_sample_kb.py` loads every sample file, splits it, and sends it to
  Pinecone.
- `run.py` ingests one file and prints nothing. It is a quick test script.

## API reference

Base path: `/api`

### `GET /api/health`

Checks that the service is up.

```json
{ "status": "ok", "service": "RetrievAgent - Agentic RAG Copilot" }
```

### `POST /api/chat`

Runs the agent on one question, saves the audit record, and returns the
answer.

**Request**

```json
{ "question": "How do I reset my VPN password?" }
```

`question` must be 2 to 3000 characters.

**Response**

```json
{
  "answer": "Open the VPN client, choose Forgot password ...",
  "source_used": "private_kb",
  "trace": ["Router → KB", "Private KB retrieval → 4 chunks"],
  "citations": [
    { "title": "company_it_handbook.md", "url": "", "type": "private_kb" }
  ],
  "rewritten_query": "How do I reset my VPN password?"
}
```

`source_used` is one of `private_kb`, `web_search`, `direct`, or
`insufficient_evidence`.

### `POST /api/ingest`

Uploads one file and adds it to the vector store.

- Header `X-Admin-Key` must match `ADMIN_API_KEY`.
- File type must be one of `.pdf`, `.txt`, `.md`, `.docx`.

**Response**

```json
{
  "message": "Document indexed",
  "file": "handbook.md",
  "chunks": 12,
  "ids_created": 12
}
```

## Configuration

All settings live in `.env`. Copy `.env.example` to `.env` and set the values.

| Variable             | Default                              | What it does                     |
| -------------------- | ------------------------------------ | -------------------------------- |
| `OPENAI_API_KEY`     | –                                    | Key for OpenAI. Required.        |
| `TAVILY_API_KEY`     | –                                    | Key for web search. Required.    |
| `PINECONE_API_KEY`   | –                                    | Key for Pinecone. Required.      |
| `OPENAI_MODEL`       | `gpt-4o-mini`                        | Chat model for answers.          |
| `EMBEDDING_MODEL`    | `text-embedding-3-small`             | Model that makes the vectors.    |
| `PINECONE_INDEX_NAME`| `fde-it-support-rag`                 | Name of the Pinecone index.      |
| `PINECONE_NAMESPACE` | `company-it-kb`                      | Namespace inside the index.      |
| `TOP_K`              | `4`                                  | How many chunks to retrieve.     |
| `MAX_RETRIES`        | `2`                                  | How many times to rewrite a query.|
| `ADMIN_API_KEY`      | `change-me`                          | Key for the ingest route.        |
| `AUDIT_DB_PATH`      | `data/audit.db`                      | Path of the SQLite audit file.   |
| `UPLOAD_DIR`         | `uploads`                            | Where uploaded files are saved.  |
| `SAMPLE_KB_DIR`      | `data/sample_kb`                     | Folder of sample documents.      |
| `APP_ENV`            | `development`                        | Environment name.                |

## How to run

### 1. Install

```bash
uv sync
```

### 2. Set the keys

```bash
cp .env.example .env
```

Open `.env` and fill in the three required keys.

### 3. Load the sample knowledge base

```bash
python ingest_sample_kb.py
```

The script prints how many files, chunks, and vectors it made.

### 4. Ask a question from Python

```python
from src.retrievagent_agentic_rag_copilot.rag.workflow import ask

result = ask("How do I reset my VPN password?")
print(result["answer"])
print(result["source_used"])
print(result["trace"])
```

### 5. Start the API (not ready yet)

The router is ready, but there is no app file yet, so the API cannot start.
After the app file is added, the command will be:

```bash
uvicorn src.retrievagent_agentic_rag_copilot.main:app --reload
```

## Screenshots

Replace each placeholder file with a real image. Keep the same file names so
this README works without edits.

### Chat answer with private KB source

![Chat answer](docs/screenshots/chat-answer.png)

> Placeholder: POST `/api/chat` with a question that the KB can answer.

### Chat answer with web fallback

![Web fallback answer](docs/screenshots/web-fallback.png)

> Placeholder: POST `/api/chat` with a question the KB cannot answer.

### Ingest a document

![Ingest document](docs/screenshots/ingest.png)

> Placeholder: POST `/api/ingest` with a file and the admin key.

### Audit table

![Audit table](docs/screenshots/audit-table.png)

> Placeholder: the `query_audit` table in a SQLite viewer.

## Not done yet

- No FastAPI app file, so the API does not start yet.
- The chat API has no web page.
- No tests.
- `api/routes.py` imports `chunk_documents`, but `services/ingestion.py`
  defines `chunk_document`. The import fails until the names match.
