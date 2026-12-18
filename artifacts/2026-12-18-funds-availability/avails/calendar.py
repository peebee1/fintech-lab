"""Regulation CC (12 CFR Part 229) business days and deposit cutoff timing.

The calendar is 12 CFR 229.2(g): weekends and ten named holidays, with the next
Monday excluded only when one of the four fixed dates falls on a Sunday. The
regulation's own list does not name Juneteenth and does not move a Saturday
holiday to Friday, so neither does this model.
"""

from __future__ import annotations

from datetime import date, timedelta

CUTOFF_MINUTE = 14 * 60  # a 14:00 local cutoff, an assumption


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    last = (date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def holidays(year: int) -> set[date]:
    return {
        date(year, 1, 1),
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        _last_weekday(year, 5, 0),
        date(year, 7, 4),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 10, 0, 2),
        date(year, 11, 11),
        _nth_weekday(year, 11, 3, 4),
        date(year, 12, 25),
    }


def is_business_day(day: date) -> bool:
    if day.weekday() >= 5 or day in holidays(day.year):
        return False
    prior = day - timedelta(days=1)
    return not (
        prior.weekday() == 6 and (prior.month, prior.day) in {(1, 1), (7, 4), (11, 11), (12, 25)}
    )


def on_or_after(day: date) -> date:
    while not is_business_day(day):
        day += timedelta(days=1)
    return day


def next_business_day(day: date) -> date:
    return on_or_after(day + timedelta(days=1))


def add_business_days(day: date, n: int) -> date:
    """The date n business days after day; day 0 is the deposit banking day."""
    if n < 0:
        raise ValueError("n must be non-negative")
    current = day if is_business_day(day) else on_or_after(day)
    for _ in range(n):
        current = next_business_day(current)
    return current


def business_days_between(start: date, n: int) -> tuple[date, ...]:
    days: list[date] = []
    current = on_or_after(start)
    for _ in range(n):
        days.append(current)
        current = next_business_day(current)
    return tuple(days)


def banking_day(day: date, minute: int, cutoff: int = CUTOFF_MINUTE) -> date:
    if is_business_day(day) and minute < cutoff:
        return day
    return on_or_after(day + timedelta(days=1))
