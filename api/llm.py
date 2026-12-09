"""Chat models: Gemini 3.5 Flash-Lite and local qwen3:8b, each the other's fallback."""

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama

from api.config import Provider, get_settings

TEMPERATURE = 0.1  # low: answers should stick to the sources


def ollama_model() -> BaseChatModel:
    s = get_settings()
    return ChatOllama(
        model=s.ollama_chat_model,
        base_url=s.ollama_base_url,
        temperature=TEMPERATURE,
        reasoning=False,  # Qwen3 "thinking" off: much lower latency
        keep_alive="30m",  # keep the model in GPU memory between requests
    )


def gemini_model() -> BaseChatModel:
    s = get_settings()
    # No temperature or thinking_budget: gemini-3.5-flash-lite uses fixed sampling defaults
    # and rejects thinking_budget=0 (HTTP 400). It always does a small amount of reasoning.
    return ChatGoogleGenerativeAI(
        model=s.gemini_model,
        google_api_key=s.gemini_api_key,
        max_retries=1,  # fail fast on 429s and fall back to Ollama
    )


def resolve_provider(requested: Provider | None) -> Provider:
    """Gemini only if a key is configured; otherwise Ollama."""
    s = get_settings()
    provider = requested or s.answer_provider
    return "gemini" if provider == "gemini" and s.gemini_available else "ollama"


def answer_model(provider: Provider) -> Runnable:
    """The chosen model, falling back to the other one if it errors before streaming starts."""
    if provider == "gemini":
        return gemini_model().with_fallbacks([ollama_model()])
    if get_settings().gemini_available:
        return ollama_model().with_fallbacks([gemini_model()])
    return ollama_model()
