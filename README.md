# RetrievAgent – Agentic RAG Copilot

An IT support copilot that answers questions from a private company knowledge
base. When the private data is not enough, it searches the web and says that
the answer comes from outside sources.

![Project status](https://img.shields.io/badge/status-in%20progress-orange)
![Python](https://img.shields.io/badge/python-3.15%2B-blue)
![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-green)

<img src="docs/screenshots/chat-screen.png" alt="Chat screen" width="75%" />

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
- **OpenRouter** – writes the answers by default, using the free model set in
  `OPENROUTER_MODEL` (for example `nvidia/nemotron-3.5-lightning:free`).
- **OpenAI** – writes the answers and makes the embeddings when a provider
  is set to `openai`.
- **Tavily** – searches the web as a fallback.
- **FastAPI** – serves the API.
- **SQLite** – keeps the audit log.
- **uv** – manages the Python environment.

## Architecture at a glance

The diagram goes from top to bottom. If your viewer draws it small, zoom the
preview. On GitHub, open the image to see it at full size.

```mermaid
%%{init: {"themeVariables": {"fontSize": "14px"}, "flowchart": {"nodeSpacing": 30, "rankSpacing": 30}}}%%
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
%%{init: {"themeVariables": {"fontSize": "14px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 40}}}%%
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
├── static/
│   ├── css/style.css       # Styles for the chat page
│   └── js/app.js           # Browser code for chat and upload
├── templates/index.html    # Chat page
├── src/retrievagent_agentic_rag_copilot/
│   ├── main.py             # FastAPI app entry point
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
├── delete_ingested_sample_kb.py  # Delete the Pinecone index and its vectors
├── run.py                  # Starts the app
├── pyproject.toml
├── requirements.txt
└── README.md
```

## What is done so far

### Web UI

- The chat page in `templates/index.html` uses `static/css/style.css` and
  `static/js/app.js`.
- It shows the answer, the source badge, citations, and the live agent trace.
- The upload dialog indexes a document through `/api/ingest` with the admin key.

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
- `delete_ingested_sample_kb.py` deletes the whole Pinecone index and its
  vectors. It asks for confirmation unless you pass `--yes`.
- `run.py` starts the web app and the API. See [How to run](#how-to-run).

## API reference

Base path: `/api`

### `GET /api/health`

Checks that the service is up.

```json
{
  "status": "ok",
  "service": "RetrievAgent - Agentic RAG Copilot",
  "llm_provider": "openrouter",
  "llm_model": "nvidia/nemotron-3.5-lightning:free"
}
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
| `LLM_PROVIDER`       | `openrouter`                         | Chat provider: `openrouter` or `openai`. |
| `OPENROUTER_API_KEY` | –                                    | Key for OpenRouter. Required when a provider is `openrouter`. |
| `OPENROUTER_MODEL`   | –                                    | OpenRouter model for the answers. Required when the chat provider is `openrouter`, e.g. `nvidia/nemotron-3.5-lightning:free`. |
| `EMBEDDING_PROVIDER` | `openrouter`                         | Embedding provider: `openrouter` or `openai`. |
| `EMBEDDING_SIZE`     | `small`                              | With OpenRouter: `small` or `large` model. |
| `OPENROUTER_EMBEDDING_MODEL` | `nvidia/nemotron-3.5-embed-1b:free` | Small embedding model. Makes 1536 numbers per vector. |
| `OPENROUTER_EMBEDDING_MODEL_LARGE` | `nvidia/nemotron-3.5-embed-8b:free` | Large embedding model. Makes 3072 numbers per vector. |
| `OPENAI_API_KEY`     | –                                    | Key for OpenAI. Required only when a provider is `openai`. |
| `TAVILY_API_KEY`     | –                                    | Key for web search. Required.    |
| `PINECONE_API_KEY`   | –                                    | Key for Pinecone. Required.      |
| `OPENAI_MODEL`       | `gpt-4o-mini`                        | Chat model when the chat provider is `openai`. |
| `EMBEDDING_MODEL`    | `text-embedding-3-small`             | Embedding model when the embedding provider is `openai`. |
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

Open `.env` and fill in the keys.

**Chat model.** By default the app talks to OpenRouter. Set `OPENROUTER_MODEL`
to a free model, for example `nvidia/nemotron-3.5-lightning:free`. Get a key
from <https://openrouter.ai/keys> and set `OPENROUTER_API_KEY`. To use OpenAI
for chat instead, set `LLM_PROVIDER=openai`.

**Embeddings.** By default the embeddings also use OpenRouter, with the free
model `nvidia/nemotron-3.5-embed-1b:free`. The same key works. To use the
larger model, set `EMBEDDING_SIZE=large`.

A vector size cannot change inside one Pinecone index. The app deletes the
old index and makes a new one when the size is different, so run
`python ingest_sample_kb.py` again after you change the model. Ingest builds
the index at 1536 (small) or 3072 (large) numbers per vector.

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

### 5. Start the app

```bash
python run.py
```

Open `http://127.0.0.1:8000` in a browser. The page loads the chat UI from
`templates/index.html` and the files from `static/`. The API is at `/api`.
`run.py` starts the server with auto-reload, so it restarts when you save a
file. Stop it with Ctrl+C.

## Screenshots

### Chat screen

<img src="docs/screenshots/chat-screen.png" alt="Chat screen" width="75%" />

The landing page with example questions, the LangGraph workflow card, and the
agent trace panel.

### Private KB answer

<img src="docs/screenshots/private-kb-response.png" alt="Private KB answer" width="75%" />

A VPN question answered from the private company knowledge base. The trace
shows retrieval, the KB grade, and the final source.

### Web search fallback

<img src="docs/screenshots/web-search-response.png" alt="Web search answer" width="75%" />

The KB evidence was weak, so the agent searched the web with Tavily. The
answer is marked as external and the trace shows the fallback and web grade.

### Direct answer

<img src="docs/screenshots/direct-response.png" alt="Direct answer" width="75%" />

Small talk such as "Who are you?" skips retrieval and gets a direct reply.

## Not done yet

- No tests.
- The chat route has no authentication. Only ingest is protected by
  `ADMIN_API_KEY`.
- The audit table has no viewer page. Open `data/audit.db` with a SQLite tool.
