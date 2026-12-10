"""Atlas API.

    uv run uvicorn api.main:app --reload --reload-dir api --host 127.0.0.1 --port 8000

POST /auth/login {username} returns a JWT for a demo user; /chat and /feedback need it as
`Authorization: Bearer <token>`. Retrieval is filtered by the signed-in user's groups.

POST /chat runs the agent (api/agent/graph.py) and streams Server-Sent Events:
    meta       {trace_id, trace_url, provider, conversation_id}
    step       {step, ms, ...}            one per agent step, for the debug panel
    citations  {sources: [...]}           the chunks given to the model, labelled S1..Sn
    token      {text}                     answer text, streamed
    done       {answer, cited, model, standalone, rejected, blocked, latency_ms, first_token_ms}
    error      {message}

`done.answer` is the final answer: it differs from the streamed tokens when the citation
check rejects the answer, when personal data is masked, when the agent abstained without
calling the model, or when the input check refused the question.

POST /feedback {trace_id, value: 1 | 0, comment?} records thumbs up/down as a Langfuse score.

GET /conversations lists the signed-in user's past chats; GET /conversations/{id} loads one
(404 unless it is theirs).
"""

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel, Field

from api import history
from api.agent.graph import agent
from api.auth import User, current_user, demo_users, issue_token
from api.config import Provider, get_settings
from api.guardrails import injection, pii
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
    await run_in_threadpool(injection.warm_up)
    await run_in_threadpool(pii.warm_up)
    yield


app = FastAPI(title="Atlas API", version="0.3.0", lifespan=lifespan)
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


class LoginRequest(BaseModel):
    username: str


class FeedbackRequest(BaseModel):
    trace_id: str
    value: int = Field(ge=0, le=1)  # 1 = thumbs up, 0 = thumbs down
    comment: str | None = Field(default=None, max_length=1000)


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


@app.get("/auth/users")
def users() -> list[User]:
    """The demo users, for the sign-in screen."""
    return list(demo_users().values())


@app.post("/auth/login")
def login(req: LoginRequest) -> dict:
    user = demo_users().get(req.username)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user")
    return {"access_token": issue_token(user), "token_type": "bearer", "user": user}


@app.post("/chat")
async def chat(req: ChatRequest, user: User = Depends(current_user)) -> StreamingResponse:  # noqa: B008
    return StreamingResponse(
        chat_events(req, user),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/feedback", status_code=status.HTTP_204_NO_CONTENT)
async def feedback(req: FeedbackRequest, user: User = Depends(current_user)) -> None:  # noqa: B008
    if not await run_in_threadpool(history.owns_trace, req.trace_id, user.username):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No answer of yours has this trace ID")
    langfuse = get_langfuse()
    langfuse.create_score(
        name="user_feedback",
        value=req.value,
        data_type="BOOLEAN",
        trace_id=req.trace_id,
        # One score per answer: voting again replaces the earlier vote.
        score_id=f"feedback-{req.trace_id}",
        comment=req.comment,
    )
    langfuse.flush()


@app.get("/conversations")
async def list_conversations(user: User = Depends(current_user)) -> list[dict]:  # noqa: B008
    return await run_in_threadpool(history.conversations, user.username)


@app.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: UUID, user: User = Depends(current_user)) -> dict:  # noqa: B008
    msgs = await run_in_threadpool(history.messages, str(conversation_id), user.username)
    if msgs is None:  # also when it exists but belongs to someone else: don't reveal which
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return {"id": str(conversation_id), "messages": msgs}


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


async def load_history(conversation_id: str, username: str) -> list[dict]:
    try:
        return await run_in_threadpool(history.load, conversation_id, username)
    except Exception:
        log.exception("could not load chat history")
        return []


async def own_conversation(conversation_id: UUID | None, username: str) -> str:
    """The conversation to continue: the requested one if it is the user's, else a new one."""
    if conversation_id is None:
        return history.new_conversation_id()
    try:
        owner = await run_in_threadpool(history.owner, str(conversation_id))
    except Exception:
        log.exception("could not check the conversation owner")
        return history.new_conversation_id()
    return str(conversation_id) if owner in (None, username) else history.new_conversation_id()


async def chat_events(req: ChatRequest, user: User) -> AsyncIterator[str]:
    langfuse = get_langfuse()
    provider = resolve_provider(req.provider)
    conversation_id = await own_conversation(req.conversation_id, user.username)
    started = time.perf_counter()

    with (
        langfuse.start_as_current_observation(
            name="chat", as_type="chain", input={"question": req.question}
        ) as root,
        # session_id groups a conversation's traces in Langfuse's Sessions view
        propagate_attributes(
            trace_name="chat",
            session_id=conversation_id,
            user_id=user.username,
            tags=[f"provider:{provider}", *(f"group:{g}" for g in user.groups)],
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
                "history": await load_history(conversation_id, user.username),
                "provider": provider,
                "groups": user.groups,  # from the verified token, never from the request
            }
            final: dict = {}
            steps: list[dict] = []  # every node's steps (inal keeps only the last node's)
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
                        steps.append(step)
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
                    "blocked": final.get("blocked", False),
                }
            )
            done = {
                "answer": answer,
                "cited": final.get("cited", []),
                "model": final.get("model"),
                "standalone": final.get("standalone"),
                "rejected": final.get("rejected"),
                "blocked": final.get("blocked", False),
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "first_token_ms": first_token_ms,
            }
            yield sse("done", done)
            # Saved with the answer so the conversation list can redraw it later.
            details = {
                **done,
                "sources": [s.to_dict() for s in final.get("sources", [])],
                "steps": steps,
            }
            del details["answer"]
            try:
                await run_in_threadpool(
                    history.append,
                    conversation_id,
                    user.username,
                    req.question,
                    answer,
                    trace_id,
                    details,
                )
            except Exception:
                log.exception("could not save chat history")
        except Exception as exc:  # report to the UI and the trace instead of dropping the stream
            log.exception("chat failed")
            root.update(level="ERROR", status_message=str(exc))
            yield sse("error", {"message": "Something went wrong while answering. Please retry."})
