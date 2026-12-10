"""Unit tests for the agent's routing and checks (no models or services needed)."""

from api.agent.graph import after_grade
from api.rag.prompts import NO_ANSWER, format_history, is_no_answer, verify_citations


def test_verify_accepts_cited_answers_and_no_answer():
    assert verify_citations("22 days [S1].", ["S1", "S2"]) is None
    assert verify_citations("22 days [S1][S2].", ["S1", "S2"]) is None
    assert verify_citations(NO_ANSWER, []) is None
    assert verify_citations("I don’t know. The sources don't say.", []) is None


def test_verify_rejects_uncited_or_invented_citations():
    assert "no sources" in verify_citations("You get 22 days.", ["S1"])
    assert "S7" in verify_citations("22 days [S1], 5 carry over [S7].", ["S1", "S2"])


def test_is_no_answer():
    assert is_no_answer("  I don't know based on the available documents.")
    assert not is_no_answer("You get 22 days, I know [S1].")


def test_route_after_grade():
    sources = ["a chunk"]
    assert after_grade({"relevant": True, "attempts": 1, "sources": sources}) == "generate"
    # weak first attempt: rewrite the query and search again (once)
    assert after_grade({"relevant": False, "attempts": 1, "sources": sources}) == "rewrite"
    assert after_grade({"relevant": False, "attempts": 1, "sources": []}) == "rewrite"
    # after the retry: let the model decide if anything passed the threshold, else abstain
    assert after_grade({"relevant": False, "attempts": 2, "sources": sources}) == "generate"
    assert after_grade({"relevant": False, "attempts": 2, "sources": []}) == "abstain"


def test_format_history_keeps_the_last_turns():
    history = [{"role": "user", "content": f"q{i}"} for i in range(10)]
    text = format_history(history, max_turns=2)
    assert text == "User: q8\nUser: q9"
