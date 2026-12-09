"""Langfuse client (self-hosted). Traces are exported in the background over OpenTelemetry."""

from functools import lru_cache

from langfuse import Langfuse

from api.config import get_settings


@lru_cache
def get_langfuse() -> Langfuse:
    s = get_settings()
    return Langfuse(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key,
        host=s.langfuse_host,
        environment="local",
    )
