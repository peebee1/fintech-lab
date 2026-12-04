# A failed charge is a date, not a count

A synthetic subscription book of 6,000 card-on-file payers and 61,961 monthly charges,
replayed by fifteen dunning policies on the same failures. The measure is recovered
revenue, by decline class, with the authorisation fee on every decline priced in.

## Problem

A renewal fails and the billing system starts a retry ladder: day 0, day 2, day 5, maybe
day 7. The ladder is a list of offsets, and offsets are the one thing the failure does not
care about.

An insufficient funds decline is not a failed payment. It is a payment that arrived at the
wrong moment. The money exists, it lands on a payday, and the retry either reaches that
date or it does not. A ladder that stops at day 5 cannot reach a payday that is 12 days
away, and no amount of retries inside the first week changes that.

An expired card is a different problem with a different shape. The card is dead from a
calendar date and every subsequent attempt fails, so retries do not just fail to fix it,
they spend money to learn nothing. Only a card refresh moves it.

Two failure classes, two mechanisms, and almost every dunning product treats them as one
ladder problem.

## Why it matters

Recovered renewals are the cheapest revenue in a subscription business: no acquisition
cost, no new customer, the price is already agreed. Involuntary churn is the part of churn
that a policy can fix, and the policy is a set of dates.

On this book, six attempts inside the first week recover USD 13,503 of USD 195,872. One
attempt on day 21 recovers USD 28,935. The ladder is not underperforming by a few points.
It is aiming at the wrong week.

## Design

The unit is one charge: subscriber, amount, billing day, the decline code the issuer
returned, and the earliest day a plain attempt can settle it. That last field is the ground
truth, drawn once per charge and never changed, so every policy replays exactly the same
failures and only the attempt dates differ.

Four decline classes:

- `insufficient_funds` clears on the subscriber's next payday, and for 7 percent of them
  the account is short for a second cycle.
- `do_not_honor` is transient and clears somewhere in days 2 to 9.
- `expired` is a calendar step. The card is dead from its expiry month onward.
- `closed` never clears.

A policy is a function from one charge to a list of absolute days, and the replay settles
on the first attempt at or after the clearing day. The decline code is visible to the
policy because the issuer returns it, which is why the code aware policies may branch on
it.

The book stops billing a dead card after two cycles. Without that rule a dead card is
charged every month to the end of the horizon and the expiry class grows to 95 percent of
all failures, which is an artefact of the generator rather than a property of the problem.

### Decisions and tradeoffs

| Decision | Alternative | Why |
|---|---|---|
| Model a charge as a dated event with a known clearing day | Model a monthly churn probability | A probability cannot be retried; the artifact is about dates |
| Cap the payday rule at 21 days | Leave the window open | An open window turns the comparison into who waits longest, and 36 percent of the class needs more than 21 days anyway |
| Stop billing a dead card after two cycles | Bill to the end of the horizon | Ten months of charges on one dead card made the expiry class 95 percent of failures and the retry question invisible |
| Count recovered revenue | Count recovered charges | Tiers run from USD 19 to USD 99, so a charge count ranks policies by how many cheap subscribers they recover |
| Price declines at 15 cents and lookups at 4 cents | Ignore operating cost | Small next to the revenue, but a table that says zero cost would be lying about how the business works |
| Branch on the decline code | One ladder for every code | The code is returned on the first attempt and it changes the right retry date by weeks |
| Report the expiry class separately | Fold it into one total | Three quarters of the failed value cannot be retried at all, and blending it hides that |

## Run

```bash
cd artifacts/2026-12-04-dunning-timing
PYTHONPATH=. python -m dunning.cli bench     # writes results/
PYTHONPATH=. python -m dunning.cli show      # prints the same numbers
uv run pytest                                 # from the lab root
```

No network, no wall clock, one seed, integer cents, 30 day months. The suite and the bench
each run in under a second.

## Results

Book: 6,000 subscribers, 61,961 charges, USD 2,243,619 billed over 12 cycles. 5,318 charges
failed, USD 195,872, 8.58 percent of charges. 76.31 percent of those failures are expired
cards, carrying USD 150,242, 76.7 percent of the failed value.

### One retry, moved later

The same failures, one attempt on the billing day and one at the offset. This is the
control: if moving one attempt does not move the number, the timing story is false.

| Retry at day | Recovered | All failures | Insufficient funds | Declines |
|---|---|---|---|---|
| +0 | USD 0 | 0.00% | 0.00% | 5,318 |
| +2 | USD 2,322 | 1.19% | 4.63% | 10,578 |
| +5 | USD 8,567 | 4.37% | 13.23% | 10,413 |
| +7 | USD 13,503 | 6.89% | 20.82% | 10,279 |
| +14 | USD 22,816 | 11.65% | 43.65% | 10,022 |
| +21 | USD 28,935 | 14.77% | 64.36% | 9,841 |
| +29 | USD 35,549 | 18.15% | 86.75% | 9,645 |

36.31 percent of the insufficient funds value needs 22 days or more to clear. Only 19.12
percent clears inside a week, which is the entire reach of the standard ladder.

### Policies

| Policy | Declines | Recovered | All failures | Share of ceiling | Net |
|---|---|---|---|---|---|
| Charge once, no retry | 5,318 | USD 0 | 0.00% | 0.00% | -USD 798 |
| Ladder d0, +2, +5 | 15,896 | USD 8,567 | 4.37% | 7.75% | USD 6,216 |
| Ladder d0 to +7, six attempts | 31,502 | USD 13,503 | 6.89% | 12.21% | USD 8,831 |
| One retry at +14 | 10,636 | USD 22,816 | 11.65% | 20.63% | USD 21,313 |
| Payday: d0 and the next payday | 8,980 | USD 23,900 | 12.20% | 21.61% | USD 22,652 |
| Code aware, no payday signal | 7,215 | USD 20,184 | 10.30% | 18.25% | USD 19,184 |
| Code aware, payday known for all | 6,426 | USD 28,935 | 14.77% | 26.16% | USD 28,090 |
| Account updater, no retry | 5,318 | USD 71,146 | 36.32% | 64.32% | USD 70,430 |
| Updater plus code aware, 38 percent signal | 6,902 | USD 94,675 | 48.34% | 85.59% | USD 93,818 |
| Updater plus code aware, full signal | 6,426 | USD 100,081 | 51.10% | 90.48% | USD 99,318 |
| Oracle, retry only | 6,413 | USD 39,465 | 20.15% | 35.68% | USD 38,667 |
| Oracle, both channels | 6,413 | USD 110,611 | 56.47% | 100.00% | USD 109,895 |

Four numbers carry the claim.

1. **Six attempts inside a week recover 20.82 percent of the insufficient funds class. One
   attempt on day 21 recovers 64.36 percent, with 9,841 declines against 31,502.** The
   ladder spends three times the attempts to reach a third of the money, because every
   rung lands before the date.
2. **The payday calendar ties the fixed late retry on value and beats it on declines.**
   Two policies recover the identical USD 19,014 of insufficient funds, 64.35 percent: a
   retry on each subscriber's payday, and a blind retry at day 21. The calendar buys 861
   fewer declines, not more money. That is a useful surprise: the case for knowing the
   payday is efficiency, not reach.
3. **The code branch is worth what the window is worth.** Code aware at full payday
   knowledge recovers USD 28,935, the same total as the blind day-21 retry, with 6,426
   declines against 9,841. The do not honor class clears in 2 to 9 days, so two attempts
   at +3 and +9 cover it completely; the six attempt ladder reaches 74.09 percent of it.
4. **No ladder touches the bigger bill.** 76.31 percent of failures are expired cards. The
   update channel recovers 47.35 percent of that class and lifts the whole book from 14.77
   to 51.10 percent. Every retry rung, including the oracle, recovers zero of it.

Learning the payday after the fact is worth almost nothing. A policy with no prior signal
that records the day a retry clears found a signal for 217 of 6,000 subscribers and moved
from 4.37 to 4.41 percent. The signal has to arrive before the failure, or it does not
arrive.

Inverting which issuers the update channel reaches, on an otherwise identical book, moves
its value by USD 2,614, 3.7 percent of its gain. The channel's value here is about reach,
not about which issuers it covers.

## Limits

- The book is synthetic. Payday placement, reissue rates, decline frequencies and the 38
  percent signal coverage are modelled, not observed.
- No self-serve update link. A real dunning email recovers some expired cards through the
  customer, so the update channel's share is an upper bound on the automated path, not on
  every path.
- Two cycles of billing on a dead card, then the subscriber stops being charged. A longer
  dunning tail would raise the expiry class and the updater's absolute value.
- 30 day months. Calendar months shift payday gaps by a day or two and would move the
  sweep slightly, not the shape.
- Recovery is counted at the charge, not discounted for the delay. A day-21 retry collects
  later than a day-2 retry, and this book does not price the float.
- Failure cost is the decline fee and the lookup only. No support ticket, no scheme fine,
  no issuer velocity block after repeated attempts.
- One seed. The direction of every comparison held at 400 and 800 subscriber books, and the
  window sweep is monotone by construction, but the exact percentages are seed specific.
- The 21 day cap on the payday rule is a policy choice, not a scheme rule. Remove it and
  the calendar keeps gaining, which is the next question rather than a result.

## Next

- Add a self-serve update flow and price it against the update channel, so the two paths
  to the same card refresh can be compared.
- Fit the clearing gap distribution from real cleared-charge timestamps instead of a
  payday model. The sweep shape is the thing worth validating first.
- Price the retry in scheme terms: several networks cap attempts or charge for declines
  beyond a threshold, which is exactly the budget this book spends freely.
- Test whether a retry at day 21 is acceptable to the customer. The book has no
  cancellation behaviour attached to late collection, and a policy that annoys the payer
  is not free.
