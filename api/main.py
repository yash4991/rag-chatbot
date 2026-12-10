"""Atlas API.

    uv run uvicorn api.main:app --reload --port 8000

POST /chat streams Server-Sent Events:
    meta       {trace_id, trace_url, provider}
    citations  {sources: [...]}        the retrieved chunks, labelled S1..Sn
    token      {text}                  answer text, streamed
    done       {cited, model, latency_ms, first_token_ms}
    error      {message}
"""

import json
import logging
import time
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel, Field

from api.config import Provider, get_settings
from api.llm import answer_model, resolve_provider
from api.rag.prompts import build_messages, extract_citations
from api.rag.retrieval import retrieve
from api.tracing import get_langfuse

log = logging.getLogger("atlas")

app = FastAPI(title="Atlas API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    provider: Provider | None = None  # None = ANSWER_PROVIDER from .env


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/config")
def config() -> dict:
    """What the UI needs to show the model picker."""
    s = get_settings()
    return {
        "providers": {
            "gemini": {"available": s.gemini_available, "model": s.gemini_model},
            "ollama": {"available": True, "model": s.ollama_chat_model},
        },
        "default_provider": resolve_provider(None),
    }


@app.post("/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        chat_events(req),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def trace_url(trace_id: str | None) -> str | None:
    """Link to the trace in Langfuse, or None if Langfuse is down: tracing must never stop chat.

    The SDK looks up the project ID over HTTP the first time, so this can fail.
    """
    try:
        return get_langfuse().get_trace_url(trace_id=trace_id)
    except Exception:  # noqa: BLE001 - any tracing failure only loses the link
        log.warning("Langfuse unreachable; answering without a trace link")
        return None


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def chat_events(req: ChatRequest) -> AsyncIterator[str]:
    langfuse = get_langfuse()
    provider = resolve_provider(req.provider)
    started = time.perf_counter()

    with (
        langfuse.start_as_current_observation(
            name="chat", as_type="chain", input={"question": req.question}
        ) as root,
        propagate_attributes(trace_name="chat", tags=[f"provider:{provider}"]),
    ):
        trace_id = langfuse.get_current_trace_id()
        yield sse(
            "meta",
            {"trace_id": trace_id, "trace_url": trace_url(trace_id), "provider": provider},
        )
        try:
            # 1. Retrieve
            with langfuse.start_as_current_observation(
                name="retrieve", as_type="retriever", input={"question": req.question}
            ) as span:
                sources = await run_in_threadpool(retrieve, req.question)
                span.update(
                    output=[{"id": s.id, "chunk_id": s.chunk_id, "score": s.score} for s in sources]
                )
            yield sse("citations", {"sources": [s.to_dict() for s in sources]})

            # 2. Generate (the callback handler records the LLM call as a Langfuse generation)
            answer, model_name, first_token_ms = "", None, None
            stream = answer_model(provider).astream(
                build_messages(req.question, sources),
                config={"callbacks": [CallbackHandler()], "run_name": "generate"},
            )
            async for chunk in stream:
                model_name = model_name or chunk.response_metadata.get("model_name")
                if chunk.text:
                    if first_token_ms is None:
                        first_token_ms = round((time.perf_counter() - started) * 1000)
                    answer += chunk.text
                    yield sse("token", {"text": chunk.text})

            cited = extract_citations(answer)
            root.update(output={"answer": answer, "cited": cited})
            yield sse(
                "done",
                {
                    "cited": cited,
                    "model": model_name,
                    "latency_ms": round((time.perf_counter() - started) * 1000),
                    "first_token_ms": first_token_ms,
                },
            )
        except Exception as exc:  # report to the UI and the trace instead of dropping the stream
            log.exception("chat failed")
            root.update(level="ERROR", status_message=str(exc))
            yield sse("error", {"message": "Something went wrong while answering. Please retry."})
