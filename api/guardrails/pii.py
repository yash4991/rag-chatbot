"""Mask personal contact details with Presidio.

Applied to document chunks at ingestion (so personal data never reaches the index, the
model or the source panel) and again to every answer.

What is masked, and what is not:
- personal email addresses (a person's name before the @, like priya.raman@...): masked
- phone numbers: masked, except toll-free lines (1-800, 888, ...), which are published
- team mailboxes (finance-ops@, it-help@, security@): kept, answers need them
- names: kept ("who leads investigations?" must still be answerable; access control
  decides who may read the document)
- card numbers, US SSNs and IBANs: masked (Presidio's built-in recognizers)

Presidio's built-in email and phone recognizers are replaced: they validate the domain and
number, so they miss the fictional *.example addresses and 555 numbers used in this corpus.
"""

import re
from functools import lru_cache

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpEngineProvider

EMAIL = "EMAIL_ADDRESS"
PHONE = "PHONE_NUMBER"
ENTITIES = [EMAIL, PHONE, "CREDIT_CARD", "US_SSN", "IBAN_CODE"]
MASKS = {EMAIL: "[email hidden]", PHONE: "[phone hidden]"}
DEFAULT_MASK = "[hidden]"

PERSONAL_EMAIL = re.compile(r"^[a-z]+\.[a-z]+(?:\.[a-z]+)?@", re.IGNORECASE)
TOLL_FREE = re.compile(r"^(?:\+?1[\s.-]?)?\(?8(?:00|33|44|55|66|77|88)\)?[\s.-]")


@lru_cache
def _analyzer() -> AnalyzerEngine:
    nlp = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        }
    ).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
    for name in ("EmailRecognizer", "PhoneRecognizer"):
        analyzer.registry.remove_recognizer(name)
    analyzer.registry.add_recognizer(
        PatternRecognizer(
            supported_entity=EMAIL,
            patterns=[Pattern("email", r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", 0.9)],
        )
    )
    analyzer.registry.add_recognizer(
        PatternRecognizer(
            supported_entity=PHONE,
            patterns=[
                # +1 555 0142, +44 20 7946 0958, (555) 012-3456, 1-800-555-0199
                Pattern("intl", r"\+\d{1,3}(?:[\s.-]?\(?\d{1,4}\)?){2,4}\b", 0.8),
                Pattern("us", r"(?<![\w+])(?:1[\s.-])?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b", 0.8),
            ],
        )
    )
    return analyzer


def _is_personal(entity: str, value: str) -> bool:
    if entity == EMAIL:
        return bool(PERSONAL_EMAIL.match(value))
    if entity == PHONE:
        return not TOLL_FREE.match(value)
    return True


def find(text: str) -> list[RecognizerResult]:
    """Personal data in `text`, as Presidio results (entity type, start, end)."""
    results = _analyzer().analyze(text, language="en", entities=ENTITIES)
    return [r for r in results if _is_personal(r.entity_type, text[r.start : r.end])]


def mask(text: str) -> str:
    """`text` with personal data replaced by a placeholder like "[email hidden]"."""
    # Replace from the end so earlier offsets stay valid; skip overlapping matches.
    out, last_start = text, len(text) + 1
    for r in sorted(find(text), key=lambda r: r.start, reverse=True):
        if r.end > last_start:
            continue
        out = out[: r.start] + MASKS.get(r.entity_type, DEFAULT_MASK) + out[r.end :]
        last_start = r.start
    return out


def warm_up() -> None:
    _analyzer()
