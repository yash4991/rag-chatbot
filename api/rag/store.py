"""Qdrant vector store: one point per chunk, a dense and a sparse (BM25) vector, metadata in the payload."""

import uuid
from functools import lru_cache
from typing import Literal

from qdrant_client import QdrantClient, models

from api.config import get_settings
from api.rag.chunking import Chunk
from api.rag.documents import SourceDocument
from api.rag.embeddings import EMBEDDING_DIM

DENSE = "dense"
SPARSE = "bm25"
SearchMode = Literal["dense", "sparse", "hybrid"]


@lru_cache
def client() -> QdrantClient:
    return QdrantClient(url=get_settings().qdrant_url)


def collection() -> str:
    return get_settings().qdrant_collection


def has_current_schema() -> bool:
    """False if the collection is missing or predates the sparse vector (Phase 1 index)."""
    c, name = client(), collection()
    if not c.collection_exists(name):
        return False
    sparse = c.get_collection(name).config.params.sparse_vectors or {}
    return SPARSE in sparse


def ensure_collection(recreate: bool = False) -> None:
    c, name = client(), collection()
    if recreate and c.collection_exists(name):
        c.delete_collection(name)
    if c.collection_exists(name):
        return
    c.create_collection(
        name,
        vectors_config={
            DENSE: models.VectorParams(size=EMBEDDING_DIM, distance=models.Distance.COSINE)
        },
        sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    # Indexes make filtering by these fields fast (doc_id for re-ingestion, acl_groups for access).
    for field in ("doc_id", "acl_groups", "source_type"):
        c.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD)


def point_id(chunk_id: str) -> str:
    """Stable ID, so re-ingesting a document overwrites its points instead of duplicating."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"atlas:{chunk_id}"))


def delete_document(doc_id: str) -> None:
    client().delete(
        collection(),
        points_selector=models.FilterSelector(filter=_match("doc_id", doc_id)),
    )


def upsert_chunks(
    doc: SourceDocument,
    chunks: list[Chunk],
    dense: list[list[float]],
    sparse: list[models.SparseVector],
) -> None:
    points = [
        models.PointStruct(
            id=point_id(chunk.chunk_id),
            vector={DENSE: d, SPARSE: s},
            payload={
                "chunk_id": chunk.chunk_id,
                "doc_id": doc.doc_id,
                "title": doc.title,
                "section": chunk.section,
                "text": chunk.text,
                "source_type": doc.source_type,
                "path": doc.path,
                "department": doc.department,
                "acl_groups": doc.acl_groups,
                "version": doc.version,
                "updated_at": doc.updated_at,
            },
        )
        for chunk, d, s in zip(chunks, dense, sparse, strict=True)
    ]
    client().upsert(collection(), points=points, wait=True)


def search(
    dense: list[float] | None,
    sparse: models.SparseVector | None,
    limit: int,
    mode: SearchMode = "hybrid",
    groups: list[str] | None = None,
) -> list[models.ScoredPoint]:
    """Dense, sparse, or both fused with Reciprocal Rank Fusion (RRF) inside Qdrant.

    RRF combines rankings, not raw scores: a chunk ranked high by either method rises.
    Cosine and BM25 scores have different scales, so adding them directly would not work.
    """
    query_filter = None
    if groups is not None:
        # Only chunks whose acl_groups overlap the user's groups (used from Phase 4).
        query_filter = models.Filter(
            must=[models.FieldCondition(key="acl_groups", match=models.MatchAny(any=groups))]
        )
    c, name = client(), collection()
    if mode == "dense":
        result = c.query_points(
            name,
            query=dense,
            using=DENSE,
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
        )
    elif mode == "sparse":
        result = c.query_points(
            name,
            query=sparse,
            using=SPARSE,
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
        )
    else:
        result = c.query_points(
            name,
            prefetch=[
                models.Prefetch(query=dense, using=DENSE, limit=limit, filter=query_filter),
                models.Prefetch(query=sparse, using=SPARSE, limit=limit, filter=query_filter),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )
    return result.points


def count() -> int:
    return client().count(collection()).count


def _match(key: str, value: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key=key, match=models.MatchValue(value=value))]
    )
