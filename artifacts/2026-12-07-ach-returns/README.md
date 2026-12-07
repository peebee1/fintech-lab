# An unauthorized return rate is a ratio, not a risk score

A synthetic ACH debit book of 6,000 payers and 36,000 monthly debits worth
USD 1,868,674.26, replayed by thirteen policies. The measure is the unauthorized return
rate, the share of submitted debits that come back as unauthorized, which is the number an
origination agreement is written against.

## Problem

The rate is a fraction. The numerator is the count of unauthorized returns, and the
denominator is the count of debits initiated. A payment team can move either side, and most
controls move the side that is easiest to reach.

On this book 562 debits come back unauthorized, 1.56 percent, from 253 payers out of 6,000.
A payer who revokes a mandate and keeps getting debited returns every month, so 309 of the
562 returns are repeats of a return that already happened. That is 55.0 percent of the
numerator produced by payers the originator has already been told about.

Every other control in the book moves the denominator. An affordability screen declines
4,263 insufficient funds debits and 39 unauthorized ones, so the runs get cleaner and the
ratio gets worse. A value cap declines 486 debits and 6 unauthorized ones, which does
almost nothing to the ratio at all. Retrying insufficient funds is the clearest case: it
adds 3,973 debits and no unauthorized returns, and the ratio falls.

## Why it matters

The number decides whether an originator keeps its channel. It is reported monthly, it has
a ceiling, and a breach is a commercial event rather than an operational one.

That makes the ratio a target, and a target with two inputs is a target that gets gamed in
the direction that is cheap. On this book the cheapest way to move the number is a dunning
retry, which collects real money and dilutes the denominator at the same time. The control
that actually reduces the number, blocking a payer after their first unauthorized return,
costs USD 17,960 of collections the payer would otherwise have made, because a stale
mandate is mostly a working mandate.

The arithmetic is worth stating plainly. Remove `d` debits carrying `r` unauthorized
returns from a book of `N` debits and `R` returns, and the rate becomes `(R - r) / (N - d)`.
The rate falls only when the removed cohort's own rate exceeds the book's. A rule that
blocks before it has seen a return has no information about `r`, so it cannot lower the
rate by blocking alone. It lowers the rate only when the cohort it removes is genuinely
worse than average, and a cohort selected on recency is genuinely better.

## Design

The unit is one debit: payer, cycle, amount, the outcome the bank would have returned, and
the retry attempt that would clear an insufficient funds return. Every outcome is drawn
once, before any policy runs. A policy can hide a debit or add a retry, and it can never
change what a debit would have done. That is what makes the policy comparison a comparison
of policies and not of books.

Four levers are modelled:

- **Block after a return.** Event keyed and after the fact: the payer is cut off from the
  cycle after their first unauthorized return. Each affected payer contributes exactly one
  return.
- **Block before a return.** Cohort keyed: by mandate age, by new payer status with a tight
  balance, or by amount. These are the controls that look like risk controls.
- **Reconfirm the mandate.** A campaign reaches stale mandates, keeps the payers who
  confirm, and stops debiting the ones who do not. Two channels, email at 12 percent
  response and phone at 55 percent.
- **Retry.** Three attempts on an insufficient funds return, and optionally one on an
  unauthorized return. Retries are submitted debits, so they count in the denominator.

Net cash is collected value minus the origination fee, the returned item fee, and any
campaign cost. Value that a policy no longer collects because it stopped submitting a debit
that would have settled is reported separately as forgone, because it is the real price of
a block and it does not appear in a fee line.

### Decisions and tradeoffs

| Decision | Alternative | Why |
|---|---|---|
| Integer cents and integer basis points | floats | every published number is exact and reproducible |
| Outcomes drawn once per debit, never per policy | re-draw under each policy | the counterfactual is the same debit, not a similar one |
| Retries modelled inside the cycle | spaced retries | spacing changes cash timing; the ratio only sees counts |
| Confirmed mandate keeps its own debits | campaign removes the whole class | a confirmed mandate is a working payer, not a saved one |
| Non-responders stop being debited | keep debiting them | that is the compliant response, and it is where the cost lands |
| Forgotten collection value shown as a cost | fees only | a block that removes a good debit is not free |
| Ceiling is a 50 basis point parameter | cite a specific rule | the shape is the argument; the number is an input |
| A perfect foresight row stays in the table | omit it | the floor on the rate costs more than the returns are worth |

The identity is checked as an invariant, not asserted in prose. For every policy, the
engine's reported rate equals `(baseline returns - blocked - reconfirmed + added) /
(baseline debits - blocked + retries)`.

## Run

```
PYTHONPATH=artifacts/2026-12-07-ach-returns uv run python -m achreturns.cli bench
PYTHONPATH=artifacts/2026-12-07-ach-returns uv run python -m achreturns.cli show
```

`bench` writes `results/summary.json` and `results/summary.md`. `show` prints the same
tables without touching the tree. No network, no key, no clock. The suite runs from the lab
root with `uv run pytest artifacts/2026-12-07-ach-returns`, 40 tests in under two seconds.

## Results

The book: 6,000 payers, 36,000 debits, USD 1,868,674.26 billed, USD 1,742,007.98 collected.
1,840 debits return insufficient funds (5.11 percent, USD 94,016.76), 50 return a closed
account (USD 2,597.10), and 562 return unauthorized (1.56 percent, USD 30,052.42) from 253
payers. 556 payers carry a stale mandate, 81 revoke during the horizon, 23 were never
authorized, and 1,069 are new payers.

| Policy | Debits | Unauthorized | Rate | Change | Forgone | Net vs baseline | Cost per bp |
|---|---|---|---|---|---|---|---|
| Submit every debit | 36,000 | 562 | 1.56% | 0.00% | USD 0.00 | USD 0.00 | n/a |
| Decline new payers with a tight balance | 31,698 | 523 | 1.65% | -0.09% | USD 207,785.12 | -USD 205,267.48 | n/a |
| Review debits over USD 150 | 35,514 | 556 | 1.57% | -0.01% | USD 83,460.14 | -USD 83,206.62 | n/a |
| Stop debiting mandates older than three years | 30,174 | 396 | 1.31% | +0.25% | USD 286,749.78 | -USD 283,194.96 | USD 11,327.80 |
| Stop debiting mandates older than two years | 25,536 | 265 | 1.04% | +0.52% | USD 514,305.81 | -USD 508,045.33 | USD 9,770.10 |
| Three retries on insufficient funds | 39,973 | 562 | 1.41% | +0.15% | USD 0.00 | +USD 48,367.84 | -USD 3,224.52 |
| Retry the unauthorized returns too | 36,562 | 1,124 | 3.07% | -1.51% | USD 0.00 | -USD 2,146.84 | n/a |
| Block after the first unauthorized return | 35,318 | 253 | 0.72% | +0.84% | USD 19,329.99 | -USD 17,960.25 | USD 213.81 |
| Reconfirm stale mandates by email | 32,994 | 372 | 1.13% | +0.43% | USD 137,184.37 | -USD 134,439.65 | USD 3,126.50 |
| Reconfirm stale mandates by phone | 34,476 | 374 | 1.08% | +0.48% | USD 66,109.68 | -USD 62,445.64 | USD 1,300.95 |
| Block repeats, then retry insufficient funds | 39,247 | 253 | 0.64% | +0.92% | USD 19,329.99 | +USD 30,218.24 | -USD 328.46 |
| Block repeats, then reconfirm by phone | 34,198 | 98 | 0.29% | +1.27% | USD 66,109.68 | -USD 61,383.68 | USD 483.34 |
| Block exactly the mandates that will fail | 34,482 | 0 | 0.00% | +1.56% | USD 49,456.75 | -USD 46,842.99 | USD 300.28 |

Cost per basis point is the net cash change divided by points removed, so a negative number
is a policy that pays for itself. Two things fall out of that column. Blocking after the
first return is the cheapest real reduction at USD 213.81 per point. Blocking repeats and
then retrying insufficient funds beats it on both axes at once, USD 328.46 earned per
point, because a retry that settles is a collection and a retry that fails is a debit.

### What each pre-emptive rule removes

| Rule | Debits removed | Their own rate | Book rate | Rate after |
|---|---|---|---|---|
| Decline new payers with a tight balance | 4,302 | 0.91% | 1.56% | 1.65% |
| Review debits over USD 150 | 486 | 1.23% | 1.56% | 1.57% |
| Stop debiting mandates older than three years | 5,826 | 2.85% | 1.56% | 1.31% |
| Stop debiting mandates older than two years | 10,464 | 2.84% | 1.56% | 1.04% |
| Block after the first unauthorized return | 682 | 45.31% | 1.56% | 0.72% |

The first two rows are the finding. The new payer screen is a good control on its own
terms, it removes 4,263 insufficient funds debits, and it makes the published ratio 9 basis
points worse, because a payer with a mandate younger than 120 days has not had time to
revoke anything. The value cap removes 1.35 percent of the book's debits and 1.07 percent
of its unauthorized returns, so it moves the ratio by one basis point. Neither control is
wrong. The metric is measuring the mix.

### Tolerating repeats

| Block after | Unauthorized | Debits | Rate | Change | Forgone |
|---|---|---|---|---|---|
| 1 return | 253 | 35,318 | 0.72% | +0.84% | USD 19,329.99 |
| 2 returns | 355 | 35,774 | 0.99% | +0.57% | USD 529.44 |
| 3 returns | 432 | 35,868 | 1.20% | +0.36% | USD 0.00 |
| 4 returns | 494 | 35,931 | 1.37% | +0.19% | USD 0.00 |

The rate is linear in the tolerance, because the numerator is a count of events with a cap
on it. One repeat tolerance costs 27 basis points and saves USD 18,800 of forgone
collections. Past the third return the forgone column is zero: the remaining repeat
offenders were going to fail anyway, so there is nothing left to protect.

### What a retry counts as

| Policy | Retries | Failed retries | Rate | Rate without failed retries | From the denominator |
|---|---|---|---|---|---|
| Three retries on insufficient funds | 3,973 | 2,804 | 1.41% | 1.51% | 0.10% |
| Block repeats, then retry insufficient funds | 3,929 | 2,438 | 0.64% | 0.69% | 0.05% |

Fifteen basis points of improvement, ten of them from attempts that failed. A failed retry
is a debit that failed twice and a return that is not unauthorized, so it moves the ratio
while collecting nothing. That is not a reason to stop retrying: the five real points and
the USD 48,367.84 of collections are the reason to retry. It is a reason to stop reading
the ratio as a measure of fraud.

### The rate by cycle

| Cycle | Debits | Unauthorized | Rate | Debits after | Unauthorized after | Rate after |
|---|---|---|---|---|---|---|
| 1 | 6,000 | 50 | 0.83% | 6,000 | 50 | 0.83% |
| 2 | 6,000 | 70 | 1.17% | 5,950 | 47 | 0.79% |
| 3 | 6,000 | 88 | 1.47% | 5,903 | 41 | 0.69% |
| 4 | 6,000 | 118 | 1.97% | 5,862 | 49 | 0.84% |
| 5 | 6,000 | 102 | 1.70% | 5,813 | 23 | 0.40% |
| 6 | 6,000 | 134 | 2.23% | 5,790 | 43 | 0.74% |

The first cycle of a book carries 0.83 percent because nobody has revoked yet. By the sixth
cycle it is 2.23 percent on the same payers, and the whole difference is repeat returns. The
line is not monotone from cycle to cycle because revocations arrive at random; the level at
the end of the horizon is the one the monthly report sees.

The perfect foresight row is the cheapest rate on the table and it still costs money.
Blocking every payer who will ever return a debit, from cycle one, takes the rate to
zero and forgoes USD 49,456.75 of collections to avoid USD 30,052.42 of unauthorized
returns. A payer-level block is the wrong instrument: the payer who returns once is mostly
a working payer. That is also why the better policy in the table is event keyed rather than
cohort keyed.

## Limits

- The ceiling is a parameter set to 50 basis points, not a citation of any rule. The
  arithmetic holds at any ceiling; only the verdict on which policy passes moves.
- One originator, one book, one seed. The directions are pinned by tests, the cents are not
  a forecast. Never-returned mandates, closed accounts and revocations are independent
  draws, so the real correlation between them is absent.
- A deferral is not a decline. A control that moves a debit to the next cycle keeps it
  inside a rolling window and leaves the ratio alone; only a control that removes the debit
  moves the ratio. The screen here declines.
- The campaign assumes a stale mandate that does not respond must stop being debited. A
  softer policy keeps the revenue and the returns, and its economics are not modelled.
- Retries are modelled inside the cycle. Spacing them changes when the cash arrives, which
  matters to a treasurer and not to this ratio.
- Blocking a payer after one return forgives every good month that payer would have paid.
  A verify and resume flow would recover some of that, at the cost of a check per payer.
- The oracle blocks payers, not debits. It is a floor on the rate and not a ceiling on
  cash, which is why its net is below the baseline.
- Fees are a flat 32 cents per debit and USD 3.50 per return. Real pricing is tiered and
  the tiers would move net cash, not the counts.

## Next

- Price a verify then resume flow, so a payer who returns once is checked rather than
  dropped and the good months survive.
- Move from the horizon aggregate to a rolling 60 day window, which is the shape the
  monthly report actually uses and which makes deferral visible.
- Add the real driver of the fee line: a return that is re-presented by the bank rather
  than re-originated by the merchant.
- Test the combination that should be cheapest and is not on the ladder: reconfirm only
  the payers who already returned once. It costs a phone call per affected payer, 253 of
  them, instead of per stale mandate, 556.
