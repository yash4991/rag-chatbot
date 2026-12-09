"""Qdrant vector store: one point per chunk, with metadata in the payload."""

import uuid
from functools import lru_cache

from qdrant_client import QdrantClient, models

from api.config import get_settings
from api.rag.chunking import Chunk
from api.rag.documents import SourceDocument
from api.rag.embeddings import EMBEDDING_DIM

DENSE = "dense"  # named vector; Phase 3 adds a "sparse" one next to it


@lru_cache
def client() -> QdrantClient:
    return QdrantClient(url=get_settings().qdrant_url)


def collection() -> str:
    return get_settings().qdrant_collection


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


def upsert_chunks(doc: SourceDocument, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    points = [
        models.PointStruct(
            id=point_id(chunk.chunk_id),
            vector={DENSE: vector},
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
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    client().upsert(collection(), points=points, wait=True)


def search(
    vector: list[float], limit: int, groups: list[str] | None = None
) -> list[models.ScoredPoint]:
    query_filter = None
    if groups is not None:
        # Only chunks whose acl_groups overlap the user's groups (used from Phase 4).
        query_filter = models.Filter(
            must=[models.FieldCondition(key="acl_groups", match=models.MatchAny(any=groups))]
        )
    return (
        client()
        .query_points(
            collection(),
            query=vector,
            using=DENSE,
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
        )
        .points
    )


def count() -> int:
    return client().count(collection()).count


def _match(key: str, value: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key=key, match=models.MatchValue(value=value))]
    )
