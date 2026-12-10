"""Cross-encoder reranking (FastEmbed, in-process on CPU).

Retrieval embeds question and chunk separately, then compares vectors: fast, but coarse.
A cross-encoder reads the question and one chunk together and scores how well the chunk
answers it: much more accurate, too slow for the whole corpus, fine for 20 candidates.
"""

from functools import lru_cache

from fastembed.rerank.cross_encoder import TextCrossEncoder

from api.config import get_settings


@lru_cache
def _model() -> TextCrossEncoder:
    return TextCrossEncoder(get_settings().rerank_model)


def score(question: str, passages: list[str]) -> list[float]:
    """One relevance score per passage (a logit: higher is more relevant, not a probability)."""
    if not passages:
        return []
    return [float(s) for s in _model().rerank(question, passages)]


def warm_up() -> None:
    """Load the model now (first load reads it from disk, about a second)."""
    score("warm up", ["warm up"])
