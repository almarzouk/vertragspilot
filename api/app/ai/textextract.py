"""Text from PDF (text layer) and DOCX, page by page. Scanned PDFs without a text layer are flagged, not OCRed."""

import io
from dataclasses import dataclass

from docx import Document
from pypdf import PdfReader

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass
class ExtractedText:
    pages: list[str]
    quality: str  # ok | low


def sniff_mime(data: bytes, filename: str) -> str | None:
    """Trust the bytes, not the browser's Content-Type."""
    if data.startswith(PDF_MAGIC):
        return "application/pdf"
    if data.startswith(ZIP_MAGIC) and filename.lower().endswith(".docx"):
        return DOCX_MIME
    return None


def _normalise(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.replace("\r", "").split("\n")]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def extract_text(data: bytes, mime: str) -> ExtractedText:
    if mime == "application/pdf":
        reader = PdfReader(io.BytesIO(data))
        pages = [_normalise(p.extract_text() or "") for p in reader.pages]
    elif mime == DOCX_MIME:
        doc = Document(io.BytesIO(data))
        paras = [p.text for p in doc.paragraphs]
        # DOCX has no fixed pages: cut at explicit page breaks or every ~3000 characters.
        pages, cur = [], ""
        for p in paras:
            if len(cur) + len(p) > 3000 and cur:
                pages.append(_normalise(cur))
                cur = ""
            cur += p + "\n"
        if cur.strip():
            pages.append(_normalise(cur))
    else:
        raise ValueError("unsupported type")
    chars = sum(len(p) for p in pages)
    quality = "ok" if pages and chars / max(len(pages), 1) > 200 else "low"
    return ExtractedText(pages=pages or [""], quality=quality)
