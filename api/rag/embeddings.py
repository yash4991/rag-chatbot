"""Dense embeddings from bge-m3 running in Ollama (local, free, 1024 dimensions)."""

from functools import lru_cache

from langchain_ollama import OllamaEmbeddings

from api.config import get_settings

EMBEDDING_DIM = 1024  # bge-m3
BATCH_SIZE = 32


@lru_cache
def _client() -> OllamaEmbeddings:
    s = get_settings()
    return OllamaEmbeddings(model=s.ollama_embed_model, base_url=s.ollama_base_url)


def embed_documents(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        vectors += _client().embed_documents(texts[start : start + BATCH_SIZE])
    return vectors


def embed_query(text: str) -> list[float]:
    return _client().embed_query(text)
