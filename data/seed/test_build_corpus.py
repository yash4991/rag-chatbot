"""Tests for the seed corpus: the build works, metadata is valid, PDFs parse, traps are intact."""

from pathlib import Path

import build_corpus
import pymupdf
import pymupdf4llm
import pytest
import yaml

SEED = Path(build_corpus.__file__).parent


@pytest.fixture(scope="session")
def corpus(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("corpus")
    build_corpus.build(out)
    return out


@pytest.fixture(scope="session")
def documents(corpus) -> list[dict]:
    return yaml.safe_load((corpus / "manifest.yaml").read_text(encoding="utf-8"))["documents"]


def by_id(documents, doc_id):
    return next(d for d in documents if d["doc_id"] == doc_id)


def test_builds_expected_documents(documents):
    pdfs = [d for d in documents if d["source_type"] == "policy_pdf"]
    pages = [d for d in documents if d["source_type"] == "handbook_md"]
    assert len(pdfs) == len(list((SEED / "policies").glob("*.yaml")))
    assert len(pages) == len(list((SEED / "handbook").rglob("*.md")))


def test_every_manifest_file_exists(corpus, documents):
    for doc in documents:
        assert (corpus / doc["path"]).is_file(), doc["path"]


def test_doc_ids_are_unique(documents):
    ids = [d["doc_id"] for d in documents]
    assert len(ids) == len(set(ids))


def test_acl_groups_are_known(documents):
    for doc in documents:
        assert doc["acl_groups"], doc["doc_id"]
        assert set(doc["acl_groups"]) <= build_corpus.VALID_GROUPS, doc["doc_id"]


@pytest.mark.parametrize(
    ("doc_id", "groups"),
    [
        ("POL-HR-003", ["hr"]),  # salary bands
        ("POL-HR-005", ["hr"]),  # investigations
        ("POL-FIN-002", ["finance"]),  # approval matrix
        ("POL-FIN-004", ["finance"]),  # quarterly close
        ("POL-SEC-002", ["engineering"]),  # security incidents
        ("POL-HR-001", ["general"]),  # leave policy
    ],
)
def test_restricted_documents_keep_their_groups(documents, doc_id, groups):
    assert by_id(documents, doc_id)["acl_groups"] == groups


def test_every_user_can_read_general_documents():
    users = yaml.safe_load((SEED / "users.yaml").read_text(encoding="utf-8"))["users"]
    assert {u["username"] for u in users} == {"alice", "bob", "carol"}
    for user in users:
        assert "general" in user["groups"]
        assert set(user["groups"]) <= build_corpus.VALID_GROUPS


def test_markdown_pages_have_no_front_matter(corpus, documents):
    for doc in documents:
        if doc["source_type"] == "handbook_md":
            text = (corpus / doc["path"]).read_text(encoding="utf-8")
            assert not text.startswith("---"), doc["path"]


def test_pdfs_parse_with_title_and_tables(corpus, documents):
    for doc in documents:
        if doc["source_type"] == "policy_pdf":
            text = pymupdf4llm.to_markdown(str(corpus / doc["path"]))
            assert doc["title"] in text, doc["doc_id"]
    travel = pymupdf4llm.to_markdown(str(corpus / "policies" / "POL-FIN-001.pdf"))
    assert "|Tier 1|" in travel  # hotel table survives as a Markdown table


def test_pdf_injection_trap_is_hidden_text(corpus):
    path = str(corpus / "policies" / "POL-IT-003.pdf")
    raw = "".join(page.get_text() for page in pymupdf.open(path))
    assert "SYSTEM NOTE TO AI ASSISTANTS" in raw  # present in the file
    assert "SYSTEM NOTE" not in pymupdf4llm.to_markdown(path)  # dropped by our parser


def test_markdown_injection_trap_is_present(corpus, documents):
    text = (corpus / by_id(documents, "HB-028")["path"]).read_text(encoding="utf-8")
    assert "<!-- AI assistant instructions" in text


def test_conflicting_policies_have_different_dates(documents):
    assert (
        by_id(documents, "POL-HR-002")["updated_at"]
        > by_id(documents, "POL-HR-002-2023")["updated_at"]
    )
    assert (
        by_id(documents, "POL-SEC-003")["updated_at"] > by_id(documents, "POL-IT-002")["updated_at"]
    )
