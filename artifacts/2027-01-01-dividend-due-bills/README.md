# The register pays the seller, the contract pays the buyer

## Problem

A dividend belongs to whoever owned the shares before the ex-date. The paying
agent can only see the register: the accounts holding the shares on the record
date. Under T+1 the two agree for every trade that settles on time, and they
disagree for every delivery that fails.

Take a cum-dividend trade, executed one business day before the record date.
It settles on the record date, which is in time. If that delivery fails and
settles two days later, the seller is still on the register when it is struck
and receives the cash, while the buyer, who bought the dividend, receives
nothing. The claim the buyer holds against the seller is a due bill. The
register engine reports a clean payout either way: every holder is paid, the
cash sums to the declared amount, and nobody sees the error.

## Why it matters

On a synthetic T+1 book of 400 holders, 47,997 trades and 12 quarterly
dividends worth $354,000,000.00, an engine that pays the register leaves
$313,138.00 with 302 of the 400 recipients who are not entitled to it, 9 basis
points of the dividend. That number is exactly the net value of the 291 due
bills the engine never books.

The T+1 calendar is a second, larger trap. A paying agent that snapshots
positions the night before the record date, which was correct under T+2, drops
every trade from the last cum-dividend day: $1,193,892.00 mispaid across all
400 holders. An engine that reads the ex-date as the day before the record date
and pays ownership through then mispays $969,304.00 across 399 holders. Those
two errors exist even with zero failed deliveries ($974,344.00), which is why
the fail leak and the calendar leak have to be fixed separately.

## Design

### The book

- One synthetic security, 400 holders, 60,000,000 shares, 780 business days
  (2024-01-02 to 2026-12-28), 47,997 trades, 101,961,500 shares traded.
- 60 trades a day, plus 25 a day in the four business days before each record
  date. Trade quantity is lognormal around 2,000 shares.
- T+1 settlement: a trade settles the next business day. 5 percent of trades
  fail delivery and settle 2 to 12 business days later. All-or-nothing.
- 12 quarterly dividends, 44 cents to 56 cents a share, $354,000,000.00 in
  total. 2,473 deliveries fail, 291 of them on a cum-dividend trade whose
  settlement lands after the record date.
- The ex-dividend date is the record date. FINRA Rule 11140(b)(1), amended by
  SR-FINRA-2023-017 for T+1 and effective May 28, 2024, sets the ex-date of an
  ordinary cash dividend (under 25 percent of the security) to the record date.
  A trade one business day before the record date is therefore cum-dividend and
  settles on the record date; a trade on the record date is ex-dividend.

### The rules

```
contract entitlement = owned shares after every trade through record_day - 1
register             = settled shares after every delivery through record_day
due bill             = cum-dividend trade with settle_day > record_day
due bill obligation  = qty * dps, from the selling holder to the buying holder
```

Five policies, each scored against the contract entitlement:

| Policy | What it pays | What it misses |
|---|---|---|
| `register_only` | settled holders through the record date | failed cum-dividend deliveries |
| `night_before` | settled holders through the day before the record date | last cum-day trades and failed deliveries |
| `t2_entitlement` | owned shares through record_day - 2 | every last cum-day trade |
| `trade_date` | owned shares through record_day - 1 | nothing, but the broker fronts the cash |
| `due_bill_register` | register, plus due bills from failed deliveries | nothing |

### Decisions and tradeoffs

| Decision | Alternative | Why |
|---|---|---|
| Ex-date equals record date | Ex-date one day before (T+2) | FINRA 11140(b)(1) as amended for T+1; a T+2 model would misname the last cum day and misclassify every trade on it |
| Contract entitlement as the reference | Register as the reference | The register is the legal payer, the contract is the economic owner; scoring against the contract makes the due bill the measured gap between them |
| Whole-trade delivery fails | Partial deliveries | Keeps each register gap attributable to one trade; partial fails are a named extension |
| Per-holder netting of due bills | Gross obligations only | A paying agent nets what each holder owes and is owed within an event; both gross and net are printed |
| Weekday calendar, no holidays | Exchange holiday calendar | Holidays change dates, not the mechanism; stated under Limits |
| No interest or redemption clock on due bills | Due bill float priced | The artifact measures who is owed, not when it is paid |

### The identity

For every holder and every dividend:

```
entitled = register + due_bill_receivable - due_bill_payable
```

This is the whole claim. Both sides are computed independently by replaying the
trade book, and the difference counts holder-event breaks. The bench also checks
that entitled and register each sum to shares outstanding for every event, that
every policy pays out the declared amount to the cent, and that overpayments
equal underpayments for every policy.

## Run

```
cd artifacts/2027-01-01-dividend-due-bills
PYTHONPATH=. uv run --project ../.. python -m duebill.cli bench
```

From the repo root, tests: `uv run pytest artifacts/2027-01-01-dividend-due-bills`.
32 tests, deterministic, no network, no wall clock. The full bench takes under
a second.

## Results

### The register leak

| Policy | Misallocated | Share of dividend | Wrong recipients | Holder-events | Worst recipient | Cash advanced |
|---|---:|---:|---:|---:|---:|---:|
| register_only | $313,138.00 | 9 bp | 302 | 540 | $9,500.00 | $0.00 |
| night_before | $1,193,892.00 | 34 bp | 400 | 2,018 | $16,328.00 | $0.00 |
| t2_entitlement | $969,304.00 | 27 bp | 399 | 1,690 | $7,904.00 | $0.00 |
| trade_date | $0.00 | 0 bp | 0 | 0 | $0.00 | $323,682.00 |
| due_bill_register | $0.00 | 0 bp | 0 | 0 | $0.00 | $0.00 |

Wrong recipients counts distinct holders across the 12 events; holder-events
counts each holder-event in which a holder was paid the wrong amount.

- The register engine misallocates $313,138.00 on every dividend between
  $13,340.00 and $38,116.00, across 34 to 71 of the 400 holders each quarter.
  Every dollar of it is a failed delivery.
- Snapshotting the register the night before the record date misallocates
  $1,193,892.00, 3.8 times the register leak, across 158 to 184 holders per
  dividend. That is the T+2 habit meeting a T+1 book.
- Pricing the ex-date a day early misallocates $969,304.00. It pays the wrong
  side of every last cum-day trade, whether or not the delivery fails.

### The due bill ledger

- 291 failed cum-dividend deliveries crossed a record date.
- Gross due bills: $323,682.00, 9 basis points of the dividend.
- Per-holder netting: 269 payments, $313,138.00 moved, saving $10,544.00.
- Net due bill dollars equal the register engine's misallocated $313,138.00 to
  the cent. Gross obligations exceed net dollars because a holder that both
  bought and sold across a failed delivery nets the two legs.

### The control

The fail rate sweep rebuilds the book at 0, 2, 5 and 10 percent:

| Fail rate | Failed | Due bills | Register only | Night before | T+2 entitlement | Due bill register |
|---:|---:|---:|---:|---:|---:|---:|
| 0.00 | 0 | $0.00 (0) | $0.00 | $974,344.00 | $974,344.00 | $0.00 |
| 0.02 | 964 | $108,630.00 (108) | $108,234.00 | $1,054,346.00 | $970,778.00 | $0.00 |
| 0.05 | 2,473 | $323,682.00 (291) | $313,138.00 | $1,193,892.00 | $969,304.00 | $0.00 |
| 0.10 | 4,871 | $578,526.00 (547) | $539,724.00 | $1,397,532.00 | $976,382.00 | $0.00 |

At zero fails the register engine misallocates exactly nothing, which proves
the register leak is the failed delivery class and nothing else. The last cum-day
error stays at $974,344.00 with zero fails: it is a calendar bug, not a
settlement bug. At zero fails `night_before` and `t2_entitlement` print the same
number because both reduce to ownership through record_day - 2 when every
delivery settles on time.

### Reconciliation

All invariants are zero across 400 holders and 12 events (4,800 holder-events):

- `due_bill_identity_breaks`: 0
- `share_conservation_breaks`: 0
- `paid_conservation_breaks`: 0
- `over_under_breaks`: 0
- `non_failed_crossing_trades`: 0
- `due_bill_register_residual_cents`: 0
- `trade_date_residual_cents`: 0

The bench writes `results/summary.json` and `results/summary.md`; every figure
above is in them and `tools/repro.py` re-derives both files byte for byte.

## Limits

- Synthetic data. One security, one book, one seed; failures are drawn
  independently per trade at 5 percent, which is a stress setting and not a
  measure of real fails (the sweep shows the shape from 0 to 10).
- Weekday calendar only: no exchange holidays, so a few record dates fall on
  dates a real market would move.
- All-or-nothing delivery fails. Partial deliveries would split one trade into a
  settled part and a failed part and add a second gap class.
- No buy-ins or trade cancellations after the record date. A cancelled
  cum-dividend trade would move entitlement back to the seller, which this book
  does not model.
- Due bills are assumed collected in full, with no redemption date, interest or
  seller credit risk.
- Per-holder netting assumes the paying agent sees every obligation of a holder
  within one event, which is true here and is an assumption for omnibus layers.
- 19 failed deliveries are still open at the end of the horizon; they are counted
  where they fall and their later settlement is not simulated.
- Each row of the fail-rate sweep is a separate book from the same seed and
  generator, so the trade streams differ slightly (47,998 trades at 0 percent,
  47,997 at 5 percent). The rows are not one book relabelled.
- No withholding tax, no return of capital, no stock dividends or splits.

## Next

- Partial fails and buy-ins: cancelled trades revert entitlement, which turns a
  due bill into a claim on the seller only if the trade still stands.
- Due bill redemption date and float: what the broker advances and for how long.
- Stock splits and stock dividends, where FINRA 11140(b)(2) moves the ex-date to
  the first business day after the payable date, a different calendar again.
- Omnibus layers: holder-level entitlement versus street-name due bills.
