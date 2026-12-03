# The dashboard went red because it read the clock

A public repo failed CI one day after every ship, and no code had changed.

The lab's README dashboard prints a streak: how many consecutive days an artifact shipped.
It computed that number against `date.today()`. Rendered on the ship date, the committed
block said 3 day streak. Rendered on 2026-12-04, the same ledger said 0 day streak, and CI
compares the committed text, so `render_readme.py --check` failed and the build went red on
a repo nobody had touched.

The fix is one idea: the dashboard is a record, not a clock read. The streak is now measured
to the last ship date in the ledger and labelled with it ("best 6, as of 2026-12-02"), so the
number describes what happened and cannot decay. The block renders byte identical whether the
clock says 2026-12-03 or 2027-01-15, and one of the 6 new tests swaps the date type for a
subclass whose `today()` raises, so a future wall clock read fails the suite instead of CI.

Limit: this only proves the render path. A ledger entry with a wrong date still renders a
wrong streak, and nothing here checks that a ship actually happened on the date it claims.

Code: https://github.com/peebee1/fintech-lab/commit/8f3135b
