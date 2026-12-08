from datetime import date

from app.domain.deadlines import Period, add_months, compute_notice_deadline
from app.domain.holidays import easter_sunday, is_business_day, previous_business_day, public_holidays


def test_easter() -> None:
    assert easter_sunday(2026) == date(2026, 4, 5)
    assert easter_sunday(2027) == date(2027, 3, 28)


def test_state_holidays() -> None:
    bw = public_holidays(2026, "BW")
    hh = public_holidays(2026, "HH")
    assert date(2026, 1, 6) in bw and date(2026, 1, 6) not in hh  # Heilige Drei Könige only in BW
    assert date(2026, 10, 31) in hh and date(2026, 10, 31) not in bw  # Reformationstag in HH
    assert date(2026, 12, 25) in bw and date(2026, 12, 25) in hh


def test_period_parse() -> None:
    assert (Period.parse("3M").amount, Period.parse("3M").unit) == (3, "M")
    assert (Period.parse("6W").amount, Period.parse("6W").unit) == (6, "W")
    assert (Period.parse("30D").amount, Period.parse("30D").unit) == (30, "D")


def test_month_end_preserved() -> None:
    assert add_months(date(2027, 3, 31), -1, keep_month_end=True) == date(2027, 2, 28)
    assert add_months(date(2027, 2, 28), 1, keep_month_end=True) == date(2027, 3, 31)


def test_notice_three_months_to_year_end() -> None:
    d = compute_notice_deadline(start=date(2026, 1, 1), end=date(2027, 12, 31), notice="3M", renewal_months=12, today=date(2027, 1, 10))
    assert d.term_end == date(2027, 12, 31)
    assert d.due_on == date(2027, 9, 30)  # month end kept
    assert d.send_by == d.due_on and is_business_day(d.send_by)


def test_notice_due_on_weekend_is_not_extended() -> None:
    # § 193 BGB does not extend notice periods: if the last day is a Sunday, send by the Friday before.
    d = compute_notice_deadline(start=date(2027, 2, 1), end=date(2028, 1, 31), notice="3M", renewal_months=0, today=date(2027, 6, 1))
    assert d.due_on == date(2027, 10, 31)
    assert d.send_by == date(2027, 10, 29)
    assert "§ 193" in d.explanation


def test_holiday_moves_send_by_back() -> None:
    # 1 May 2028 is a Monday holiday: send by Friday 28 April.
    assert previous_business_day(date(2028, 5, 1)) == date(2028, 4, 28)


def test_renewal_rolls_forward() -> None:
    d = compute_notice_deadline(start=date(2024, 1, 1), end=date(2025, 12, 31), notice="3M", renewal_months=12, today=date(2026, 11, 1))
    assert d.term_end == date(2027, 12, 31)
    assert d.due_on == date(2027, 9, 30)


def test_weeks_and_days() -> None:
    d = compute_notice_deadline(start=None, end=date(2027, 6, 30), notice="6W", renewal_months=0, today=date(2027, 1, 1))
    assert d.due_on == date(2027, 5, 19)
