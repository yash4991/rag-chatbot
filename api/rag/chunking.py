"""Split Markdown into heading-aware chunks with a contextual header.

Strategy:
1. Split on headings, so a chunk never mixes two sections.
2. Split long sections into ~500-token pieces with ~15% overlap.
3. Prefix each chunk with "Title > Section" before embedding, so a chunk like
   "Up to 5 days carry over" still says which policy it belongs to.
"""

import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

# Characters, not tokens: ~4 characters per token for English text.
CHUNK_SIZE = 2000  # ~500 tokens
CHUNK_OVERLAP = 300  # ~15%

_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # "<doc_id>#<index>"
    doc_id: str
    index: int
    title: str
    section: str  # "2. Booking travel" or "Rotation > Response times"
    text: str  # the chunk body shown to users and to the LLM

    @property
    def context_header(self) -> str:
        return f"{self.title} > {self.section}" if self.section else self.title

    @property
    def embedding_text(self) -> str:
        return f"{self.context_header}\n\n{self.text}"


def split_sections(markdown: str) -> list[tuple[str, str]]:
    """Split on #, ## and ### headings -> [(section_path, body)].

    The body keeps its original line breaks (blank lines separate paragraphs from tables).
    The h1 is the document title, so the section path is built from h2 and h3 only.
    Lines starting with # inside ``` code blocks are not headings.
    """
    sections: list[tuple[str, str]] = []
    headings: dict[int, str] = {}  # level -> heading text
    lines: list[str] = []
    in_code = False

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body:
            path = " > ".join(headings[level] for level in (2, 3) if level in headings)
            sections.append((path, body))
        lines.clear()

    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        match = None if in_code else _HEADING.match(line)
        if match:
            flush()
            level = len(match.group(1))
            headings = {lvl: text for lvl, text in headings.items() if lvl < level}
            headings[level] = match.group(2)
        else:
            lines.append(line)
    flush()
    return sections


def chunk_markdown(
    doc_id: str,
    title: str,
    markdown: str,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[Chunk] = []
    for path, body in split_sections(markdown):
        for piece in splitter.split_text(body):
            piece = piece.strip()
            if not piece:
                continue
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}#{len(chunks)}",
                    doc_id=doc_id,
                    index=len(chunks),
                    title=title,
                    section=path,
                    text=piece,
                )
            )
    return chunks
