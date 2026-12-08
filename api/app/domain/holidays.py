"""German public holidays per Bundesland, computed from the rules (no external data needed).

Only the states the demo tenants use are complete (BW, BY, NW, NI, HE, BE); others fall back to the nationwide days.
"""

from datetime import date, timedelta
from functools import lru_cache


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm (Meeus/Jones/Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


@lru_cache(maxsize=256)
def public_holidays(year: int, state: str = "BW") -> dict[date, str]:
    e = easter_sunday(year)
    days: dict[date, str] = {
        date(year, 1, 1): "Neujahr",
        e - timedelta(days=2): "Karfreitag",
        e + timedelta(days=1): "Ostermontag",
        date(year, 5, 1): "Tag der Arbeit",
        e + timedelta(days=39): "Christi Himmelfahrt",
        e + timedelta(days=50): "Pfingstmontag",
        date(year, 10, 3): "Tag der Deutschen Einheit",
        date(year, 12, 25): "1. Weihnachtstag",
        date(year, 12, 26): "2. Weihnachtstag",
    }
    if state in {"BW", "BY", "ST"}:
        days[date(year, 1, 6)] = "Heilige Drei Könige"
    if state in {"BW", "BY", "HE", "NW", "RP", "SL"}:
        days[e + timedelta(days=60)] = "Fronleichnam"
    if state in {"BW", "BY", "NW", "RP", "SL"}:
        days[date(year, 11, 1)] = "Allerheiligen"
    if state in {"BB", "MV", "SN", "ST", "TH", "HB", "HH", "NI", "SH"}:
        days[date(year, 10, 31)] = "Reformationstag"
    if state == "BE":
        days[date(year, 3, 8)] = "Internationaler Frauentag"
    return days


def is_business_day(d: date, state: str = "BW", extra: frozenset[date] = frozenset()) -> bool:
    return d.weekday() < 5 and d not in public_holidays(d.year, state) and d not in extra


def previous_business_day(d: date, state: str = "BW", extra: frozenset[date] = frozenset()) -> date:
    while not is_business_day(d, state, extra):
        d -= timedelta(days=1)
    return d


def next_business_day(d: date, state: str = "BW", extra: frozenset[date] = frozenset()) -> date:
    while not is_business_day(d, state, extra):
        d += timedelta(days=1)
    return d
