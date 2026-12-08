"""Plain, readable PDFs (generated contracts, termination letters, demo documents) with fpdf2."""

import os
from pathlib import Path

from fpdf import FPDF

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
]
_REPL = {"„": '"', "“": '"', "”": '"', "‚": "'", "‘": "'", "’": "'", "–": "-", "—": "-", "…": "...", "§": "§", "€": "EUR"}


def _font() -> str | None:
    env = os.environ.get("PDF_FONT")
    for p in [env, *FONT_CANDIDATES]:
        if p and Path(p).is_file():
            return p
    return None


class _Doc(FPDF):
    footer_text = ""

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font(self.font_family, size=8)
        self.set_text_color(120)
        self.cell(0, 8, f"{self.footer_text}  ·  Seite {self.page_no()}/{{nb}}", align="C")


def render_pdf(title: str, body: str, footer: str = "VertragsPilot · synthetische Demodaten") -> bytes:
    pdf = _Doc(format="A4")
    pdf.footer_text = footer
    pdf.alias_nb_pages()
    pdf.set_margins(22, 20, 22)
    pdf.set_auto_page_break(True, 20)
    font = _font()
    if font:
        pdf.add_font("Body", "", font)
        family = "Body"
    else:
        family = "Helvetica"
        for a, b in _REPL.items():
            title, body = title.replace(a, b), body.replace(a, b)
        title = title.encode("latin-1", "replace").decode("latin-1")
        body = body.encode("latin-1", "replace").decode("latin-1")
    pdf.add_page()
    pdf.set_font(family, size=15)
    pdf.multi_cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    for para in body.split("\n"):
        if para.startswith("\f"):  # explicit page break marker
            pdf.add_page()
            para = para[1:]
        heading = para.startswith("§") or (para[:3].rstrip(".").isdigit() and len(para) < 80)
        pdf.set_font(family, size=11 if heading else 10)
        if heading:
            pdf.ln(2)
        pdf.multi_cell(0, 5.4, para if para else " ", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
