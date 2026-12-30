# A wash sale rule that looks forward only misses the 30 days before the sale

## Problem

A loss on a stock sale is disallowed when substantially identical stock is acquired
in a 61 day window: 30 days before the sale and 30 days after it (IRC section 1091).
The disallowed loss is not gone. It is added to the basis of the replacement shares,
and their holding period includes the holding period of the shares sold. If the
replacement is bought inside an IRA, the loss is disallowed with no basis step up
at all: it is gone for good.

Most of the code that ships against this rule models it as a question: did the
taxpayer buy the stock back after the sale? That question misses three things.
It ignores the 30 days before the sale, which is where a dividend reinvestment or an
add-on purchase sits. It cannot express a partial replacement, where 40 of 100 shares
came back. And a broker's own system cannot see the other account, so the IRA
purchase that permanently kills the deduction is invisible to it.

This bench implements the rule as a lot ledger and scores seven wrong versions of it
against a synthetic book where every sale carries a labelled replacement class, so
each policy fails at exactly one rule and the dollars are the policy's own.

## Why it matters

On 400 synthetic taxpayers, 3,932 sales and $92,183,565.66 of stock sold over three
years, unadjusted realized losses are $7,411,468.27. The statutory engine disallows
$4,374,614.68 of that, 59.02 percent, across 1,533 sales and 224,836 shares.

- A forward-only engine leaves the entire prior window deductible: $468,053.10 of
  prior purchases and $21,796.30 of dividend reinvestment, $489,849.40 in all,
  11.2 percent of what the rule disallows.
- An engine that only disallows a full replacement flags 1 of 323 partial
  replacements and misses $666,637.00, 15.24 percent of the disallowance.
- An engine that sees the taxable account only allows every IRA replacement:
  $606,039.21 of permanently lost loss reported as deductible, $247,264.00 of tax.
- An engine that disallows the loss but forgets the basis step up drops
  $3,018,909.58 of basis and reports $1,454,328.19 more taxable income over the
  three years, $593,365.90 of tax, for a loss the law defers rather than destroys.
- The holding period tack reclassifies 639 sales and moves $1,045,891.36 of net
  result from the short-term column into the long-term column. This bench reports
  that shift and does not price it (see Limits).

Of the $4,374,614.68 disallowed, $2,357,730.21 comes back through a higher basis on
a later sale inside the horizon, $1,410,845.26 is still sitting in open lots at the
end, and $606,039.21 is permanent.

## Design

### The book

- 400 taxpayers, 24 synthetic securities, 756 business days (2023-01-03 to 2025-11-25).
- 9,516 trades: 5,584 buys, 3,932 sells, 827,497 shares sold, $92,183,565.66.
- Each taxpayer holds 4 securities and trades them as position cycles: buy, sell
  the lots older than 40 days, then replace the position or not.
- Every sale is generated with one replacement class: `wait` (no replacement),
  `same_day`, `partial` (25, 50 or 75 percent of the sold shares), `late` (22 to 30
  days after), `ira` (replacement bought inside the IRA), `prior` (an add-on
  purchase 15 days before the sale, left unsold), or `drip` (a small reinvestment
  lot 15 days before the sale, 2 to 12 shares).
- The generator keeps its own lot ledger and labels each sale with the shares it
  placed in the window. Sales on one taxpayer and security are at least 110 days
  apart, so windows never overlap and the label is exact: a test recomputes it from
  the flat trade list alone.

### The engine

```
window            = sale day - 30 .. sale day + 30      (both halves)
realized loss     = sum over FIFO lots sold of (sale price - lot basis) * shares
replacement       = acquisitions in window, earliest first, capacity used once
disallowed        = matched shares * the sold lot's loss per share
replacement basis = replacement basis + loss per share     (taxable account)
replacement hold  = earlier of the two holding starts      (matched shares)
IRA replacement   = disallowed, no basis change
```

Lot consumption is FIFO, replacement matching is earliest acquisition first, and a
matched replacement lot is split: the matched shares carry the higher basis and the
tacked holding start, the rest keep theirs. A share acquired in the window and sold
in the same sale cannot replace itself. Long term means held 365 days or more.
The fixture tests pin each of these on a hand built ledger.

### The policies

| Policy id | The one rule it changes |
|---|---|
| `ignore` | No wash sale rule at all |
| `forward_only` | Window is day 0 to day 30; the prior 30 days are not searched |
| `whole_only` | Disallows only when replacement shares cover every share sold |
| `ira_blind` | Sees the taxable account only; IRA acquisitions are invisible |
| `no_basis_add` | Disallows the loss, never adds it to the replacement basis |
| `no_tack` | Adds basis, does not tack the holding period |
| `ira_as_deferred` | Treats an IRA replacement as deferred basis it will never use |
| `statutory` | Full rule |

### Decisions and tradeoffs

| Decision | Choice | What it costs | Why not the alternative |
|---|---|---|---|
| Day grid | Business days, 756 sessions | The 30 day window is 30 sessions, about six weeks, not 30 calendar days | Prices are only defined on sessions; a calendar grid would need weekend prices |
| Substantially identical | Same security id only | Options, ETFs, convertible bonds and pairs are not candidates | A similarity rule needs a spec and a citation; same id is the unambiguous core |
| Lot consumption | First in, first out | Specific identification would sell the highest basis lot and change every number | FIFO is one deterministic rule; specific id needs elections and a taxpayer choice |
| Replacement matching | Earliest acquisition first, capacity consumed once | The IRS does not prescribe an order; another engine allocates differently on multiple lots | Earliest first is the most conservative and is pinned in fixtures |
| Partial replacement | Per sold lot, loss per share times matched shares | Mixed loss and gain lots allocate to the loss lot first | Pro rata across all sold shares would disallow a slice of a gain |
| IRA rule | Permanent disallowance, no basis step up | Roth and traditional IRAs treated alike; distributions not modelled | This is the rule that makes the taxable-only defect expensive |
| Tax | One flat 40.8 percent rate on net realized result | Long and short term are not priced apart; no $3,000 loss cap | The wide spread between the ladder rows is basis, not rate; see Limits |
| Book | Labeled replacement classes, disjoint windows | The class mix is a generator choice, not a survey | An injected label is the only ground truth available without real 1099-Bs |
| Policy execution | Each policy runs its own lot ledger | Later classes differ by a basis path effect, so totals are not a clean subtraction | Freezing one loss schedule would hide that a dropped basis step up changes later gains |

## Run

```
cd artifacts/2026-12-30-wash-sales
PYTHONPATH=$PWD uv run --project ../.. python -m wash.cli bench
```

Writes `results/summary.json` and `results/summary.md` in about 0.2 seconds.
Standard library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-30-wash-sales
```

30 tests pass in about 0.8 seconds. `tools/gate.py` runs the suite twice and
re-derives both results files with the committed command.

## Results

Measured on the committed book, seed 20261230. Full generated tables are in
`results/summary.md`.

### Policy ladder

Flat 40.8 percent rate on net realized result. Extra tax is against the statutory
engine.

| Policy | Disallowed | Permanent | Basis dropped | Sales flagged | Net taxable | Tax | Extra tax |
|---|---|---|---|---|---|---|---|
| No wash sale rule | $0.00 | $0.00 | $0.00 | 0 | $2,210,132.10 | $901,733.90 | -$822,888.86 |
| Forward only | $3,788,875.74 | $595,723.74 | $0.00 | 1,116 | $3,931,857.48 | $1,604,197.85 | -$120,424.91 |
| Whole replacement only | $3,012,277.05 | $575,723.86 | $0.00 | 777 | $3,640,158.77 | $1,485,184.78 | -$239,437.98 |
| Taxable account only | $3,768,575.47 | $0.00 | $0.00 | 1,379 | $3,620,977.36 | $1,477,358.76 | -$247,264.00 |
| No basis step up | $3,471,212.66 | $452,303.08 | $3,018,909.58 | 1,335 | $5,681,344.76 | $2,317,988.66 | +$593,365.90 |
| No holding tack | $4,374,614.68 | $606,039.21 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | $0.00 |
| IRA as deferred basis | $4,374,614.68 | $0.00 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | $0.00 |
| Statutory | $4,374,614.68 | $606,039.21 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | ground truth |

### Where the disallowed loss comes from

Statutory engine, by injected class.

| Class | Sales | Loss sales | Replacement shares | Matched | Disallowed | Share |
|---|---|---|---|---|---|---|
| wait | 1,345 | 795 | 0 | 0 | $0.00 | 0.00% |
| same_day | 737 | 441 | 86,522 | 86,522 | $1,680,241.37 | 38.41% |
| partial | 549 | 323 | 35,008 | 35,008 | $666,637.00 | 15.24% |
| late | 378 | 233 | 47,492 | 47,492 | $931,847.70 | 21.30% |
| ira | 294 | 154 | 31,190 | 31,190 | $606,039.21 | 13.85% |
| prior | 403 | 238 | 23,668 | 23,668 | $468,053.10 | 10.70% |
| drip | 226 | 144 | 956 | 956 | $21,796.30 | 0.50% |

### Where the broken rules land

| Policy | Class | Statutory | Policy | Detection |
|---|---|---|---|---|
| Forward only | prior | $468,053.10 | $0.00 | 0 of 238 sales |
| Forward only | drip | $21,796.30 | $0.00 | 0 of 144 sales |
| Whole replacement only | partial | $666,637.00 | $1.09 | 1 of 323 sales |
| Taxable account only | ira | $606,039.21 | $0.00 | 0 of 154 sales |

The other classes differ under those policies only through the basis path: a policy
that allows more loss carries a lower basis on the later lots. The largest such
difference is $42,110.40 on the same_day class under forward only, 2.5 percent of
that class, which its rule treats exactly as the statutory engine does.

### Where the disallowed loss goes

| Bucket | Dollars | Share of disallowed |
|---|---|---|
| Recovered by a later sale inside the horizon | $2,357,730.21 | 53.90% |
| Still in open lots at the end | $1,410,845.26 | 32.25% |
| Permanently disallowed in an IRA | $606,039.21 | 13.85% |
| Total disallowed | $4,374,614.68 | 100.00% |

Reconciliation, computed from two independent runs: statutory net taxable
$4,227,016.57 minus the no-rule net taxable $2,210,132.10 equals $2,016,884.47,
which is exactly the open lots $1,410,845.26 plus the permanent IRA loss
$606,039.21. The recovered half cancels because the higher basis is used inside the
horizon. Dropping the basis step up raises net taxable by $1,454,328.19 instead,
because it never recovers either bucket.

### Holding period tack

| Policy | Net long-term | Net short-term | Sales reclassified |
|---|---|---|---|
| No holding tack | $941,559.58 | $3,285,456.99 | 0 |
| Statutory | -$104,331.78 | $4,331,348.35 | 639 |

Tacking turns 639 later sales long-term; because the book's later results are mostly
losses, the shift moves $1,045,891.36 of net result from the short-term column to the
long-term column. In this book the tack costs tax at a short-term rate, which is the
opposite of the usual story about holding periods; it is arithmetic on a loss-heavy
book, and it is reported as a classification shift, not a tax number.

### Invariants and controls

- 8 policy runs, 0 breaks in the disallowed identity (disallowed = basis added +
  permanent + dropped), 0 in the basis identity (basis added = recovered + open),
  0 across the reconciled net taxable, 0 economic realized total mismatches across
  policies, and the no-rule run's net taxable equals the book's gains minus losses
  to the cent.
- 3,932 of 3,932 sales have matched shares equal to the injected window shares:
  no missed or spurious replacement.
- Controls that bit: 1,533 sales flagged of 1,533 labelled, all six replacement
  classes non-zero, 639 sales reclassified by the tack, $2,357,730.21 recovered and
  $1,410,845.26 open.

## Limits

- The book is synthetic, one seed, three years. Prices, position sizes, class mix
  and replacement timing are modelling assumptions, not a survey of any brokerage
  book or any 1099-B population.
- Day indices are business days, so the 30 day window here spans 30 sessions, about
  six weeks. The statute counts calendar days. A calendar accurate window would need
  weekend prices and a holiday calendar.
- Substantially identical means the same security id. Options, ETFs, mutual funds,
  convertible bonds, preferred and pairs are not modelled, and neither are
  constructive sales or straddles.
- One taxpayer per book. Spouses, joint accounts, entities under common control and
  related party purchases are not modelled; in practice these are the accounts a
  broker cannot see, which is the same blind spot as the IRA case.
- FIFO only. Specific identification, average cost for funds, and lot elections are
  not modelled; a specific id engine would choose the highest basis lot and change
  every number here.
- The replacement matching order (earliest acquisition first, capacity once) is a
  documented convention. The statute does not prescribe an order and engines differ
  on multiple replacement lots.
- IRAs are modelled as the permanent case only, with no distribution, no Roth
  conversion and no withdrawal. There is no penalty calculation.
- One flat 40.8 percent rate on net realized result. Long-term and short-term are
  reported separately but not priced apart, there is no $3,000 capital loss cap, no
  carryforward, no state tax, and no wash sale across tax years.
- No transaction costs, no dividends in cash (the `drip` class is a small add-on
  purchase 15 days before the sale, standing in for a reinvestment), and positions
  that predate 2023-01-03 are not modelled.
- Each policy runs its own lot ledger. A policy that allows more loss lowers the
  basis on later lots, so its later losses also differ; only the class its rule
  exists for is a clean comparison.
- The class mix is deliberately replacement-heavy (66 percent of sales have a
  replacement in the window) so every rule binds. A real harvest book will have a
  different wash rate, and the 59.02 percent is a property of this book.

## Next

- Add a 1099-B reconciliation view: the reportable basis a broker sends against the
  basis the statutory engine computes, which is the artifact a tax product needs.
- Add specific identification lots and an election, then price the difference
  between FIFO and highest-basis-in-first-out.
- Add the $3,000 capital loss cap and a carryforward so the long-term and short-term
  difference can be priced rather than reported as a shift.
- Add spouse and joint accounts, and the IRA distribution consequence, so the
  permanent loss has a line on a return.
- Add option and ETF pair candidates behind a stated similarity rule, so the
  "substantially identical" boundary is measured instead of assumed.
- Sweep the class mix and the window length over several seeds to see which of the
  four defects dominates at realistic wash rates.
