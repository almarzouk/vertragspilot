"""Risk rules written by the legal team, checked deterministically against the contract text and fields.

Kinds:
* auto_renewal_max   params {"max_months": 12}: automatic renewal longer than allowed
* pattern            params {"pattern": "...", "mode": "present"|"absent"}: wording found (or missing)
* foreign_law        governing law other than German law
* missing_dpa        contract type processes personal data but the text has no AVV (Art. 28 DSGVO)
"""

import re
from dataclasses import dataclass
from typing import Any

MAX_PATTERN = 300
_NESTED_QUANT = re.compile(r"\([^)]*[+*][^)]*\)[+*{]")  # (a+)+ style: catastrophic backtracking


def validate_pattern(pattern: str) -> str | None:
    """Returns an error message, or None when the pattern is safe to run."""
    if not pattern or len(pattern) > MAX_PATTERN:
        return f"Muster fehlt oder ist länger als {MAX_PATTERN} Zeichen."
    if _NESTED_QUANT.search(pattern):
        return "Verschachtelte Wiederholungen wie (a+)+ sind nicht erlaubt."
    try:
        re.compile(pattern, re.IGNORECASE)
    except re.error as e:
        return f"Ungültiger regulärer Ausdruck: {e}"
    return None


@dataclass
class RuleInput:
    id: str
    kind: str
    params: dict[str, Any]
    severity: str
    message: str
    contract_type_ids: list[str]


@dataclass
class Finding:
    rule_id: str
    severity: str
    message: str
    quote: str
    page_no: int | None


def _sentence_hit(pages: list[str], pattern: str) -> tuple[str, int] | None:
    rx = re.compile(pattern, re.IGNORECASE)
    for i, page in enumerate(pages, start=1):
        m = rx.search(page)
        if m:
            s = max(page.rfind(". ", 0, m.start()), page.rfind("\n", 0, m.start()))
            ends = [x for x in (page.find(". ", m.end()), page.find("\n", m.end())) if x >= 0]
            e = min(ends) + 1 if ends else len(page)
            return page[s + 1 : e].strip()[:400], i
    return None


DPA_PATTERN = r"Auftragsverarbeitung|Art\.?\s*28\s*DSGVO|data processing agreement|AVV"


def evaluate(
    rules: list[RuleInput],
    *,
    pages: list[str],
    fields: dict[str, tuple[str | None, str, int | None]],  # key -> (value, quote, page)
    contract_type_id: str,
    requires_dpa: bool,
) -> list[Finding]:
    out: list[Finding] = []
    for r in rules:
        if r.contract_type_ids and contract_type_id not in r.contract_type_ids:
            continue
        if r.kind == "auto_renewal_max":
            value, quote, page = fields.get("auto_renewal", (None, "", None))
            try:
                months = int(value) if value else 0
            except ValueError:
                months = 0
            if months > int(r.params.get("max_months", 12)):
                out.append(Finding(r.id, r.severity, r.message, quote, page))
        elif r.kind == "pattern":
            pattern = str(r.params.get("pattern", ""))
            if validate_pattern(pattern):
                continue
            hit = _sentence_hit(pages, pattern)
            if r.params.get("mode", "present") == "present" and hit:
                out.append(Finding(r.id, r.severity, r.message, hit[0], hit[1]))
            elif r.params.get("mode") == "absent" and not hit:
                out.append(Finding(r.id, r.severity, r.message, "", None))
        elif r.kind == "foreign_law":
            value, quote, page = fields.get("governing_law", (None, "", None))
            if value and value != "DE":
                out.append(Finding(r.id, r.severity, r.message, quote, page))
        elif r.kind == "missing_dpa":
            if requires_dpa and not _sentence_hit(pages, DPA_PATTERN):
                out.append(Finding(r.id, r.severity, r.message, "", None))
    return out
