"""Notice deadlines for contracts, following the BGB rules on periods (§§ 186 to 193).

Rules applied (and covered by tests):
* A notice period counted back from the end of the term ends on the day that corresponds by number to the
  term end (§ 188 Abs. 2 BGB applied backwards); if that day does not exist, the last day of that month (§ 188 Abs. 3).
  A term ending on the last day of a month gives the last day of the earlier month ("zum Monatsende").
* Weeks: the same weekday n weeks earlier; days: n days earlier.
* § 193 BGB does NOT move a notice period to the next working day (the period protects the recipient; BGH, Urteil
  vom 17.02.2005, III ZR 172/04). So the legal last day stays, and we add a recommended "send by" date: the last
  working day on or before it, because a letter cannot be expected to arrive on a Sunday or a holiday.
* Automatic renewal: if the term ended without notice, the contract runs on in renewal periods; we roll the term
  forward until it ends on or after today.

The model never computes dates. It only suggests the raw values, which a person confirms.
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from .holidays import is_business_day, previous_business_day

_PERIOD = re.compile(r"^(\d{1,3})([DWM])$")


@dataclass(frozen=True)
class Period:
    amount: int
    unit: str  # D, W, M

    @classmethod
    def parse(cls, value: str) -> "Period":
        m = _PERIOD.match(value.strip().upper())
        if not m:
            raise ValueError(f"Ungültige Frist: {value!r} (erwartet z. B. 3M, 6W, 30D)")
        amount = int(m.group(1))
        if amount <= 0:
            raise ValueError("Frist muss größer als 0 sein")
        return cls(amount, m.group(2))

    def __str__(self) -> str:
        return f"{self.amount}{self.unit}"

    def describe(self, lang: str = "de") -> str:
        names = {
            "de": {"D": ("Tag", "Tage"), "W": ("Woche", "Wochen"), "M": ("Monat", "Monate")},
            "en": {"D": ("day", "days"), "W": ("week", "weeks"), "M": ("month", "months")},
        }[lang]
        one, many = names[self.unit]
        return f"{self.amount} {one if self.amount == 1 else many}"


def _is_month_end(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def add_months(d: date, months: int, keep_month_end: bool = True) -> date:
    """Shift by whole months; a missing day becomes the last day of the month (§ 188 Abs. 3 BGB)."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    last = calendar.monthrange(year, month)[1]
    if keep_month_end and _is_month_end(d):
        return date(year, month, last)
    return date(year, month, min(d.day, last))


def notice_due(term_end: date, period: Period) -> date:
    """Last day on which the notice must be received so that the contract ends at `term_end`."""
    if period.unit == "D":
        return term_end - timedelta(days=period.amount)
    if period.unit == "W":
        return term_end - timedelta(weeks=period.amount)
    return add_months(term_end, -period.amount)


def current_term_end(start: date | None, end: date, renewal_months: int | None, today: date) -> date:
    """The end of the running term, rolled forward through automatic renewals that already happened."""
    if not renewal_months or renewal_months <= 0:
        return end
    term_end = end
    guard = 0
    while term_end < today and guard < 600:
        term_end = add_months(term_end, renewal_months)
        guard += 1
    return term_end


@dataclass(frozen=True)
class NoticeDeadline:
    term_end: date
    due_on: date
    send_by: date
    explanation: str


def compute_notice_deadline(
    *,
    start: date | None,
    end: date,
    notice: str,
    renewal_months: int | None,
    today: date,
    state: str = "BW",
    extra_holidays: frozenset[date] = frozenset(),
) -> NoticeDeadline:
    period = Period.parse(notice)
    term_end = current_term_end(start, end, renewal_months, today)
    due = notice_due(term_end, period)
    # If the deadline for this term already passed and the contract renews, the next chance is the following term.
    if due < today and renewal_months:
        term_end = add_months(term_end, renewal_months)
        due = notice_due(term_end, period)
    send_by = previous_business_day(due, state, extra_holidays)
    parts = [
        f"Laufzeitende {term_end:%d.%m.%Y}, Kündigungsfrist {period.describe()}: Zugang spätestens am {due:%d.%m.%Y} (§ 188 BGB).",
    ]
    if send_by != due:
        parts.append(
            f"Der {due:%d.%m.%Y} ist kein Werktag. § 193 BGB verlängert Kündigungsfristen nicht, daher Versand bis {send_by:%d.%m.%Y} empfohlen."
        )
    if renewal_months:
        parts.append(f"Ohne Kündigung verlängert sich der Vertrag um {renewal_months} Monate.")
    return NoticeDeadline(term_end=term_end, due_on=due, send_by=send_by, explanation=" ".join(parts))


def reminder_due(deadline_send_by: date, stages: list[int], today: date) -> list[int]:
    """Which reminder stages (days before) are due today or overdue and should be sent once."""
    left = (deadline_send_by - today).days
    return [s for s in sorted(stages, reverse=True) if left <= s]


def business_days_between(a: date, b: date, state: str = "BW") -> int:
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if is_business_day(d, state):
            n += 1
    return n
