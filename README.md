# Atlas

A local RAG chatbot for a fictional company, built to learn and demonstrate how production RAG systems work: hybrid retrieval, an agent flow, guardrails, access control, tracing and evals.

See [docs/PLAN.md](docs/PLAN.md) for the full plan.

## Stack

FastAPI · LangGraph · Qdrant · Postgres · Langfuse (self-hosted) · Ollama (`qwen3:8b`, `bge-m3`) · Gemini 2.5 Flash · Angular 20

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

## Local URLs

| Service | URL |
| --- | --- |
| Langfuse | http://localhost:3000 (login: `admin@atlas.local`, password in `.env`) |
| Qdrant dashboard | http://localhost:6333/dashboard |
| Postgres | `localhost:5432` (databases `atlas` and `langfuse`) |

## Layout

```
api/        FastAPI app (rag/, agent/, guardrails/, tests/)
web/        Angular app (Phase 1)
eval/       datasets, eval suite, reports
data/seed/  corpus sources and generator
scripts/    setup and environment checks
docs/       plan and interview map
```
