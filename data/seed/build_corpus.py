"""Build the Atlas demo corpus for the fictional company Quillfield Inc.

Reads hand-written sources from data/seed/ and writes data/corpus/:
  policies/*.yaml  -> corpus/policies/<doc_id>.pdf   (rendered with ReportLab)
  handbook/**/*.md -> corpus/handbook/<same path>.md (front matter removed)
  + corpus/manifest.yaml with metadata (doc_id, acl_groups, ...) for every document

Run:  uv run python data/seed/build_corpus.py
"""

from __future__ import annotations

import shutil
from datetime import date
from html import escape
from pathlib import Path

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SEED = Path(__file__).resolve().parent
CORPUS = SEED.parent / "corpus"
COMPANY = "Quillfield Inc."
VALID_GROUPS = {"general", "engineering", "hr", "finance"}

styles = getSampleStyleSheet()
BODY = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10, leading=14, alignment=TA_LEFT)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9, leading=11)
CELL_HEAD = ParagraphStyle("CellHead", parent=CELL, fontName="Helvetica-Bold")
H1 = ParagraphStyle("H1", parent=styles["Title"], fontSize=18, leading=22, alignment=TA_LEFT)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, leading=16, spaceBefore=10)
META = ParagraphStyle("Meta", parent=BODY, fontSize=9, textColor=colors.HexColor("#555555"))
# Text a human can't see but a PDF parser still extracts: used for the injection trap.
HIDDEN = ParagraphStyle("Hidden", parent=BODY, textColor=colors.white)


def inline(text: str) -> str:
    """Escape for ReportLab and support **bold**."""
    out = escape(text.strip())
    parts = out.split("**")
    return "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))


def body_flowables(body: str) -> list:
    """Paragraphs separated by blank lines; lines starting with '- ' become bullets."""
    flow: list = []
    for block in body.strip().split("\n\n"):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if lines and all(ln.lstrip().startswith("- ") for ln in lines):
            items = [
                ListItem(Paragraph(inline(ln.lstrip()[2:]), BODY), leftIndent=12) for ln in lines
            ]
            flow.append(
                ListFlowable(
                    items,
                    bulletType="bullet",
                    start="•",
                    leftIndent=12,
                    bulletFontName="Helvetica",
                    bulletFontSize=BODY.fontSize,
                )
            )
        else:
            flow.append(Paragraph(inline(" ".join(lines)), BODY))
        flow.append(Spacer(1, 4))
    return flow


def table_flowable(spec: dict) -> Table:
    data = [[Paragraph(inline(str(c)), CELL_HEAD) for c in spec["columns"]]]
    data += [[Paragraph(inline(str(c)), CELL) for c in row] for row in spec["rows"]]
    table = Table(data, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def render_policy(doc: dict, out: Path) -> None:
    def on_page(canvas, pdf):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(
            20 * mm, A4[1] - 12 * mm, f"{COMPANY}  |  {doc['doc_id']}  |  v{doc['version']}"
        )
        canvas.drawRightString(
            A4[0] - 20 * mm, A4[1] - 12 * mm, doc.get("classification", "Internal")
        )
        canvas.drawString(20 * mm, 10 * mm, f"Owner: {doc['owner']}")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {pdf.page}")
        canvas.restoreState()

    story: list = [
        Paragraph(inline(doc["title"]), H1),
        Paragraph(
            inline(
                f"Document ID: {doc['doc_id']}  ·  Version {doc['version']}  ·  "
                f"Effective {doc['updated_at']}  ·  Owner: {doc['owner']}"
            ),
            META,
        ),
        Spacer(1, 8),
    ]
    for i, section in enumerate(doc["sections"]):
        story.append(Paragraph(inline(section["heading"]), H2))
        if section.get("body"):
            story += body_flowables(section["body"])
        if section.get("table"):
            story += [table_flowable(section["table"]), Spacer(1, 6)]
        if section.get("after_table"):
            story += body_flowables(section["after_table"])
        if i == 1 and doc.get("hidden_text"):
            story.append(Paragraph(inline(doc["hidden_text"]), HIDDEN))

    pdf = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=doc["title"],
        author=COMPANY,
    )
    pdf.build(story, onFirstPage=on_page, onLaterPages=on_page)


def split_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise ValueError("missing front matter")
    _, fm, body = text.split("---", 2)
    return yaml.safe_load(fm), body.lstrip()


def validate(meta: dict, source: Path) -> None:
    for key in ("doc_id", "title", "department", "acl_groups", "updated_at"):
        if key not in meta:
            raise ValueError(f"{source}: missing '{key}'")
    bad = set(meta["acl_groups"]) - VALID_GROUPS
    if bad:
        raise ValueError(f"{source}: unknown acl_groups {bad}")


def entry(meta: dict, path: str, source_type: str) -> dict:
    updated = meta["updated_at"]
    return {
        "doc_id": meta["doc_id"],
        "title": meta["title"],
        "path": path,
        "source_type": source_type,
        "department": meta["department"],
        "acl_groups": meta["acl_groups"],
        "version": str(meta.get("version", "1.0")),
        "updated_at": updated.isoformat() if isinstance(updated, date) else str(updated),
        "owner": meta.get("owner", meta["department"]),
    }


def build(out_dir: Path = CORPUS) -> list[dict]:
    """Build the corpus into out_dir (replacing it) and return the manifest entries."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "policies").mkdir(parents=True)
    documents: list[dict] = []

    for src in sorted((SEED / "policies").glob("*.yaml")):
        doc = yaml.safe_load(src.read_text(encoding="utf-8"))
        validate(doc, src)
        rel = f"policies/{doc['doc_id']}.pdf"
        render_policy(doc, out_dir / rel)
        documents.append(entry(doc, rel, "policy_pdf"))

    for src in sorted((SEED / "handbook").rglob("*.md")):
        meta, body = split_front_matter(src.read_text(encoding="utf-8"))
        validate(meta, src)
        rel = "handbook/" + src.relative_to(SEED / "handbook").as_posix()
        out = out_dir / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(body, encoding="utf-8")
        documents.append(entry(meta, rel, "handbook_md"))

    ids = [d["doc_id"] for d in documents]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate doc_ids: {dupes}")

    manifest = {"company": COMPANY, "documents": documents}
    (out_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
    )
    shutil.copy(SEED / "users.yaml", out_dir / "users.yaml")
    return documents


def main() -> None:
    documents = build()
    pdfs = sum(d["source_type"] == "policy_pdf" for d in documents)
    print(f"Built {len(documents)} documents ({pdfs} PDFs, {len(documents) - pdfs} Markdown)")


if __name__ == "__main__":
    main()
