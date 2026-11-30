# Duplicate invoices: the rule that catches the second payment is the rule that flags the rent

An accounts payable team pays a vendor twice. The second payment is usually a re-send
of an invoice already on file, and the control that catches it, same supplier and same
invoice number, is precise and cheap. It is also blind to most of the money: on this
book it recovers 44.77 percent of the duplicate dollars, because a duplicate billed
under a new number, or by a fraudster's supplier record on a real vendor's bank
account, never matches a number.

The obvious next rule, same supplier and same amount inside 30 days, sees more and
spends half its review time on rent. On 32,340 synthetic invoices, 51.82 percent of
that queue is an ordinary standing bill.

A composite that knows a standing bill when it sees one, because the earlier record is
itself one month after a matching bill, catches 93.77 percent of the duplicate value
with a queue that is 77.44 percent duplicates. At three reviews a day it catches 85.46
percent, and ordering that queue by score times amount is worth USD 235,353.48 over
arrival order.

## Problem

Duplicate payment is not a rare edge case, it is a queue. A vendor resends an invoice.
A clerk re-keys one under a new number because the first scan was unreadable. A
fraudster opens a supplier record on a real vendor's bank account and bills an amount
that has already been approved once.

Each variant defeats the control built for the previous one:

- Matching supplier and invoice number catches the re-send, and nothing else.
- Matching supplier and amount inside 30 days catches the re-keyed record and floods
  the queue with subscriptions, rent, and service charges.
- Matching the bank account catches the fraudster record and flags every payment to a
  parent company and subsidiary that share a treasury account.

The team has a fixed number of reviews a day. Every false positive costs a review that
could have gone to a real duplicate, so a rule is not measured by what it can find
with unlimited time. It is measured by what it finds inside the budget.

## Why it matters

On a 180 day book of 32,340 invoices worth USD 127,199,010.22:

- 477 invoice pairs are duplicates, worth USD 1,798,470.55, 1.41 percent of value,
  2.65 pairs arriving a day.
- 114 of those pairs, USD 396,769.04, arrive more than 30 days after the first record.
  Any 30 day window is blind to 22.06 percent of the money by construction.
- The invoice number rule catches USD 805,188.68, 44.77 percent, and every one of its
  219 flags is a real duplicate.
- The same supplier, same amount rule catches USD 1,159,295.41, 64.46 percent, with
  precision of 50.43 percent. 298 of its 575 flags are recurring bills.
- Same bank and amount catches USD 1,401,701.51, 77.93 percent, at 56.01 percent
  precision, because 111 bank accounts carry more than one supplier record.
- The composite catches USD 1,686,519.61, 93.77 percent, with 572 flags and precision
  of 77.44 percent.
- At three reviews a day the composite catches USD 1,537,110.75, 85.46 percent, at
  92.61 percent precision: USD 27.04 of duplicate value per review minute. The number
  rule returns USD 25.37 per minute and the amount rule USD 25.00, so the composite is
  not bought with cheaper minutes, it is bought with more of the book.

Cross-supplier duplicates, a fraudster record sharing a real vendor's bank account,
are 18.75 percent of the duplicate value, USD 337,295.40 across 95 pairs. The number
rule cannot see one of them. That is the structural reason a single rule cannot be the
control.

## Design

Five modules, one direction of data flow, money in integer cents, scores in integer
basis points so two runs are byte identical.

- `duppay/book.py`: the book. 900 supplier records from a log normal amount
  distribution, median USD 2,722, plus 60 fraudster records placed on real vendors'
  bank accounts. 20 percent of suppliers are monthly billers, so the false positive
  engine is in the book, not injected after the fact. Every invoice gets a number, a
  date, a receipt day, a PO, a reference and a bank account.
- `duppay/rules.py`: candidate generation and scoring. Four cheap rules and one
  composite. All rules look backwards only, so a rule can never flag the first record
  of a pair, and ids are assigned after a shuffle so an id tie break carries no
  information about the label.
- `duppay/bench.py`: the eval. Recall and precision by class, a threshold sweep, a
  review capacity sweep from one to forty reviews a day, an ordering comparison, and
  two stress books at a quarter and double the duplicate rate.
- `duppay/cli.py`: `bench` writes `results/`, `show` prints without writing.

The composite is a weighted pair score out of 10,000 basis points:

| Feature | Weight | Why it is there |
|---|---|---|
| Same normalised invoice number | 3,000 | The only feature that is nearly proof on its own |
| Amount gap, full inside 2 percent | 2,500 | A duplicate is usually the same number to the cent |
| Date gap, decays to zero at 45 days | 1,500 | A second payment follows the first closely |
| Reference text similarity | 1,000 | Same wording, same PO description |
| Shared bank account | 500 | Weak on its own, strong with an amount match |
| Bank account carries several supplier records | 1,500 | The vendor master defect behind the fraud class |
| Inside a standing monthly series | minus 2,500 | Rent is not a duplicate |

Decisions and tradeoffs:

| Decision | Alternative | Why this way | What it costs |
|---|---|---|---|
| Score pairs, not invoices | Classify each invoice | A duplicate is a relation between two records | Every rule needs the prior record, so nothing is caught on day one of the book |
| Keep the number rule as its own row | Fold into the composite | Its 100 percent precision is the floor a buyer will trust | 44.77 percent recall, and 55 percent of the value is outside it |
| 30 day window on the cheap rules | The 120 day composite window | It is the control teams actually run | The cheap rules are blind to 22.06 percent of duplicate value |
| Monthly discount needs a third month | Discount any pair about 30 days apart | A re-sent invoice a month later is indistinguishable from a standing bill | A re-keyed duplicate that lands on a series month is discounted too, which is most of the 6.23 percent the composite misses |
| 120 day composite window | 30 days | Late duplicates are 22.06 percent of the money | More candidate pairs, so precision falls as the threshold falls |
| Rank by score times amount | Rank by score | The budget buys dollars, not flags | Big tickets jump the queue, small duplicates wait, which is correct for a cash control but harsh on the small vendor |
| Three reviews a day | Forty a day | The constraint must bite for the artifact to measure anything | 193 flagged invoices are never reviewed, and the queue order decides which |

## Run

```
PYTHONPATH=artifacts/2026-11-30-duplicate-invoices uv run python -m duppay.cli bench
```

Writes `results/summary.json` and `results/summary.md`. Add `show` instead of `bench`
to print without writing. About three seconds, no network, no key, no wall clock.

`uv run pytest artifacts/2026-11-30-duplicate-invoices` runs 22 tests. The book, its
scores and the bench are built once per session.

## Results

Every number below is written by the command above and re-derived by `tools/repro.py`.

| Policy | Flagged | Precision | Caught | Recall | Cents per review minute |
|---|---|---|---|---|---|
| number_only | 219 | 100.00% | USD 805,188.68 | 44.77% | 2451.10 |
| amount_30d | 575 | 50.43% | USD 1,159,295.41 | 64.46% | 1344.11 |
| bank_amount_30d | 648 | 56.01% | USD 1,401,701.51 | 77.93% | 1442.07 |
| bank_multi_payee | 7,168 | 2.13% | USD 609,151.06 | 33.87% | 56.65 |
| composite at 45.00 | 572 | 77.44% | USD 1,686,519.61 | 93.77% | 1965.64 |

At three reviews a day, 90 seconds each:

| Policy | Reviewed | Precision | Caught | Recall | Cents per review minute |
|---|---|---|---|---|---|
| number_only | 206 | 100.00% | USD 784,031.45 | 43.59% | 2537.31 |
| amount_30d | 293 | 82.59% | USD 1,098,898.06 | 61.10% | 2500.33 |
| bank_amount_30d | 340 | 87.64% | USD 1,312,403.84 | 72.97% | 2573.34 |
| composite at 45.00 | 379 | 92.61% | USD 1,537,110.75 | 85.46% | 2703.80 |

The threshold sweep is a plateau and then a cliff. Thresholds 30 to 40 all catch
USD 1,797,942.04, 99.97 percent, with about 53 percent precision and 890 flags. At 45
the queue falls to 572 flags for 6.2 percentage points of recall. Above 65 the queue is
100 percent precise and half the money is gone.

Review capacity decides how much of the queue is read:

| Reviews a day | Amount rule caught | Composite caught | Composite precision | Turned away |
|---|---|---|---|---|
| 1 | USD 800,256.78 | USD 990,367.40 | 98.73% | 414 |
| 2 | USD 1,022,203.44 | USD 1,353,574.29 | 95.78% | 287 |
| 3 | USD 1,098,898.06 | USD 1,537,110.75 | 92.61% | 193 |
| 5 | USD 1,142,812.37 | USD 1,651,928.64 | 87.26% | 93 |
| 10 | USD 1,156,184.31 | USD 1,680,730.74 | 79.63% | 22 |
| 40 | USD 1,159,295.41 | USD 1,686,519.61 | 77.44% | 0 |

At 40 reviews a day the budget stops binding for the amount rule, at 10 it nearly
stops for the composite, and at 3 both are constrained. That is why the headline is
three: a control that never binds cannot be measured.

Ordering, at the same 379 reviews:

- Score times amount: USD 1,537,110.75.
- Score alone: USD 1,340,327.05.
- Arrival order: USD 1,301,757.27.

The ordering is worth USD 235,353.48, more than the gap between the number rule and the
amount rule at the same budget.

Stress, at unlimited review time and half and double the duplicate rate: the composite
holds 92.94 percent recall at 66.06 percent precision at 75 basis points, and 94.53
percent at 87.64 percent precision at 300 basis points. The cheap rules move much more:
the amount rule falls from 62.87 percent recall at 32.68 percent precision to 58.93
percent at 66.58 percent, so its precision depends heavily on how many duplicates exist
at all.

## Limits

- The book is synthetic. The generator knows the truth, and the duplicate classes are
  the ones I chose: a re-send, a re-keyed number, and a fraudster record on a real bank
  account. A real book has paper invoices, credit notes, and partial payments, none of
  which are modelled.
- Every duplicate keeps the original amount to the cent, or inside 2 percent. A second
  payment of a different amount, which is what a partial credit or a split shipment
  produces, is not detected at all.
- The recurring discount is the known blind spot. A re-keyed duplicate that lands on a
  month of a standing series is discounted and lost. That is most of the 6.23 percent
  the composite misses, and the test names the hole rather than hiding it.
- Precision is a function of the recurring population. In a book of mostly one-off
  suppliers the amount rule would look better and the composite would have less to do.
- One currency, one bank network, no vendor master history. The bank multi payee feature
  is a static flag over the whole book; a real control would key on the date the bank
  detail changed, which this book does not carry.
- Review time is a flat 90 seconds. A real duplicate review takes minutes when the
  vendor has to be called.

## Next

- Line item matching: a duplicate with a different total is still a duplicate if the
  lines match.
- Bank detail change control: the cross-supplier class is a vendor master defect before
  it is a duplicate, and a control keyed on the change date would catch it without a
  duplicate rule at all.
- A partial amount tolerance built on the PO, not on the invoice, which is where a
  split shipment shows up.
- Replay on a public AP dataset, if one exists with labelled duplicates. Nothing here
  needs the generator except the labels.
