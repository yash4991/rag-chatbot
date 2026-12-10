"""Atlas API.

    uv run uvicorn api.main:app --reload --reload-dir api --host 127.0.0.1 --port 8000

POST /chat runs the agent (api/agent/graph.py) and streams Server-Sent Events:
    meta       {trace_id, trace_url, provider, conversation_id}
    step       {step, ms, ...}            one per agent step, for the debug panel
    citations  {sources: [...]}           the chunks given to the model, labelled S1..Sn
    token      {text}                     answer text, streamed
    done       {answer, cited, model, standalone, rejected, latency_ms, first_token_ms}
    error      {message}

`done.answer` is the final answer: it differs from the streamed tokens when the citation
check rejects the answer, or when the agent abstained without calling the model.
"""

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel, Field

from api import history
from api.agent.graph import agent
from api.config import Provider, get_settings
from api.llm import resolve_provider
from api.rag import rerank, sparse
from api.tracing import get_langfuse

log = logging.getLogger("atlas")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load the CPU models now, not on the first question.
    if get_settings().rerank_enabled:
        await run_in_threadpool(rerank.warm_up)
    await run_in_threadpool(sparse.embed_query, "warm up")
    yield


app = FastAPI(title="Atlas API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    provider: Provider | None = None  # None = ANSWER_PROVIDER from .env
    conversation_id: UUID | None = None  # None = start a new conversation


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


async def load_history(conversation_id: str) -> list[dict]:
    try:
        return await run_in_threadpool(history.load, conversation_id)
    except Exception:
        log.exception("could not load chat history")
        return []


async def chat_events(req: ChatRequest) -> AsyncIterator[str]:
    langfuse = get_langfuse()
    provider = resolve_provider(req.provider)
    conversation_id = str(req.conversation_id or history.new_conversation_id())
    started = time.perf_counter()

    with (
        langfuse.start_as_current_observation(
            name="chat", as_type="chain", input={"question": req.question}
        ) as root,
        # session_id groups a conversation's traces in Langfuse's Sessions view
        propagate_attributes(
            trace_name="chat", session_id=conversation_id, tags=[f"provider:{provider}"]
        ),
    ):
        trace_id = langfuse.get_current_trace_id()
        yield sse(
            "meta",
            {
                "trace_id": trace_id,
                "trace_url": trace_url(trace_id),
                "provider": provider,
                "conversation_id": conversation_id,
            },
        )
        try:
            inputs = {
                "question": req.question,
                "history": await load_history(conversation_id),
                "provider": provider,
                "groups": None,  # Phase 4: the user's groups from their JWT
            }
            final: dict = {}
            first_token_ms = None
            async for mode, payload in agent.astream(
                inputs,
                config={"callbacks": [CallbackHandler()], "run_name": "agent"},
                stream_mode=["messages", "updates"],
            ):
                if mode == "messages":
                    chunk, meta = payload
                    # Only the answer is streamed; condense/grade/rewrite are internal.
                    if meta.get("langgraph_node") == "generate" and chunk.text:
                        if first_token_ms is None:
                            first_token_ms = round((time.perf_counter() - started) * 1000)
                        yield sse("token", {"text": chunk.text})
                    continue
                for node, update in payload.items():  # mode == "updates"
                    if not update:
                        continue
                    final.update(update)
                    for step in update.get("steps", []):
                        yield sse("step", step)
                    if node == "retrieve":
                        yield sse(
                            "citations", {"sources": [s.to_dict() for s in update["sources"]]}
                        )

            answer = final.get("answer", "")
            root.update(
                output={
                    "answer": answer,
                    "cited": final.get("cited", []),
                    "standalone": final.get("standalone"),
                    "rejected": final.get("rejected"),
                }
            )
            yield sse(
                "done",
                {
                    "answer": answer,
                    "cited": final.get("cited", []),
                    "model": final.get("model"),
                    "standalone": final.get("standalone"),
                    "rejected": final.get("rejected"),
                    "latency_ms": round((time.perf_counter() - started) * 1000),
                    "first_token_ms": first_token_ms,
                },
            )
            try:
                await run_in_threadpool(
                    history.append, conversation_id, req.question, answer, trace_id
                )
            except Exception:
                log.exception("could not save chat history")
        except Exception as exc:  # report to the UI and the trace instead of dropping the stream
            log.exception("chat failed")
            root.update(level="ERROR", status_message=str(exc))
            yield sse("error", {"message": "Something went wrong while answering. Please retry."})
