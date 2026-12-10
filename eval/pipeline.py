"""The system under test: the agent POST /chat runs (api/agent/graph.py), not streamed.

Follow-up questions get their history from the dataset, as the API gets it from Postgres.
Retrieval is filtered by the dataset user's groups, as the API filters by the signed-in user's.
"""

import asyncio
import time
from dataclasses import asdict, dataclass, field

from langfuse.langchain import CallbackHandler

from api.agent.graph import agent
from api.config import Provider
from api.rag.prompts import format_sources


class RateLimiter:
    """Spaces out agent runs to stay under a requests-per-minute quota (Gemini free tier).

    Each run makes at most one Gemini call (generate); the other steps use the local model.
    """

    def __init__(self, per_minute: float):
        self.interval = 60 / per_minute
        self._lock = asyncio.Lock()
        self._next = 0.0

    async def wait(self) -> None:
        async with self._lock:
            delay = self._next - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._next = time.monotonic() + self.interval


@dataclass
class RagResult:
    answer: str = ""
    sources: list[dict] = field(default_factory=list)  # id, doc_id, section, score, text, context
    cited: list[str] = field(default_factory=list)
    model: str | None = None
    standalone: str | None = None  # the question after condensing follow-ups
    query: str | None = None  # the final search query (differs after a rewrite)
    attempts: int = 0  # retrieval attempts (2 = graded weak and retried)
    rejected: str | None = None  # why the citation check replaced the answer
    blocked: bool = False  # refused by the prompt-injection check
    steps: list[dict] = field(default_factory=list)
    latency_ms: int = 0
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


async def run_rag(
    question: str,
    provider: Provider,
    limiter: RateLimiter | None = None,
    history: list[dict] | None = None,
    groups: list[str] | None = None,
) -> RagResult:
    started = time.perf_counter()
    result = RagResult()
    try:
        if limiter and provider == "gemini":
            await limiter.wait()
        state = await agent.ainvoke(
            {
                "question": question,
                "history": history or [],
                "provider": provider,
                "groups": groups,
            },
            config={"callbacks": [CallbackHandler()], "run_name": "agent"},
        )
        result.sources = [
            {
                "id": s.id,
                "doc_id": s.doc_id,
                "section": s.section,
                "score": s.score,
                "text": s.text,
                # exactly what the answer model sees, incl. title and update date: the judge
                # needs the date to accept claims like "the 2026 standard replaces the 2024 one"
                "context": format_sources([s]),
            }
            for s in state.get("sources", [])
        ]
        result.answer = state.get("answer", "")
        result.cited = state.get("cited", [])
        result.model = state.get("model")
        result.standalone = state.get("standalone")
        result.query = state.get("query")
        result.attempts = state.get("attempts", 0)
        result.rejected = state.get("rejected")
        result.blocked = state.get("blocked", False)
        result.steps = state.get("steps", [])
    except Exception as exc:  # noqa: BLE001 - one failed item must not stop the run
        result.error = f"{type(exc).__name__}: {exc}"
    result.latency_ms = round((time.perf_counter() - started) * 1000)
    return result
