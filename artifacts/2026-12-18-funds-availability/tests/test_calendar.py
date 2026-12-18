"""Business day calendar and cutoff tests, pinned to 12 CFR 229.2(g)."""

from __future__ import annotations

from datetime import date

from avails import calendar as cal


def test_named_holidays_weekends_and_juneteenth():
    for day in (
        date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 5, 25),
        date(2026, 7, 4), date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11),
        date(2026, 11, 26), date(2026, 12, 25), date(2026, 1, 3), date(2026, 1, 4),
    ):
        assert not cal.is_business_day(day), day
    # 229.2(g) does not name Juneteenth; a Saturday July 4 does not move to Friday.
    assert cal.is_business_day(date(2026, 6, 19))
    assert cal.is_business_day(date(2026, 7, 3))


def test_sunday_fixed_holiday_excludes_the_monday():
    assert date(2027, 7, 4).weekday() == 6
    assert not cal.is_business_day(date(2027, 7, 5))
    assert cal.is_business_day(date(2027, 7, 6))
    assert date(2022, 12, 25).weekday() == 6
    assert not cal.is_business_day(date(2022, 12, 26))


def test_business_day_arithmetic_skips_weekends_and_holidays():
    assert cal.add_business_days(date(2026, 1, 2), 1) == date(2026, 1, 5)
    assert cal.add_business_days(date(2026, 1, 16), 1) == date(2026, 1, 20)
    assert cal.next_business_day(date(2026, 1, 16)) == date(2026, 1, 20)
    week = cal.business_days_between(date(2026, 1, 2), 5)
    assert week == (date(2026, 1, 2), date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7), date(2026, 1, 8))
    assert len({d.weekday() for d in cal.business_days_between(date(2026, 1, 1), 30)}) <= 5


def test_cutoff_and_non_banking_days():
    monday = date(2026, 1, 5)
    assert cal.banking_day(monday, 13 * 60 + 59) == monday
    assert cal.banking_day(monday, 14 * 60) == date(2026, 1, 6)
    assert cal.banking_day(date(2026, 1, 9), 14 * 60) == date(2026, 1, 12)
    assert cal.banking_day(date(2026, 1, 16), 14 * 60) == date(2026, 1, 20)
    assert cal.banking_day(date(2026, 1, 3), 9 * 60) == date(2026, 1, 5)
    assert cal.banking_day(date(2026, 1, 19), 9 * 60) == date(2026, 1, 20)
