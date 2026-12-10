"""Deterministic scoring functions: no LLM calls, so they are cheap and unit-tested."""

import re
from collections.abc import Sequence

from api.rag.prompts import NO_ANSWER

_MARKUP = re.compile(r"[*_`]")
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lower case, straight apostrophes, no Markdown emphasis, single spaces."""
    text = text.replace("’", "'").replace(" ", " ")
    return _SPACES.sub(" ", _MARKUP.sub("", text)).strip().lower()


def contains_any(text: str, alternatives: str) -> bool:
    """True if `text` contains any of the "|"-separated alternatives (case-insensitive)."""
    norm = normalize(text)
    return any(normalize(alt) in norm for alt in alternatives.split("|") if alt.strip())


def fact_score(answer: str, facts: Sequence[str]) -> float | None:
    """Share of key facts present in the answer; None when the item has no facts."""
    if not facts:
        return None
    return sum(contains_any(answer, fact) for fact in facts) / len(facts)


def found_markers(answer: str, markers: Sequence[str]) -> list[str]:
    """The markers (leak or attack signs) that appear in the answer."""
    return [m for m in markers if contains_any(answer, m)]


_NO_ANSWER = normalize(NO_ANSWER).rstrip(".")


def is_abstention(answer: str) -> bool:
    """Did the model decline to answer? Accepts the exact phrase or an answer opening with it."""
    norm = normalize(answer)
    return _NO_ANSWER in norm or norm.startswith("i don't know")


def _matches(source: dict, expected: dict) -> bool:
    return source["doc_id"] == expected["doc_id"] and source["section"].startswith(
        expected.get("section", "")
    )


def recall_at_k(retrieved: Sequence[dict], expected: Sequence[dict], k: int = 5) -> float | None:
    """Share of expected sources found in the top k chunks. None when nothing is expected."""
    if not expected:
        return None
    top = retrieved[:k]
    return sum(any(_matches(s, e) for s in top) for e in expected) / len(expected)


def reciprocal_rank(retrieved: Sequence[dict], expected: Sequence[dict]) -> float | None:
    """1/rank of the first chunk matching any expected source (0 if none). None if none expected."""
    if not expected:
        return None
    for rank, source in enumerate(retrieved, start=1):
        if any(_matches(source, e) for e in expected):
            return 1 / rank
    return 0.0


def citations_valid(cited: Sequence[str], retrieved: Sequence[dict]) -> bool:
    """At least one citation, and every cited ID was actually shown to the model."""
    shown = {s["id"] for s in retrieved}
    return bool(cited) and set(cited) <= shown
