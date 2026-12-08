"""Split page text into retrieval chunks along clause headings (§ 3, Ziffer 4, "5. Laufzeit")."""

import re
from dataclasses import dataclass

HEADING = re.compile(r"^(§\s*\d+[a-z]?\b.*|\d{1,2}\.\s+[A-ZÄÖÜ][^\n]{2,80}|Article\s+\d+.*|Clause\s+\d+.*)$", re.MULTILINE)
MAX_CHARS = 900


@dataclass
class ChunkText:
    page_no: int
    heading: str
    text: str


def chunk_pages(pages: list[str]) -> list[ChunkText]:
    out: list[ChunkText] = []
    heading = ""
    for page_no, page in enumerate(pages, start=1):
        blocks: list[tuple[str, str]] = []
        pos = 0
        for m in HEADING.finditer(page):
            if m.start() > pos:
                blocks.append((heading, page[pos : m.start()]))
            heading = m.group(0).strip()[:250]
            pos = m.start()
        blocks.append((heading, page[pos:]))
        for h, text in blocks:
            text = text.strip()
            if not text:
                continue
            while len(text) > MAX_CHARS:
                cut = text.rfind(". ", 0, MAX_CHARS)
                cut = cut + 1 if cut > MAX_CHARS // 2 else MAX_CHARS
                out.append(ChunkText(page_no, h, text[:cut].strip()))
                text = text[cut:].strip()
            if text:
                out.append(ChunkText(page_no, h, text))
    return out
