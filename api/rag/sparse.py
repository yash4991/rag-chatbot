"""Sparse BM25 vectors from FastEmbed (in-process on CPU).

Dense embeddings match meaning ("lost laptop" ~ "stolen device"); BM25 matches exact words,
which dense search often misses: error codes (QF-PAY-2009), commands (qf rollback), names.
FastEmbed computes term frequencies; Qdrant applies IDF at query time (Modifier.IDF), so
corpus statistics stay correct as documents are added or removed.
"""

from functools import lru_cache

from fastembed import SparseTextEmbedding
from qdrant_client import models

BM25_MODEL = "Qdrant/bm25"


@lru_cache
def _model() -> SparseTextEmbedding:
    return SparseTextEmbedding(BM25_MODEL)


def _to_qdrant(embedding) -> models.SparseVector:
    return models.SparseVector(indices=embedding.indices.tolist(), values=embedding.values.tolist())


def embed_documents(texts: list[str]) -> list[models.SparseVector]:
    return [_to_qdrant(e) for e in _model().embed(texts)]


def embed_query(text: str) -> models.SparseVector:
    # query_embed gives every query term weight 1: BM25 scoring happens on the document side.
    return _to_qdrant(next(iter(_model().query_embed(text))))
