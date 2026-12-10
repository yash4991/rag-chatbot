"""Ingest the corpus into Qdrant.

    uv run python -m api.rag.ingest              # only new or changed documents
    uv run python -m api.rag.ingest --recreate   # wipe and rebuild everything

A Postgres registry stores each document's content hash, so unchanged files are skipped
and documents removed from the manifest have their chunks deleted.
"""

import argparse
import time

import psycopg

from api.config import get_settings
from api.guardrails import pii
from api.rag import sparse, store
from api.rag.chunking import chunk_markdown
from api.rag.documents import content_hash, load_manifest, load_text
from api.rag.embeddings import embed_documents

# Bump when parsing/chunking/embedding changes, so every document is re-processed.
PIPELINE_VERSION = "p4-guardrails-v1"

REGISTRY_DDL = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id           text PRIMARY KEY,
    title            text NOT NULL,
    path             text NOT NULL,
    content_hash     text NOT NULL,
    pipeline_version text NOT NULL,
    chunk_count      integer NOT NULL,
    ingested_at      timestamptz NOT NULL DEFAULT now()
)
"""


def run(recreate: bool = False) -> None:
    settings = get_settings()
    corpus = settings.corpus_dir
    docs = load_manifest(corpus)
    if not recreate and not store.has_current_schema():
        print("Index is missing or has no BM25 vectors (built before Phase 3): rebuilding it.")
        recreate = True
    store.ensure_collection(recreate=recreate)

    with psycopg.connect(settings.database_url, autocommit=True) as db:
        db.execute(REGISTRY_DDL)
        if recreate:
            db.execute("TRUNCATE documents")
        known = {
            row[0]: (row[1], row[2])
            for row in db.execute("SELECT doc_id, content_hash, pipeline_version FROM documents")
        }

        added = skipped = 0
        for doc in docs:
            digest = content_hash(doc.file(corpus))
            if known.get(doc.doc_id) == (digest, PIPELINE_VERSION):
                skipped += 1
                continue

            start = time.perf_counter()
            # Personal emails and phone numbers are masked before anything is indexed.
            text = pii.mask(load_text(doc, corpus))
            chunks = chunk_markdown(doc.doc_id, doc.title, text)
            texts = [c.embedding_text for c in chunks]
            dense, bm25 = embed_documents(texts), sparse.embed_documents(texts)
            store.delete_document(doc.doc_id)
            store.upsert_chunks(doc, chunks, dense, bm25)
            db.execute(
                """
                INSERT INTO documents
                    (doc_id, title, path, content_hash, pipeline_version, chunk_count)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE SET
                    title = EXCLUDED.title, path = EXCLUDED.path,
                    content_hash = EXCLUDED.content_hash,
                    pipeline_version = EXCLUDED.pipeline_version,
                    chunk_count = EXCLUDED.chunk_count, ingested_at = now()
                """,
                (doc.doc_id, doc.title, doc.path, digest, PIPELINE_VERSION, len(chunks)),
            )
            added += 1
            elapsed = time.perf_counter() - start
            print(f"  {doc.doc_id:<16} {len(chunks):>3} chunks  {elapsed:5.1f}s  {doc.title}")

        removed = sorted(set(known) - {d.doc_id for d in docs})
        for doc_id in removed:
            store.delete_document(doc_id)
            db.execute("DELETE FROM documents WHERE doc_id = %s", (doc_id,))
            print(f"  {doc_id:<16} removed (no longer in the manifest)")

    print(
        f"\nIngested {added}, unchanged {skipped}, removed {len(removed)}. "
        f"Collection '{store.collection()}' now has {store.count()} chunks."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--recreate", action="store_true", help="wipe and rebuild the index")
    run(recreate=parser.parse_args().recreate)


if __name__ == "__main__":
    main()
