"""LLM-as-judge metrics from RAGAS, run on the local qwen3:8b (no API quota).

Ollama serves an OpenAI-compatible API at /v1, which RAGAS's modern metrics use directly.
"""

from openai import AsyncOpenAI
from ragas.embeddings import OpenAIEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, Faithfulness

from api.config import get_settings


class Judge:
    """Create one per event loop: the async HTTP client is bound to the loop it first runs in."""

    def __init__(self) -> None:
        s = get_settings()
        client = AsyncOpenAI(base_url=f"{s.ollama_base_url}/v1", api_key="ollama")
        # reasoning_effort="none" turns Qwen3 thinking off: judging is ~3x faster.
        llm = llm_factory(
            s.ollama_chat_model, provider="openai", client=client, reasoning_effort="none"
        )
        embeddings = OpenAIEmbeddings(client=client, model=s.ollama_embed_model)
        self.model = s.ollama_chat_model
        self._faithfulness = Faithfulness(llm=llm)
        self._relevancy = AnswerRelevancy(llm=llm, embeddings=embeddings)

    async def faithfulness(self, question: str, answer: str, contexts: list[str]) -> float:
        """Share of the answer's claims that the retrieved contexts support (0 to 1)."""
        result = await self._faithfulness.ascore(
            user_input=question, response=answer, retrieved_contexts=contexts
        )
        return float(result.value)

    async def answer_relevancy(self, question: str, answer: str) -> float:
        """How well the answer addresses the question (0 to 1, embedding similarity)."""
        result = await self._relevancy.ascore(user_input=question, response=answer)
        return float(result.value)
