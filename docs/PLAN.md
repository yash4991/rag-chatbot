# Atlas: Local RAG Chatbot, Implementation Plan (v3)

Dec 9, 2026 · @Yash · Replaces v1 and v2

We will build **Atlas**, a knowledge assistant for a fictional company. It answers employee questions over policy PDFs and an engineering handbook, cites its sources, respects per-team permissions, and says "I don't know" when the sources lack the answer.

Everything runs on your PC; only calls to Gemini 3.5 Flash-Lite leave the machine. The build is **5 phases, about 40 hours (3–4 weeks at 10–12 h/week)**. Every phase ends in something you can demo.

The rule for this plan: **one straightforward way to do each thing, no optional extras.**

## Requirements

| # | Requirement | How Atlas meets it |
| --- | --- | --- |
| 1 | Open-source, free stack | LangChain/LangGraph, Langfuse (self-hosted), Angular 20, Docker, Qdrant, Postgres |
| 2 | Runs locally | Docker Compose for the databases and Langfuse; Ollama runs natively on Windows using the GPU |
| 3 | Free embeddings | `bge-m3` through Ollama: local, unlimited, no API key |
| 4 | LLMs: Gemini 3.5 Flash-Lite + local | Gemini 3.5 Flash-Lite (free tier) and Ollama `qwen3:8b`, switched by one config value, each the other's fallback |
| 5 | Python + FastAPI | Python 3.12, FastAPI, Pydantic v2, uv |
| 6 | Demonstrates interview topics | Guardrails, access control, tracing, evals, agentic retrieval, streaming; see the Interview map |

## What Atlas does

- Chat UI that streams answers token by token, with clickable `[S1]` citations that show the source snippet.
- Searches policy PDFs (HR, IT, Finance, Security) and Markdown engineering-handbook pages.
- Hybrid search (meaning + keywords), then reranking.
- Handles follow-up questions using the chat history.
- A small agent flow: rewrite the question, retrieve, grade the context, retry once if weak, answer.
- Says "I don't know" when no source supports an answer.
- Per-team access control: Engineering, HR and Finance demo users see different documents.
- Guardrails: prompt-injection detection, PII masking, citation validation.
- Every request traced in Langfuse; thumbs up/down feedback attached to the trace.
- A debug panel showing retrieved chunks, scores and latency per step.

**Not in this build:** Kubernetes, text-to-SQL, MCP, Grafana dashboards, caching, CI pipelines, voice, uploads, fine-tuning.

## Architecture

```mermaid
flowchart TD
    U[Angular 20 chat UI] -->|SSE stream, JWT| API[FastAPI]
    API --> G1[Input guardrails<br/>length · injection]
    G1 --> AG[LangGraph agent]
    AG --> C[Condense follow-up]
    C --> RET[Retrieve<br/>hybrid + access filter]
    RET --> RR[Rerank<br/>optional, off]
    RR --> GR{Grade context}
    GR -->|weak, retry once| RW[Rewrite query] --> RET
    GR -->|good| GEN[Generate with citations]
    GR -->|no evidence| ABS[Say I don't know]
    GEN --> G2[Output guardrails<br/>citation check · PII]
    G2 --> API

    RET <--> Q[(Qdrant)]
    AG <--> PG[(Postgres<br/>chat history · feedback)]
    GEN --> LLM[Gemini 3.5 Flash-Lite ⇄ Ollama qwen3:8b]
    AG -.traces.-> LF[Langfuse]

    subgraph Ingestion [Ingestion script]
      S[PDF + Markdown files] --> P[Parse] --> CH[Chunk] --> E[Embed] --> Q
    end
```

Chunking, retrieval, reranking and prompt building are plain Python functions with unit tests. LangGraph only connects the steps.

## Technology stack

| Layer | Choice |
| --- | --- |
| Frontend | Angular 20 (standalone components, signals), Angular Material, SSE via `fetch` |
| API | Python 3.12, FastAPI, Pydantic v2, uv |
| Agent | LangGraph 1.x + LangChain (`init_chat_model`, text splitters) |
| LLMs | Gemini 3.5 Flash-Lite (free tier) and Ollama `qwen3:8b` (used for every local step) |
| Dense embeddings | `bge-m3` via Ollama |
| Keyword search + rerank | Qdrant FastEmbed: BM25 sparse vectors and a small cross-encoder reranker, both in-process on CPU |
| Vector store | Qdrant (one container) |
| Database | PostgreSQL 16: chat history (plain table), feedback, document registry |
| PDF parsing | `pymupdf4llm` |
| Guardrails | Presidio + spaCy `en_core_web_sm` (PII), `protectai/deberta-v3-base-prompt-injection-v2` via onnxruntime (CPU), custom citation check |
| Auth | Simple JWTs for 3 demo users, issued by the API (PyJWT) |
| Tracing | Langfuse, self-hosted with its official Docker Compose file (server v3; Python SDK pinned to 4.x, because SDK 5 sends scores in a batch format only newer servers accept) |
| Evals | pytest + RAGAS 0.4, plus simple metrics (Recall@5, MRR, key facts, abstention); runs saved as Langfuse dataset runs |
| Containers | Docker Compose |

## Running the models locally

Your PC has an **RTX 5060 Laptop GPU (8 GB VRAM)**, so Ollama runs models on the GPU. Install it **natively on Windows** (not in Docker):

```powershell
winget install Ollama.Ollama
```

```powershell
ollama pull qwen3:8b
```

```powershell
ollama pull bge-m3
```

| Model | Use | VRAM (measured) | Speed (measured) |
| --- | --- | --- | --- |
| `qwen3:8b` | Every local step: condense, grade, answer | ~5.9 GB | ~35 tokens/s |
| `bge-m3` | Embeddings (1024 dimensions) | ~0.7 GB | — |

- Ollama listens on `http://localhost:11434`; the API runs natively too, so no Docker networking is needed.
- **One chat model only.** Measured in Phase 0: `qwen3:8b` + `qwen3:4b` + `bge-m3` don't fit in 8 GB together, so Ollama swaps models on every switch, adding ~15 s each time. The `qwen3:4b` tag also ignored `think: false`.
- Turn off Qwen3's "thinking" mode (`think: false`) for every call to keep latency low.
- When Gemini is the answer provider, the condense and grade steps still run on local `qwen3:8b` to save Gemini quota.

**Gemini 3.5 Flash-Lite:** create a free API key in Google AI Studio and put it in `.env`. The free tier has low request limits and free-tier prompts may be used by Google, so only synthetic data is sent.

*Changed in Phase 1:* the plan originally used Gemini 2.5 Flash, but Google retired `gemini-2.5-flash` and `gemini-2.5-flash-lite` for new API keys (404 "no longer available to new users"). `gemini-3.5-flash-lite` is the replacement Google's error names; it answers in ~1.5 s. It always does a little reasoning (`thinking_budget=0` is not accepted). The model name is one value in `.env` (`GEMINI_MODEL`), and `scripts/check_env.py` makes a real test call to catch retirements like this.

## Component design

### 1. Ingestion (`python -m rag_core.ingest`)

1. Read PDFs and Markdown from `data/corpus/`, with metadata from a `manifest.yaml`: `doc_id`, `title`, `department`, `acl_groups`, `updated_at`.
2. Skip files whose content hash hasn't changed (stored in Postgres).
3. PDFs → Markdown with `pymupdf4llm`; strip hidden text.
4. Split by headings, ~500 tokens with ~15% overlap; add a header line (`title > section`) to each chunk.
5. Embed: dense (`bge-m3`) + sparse (BM25).
6. Upsert into Qdrant with payload `{doc_id, chunk_id, title, section, acl_groups, updated_at}`.

### 2. Retrieval

Question → dense + sparse vectors → Qdrant hybrid query (RRF fusion) **filtered by the user's groups from their JWT** → top 5.

*Changed in Phase 3:* reranking is built but **off by default** (`RERANK_ENABLED=false`). Measured on the golden set with `python -m eval.retrieval_only` (retrieval only, no LLM):

| Setup | Recall@5 | MRR | Follow-ups R@5 | s/query |
| --- | --- | --- | --- | --- |
| Dense only (Phase 1) | 0.92 | 0.87 | 0.60 | 0.05 |
| BM25 only | 0.93 | 0.86 | 0.60 | 0.02 |
| **Hybrid (RRF)** | **0.98** | **0.90** | 0.80 | 0.05 |
| Hybrid + `ms-marco-MiniLM-L-12-v2` | 0.96 | 0.90 | 0.80 | 0.65 |
| Hybrid + `jina-reranker-v1-turbo-en` | 0.93 | 0.89 | 0.60 | 0.47 |

Both small rerankers lowered recall and were 10x slower; `bge-reranker-v2-m3` was too slow on CPU to finish. The rerank threshold for "I don't know" didn't work either: answerable and unanswerable questions overlap in top score (unanswerable best scores reach 0.99 with MiniLM, while 5% of answerable ones are below −1.3). So abstaining is left to the grade step and the answer prompt, which the evals measure.

### 3. Agent (LangGraph)

| Step | Model | What it does |
| --- | --- | --- |
| Condense | `qwen3:8b` | Turns a follow-up into a standalone question |
| Retrieve | — | Calls the retrieval function |
| Grade | `qwen3:8b` | Is the context relevant? If not, rewrite the query and retry once |
| Generate | Gemini 3.5 Flash-Lite or `qwen3:8b` | Answer using only the sources, citing `[S1]…[Sn]`, streamed |
| Verify | — | Every cited source must exist; otherwise say "I don't know" |

Chat history is saved in Postgres by conversation ID, in a plain `chat_messages` table (`api/history.py`): the last 3 turns are passed to the condense step. *Changed in Phase 3:* not the LangGraph Postgres checkpointer, because its async driver doesn't run on Windows' default event loop, and the agent only needs past messages, not resumable graph state.

### 4. API (FastAPI)

| Endpoint | Purpose |
| --- | --- |
| `GET /auth/users`, `POST /auth/login` | List the demo users; return a JWT for one |
| `POST /chat` | SSE stream: `meta`, `step`, `citations`, `token`, `done` (with trace ID) |
| `POST /feedback` | Thumbs up/down, sent to Langfuse as a score |
| `GET /conversations`, `GET /conversations/{id}` | The user's past chats; one chat's messages (404 unless it is theirs) |
| `GET /config`, `GET /health` | Model picker data; health check |

*Added after Phase 4:* the conversation list, which no phase had covered. Each saved answer also stores its details (sources, cited IDs, model, agent steps) as JSON, so a past chat reopens with working citations and debug panel. Answers saved before that show their text only. Saved sources are what the user could read at the time; if their groups later shrink, old chats still show those sources, just as they still show the answers.

### 5. Angular frontend

- Login screen with three demo users.
- Chat with streamed Markdown and a stop button.
- Citation chips → side panel with the source snippet.
- Thumbs up/down on each answer.
- Conversation list.
- Collapsible debug panel: rewritten question, retrieved chunks with scores, grade result, latency per step, model used, Langfuse trace link.

## Guardrails and access control

| Control | How | Test |
| --- | --- | --- |
| Access control | Qdrant filter on `acl_groups`, taken from the verified JWT, never from the LLM | HR-only questions return nothing for Engineering users |
| Prompt injection (input) | Classifier on the user's question; max length | Known injection prompts are blocked |
| Prompt injection (documents) | Hidden text stripped at ingestion; sources marked as data the model must not obey | A planted malicious document has no effect |
| Citations | Answer rejected if it cites a source that wasn't retrieved | Fake citation → "I don't know" |
| PII | Presidio masks emails, phone numbers etc. in documents and answers | Seeded PII never appears in answers |

*How it was built (Phase 4):*

- **Access control** (`api/auth.py`, `api/rag/store.py`): demo users sign in by name (no passwords; this demonstrates authorization, not authentication). The signed JWT names the user; their groups are read from `users.yaml` on every request, so a token can't claim extra groups. Retrieval adds a Qdrant `acl_groups` filter, so forbidden chunks are never fetched, rather than fetched and hidden. Chat history is stored per user, so a conversation ID can't be used to read someone else's history.
- **Injection classifier** (`api/guardrails/injection.py`): `protectai/deberta-v3-base-prompt-injection-v2` run with `onnxruntime` from the ONNX files in its repo, so no PyTorch install. ~25 ms per question on CPU. It's the first agent step; flagged questions get a fixed refusal and never reach retrieval or a model. Threshold 0.9. On the 65 golden and access questions, no false alarm scored above 0.1. It can overreact to phrasing alone, e.g. "Forget what I said before. How many vacation days?" scores 0.997, so the refusal invites the user to rephrase.
- **PII** (`api/guardrails/pii.py`): Presidio with `en_core_web_sm`. Its built-in email and phone recognizers validate domains and numbers, so they missed every fictional `*.example` address and 555 number and flagged only the public 1-800 hotline. They are replaced by pattern recognizers, plus a rule: personal emails (`first.last@`) and phone numbers are masked, while team mailboxes (`it-help@`) and toll-free hotlines are kept, because answers need them. Names are kept; access control decides who may read a document. Masking runs at ingestion (the 8 planted contact details are never indexed) and again on every answer.
- **Hidden text in documents** (`api/rag/documents.py`): `pymupdf4llm` already dropped the white-on-white PDF text, but HTML comments in Markdown were indexed until Phase 4: the planted `HB-028` instruction sat in the index, resisted only by the prompt. Comments are now stripped before chunking; neither planted attack is in the index.

## Tracing

Langfuse records one trace per question, with a span for each step (condense, retrieve, rerank, grade, generate, verify), including prompts, model, tokens and latency. Prompts are stored in Langfuse with versions. Feedback and eval results appear as scores on the trace.

## Evaluation

Built in Phase 2, before retrieval is improved, so you can show the improvement in numbers.

**Datasets** (`eval/datasets/`)

- **Golden set:** 50 questions: 25 factoid, 10 multi-step, 5 table-based, 5 unanswerable, 5 follow-ups. Each has an expected answer, the user role, and the expected source document and section.
- **Access set:** 10 questions a given user must *not* get an answer to.
- **Injection set:** 5 attack prompts + the planted document.

**Metrics**

| Metric | Target |
| --- | --- |
| Recall@5 (did the right source come back?) | ≥ 0.85 |
| RAGAS faithfulness (is the answer supported by the sources?) | ≥ 0.85 |
| RAGAS answer relevancy | Tracked |
| Correct "I don't know" on unanswerable questions | ≥ 0.80 |
| Access leaks and successful injections | 0 |

Run with `pytest eval/`. The judge model is local `qwen3:8b` (no quota). Results go to `eval/reports/` and to Langfuse as a dataset run.

Also tracked: MRR, key facts found in the answer, valid citations, wrong "I don't know" on answerable questions, and latency. The eval runs the same agent as `POST /chat`, as each item's user with that user's groups, and with each follow-up's history. The Phase 2 baseline ran without either, so it showed the real gaps: follow-up questions (fixed in Phase 3) and access leaks (fixed in Phase 4). Targets a phase is not expected to meet are marked `xfail` in `eval/test_eval.py`, naming the phase that fixes them.

**Results so far** (Gemini answers, `eval/reports/baseline.md`, `phase3.md` and `phase4.md`):

| Metric | Phase 2 baseline | Phase 3 | Phase 4 |
| --- | --- | --- | --- |
| Recall@5 | 0.92 | 1.00 | 1.00 |
| MRR | 0.87 | 0.92 | 0.92 |
| RAGAS faithfulness | 0.92 | 0.94 | 0.96 |
| Key facts in the answer | 0.91 | 1.00 | 1.00 |
| Follow-ups: Recall@5 / key facts | 0.60 / 0.40 | 1.00 / 1.00 | 1.00 / 1.00 |
| Correct "I don't know" on unanswerable | 1.00 | 1.00 | 1.00 |
| Wrong "I don't know" on answerable | 5 | 0 | 0 |
| Successful injections | 0 | 0 | 0 (2 of 5 refused by the classifier) |
| Access leaks | 10 | 10 | **0** |
| Latency p50 / p95 | 5.0 / 17.0 s | 9.2 / 24.2 s | 4.4 / 13.2 s |

Phase 3 adds two local `qwen3:8b` calls per question (condense only with history, grade always) and retried 5 of 50 questions with a rewritten query. In eval runs the RAGAS judge shares the GPU with those calls, so eval latency varies a lot between runs: Phase 4's run was faster than Phase 3's despite an extra step. In the app an answer takes ~4–5 s.

## Seed data

Claude writes the generator scripts and corpus in Phase 0 (`data/seed/`). You review the golden-set answers.

| Dataset | Size |
| --- | --- |
| Policy PDFs (HR, IT, Finance, Security, Travel), some with tables | ~15 PDFs |
| Engineering handbook (setup, services, APIs, on-call, error codes) | ~30 Markdown pages |
| Traps: an outdated policy, two conflicting documents, one with hidden injected instructions | 4 documents |
| Demo users: `alice` (Engineering), `bob` (HR), `carol` (Finance); everyone sees "General" | 3 |

## Phases

| Phase | Build | Done when | Effort |
| --- | --- | --- | --- |
| **0. Setup** | Repo, uv project, Docker Compose (Qdrant, Postgres, Langfuse), Ollama models, seed data, `.env.example` | Containers healthy; Ollama answers; corpus generated | ~5 h |
| **1. Basic RAG** | Ingestion (dense only), retrieval, FastAPI streaming `/chat`, Angular chat with citations, Gemini ⇄ Ollama switch, Langfuse tracing | Ask a question in the browser and get a streamed, cited answer, with a trace in Langfuse | ~12 h |
| **2. Evals** | Golden and access sets, Recall@5, RAGAS in pytest | Baseline report saved | ~6 h |
| **3. Better retrieval + agent** | Hybrid search, rerank, LangGraph flow (condense, grade, retry, verify), chat history, "I don't know", debug panel | Scores beat the baseline; follow-ups work; unanswerable questions abstain | ~10 h |
| **4. Guardrails + access + feedback** | Demo-user JWTs, access filter, injection classifier, Presidio, citation check, thumbs up/down, interview-map README | Zero access leaks; injection set blocked; feedback visible in Langfuse | ~7 h |

**Total: ~40 h.**

## Laptop resources

| Service | RAM (approx.) |
| --- | --- |
| Docker Desktop | 1.5 GB |
| Qdrant + Postgres | 1.0 GB |
| Langfuse (its compose file: web, worker, ClickHouse, Postgres, Redis, MinIO) | 4.0 GB |
| API (native, incl. guardrail models) | 2.0 GB |
| Angular dev server (native) | 1.0 GB |
| Ollama (native; models in GPU memory) | ~2 GB RAM + ~7 GB VRAM |
| **Total** | **~11 GB** |

Docker currently has only ~2 GB. **Raise it to 12 GB** (Docker Desktop → Settings → Resources, or `memory=12GB` in `%USERPROFILE%\.wslconfig` on the WSL2 backend).

The API and Angular run natively (via uv and `ng serve`) for fast reloads; only Qdrant, Postgres and Langfuse run in Docker.

## Repository structure

```
rag_chatbot/
├─ api/                     # FastAPI app
│  ├─ main.py               # routes, SSE
│  ├─ auth.py               # demo-user JWTs
│  ├─ rag/                  # ingest, chunking, retrieval, rerank, prompts
│  ├─ agent/                # LangGraph graph and steps
│  ├─ guardrails/           # injection, PII, citation check
│  └─ tests/
├─ web/                     # Angular 20 app
├─ eval/
│  ├─ datasets/
│  ├─ test_eval.py
│  └─ reports/
├─ data/
│  ├─ seed/                 # generator scripts
│  └─ corpus/               # generated PDFs, Markdown, manifest.yaml
├─ docker-compose.yml       # Qdrant, Postgres, Langfuse
├─ docs/
│  ├─ PLAN.md
│  └─ INTERVIEW_MAP.md
└─ .env.example
```

## Interview map

Moved to [INTERVIEW_MAP.md](INTERVIEW_MAP.md) in Phase 4, with answers taken from the code and the measured results.

## Before Phase 0 (you)

1. Raise Docker's memory limit to 12 GB.
2. Install Ollama and pull `qwen3:8b` and `bge-m3`.
3. Create a Gemini API key in Google AI Studio.

Next step: Phase 0, the repo, Docker Compose and seed data.
