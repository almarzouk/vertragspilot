"""Rule-based field extraction (German and English). Used by the stub provider and as a cross-check.

Every suggestion carries the exact quote and page it came from. Values are normalised:
dates ISO (2026-01-31), notice period 3M/6W/30D, auto renewal in months ("0" = none),
contract value "<cents>|<year|month|total>", governing law as a short code.
"""

import re
from dataclasses import dataclass, field
from datetime import date

FIELD_KEYS = (
    "counterparty",
    "start_date",
    "end_date",
    "notice_period",
    "auto_renewal",
    "contract_value",
    "governing_law",
    "jurisdiction",
)


@dataclass
class Suggestion:
    key: str
    value: str | None
    confidence: float
    page_no: int = 0
    quote: str = ""
    start: int = -1
    extra: dict[str, str] = field(default_factory=dict)


NUM_WORDS = {
    "ein": 1,
    "einen": 1,
    "eine": 1,
    "einem": 1,
    "eines": 1,
    "one": 1,
    "zwei": 2,
    "two": 2,
    "drei": 3,
    "three": 3,
    "vier": 4,
    "four": 4,
    "fünf": 5,
    "five": 5,
    "sechs": 6,
    "six": 6,
    "sieben": 7,
    "acht": 8,
    "eight": 8,
    "neun": 9,
    "zehn": 10,
    "zwölf": 12,
    "twelve": 12,
    "achtzehn": 18,
    "vierundzwanzig": 24,
    "dreißig": 30,
    "thirty": 30,
    "sechsunddreißig": 36,
    "neunzig": 90,
    "ninety": 90,
}
MONTHS = {
    "januar": 1,
    "jänner": 1,
    "februar": 2,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
    "january": 1,
    "february": 2,
    "march": 3,
    "may": 5,
    "june": 6,
    "july": 7,
    "october": 10,
    "december": 12,
}

DATE_NUM = r"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})"
DATE_WORD = r"(\d{1,2})\.?\s+([A-Za-zäÄöÖüÜ]+)\s+(\d{4})"
DATE_EN = r"([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})"
ANY_DATE = rf"(?:{DATE_NUM}|{DATE_WORD}|{DATE_EN})"
NUM = r"(\d{1,3}|[a-zäöüß]+)(?:\s*\(\d{1,3}\))?"


def parse_date(text: str) -> date | None:
    m = re.search(DATE_NUM, text)
    try:
        if m:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        m = re.search(DATE_WORD, text)
        if m and m.group(2).lower() in MONTHS:
            return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        m = re.search(DATE_EN, text)
        if m and m.group(1).lower() in MONTHS:
            return date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    except ValueError:
        return None
    return None


def parse_number(word: str) -> int | None:
    w = word.strip().lower()
    if w.isdigit():
        return int(w)
    return NUM_WORDS.get(w)


def parse_amount_cents(text: str) -> int | None:
    m = re.search(r"(\d{1,3}(?:,\d{3})+)\.(\d{2})", text)  # English 12,500.00
    if m:
        return int(m.group(1).replace(",", "")) * 100 + int(m.group(2))
    m = re.search(r"(\d{1,3}(?:[.\s]\d{3})*|\d+),(\d{2})", text)
    if m:
        return int(re.sub(r"[.\s]", "", m.group(1))) * 100 + int(m.group(2))
    m = re.search(r"(\d{1,3}(?:,\d{3})*)\.(\d{2})", text)  # English 12,500.00
    if m:
        return int(m.group(1).replace(",", "")) * 100 + int(m.group(2))
    return None


def _sentence(page: str, start: int, end: int) -> tuple[str, int]:
    """Expand a match to its sentence (the quote shown to the person)."""
    s = max(page.rfind(". ", 0, start), page.rfind("\n", 0, start))
    s = 0 if s < 0 else s + 1
    e_candidates = [i for i in (page.find(". ", end), page.find("\n", end)) if i >= 0]
    e = min(e_candidates) + 1 if e_candidates else len(page)
    quote = page[s:e].strip()
    return quote[:400], page.find(quote[:50]) if quote else -1


def _find(pages: list[str], patterns: list[str], flags: int = re.IGNORECASE) -> tuple[re.Match[str], int, str] | None:
    for pat in patterns:
        for i, page in enumerate(pages, start=1):
            m = re.search(pat, page, flags)
            if m:
                return m, i, page
    return None


def _suggest(key: str, hit: tuple[re.Match[str], int, str] | None, value: str | None, conf: float) -> Suggestion:
    if not hit or value is None:
        return Suggestion(key, None, 0.0)
    m, page_no, page = hit
    quote, start = _sentence(page, m.start(), m.end())
    return Suggestion(key, value, conf, page_no, quote, start)


def _norm_law(text: str) -> str:
    t = text.lower()
    if "deutschland" in t or "deutsches" in t or "german" in t:
        return "DE"
    if "schweiz" in t or "swiss" in t or "switzerland" in t:
        return "CH"
    if "österreich" in t or "austria" in t:
        return "AT"
    if "new york" in t:
        return "US-NY"
    if "england" in t or "english" in t:
        return "GB"
    if "niederland" in t or "netherlands" in t:
        return "NL"
    return text.strip()[:40]


def extract_fields(pages: list[str], own_names: tuple[str, ...] = ()) -> list[Suggestion]:
    out: list[Suggestion] = []

    # Counterparty: the party in the "zwischen ... und ..." block that is not us.
    hit = _find(pages, [r"(?:zwischen|between)\s+(.{3,400}?)\s+(?:und|and)\s+(.{3,200}?)(?:,|\s[-–]\s|\(|\n)"], re.IGNORECASE | re.DOTALL)
    value = None
    if hit:
        a = hit[0].group(1).split(",")[0].split("\n")[0].strip()
        b = hit[0].group(2).split(",")[0].split("\n")[0].strip()
        ours = [n.lower() for n in own_names]
        value = b if any(o in a.lower() for o in ours) or not ours else a
        if any(o in value.lower() for o in ours):
            value = a if value == b else b
    out.append(_suggest("counterparty", hit, value, 0.8))

    # Start date
    hit = _find(
        pages,
        [
            rf"(?:Vertragsbeginn|Beginn des Vertrages|Mietbeginn)\s*(?:ist|:)?\s*(?:der|am)?\s*{ANY_DATE}",
            rf"(?:beginnt|tritt)\s+(?:am|mit Wirkung zum|zum)\s+{ANY_DATE}",
            rf"(?:commences|shall commence|effective)\s+(?:on|as of)\s+{ANY_DATE}",
        ],
    )
    d = parse_date(hit[0].group(0)) if hit else None
    out.append(_suggest("start_date", hit, d.isoformat() if d else None, 0.9))

    # End date (explicit only; a term in months is left to the person, the model does not compute dates)
    hit = _find(
        pages,
        [
            rf"(?:endet|läuft)\s+(?:am|bis zum|zum)\s+{ANY_DATE}",
            rf"(?:Vertragsende|Ende der (?:Grund)?laufzeit|Laufzeit bis)\s*(?:ist|:)?\s*(?:der|zum|am)?\s*{ANY_DATE}",
            rf"bis\s+(?:zum|einschließlich)\s+{ANY_DATE}\s+(?:fest\s+)?(?:abgeschlossen|geschlossen)",
            rf"(?:expires|terminates|shall end|ends)\s+on\s+{ANY_DATE}",
        ],
    )
    d = parse_date(hit[0].group(0)) if hit else None
    out.append(_suggest("end_date", hit, d.isoformat() if d else None, 0.9))

    # Notice period
    unit_map = {
        "monat": "M",
        "monate": "M",
        "monaten": "M",
        "month": "M",
        "months": "M",
        "woche": "W",
        "wochen": "W",
        "week": "W",
        "weeks": "W",
        "tag": "D",
        "tage": "D",
        "tagen": "D",
        "day": "D",
        "days": "D",
    }
    hit = _find(
        pages,
        [
            rf"Kündigungsfrist\s+(?:von|beträgt|:)\s*(?:jeweils\s+)?{NUM}\s+(Monat(?:en|e)?|Woche(?:n)?|Tag(?:en|e)?)",
            rf"(?:mit einer Frist von|unter Einhaltung einer (?:Kündigungs)?frist von)\s+{NUM}\s+(Monat(?:en|e)?|Woche(?:n)?|Tag(?:en|e)?)",
            rf"(?:notice period of|upon|with)\s+{NUM}\s+(months?|weeks?|days?)['’]?\s+(?:prior\s+)?(?:written\s+)?notice",
            rf"notice period of\s+{NUM}\s+(months?|weeks?|days?)",
        ],
    )
    value = None
    if hit:
        n = parse_number(hit[0].group(1))
        unit = unit_map.get(hit[0].group(2).lower())
        if n and unit:
            value = f"{n}{unit}"
    out.append(_suggest("notice_period", hit, value, 0.85))

    # Automatic renewal
    hit = _find(
        pages,
        [
            rf"verlängert sich\s+(?:der Vertrag\s+)?(?:automatisch|stillschweigend|jeweils)?\s*(?:jeweils\s+)?um\s+(?:weitere\s+|ein weiteres\s+|jeweils\s+)?{NUM}\s+(Monat(?:e|en)?|Jahr(?:e|en)?)",
            r"verlängert sich\s+(?:der Vertrag\s+)?(?:automatisch|stillschweigend|jeweils)?\s*(?:jeweils\s+)?um\s+(ein weiteres)\s+(Jahr)",
            rf"(?:automatically\s+)?renew(?:s|ed)?\s+(?:automatically\s+)?for\s+(?:successive|additional|further)\s+(?:periods|terms)\s+of\s+{NUM}\s+(months?|years?)",
        ],
    )
    value = None
    if hit:
        raw = hit[0].group(1).lower()
        n = 1 if raw == "ein weiteres" else parse_number(raw)
        unit = hit[0].group(2).lower()
        if n:
            value = str(n * 12 if unit.startswith(("jahr", "year")) else n)
        out.append(_suggest("auto_renewal", hit, value, 0.85))
    else:
        none_hit = _find(
            pages, [r"verlängert sich nicht|endet automatisch|ohne dass es einer Kündigung bedarf|does not renew|shall not renew"]
        )
        out.append(_suggest("auto_renewal", none_hit, "0", 0.75) if none_hit else Suggestion("auto_renewal", None, 0.0))

    # Contract value
    hit = _find(
        pages,
        [
            r"(?:Vergütung|Entgelt|Gesamtwert|Gesamtvergütung|Nettomiete|Miete|Lizenzgebühr|Pauschale|Auftragswert|Preis)[^.\n]{0,120}?(?:EUR|€|Euro)\s*(\d{1,3}(?:\.\d{3})*,\d{2})",
            r"(?:Vergütung|Entgelt|Gesamtwert|Gesamtvergütung|Nettomiete|Miete|Lizenzgebühr|Pauschale|Auftragswert|Preis)[^.\n]{0,120}?(\d{1,3}(?:\.\d{3})*,\d{2})\s*(?:EUR|€|Euro)",
            r"(?:fee|price|remuneration|consideration)[^.\n]{0,120}?(?:EUR|€)\s*(\d{1,3}(?:,\d{3})*\.\d{2})",
        ],
    )
    value = None
    if hit:
        cents = parse_amount_cents(hit[0].group(1))
        window = hit[2][max(0, hit[0].start() - 40) : hit[0].end() + 60].lower()
        period = (
            "year"
            if re.search(r"annual fee|jährlich|pro jahr|p\.\s?a\.|per annum|annual|je kalenderjahr", window)
            else ("month" if re.search(r"monatlich|pro monat|per month|monthly", window) else "total")
        )
        if cents:
            value = f"{cents}|{period}"
    out.append(_suggest("contract_value", hit, value, 0.8))

    # Governing law
    hit = _find(
        pages,
        [
            r"(?:Es gilt|unterliegt|Anwendbar ist)\s+(?:ausschließlich\s+)?(das Recht der Bundesrepublik Deutschland|deutsche[sm]? Recht|das Recht der Schweiz|schweizerische[sm]? Recht|österreichische[sm]? Recht|das Recht des Staates New York|niederländische[sm]? Recht)",
            r"governed by (?:and construed in accordance with )?the laws? of ([A-Za-z ]{3,40}?)(?:[.,]|\s+without)",
        ],
    )
    out.append(_suggest("governing_law", hit, _norm_law(hit[0].group(1)) if hit else None, 0.9))

    # Jurisdiction
    hit = _find(
        pages,
        [
            r"Gerichtsstand\s+(?:ist|für alle Streitigkeiten[^.]{0,80}?ist)\s+([A-ZÄÖÜ][a-zäöüß]+(?:\s+am\s+Main|\s+\(Schweiz\))?)",
            r"courts? of ([A-Z][a-zA-Z ]{2,30}?)(?:[.,]|\s+shall)",
        ],
    )
    out.append(_suggest("jurisdiction", hit, hit[0].group(1).strip() if hit else None, 0.85))
    return out
