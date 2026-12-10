"""Find the chunks most relevant to a question.

hybrid search: dense (bge-m3) + sparse (BM25), fused with RRF in Qdrant -> top 5.

Optional (RERANK_ENABLED=true): fetch 20 candidates and rerank them with a cross-encoder.
Off by default: on this corpus it lowered Recall@5 and was 10x slower (eval/retrieval_only.py).
"""

from dataclasses import asdict, dataclass

from api.config import get_settings
from api.rag import rerank, sparse, store
from api.rag.embeddings import embed_query


@dataclass(frozen=True)
class Source:
    """A retrieved chunk, labelled S1..Sn in the order shown to the LLM."""

    id: str  # "S1"
    chunk_id: str
    doc_id: str
    title: str
    section: str
    text: str
    score: float  # rerank score if reranked, else the search score
    search_rank: int  # 1-based position before reranking
    source_type: str
    path: str
    updated_at: str
    acl_groups: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def retrieve(
    question: str,
    top_k: int | None = None,
    groups: list[str] | None = None,
    mode: store.SearchMode = "hybrid",
    use_rerank: bool | None = None,  # None = RERANK_ENABLED setting
    candidates: int | None = None,
) -> list[Source]:
    s = get_settings()
    top_k = top_k or s.retrieval_top_k
    use_rerank = s.rerank_enabled if use_rerank is None else use_rerank
    limit = (candidates or s.retrieval_candidates) if use_rerank else top_k
    dense = embed_query(question) if mode != "sparse" else None
    bm25 = sparse.embed_query(question) if mode != "dense" else None
    points = store.search(dense, bm25, limit=limit, mode=mode, groups=groups)

    ranked = [(p, p.score, rank) for rank, p in enumerate(points, start=1)]
    if use_rerank and points:
        scores = rerank.score(question, [_rerank_text(p.payload) for p in points])
        ranked = sorted(
            ((p, score, rank) for (p, _, rank), score in zip(ranked, scores, strict=True)),
            key=lambda item: item[1],
            reverse=True,
        )
    return [
        Source(
            id=f"S{i}",
            chunk_id=p.payload["chunk_id"],
            doc_id=p.payload["doc_id"],
            title=p.payload["title"],
            section=p.payload["section"],
            text=p.payload["text"],
            score=round(score, 4),
            search_rank=rank,
            source_type=p.payload["source_type"],
            path=p.payload["path"],
            updated_at=p.payload["updated_at"],
            acl_groups=p.payload["acl_groups"],
        )
        for i, (p, score, rank) in enumerate(ranked[:top_k], start=1)
    ]


def _rerank_text(payload: dict) -> str:
    # Same "Title > Section" context the chunk was embedded with, so the reranker knows
    # that "Tier 2 ... 220 USD" is about hotel limits in the travel policy.
    section = f" > {payload['section']}" if payload["section"] else ""
    return f"{payload['title']}{section}\n\n{payload['text']}"
