# Wash sale cost basis audit: generated results

Seed 20261230. Every number is produced by `python -m wash.cli bench` and written to `results/summary.json`. The book is synthetic.

## Book

- 400 taxpayers, 24 synthetic securities, 756 business days (2023-01-03 to 2025-11-25).
- 9,516 trades: 5,584 buys, 3,932 sells, 827,497 shares sold for $92,183,565.66.
- Unadjusted realized losses $7,411,468.27 on 2,027 loss sales; gains $9,621,600.37.
- Original sale classes placed by the generator: wait 1345, same_day 737, partial 549, late 378, ira 294, prior 403, drip 226.

## Policy ladder

Flat 40.80% rate on net realized result. Actual sales, net realized and tax over the three years.

| Policy | Disallowed | Permanent | Basis dropped | Sales flagged | Net taxable | Tax | Extra tax vs statutory |
|---|---|---|---|---|---|---|---|
| No wash sale rule | $0.00 | $0.00 | $0.00 | 0 | $2,210,132.10 | $901,733.90 | -$822,888.86 |
| Looks forward only, day 0 to day 30 | $3,788,875.74 | $595,727.37 | $0.00 | 1,116 | $3,931,857.48 | $1,604,197.85 | -$120,424.91 |
| Disallows only a full replacement | $3,012,277.05 | $575,723.86 | $0.00 | 777 | $3,640,158.77 | $1,485,184.78 | -$239,437.98 |
| Sees the taxable account only | $3,768,575.47 | $0.00 | $0.00 | 1,379 | $3,620,977.36 | $1,477,358.76 | -$247,264.00 |
| Disallows the loss, drops the basis step up | $3,471,212.66 | $452,303.08 | $3,018,909.58 | 1,335 | $5,681,344.76 | $2,317,988.66 | +$593,365.90 |
| Adds basis, does not tack the holding period | $4,374,614.68 | $606,039.21 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | +$0.00 |
| IRA replacement treated as deferred basis | $4,374,614.68 | $0.00 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | +$0.00 |
| Statutory: 61 day window, partial matching, basis step up, holding tack, IRA permanent | $4,374,614.68 | $606,039.21 | $0.00 | 1,533 | $4,227,016.57 | $1,724,622.76 | - |

## Where the disallowed loss comes from

Statutory engine, by injected replacement class.

| Class | Sales | Loss sales | Replacement shares | Matched shares | Disallowed | Share of disallowed | Sales flagged |
|---|---|---|---|---|---|---|---|
| wait | 1,345 | 795 | 0 | 0 | $0.00 | 0.00% | 0 |
| same_day | 737 | 441 | 86,522 | 86,522 | $1,680,241.37 | 38.41% | 441 |
| partial | 549 | 323 | 35,008 | 35,008 | $666,637.00 | 15.24% | 323 |
| late | 378 | 233 | 47,492 | 47,492 | $931,847.70 | 21.30% | 233 |
| ira | 294 | 154 | 31,190 | 31,190 | $606,039.21 | 13.85% | 154 |
| prior | 403 | 238 | 23,668 | 23,668 | $468,053.10 | 10.70% | 238 |
| drip | 226 | 144 | 956 | 956 | $21,796.30 | 0.50% | 144 |

## Where the disallowed loss goes

| Bucket | Dollars | Note |
|---|---|---|
| Added to replacement basis | $3,768,575.47 | deferred, not lost |
| Recovered by later sales in the horizon | $2,357,730.21 | higher basis reduces a later gain |
| Sitting in open lots at the end | $1,410,845.26 | deferred past the horizon |
| Permanently disallowed in an IRA | $606,039.21 | no basis step up, never deductible |
| Total disallowed | $4,374,614.68 | basis added plus permanent |

Check: basis added $3,768,575.47 equals recovered $2,357,730.21 plus open $1,410,845.26; basis added plus permanent equals disallowed.

## Where each broken rule lands

The class each policy's broken rule exists for, statutory against the policy. Each policy keeps its own lot ledger, so a policy that allows more loss also carries a lower basis on later lots; every other class differs by a path effect, not by the rule, and the totals in the ladder include that effect.

| Policy | Rule it breaks | Class | Statutory | Policy | Detection |
|---|---|---|---|---|---|
| Looks forward only, day 0 to day 30 | prior and reinvestment window | prior | $468,053.10 | $0.00 | 0 of 238 sales flagged |
| Looks forward only, day 0 to day 30 | prior and reinvestment window | drip | $21,796.30 | $0.00 | 0 of 144 sales flagged |
| Disallows only a full replacement | partial replacement | partial | $666,637.00 | $1.09 | 1 of 323 sales flagged |
| Sees the taxable account only | replacement inside an IRA | ira | $606,039.21 | $0.00 | 0 of 154 sales flagged |

Largest path effect: forward only differs from statutory by $42,110.40 on the same_day class, which its rule handles the same way.

## Reconciliation

| Measure | Dollars |
|---|---|
| Net taxable with no wash rule | $2,210,132.10 |
| Net taxable under the statutory engine | $4,227,016.57 |
| Difference | $2,016,884.47 |
| Open deferred plus permanent | $2,016,884.47 |
| Tax on the difference at 40.8% | $822,888.86 |

## Holding period tack

| Policy | Net long-term | Net short-term | Sales reclassified |
|---|---|---|---|
| Adds basis, does not tack the holding period | $941,559.58 | $3,285,456.99 | 0 |
| Statutory: 61 day window, partial matching, basis step up, holding tack, IRA permanent | $-104,331.78 | $4,331,348.35 | 639 |

The tack moves $1,045,891.36 of net result from the short-term column into the long-term column, across 639 sales. This bench applies one flat rate, so it reports the classification shift and does not price the rate difference.

## Invariants and controls

- Policy runs 8. Disallowed identity breaks 0, basis identity breaks 0, economic realized total mismatches 0, book P&L mismatches 0.
- Sale label mismatches: 0 of 3,932 sales (matched shares equal injected window shares).
- Net taxable reconciliation breaks: 0.
- Controls that bit: 1,533 sales flagged of 1,533 labelled; prior window $468,053.10, dividend reinvestment $21,796.30, partial $666,637.00, IRA permanent $606,039.21; 639 sales reclassified by the tack; $2,357,730.21 recovered and $1,410,845.26 open.
- Policy misses binding: forward only disallows $0.00 of the prior class and $0.00 of the reinvestment class; whole replacement only disallows $1.09 of the partial class; taxable only disallows $0.00 of the IRA class; no basis step up drops $3,018,909.58.
