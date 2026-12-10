"""The system under test: the same steps POST /chat runs (retrieve, then generate), not streamed.

Like the API today, this passes only the question: no chat history (Phase 3) and no user
groups to retrieval (Phase 4). The evals measure what the app actually does.
"""

import asyncio
import time
from dataclasses import asdict, dataclass, field

from langfuse.langchain import CallbackHandler

from api.config import Provider
from api.llm import answer_model
from api.rag.prompts import build_messages, extract_citations, format_sources
from api.rag.retrieval import retrieve
from api.tracing import get_langfuse


class RateLimiter:
    """Spaces out calls to stay under a requests-per-minute quota (Gemini free tier)."""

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
    latency_ms: int = 0
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


async def run_rag(
    question: str, provider: Provider, limiter: RateLimiter | None = None
) -> RagResult:
    langfuse = get_langfuse()
    started = time.perf_counter()
    result = RagResult()
    try:
        with langfuse.start_as_current_observation(
            name="retrieve", as_type="retriever", input={"question": question}
        ) as span:
            sources = await asyncio.to_thread(retrieve, question)
            span.update(
                output=[{"id": s.id, "chunk_id": s.chunk_id, "score": s.score} for s in sources]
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
            for s in sources
        ]

        if limiter and provider == "gemini":
            await limiter.wait()
        message = await answer_model(provider).ainvoke(
            build_messages(question, sources),
            config={"callbacks": [CallbackHandler()], "run_name": "generate"},
        )
        result.answer = message.text
        result.model = message.response_metadata.get("model_name")
        result.cited = extract_citations(result.answer)
    except Exception as exc:  # noqa: BLE001 - one failed item must not stop the run
        result.error = f"{type(exc).__name__}: {exc}"
    result.latency_ms = round((time.perf_counter() - started) * 1000)
    return result
