# Atlas

A local RAG chatbot for a fictional company, built to learn and demonstrate how production RAG systems work: hybrid retrieval, an agent flow, guardrails, access control, tracing and evals.

See [docs/PLAN.md](docs/PLAN.md) for the full plan, and [docs/INTERVIEW_MAP.md](docs/INTERVIEW_MAP.md) for common RAG interview questions with the code and numbers that answer them.

## Stack

FastAPI · LangGraph · Qdrant · Postgres · Langfuse (self-hosted) · Ollama (`qwen3:8b`, `bge-m3`) · Gemini 3.5 Flash-Lite · Angular 20

## Quick start (Windows)

Prerequisites: Docker Desktop (12 GB+ memory), [uv](https://docs.astral.sh/uv/), Node.js 22+, [Ollama](https://ollama.com).

```powershell
uv sync
```

```powershell
uv run python scripts/setup_env.py
```

Add your Gemini API key to `.env` (`GEMINI_API_KEY=`), then:

```powershell
docker compose up -d
```

```powershell
ollama pull qwen3:8b; ollama pull bge-m3
```

```powershell
uv run python data/seed/build_corpus.py
```

```powershell
uv run python scripts/check_env.py
```

## Run Atlas

Index the documents (about 1–2 minutes; re-runs skip unchanged files):

```powershell
uv run python -m api.rag.ingest
```

Start the API. The first start downloads the prompt-injection classifier (~740 MB, once):

```powershell
uv run uvicorn api.main:app --reload --reload-dir api --host 127.0.0.1 --port 8000
```

In a second terminal, start the web app and open http://localhost:4200:

```powershell
npm --prefix web install; npm --prefix web start
```

Without a Gemini key, Atlas answers with local `qwen3:8b`. The first answer after starting is slow (~20 s) while the model loads into GPU memory.

Sign in as one of three demo users: Alice (Engineering), Bob (HR) or Carol (Finance). Each can read different documents, so the same question can get different answers: ask "What is the salary band for a Staff Engineer?" as Alice, then as Bob. Rate answers with 👍/👎; ratings show as `user_feedback` scores on the trace in Langfuse.

Follow-up questions ("And for Tier 2 cities?") use the conversation so far; **New chat** starts over. Past chats are listed in the sidebar; reopening one restores its sources and debug details, and you can carry on asking. Under each answer, **How Atlas answered** shows each agent step: the standalone question, the search results with scores, the relevance grade, any retry, and the citation check, each with its latency.

Guardrails: questions that look like prompt injections are refused before any search; personal emails and phone numbers are masked when documents are indexed and again in answers.

## Run the evals

Three datasets in `eval/datasets/`: a golden set (50 questions with expected answers and sources), an access set (10 questions a user must not get answered) and an injection set (5 attacks). Answers are scored with Recall@5, MRR, key facts and RAGAS (faithfulness, answer relevancy), judged by local `qwen3:8b`. Each run is also saved in Langfuse as a dataset run, with scores on every trace.

Full run (about 15–20 minutes), report in `eval/reports/latest.md`:

```powershell
uv run python -m eval.run
```

Quick check without the judge:

```powershell
uv run python -m eval.run --sets golden --limit 10 --no-judge
```

The same run as pass/fail tests against the targets in the plan:

```powershell
uv run pytest eval/ -v
```

`eval/reports/baseline.md` is the Phase 1 baseline that later phases are compared with.

Compare retrieval setups (dense, BM25, hybrid, rerankers) without any LLM calls, in about 2 minutes:

```powershell
uv run python -m eval.retrieval_only
```

## Local URLs

| Service | URL |
| --- | --- |
| Atlas web app | http://localhost:4200 |
| Atlas API docs | http://127.0.0.1:8000/docs |
| Langfuse | http://localhost:3000 (login: `admin@atlas.local`, password in `.env`) |
| Qdrant dashboard | http://localhost:6333/dashboard |
| Postgres | `localhost:5432` (databases `atlas` and `langfuse`) |

## Layout

```
api/        FastAPI app (rag/, agent/, guardrails/, tests/)
web/        Angular chat app
eval/       datasets, eval suite, reports
data/seed/  corpus sources and generator
scripts/    setup and environment checks
docs/       plan and interview map
```
