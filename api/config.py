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
    retrieval_top_k: int = 5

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
