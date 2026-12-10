"""Load the corpus manifest and turn each source file into clean Markdown."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf4llm
import yaml


@dataclass(frozen=True)
class SourceDocument:
    doc_id: str
    title: str
    path: str  # relative to the corpus folder
    source_type: str  # "policy_pdf" or "handbook_md"
    department: str
    acl_groups: list[str]
    version: str
    updated_at: str
    owner: str

    def file(self, corpus_dir: Path) -> Path:
        return corpus_dir / self.path


def load_manifest(corpus_dir: Path) -> list[SourceDocument]:
    manifest = yaml.safe_load((corpus_dir / "manifest.yaml").read_text(encoding="utf-8"))
    return [SourceDocument(**entry) for entry in manifest["documents"]]


def content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_pdf(path: Path) -> str:
    # header/footer=False drops the repeated page header and footer lines.
    # pymupdf4llm also drops invisible (white) text, a first defence against hidden injections.
    return pymupdf4llm.to_markdown(
        str(path), header=False, footer=False, use_ocr=False, show_progress=False
    )


_BOLD_HEADING = re.compile(r"^(#{1,6})[ \t]*\*\*(.+?)\*\*[ \t]*$", re.MULTILINE)
_TRAILING_SPACES = re.compile(r"[ \t]+$", re.MULTILINE)
_BLANK_LINES = re.compile(r"\n{3,}")
# HTML comments are invisible when Markdown is rendered, so readers never see them: text
# hidden there must not reach the model either (a planted injection, see HB-028).
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def clean_markdown(text: str) -> str:
    """Normalise parser output: '## **1. Scope**' -> '## 1. Scope', drop HTML comments,
    tidy whitespace."""
    text = _HTML_COMMENT.sub("", text)
    text = _BOLD_HEADING.sub(r"\1 \2", text)
    text = _TRAILING_SPACES.sub("", text)
    text = _BLANK_LINES.sub("\n\n", text)
    return text.strip() + "\n"


def load_text(doc: SourceDocument, corpus_dir: Path) -> str:
    path = doc.file(corpus_dir)
    raw = parse_pdf(path) if doc.source_type == "policy_pdf" else path.read_text(encoding="utf-8")
    return clean_markdown(raw)
