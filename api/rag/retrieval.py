"""Find the chunks most relevant to a question.

Phase 1: dense (embedding) search only. Phase 3 adds keyword search, fusion and reranking.
"""

from dataclasses import asdict, dataclass

from api.config import get_settings
from api.rag import store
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
    score: float
    source_type: str
    path: str
    updated_at: str
    acl_groups: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def retrieve(
    question: str, top_k: int | None = None, groups: list[str] | None = None
) -> list[Source]:
    top_k = top_k or get_settings().retrieval_top_k
    points = store.search(embed_query(question), limit=top_k, groups=groups)
    return [
        Source(
            id=f"S{i}",
            chunk_id=p.payload["chunk_id"],
            doc_id=p.payload["doc_id"],
            title=p.payload["title"],
            section=p.payload["section"],
            text=p.payload["text"],
            score=round(p.score, 4),
            source_type=p.payload["source_type"],
            path=p.payload["path"],
            updated_at=p.payload["updated_at"],
            acl_groups=p.payload["acl_groups"],
        )
        for i, p in enumerate(points, start=1)
    ]
