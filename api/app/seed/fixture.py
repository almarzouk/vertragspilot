"""Writes the PDF used by the Playwright journey: a German SaaS contract that renews by 24 months (risk rule hit)."""

import random
import sys
from datetime import date
from pathlib import Path

from app.core.pdf import render_pdf
from app.seed.contract_texts import SUPPLIERS, make_spec, pages_for

if __name__ == "__main__":
    spec = make_spec(
        random.Random(7), "Albrecht Maschinenbau GmbH", "Siemensstraße 20, 70469 Stuttgart", date(2026, 12, 1), 1, SUPPLIERS[0]
    )
    spec.renewal_months, spec.notice, spec.english = 24, "3M", False
    spec.start, spec.end = date(2026, 1, 1), date(2027, 12, 31)
    spec.value_cents, spec.value_period = 4_800_000, "year"
    target = Path(sys.argv[1])
    target.write_bytes(render_pdf(spec.title, "\n\f".join(pages_for(spec))))
    print(f"wrote {target} ({spec.title})")
