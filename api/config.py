"""Settings, read from the environment and the repository's .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent

Provider = Literal["gemini", "ollama"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # LLMs
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "qwen3:8b"
    ollama_embed_model: str = "bge-m3"
    answer_provider: Provider = "gemini"

    # Data
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "atlas_chunks"
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:5432/atlas"
    corpus_dir: Path = ROOT / "data" / "corpus"

    # Retrieval
    retrieval_top_k: int = 5  # chunks given to the LLM
    retrieval_candidates: int = 20  # chunks fetched by hybrid search, before reranking
    # Reranking is off: on this corpus it lowered Recall@5 (0.98 -> 0.96 with MiniLM, 0.93
    # with jina) and took 10x longer; see `python -m eval.retrieval_only`. Kept switchable.
    rerank_enabled: bool = False
    rerank_model: str = "Xenova/ms-marco-MiniLM-L-12-v2"
    # With reranking on, chunks scoring below this are dropped (rerank logits). Answerable
    # and unanswerable questions overlap in score, so this only removes clear junk.
    min_rerank_score: float = -10.0

    # Auth: demo users from data/seed/users.yaml sign in by name (no passwords: a demo of
    # access control, not of authentication). The JWT names the user.
    jwt_secret: str = "change-me"
    jwt_ttl_minutes: int = 8 * 60
    users_file: Path = ROOT / "data" / "seed" / "users.yaml"

    # Guardrails
    injection_model: str = "protectai/deberta-v3-base-prompt-injection-v2"
    injection_threshold: float = 0.9  # block questions the classifier scores above this

    # Tracing
    langfuse_host: str = "http://localhost:3000"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""

    # Web
    cors_origins: list[str] = ["http://localhost:4200"]

    @property
    def gemini_available(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
