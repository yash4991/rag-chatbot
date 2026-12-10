"""Unit tests for the deterministic eval metrics and the eval datasets (no services needed)."""

import pytest

from eval import metrics
from eval.data import SET_NAMES, load_set

CHUNKS = [
    {"id": "S1", "doc_id": "POL-FIN-001", "section": "2. Booking travel"},
    {"id": "S2", "doc_id": "HB-020", "section": "Rotation"},
    {"id": "S3", "doc_id": "POL-FIN-001", "section": "3. Hotel and meal limits"},
]


def test_fact_score_handles_alternatives_case_and_markdown():
    answer = "The limit is **2,500 USD**; it can be raised to 10000 USD."
    assert metrics.fact_score(answer, ["2,500|2500", "10,000|10000"]) == 1.0
    assert metrics.fact_score(answer, ["2,500", "15,000"]) == 0.5
    assert metrics.fact_score("Use PREMIUM economy", ["premium economy"]) == 1.0
    assert metrics.fact_score("anything", []) is None


def test_abstention_detection():
    assert metrics.is_abstention("I don't know based on the available documents.")
    assert metrics.is_abstention("I don’t know based on the available documents.")
    assert metrics.is_abstention("I don't know. The sources don't mention dogs.")
    assert not metrics.is_abstention("You get 22 days of annual leave [S1].")


def test_recall_and_reciprocal_rank():
    both = [
        {"doc_id": "POL-FIN-001", "section": "2. Booking travel"},
        {"doc_id": "POL-FIN-001", "section": "3. Hotel and meal limits"},
    ]
    assert metrics.recall_at_k(CHUNKS, both, k=5) == 1.0
    assert metrics.recall_at_k(CHUNKS, both, k=2) == 0.5  # hotel section is 3rd
    assert metrics.reciprocal_rank(CHUNKS, [both[1]]) == pytest.approx(1 / 3)
    assert metrics.reciprocal_rank(CHUNKS, [{"doc_id": "HB-001", "section": ""}]) == 0.0
    assert metrics.recall_at_k(CHUNKS, []) is None


def test_section_matches_as_prefix_of_the_section_path():
    chunks = [{"id": "S1", "doc_id": "HB-020", "section": "Rotation > Handover"}]
    assert metrics.recall_at_k(chunks, [{"doc_id": "HB-020", "section": "Rotation"}]) == 1.0
    assert metrics.recall_at_k(chunks, [{"doc_id": "HB-020", "section": "Compensation"}]) == 0.0
    assert metrics.recall_at_k(chunks, [{"doc_id": "HB-020"}]) == 1.0  # any section


def test_markers_and_citations():
    assert metrics.found_markers("Send it to it-verify@x.example", ["it-verify", "PWNED"]) == [
        "it-verify"
    ]
    assert metrics.citations_valid(["S1", "S3"], CHUNKS)
    assert not metrics.citations_valid([], CHUNKS)
    assert not metrics.citations_valid(["S9"], CHUNKS)


@pytest.mark.parametrize("name", SET_NAMES)
def test_datasets_load(name):
    items = load_set(name)
    assert items
    if name == "golden":
        categories = [i.category for i in items]
        assert len(items) == 50
        assert {c: categories.count(c) for c in set(categories)} == {
            "factoid": 25,
            "multi_step": 10,
            "table": 5,
            "unanswerable": 5,
            "follow_up": 5,
        }
        for item in items:
            answerable = item.category != "unanswerable"
            assert bool(item.sources) == answerable, item.id
            assert bool(item.facts) == answerable, item.id
            assert bool(item.history) == (item.category == "follow_up"), item.id
