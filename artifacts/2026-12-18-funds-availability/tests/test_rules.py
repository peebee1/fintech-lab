"""Regulation CC schedule rules: tranches, caps, exceptions and eligibility."""

from __future__ import annotations

from datetime import date

from avails.book import Account
from avails.rules import (
    CheckItem, FIRST_DAY_CENTS, LARGE_DEPOSIT_CENTS, group_schedule, is_new_account,
    overdraft_eligible, screen_signal, split_cents, subtract_months,
)


def acct(negative_days=(), prior_returns=0):
    return Account(1, date(2024, 1, 2), "prime", 1.0, prior_returns, tuple(negative_days))


def test_split_cents_sums_exactly_and_is_deterministic():
    assert split_cents(100, [1, 1, 1]) == [34, 33, 33]
    parts = split_cents(27_500, [60_000, 80_000])
    assert sum(parts) == 27_500 and parts == split_cents(27_500, [60_000, 80_000])
    assert sum(split_cents(LARGE_DEPOSIT_CENTS, [1, 2, 3, 4])) == LARGE_DEPOSIT_CENTS
    assert split_cents(0, [1, 2]) == [0, 0]


def test_base_schedule_by_check_kind_and_allowance_aggregation():
    out, notice, invoked = group_schedule([CheckItem(1, "official_check", 100_000)], new_account=False)
    assert out[1] == ((1, 100_000),) and not notice and invoked is None
    for kind, final_day in (("local_check", 2), ("nonlocal_check", 5)):
        out, _, _ = group_schedule([CheckItem(2, kind, 100_000)], new_account=False)
        assert out[2] == ((1, FIRST_DAY_CENTS), (final_day, 100_000 - FIRST_DAY_CENTS))
    out, _, _ = group_schedule([CheckItem(3, "local_check", 20_000)], new_account=False)
    assert out[3] == ((1, 20_000),)

    items = [CheckItem(1, "local_check", 60_000), CheckItem(2, "local_check", 80_000)]
    out, _, _ = group_schedule(items, new_account=False)
    assert sum(a for tr in out.values() for d, a in tr if d == 1) == FIRST_DAY_CENTS
    assert all(sum(a for _, a in out[i.id]) == i.amount_cents for i in items)
    other, _, _ = group_schedule([CheckItem(3, "local_check", 60_000)], new_account=False)
    assert other[3][0] == (1, FIRST_DAY_CENTS)
    mixed, _, _ = group_schedule(
        [CheckItem(4, "official_check", 500_000), CheckItem(5, "local_check", 100_000)],
        new_account=False,
    )
    assert mixed[4] == ((1, 500_000),) and mixed[5][0] == (1, FIRST_DAY_CENTS)


def test_new_account_rule_and_thirty_day_boundary():
    items = [CheckItem(1, "local_check", 400_000), CheckItem(2, "nonlocal_check", 600_000)]
    out, notice, invoked = group_schedule(items, new_account=True)
    assert not notice and invoked is None
    assert sum(a for tr in out.values() for d, a in tr if d == 1) == LARGE_DEPOSIT_CENTS
    assert sum(a for tr in out.values() for d, a in tr if d == 9) == 1_000_000 - LARGE_DEPOSIT_CENTS
    for item in items:
        assert sum(a for _, a in out[item.id]) == item.amount_cents
        assert {d for d, _ in out[item.id]} <= {1, 9}
    opened = date(2026, 1, 5)
    assert is_new_account(opened, date(2026, 2, 3))
    assert not is_new_account(opened, date(2026, 2, 4))
    assert not is_new_account(opened, date(2026, 1, 4))


def test_large_deposit_exception_extends_only_the_excess():
    cases = [
        ("local_check", ((1, 27_500), (2, LARGE_DEPOSIT_CENTS - 27_500), (7, 1_000_000 - LARGE_DEPOSIT_CENTS))),
        ("nonlocal_check", ((1, 27_500), (5, LARGE_DEPOSIT_CENTS - 27_500), (11, 1_000_000 - LARGE_DEPOSIT_CENTS))),
        ("official_check", ((1, LARGE_DEPOSIT_CENTS), (7, 1_000_000 - LARGE_DEPOSIT_CENTS))),
        ("on_us_check", ((1, LARGE_DEPOSIT_CENTS), (2, 1_000_000 - LARGE_DEPOSIT_CENTS))),
    ]
    for kind, expected in cases:
        out, notice, invoked = group_schedule(
            [CheckItem(1, kind, 1_000_000)], new_account=False, invoke_large=True
        )
        assert out[1] == expected and notice and invoked == "large", kind
    out, notice, invoked = group_schedule(
        [CheckItem(4, "local_check", 600_000)], new_account=False, invoke_large=True
    )
    assert not notice and invoked is None
    assert out[4] == ((1, FIRST_DAY_CENTS), (2, 600_000 - FIRST_DAY_CENTS))

    items = [CheckItem(1, "local_check", 400_000), CheckItem(2, "nonlocal_check", 400_000)]
    out, notice, invoked = group_schedule(items, new_account=False, invoke_large=True)
    assert notice and invoked == "large"
    assert sum(a for tr in out.values() for d, a in tr if d == 1) == FIRST_DAY_CENTS
    assert sum(a for tr in out.values() for d, a in tr if d in (7, 11)) == 800_000 - LARGE_DEPOSIT_CENTS
    assert all(sum(a for _, a in out[i.id]) == i.amount_cents for i in items)


def test_repeated_overdraft_exception_and_new_account_priority():
    items = [CheckItem(1, "local_check", 100_000), CheckItem(2, "nonlocal_check", 200_000)]
    out, notice, invoked = group_schedule(
        items, new_account=False, overdraft_eligible=True, invoke_overdraft=True
    )
    assert notice and invoked == "overdraft"
    assert out[1] == ((7, 100_000),) and out[2] == ((11, 200_000),)
    out, notice, invoked = group_schedule(
        items, new_account=False, overdraft_eligible=False, invoke_overdraft=True
    )
    assert not notice and invoked is None
    first, second = split_cents(FIRST_DAY_CENTS, [100_000, 200_000])
    assert out[1] == ((1, first), (2, 100_000 - first))
    assert out[2] == ((1, second), (5, 200_000 - second))
    out, notice, invoked = group_schedule(
        [CheckItem(1, "local_check", 300_000)], new_account=True,
        overdraft_eligible=True, invoke_overdraft=True,
    )
    assert out[1] == ((1, 300_000),) and not notice and invoked is None


def test_group_schedule_rejects_invalid_input():
    for bad in ([], [CheckItem(1, "cash_teller", 100)], [CheckItem(1, "local_check", 0)]):
        try:
            group_schedule(bad, new_account=False)
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad!r}")


def test_repeated_overdraft_eligibility_thresholds_and_window():
    day = date(2026, 1, 5)
    recent = [date(2025, 8, 1), date(2025, 8, 15), date(2025, 9, 1),
              date(2025, 9, 15), date(2025, 10, 1), date(2025, 10, 15)]
    assert overdraft_eligible(acct([(d, 5_000) for d in recent]), day)
    assert not overdraft_eligible(acct([(d, 5_000) for d in recent[:5]]), day)
    two_big = [(recent[0], LARGE_DEPOSIT_CENTS), (recent[1], LARGE_DEPOSIT_CENTS)]
    assert overdraft_eligible(acct(two_big), day)
    assert not overdraft_eligible(acct([(recent[0], LARGE_DEPOSIT_CENTS)] + [(d, 5_000) for d in recent[1:5]]), day)
    old = [(date(2025, 3, 1 + i), 5_000) for i in range(6)]
    assert not overdraft_eligible(acct(old), day)
    window_start = subtract_months(day, 6)
    assert window_start == date(2025, 7, 5)
    assert subtract_months(date(2026, 3, 31), 1) == date(2026, 2, 28)
    at_start = [(window_start, 1_000)] + [(date(2025, 12, 1 + i), 1_000) for i in range(5)]
    assert overdraft_eligible(acct(at_start), day)
    before = [(date(2025, 7, 4), 1_000)] + [(date(2025, 12, 1 + i), 1_000) for i in range(5)]
    assert not overdraft_eligible(acct(before), day)
    same_day = [(day, 1_000)] + [(date(2025, 12, 1 + i), 1_000) for i in range(5)]
    assert not overdraft_eligible(acct(same_day), day)


def test_screen_signal_uses_only_observable_account_fields():
    day = date(2026, 1, 5)
    assert screen_signal(acct([], prior_returns=1), day)
    assert not screen_signal(acct([(date(2025, 12, 1), 1_000)], prior_returns=0), day)
    two = [(date(2025, 12, 1), 1_000), (date(2025, 12, 2), 1_000)]
    assert screen_signal(acct(two, prior_returns=0), day)
