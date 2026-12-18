# Funds availability: a five day hold is not a safety margin

A deposit does not become spendable when it lands. Under 12 CFR Part 229 Subpart B
(Regulation CC), funds become available on a date that depends on the deposit type,
the amount, the account's age and the customer's overdraft history. There is no single
holding period.

On a synthetic book of 18,000 branch deposits worth $43,177,027.00 over 180 business
days, 9,029 are checks worth $20,641,645.67, and 98 checks return unpaid for
$152,326.45:

- Holding every check five business days breaches the legal deadline on all 9,029
  check deposits, leaves $12,663,969.57 unavailable when it was due (61.35 percent of
  check value), and holds 41,793,134.01 dollars-days more than the legal floor.
- Releasing every tranche on its date instead gives zero breaches, 83,950,475.67
  dollars-days of required float, and $66,673.33 of returned check loss (43.77 percent
  of returned value).
- The day table alone (local check day 2, nonlocal day 5, official check day 1)
  breaches the deadline on 7,958 deposits for $2,370,376.60, because it omits the
  first $275 next-day tranche.
- Invoking the regulation's own exceptions to the maximum saves $10,054.24 of return
  loss for 20,559,434.21 extra dollars-days and 890 notices. Screening those exceptions
  on observable account facts captures $8,350.45, 83.05 percent of that saving, for
  6,989,997.94 extra dollars-days (34.00 percent of the float).

## Problem

A bank chooses the date it makes a deposit available, and the regulation sets the
latest date it may choose. That date is not a property of the branch or the product. It
is built from:

- the day the deposit is treated as made, after the bank's cutoff and on a business
  day calendar that excludes weekends and ten named holidays;
- the type of deposit, because cash, electronic payments and official checks are
  next-day while local and nonlocal checks follow separate schedules;
- daily aggregates, because the first $275 of a customer's ordinary checks is due the
  next business day and $6,725 is the large deposit cap, both counted per banking day;
- account age and overdraft history, which allow an exception hold of 5 or 6 extra
  business days on the excess or on all checks; and
- a notice for every deposit moved later under an exception.

A single hold period applied to every check ignores all five. It can breach the
deadline on almost every check while still holding a great deal of customer money too
long. The hard part is not knowing that checks differ. The hard part is knowing which
tranche of which deposit is due on which business day, and what the extra hold actually
buys in returned check protection.

## Why it matters

Availability is a regulated consumer right, and the deadlines carry liability under
12 CFR 229.21. A bank that holds every check five days looks conservative to its
treasury committee, but on this book it is late on every check deposit: each check
carries day-1 money, either the full amount of a next-day item or the first $275 of the
customer's ordinary checks that day. Holding it to day 5 also ties up $41.8M of
customer dollars-days more than the law requires, which is a customer cost even when no
regulator notices.

The reverse mistake is just as live. Releasing every deposit next business day is
legal, because the schedule is a ceiling and a bank may pay earlier, and it adds
$30,542.18 of returned check loss for that generosity. The exceptions in 12 CFR
229.13(b) and 229.13(d) are the only lawful way to hold longer on large or risky
deposits, and each one has a notice duty and a customer cost. Pricing which holds are
worth taking is the product question this measures.

## Design

Synthetic data only: no real customer, account, check or bank. The rule engine is a pure
function in `avails/rules.py`, the business day calendar in `avails/calendar.py`, the
seeded book in `avails/book.py`, the policies in `avails/policies.py`, and the
measurement in `avails/bench.py`. Nothing reads the network or the wall clock.

Dollar amounts are the 12 CFR 229.11(c) values in effect from July 1, 2025: $275
next-day, $550 cash allowance, $6,725 large deposit and new account cap.

### The base schedule

Day 0 is the banking day the deposit is treated as made on. A deposit at or after the
14:00 local cutoff moves to the next business day. Day k is the kth business day after
day 0.

| Deposit, in person at a branch | Required availability |
|---|---|
| Cash to an employee | Day 1, 12 CFR 229.10(a)(1) |
| Electronic payment (wire, ACH credit) | Day 1, 12 CFR 229.10(b)(1) |
| Treasury, USPS, FRB/FHLB, state or local government, cashier's, certified or teller's check, payee conditions met | Day 1, 12 CFR 229.10(c)(1)(i) through (v) |
| Check drawn on the same bank, deposited in a branch | Day 1, 12 CFR 229.10(c)(1)(vi) |
| Local check | First $275 of the customer's ordinary checks that day by day 1; remainder by day 2, 12 CFR 229.10(c)(1)(vii), 229.12(b) |
| Nonlocal check | First $275 of the customer's ordinary checks that day by day 1; remainder by day 5, 12 CFR 229.10(c)(1)(vii), 229.12(c) |
| New account, first 30 calendar days, check deposits | First $6,725 that banking day by day 1; excess by day 9, 12 CFR 229.13(a) |

The $275 allowance applies to the customer's aggregate local and nonlocal checks on one
banking day, not once per check. The model's reading of 229.13(a)(1) follows the common
bank summary of the new account rule: the first $6,725 of the day's check deposits is
available next business day whatever the check type, the excess by day 9, and the local
and nonlocal table and $275 allowance do not apply. Cash and electronic payments are
unchanged.

### Exceptions and notices

- Large deposit, 12 CFR 229.13(b): when a customer's aggregate check deposits on one
  banking day exceed $6,725, the excess is exempt from 229.10(c) and 229.12. The model
  allows the maximum reasonable extension of 229.13(h)(4): local checks to day 7,
  nonlocal to day 11, on-us branch checks one extra day to day 2, and other next-day
  check types in the excess to day 7 under the local path of 229.13(h)(2).
- Repeated overdrafts, 12 CFR 229.13(d): 6 or more negative days, or 2 or more negative
  days of $6,725 or more, within the preceding 6 months. Every check may be extended on
  the same day map as above.
- New accounts, 12 CFR 229.13(a), are part of the base schedule and do not require a
  229.13(g) notice.
- Notice of exception, 12 CFR 229.13(g): one record per delayed deposit with account
  code of up to four digits, deposit date, amount delayed, reason and availability date.
  Facts are known at deposit time here, so the notice date is the banking day; the audit
  flags any extended deposit with no notice.
- Not modeled: reasonable cause to doubt collectibility (229.13(e)), redeposited checks
  (229.13(c)), emergency conditions (229.13(f)), the one-day cash withdrawal extension
  and $550 cash allowance of 229.12(d), and ATM or mobile channels.

The calendar is 12 CFR 229.2(g) exactly: Saturday, Sunday, New Year's Day, third Monday
in January, third Monday in February, last Monday in May, July 4, first Monday in
September, second Monday in October, November 11, fourth Thursday in November and
December 25. The regulation's list does not name Juneteenth and moves a fixed holiday to
Monday only when it falls on a Sunday, so a Saturday July 4 does not close Friday July 3.
Both choices are pinned in tests.

### Synthetic book

1,200 accounts, 18,000 deposits drawn 08:00 to 17:59 over 180 business days from
2026-01-05 to 2026-09-17, seed 20261218.

- Account tiers are 80 percent prime, 15 percent watch and 5 percent high (961, 190 and
  49 accounts). 85 percent of accounts opened before the horizon; 15 percent open during
  it, creating 197 new-account customer-days. Depositor activity is lognormal so some
  accounts deposit more often than others.
- Each account carries a negative-day history and prior returned items by tier. Negative
  days and prior returns drive the eligibility rules and the observable screen. Both are
  generated on business days over 2024 and 2026 history, separate from the incoming
  check's hidden return outcome.
- Deposit mix: 10 percent cash, 40 percent electronic, 2 percent official check,
  4 percent on-us check, 24 percent local check, 20 percent nonlocal check. 9,029
  deposits are checks. Amounts are lognormal by type: median $450 cash, $1,800
  electronic, $1,500 official check, $900 on-us, $1,200 local, $1,400 nonlocal, with
  type specific caps.
- A check returns with probability 0.5 percent on prime accounts, 2.0 percent watch and
  9.0 percent high: 98 returned checks, $152,326.45. Conditional on return, the paying
  bank's notice arrives on business day 1 to 6 with weights 0.10, 0.20, 0.22, 0.20, 0.15
  and 0.13. The customer wants the funds on a day drawn 0 to 10 with weights 0.28, 0.20,
  0.16, 0.11, 0.08 and the rest spread over days 5 to 10.
- 583 customer-days carry more than $6,725 of checks. 8,691 customer-days carry any
  check. The book is labeled synthetic everywhere it appears.

### Policies

| Name | Availability rule |
|---|---|
| `next_day_all` | Every deposit at day 1 |
| `blanket_five` | Cash and electronic day 1, every check released at day 5 |
| `schedule_days_only` | Official and on-us check day 1, local day 2, nonlocal day 5; no first $275 tranche and no new account day 9 rule |
| `legal_floor` | Every tranche at its statutory date |
| `exceptions_max` | Legal floor plus 229.13(b) large deposits and 229.13(d) repeated overdrafts on every eligible customer-day, maximum extension, notices issued |
| `exceptions_screened` | The same exceptions, only where the account has a prior return in 12 months or two or more negative days in six months |
| `exceptions_oracle` | The same exceptions, only on eligible groups that actually contain a returned check. Not implementable; it bounds what the exceptions can buy |

### Measures

- A deposit breaches on a day when cumulative required funds exceed cumulative released
  funds. Breach dollars is the peak shortfall, summed over breached deposits. Late
  dollars-days is the shortfall summed over every business day it persists.
- Held dollars-days is amount times business days until release. Excess over legal is
  held minus the legal floor; a negative number means earlier release than the law
  requires.
- Return loss: a tranche released on day d is lost when the customer's intended day and
  d are both before the return notice day. This is gross return exposure with no
  balance offset, labeled as such.
- Notice violations count deposits whose legal date moved under 229.13(b) to (e) with no
  notice record. Every running policy reports zero.

### Decisions and tradeoffs

| Decision | Alternative | Why this one | What it costs |
|---|---|---|---|
| Branch deposits in person only | Mobile, ATM, business and state checks | Keeps every modeled rule unambiguously in 229.10 and 229.12 | ATM rules (229.10(a)(2), 229.12(f)) and mobile cutoffs are not measured |
| One account per customer; daily aggregates per account | Household or multi-account aggregation | Matches the rule's customer-day unit in the simplest book | A customer with several accounts could hit the $6,725 cap earlier in reality |
| 14:00 local cutoff | Bank's disclosed cutoff hour | Typical branch cutoff and testable | An earlier cutoff shifts day 0 for every afternoon deposit |
| 5 and 6 extra business days for exceptions | Longer extension with burden of proof | 229.13(h)(4) safe harbor | A bank that justifies longer holds would see more float and less loss |
| New account rule: first $6,725 day 1, excess day 9 | Reg's next-day list applied only to 229.10(c)(1)(i)-(v) types | Common bank disclosure reading; keeps one schedule for all check types | A narrower legal reading would give ordinary checks no explicit day-1 deadline |
| Reject reasonable cause (229.13(e)) and redeposited checks (229.13(c)) | Flag them on observable facts | Reasonable cause is a facts-and-circumstances judgment a generator cannot honestly inject | Both could add legal loss reduction in a real bank |
| Gross return loss with no balance offset | Net of customer balances and recoveries | Measures the exposure the availability date creates | Real credit loss is lower; the policy ranking should hold, the dollar level will not |
| One book, one seed, static parameters | Many books and stress regimes | Results reproduce byte for byte in under a second | Absolute dollars are book specific; the ordering and the binding controls are the transferable claims |

## Run

```
cd artifacts/2026-12-18-funds-availability
PYTHONPATH=$PWD uv run python -m avails.cli bench
```

Writes `results/summary.json` and `results/summary.md` in about 0.5 seconds. Standard
library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-18-funds-availability
```

36 tests pass in about 2.7 seconds. `tools/gate.py` runs the suite twice and re-derives
both results files from the committed command.

## Results

Every figure is written by `python -m avails.cli bench` and re-derived by the repo gate.

| Policy | Breach deposits | Breach % of checks | Breach $ | Late $ days | Excess over legal $ days | Return loss | Loss % of returned | Notices |
|---|---|---|---|---|---|---|---|---|
| Release everything next day | 0 | 0.00 | $0.00 | 0.00 | -40,773,448.67 | $97,215.51 | 63.82 | 0 |
| Hold every check five business days | 9,029 | 100.00 | $12,663,969.57 | 42,124,700.01 | 41,793,134.01 | $7,696.48 | 5.05 | 0 |
| Day table without the $275 rule | 7,958 | 88.14 | $2,370,376.60 | 5,521,377.97 | 5,030,898.28 | $61,308.31 | 40.25 | 0 |
| Legal floor | 0 | 0.00 | $0.00 | 0.00 | 0.00 | $66,673.33 | 43.77 | 0 |
| Legal floor + every exception to the maximum | 0 | 0.00 | $0.00 | 0.00 | 20,559,434.21 | $56,619.09 | 37.17 | 890 |
| Legal floor + screened exceptions | 0 | 0.00 | $0.00 | 0.00 | 6,989,997.94 | $58,322.88 | 38.29 | 410 |
| Legal floor + return-aware ceiling | 0 | 0.00 | $0.00 | 0.00 | 233,548.03 | $56,619.09 | 37.17 | 21 |

Legal float required by the schedule is 83,950,475.67 dollars-days. The book has
1,200 accounts, 18,000 deposits, 9,029 check deposits, 8,691 customer-days with checks,
583 customer-days over $6,725, 197 new-account customer-days and 98 returned checks
worth $152,326.45.

### Reading the table

**The blanket five day hold is breached on every check deposit.** 9,029 of 9,029 check
deposits are late, because every check carries some day-1 money. Local checks are due
by day 2, nonlocal checks still owe their first $275 on day 1, and new-account checks
owe their first $6,725 on day 1. At the deadline $12,663,969.57 is unavailable, 61.35
percent of check value, and the late shortfall accumulates to 42,124,700.01
dollars-days. It also holds 41,793,134.01 dollars-days more than the legal floor.

**What that hold buys is real but illegal, and large.** It cuts return loss from
$66,673.33 at the legal floor to $7,696.48, a saving of $58,976.85, because releasing
only on day 5 holds the funds until most return notices have arrived. There is no legal way to buy that much protection: the
exception ladder below saves at most $10,054.24, because the statute only lets a bank
extend large deposits and repeated overdrafters, and only by 5 or 6 business days. The
blanket hold is not a conservative version of the schedule. It is a different,
non-compliant policy.

**The day table alone still breaches.** Releasing official checks day 1, local checks
day 2 and nonlocal checks day 5 looks like the regulation's table and is how most
disclosures read at a glance. It misses the first $275 of each customer's ordinary
checks on each banking day: 7,958 deposits are late, for $2,370,376.60 at the deadline
and 5,521,377.97 late dollars-days. That is the hidden rule the headline table exists
to expose.

**The legal floor is the reference, not the safest choice.** Releasing every tranche on
its date gives zero breaches, 83,950,475.67 dollars-days of required float and
$66,673.33 of returned check loss, 43.77 percent of returned value and 32.30 bps of
check volume. Releasing everything next day is also legal, since the dates are
ceilings, and costs $30,542.18 more loss while giving customers 40,773,448.67
dollars-days of early access.

**The exceptions bind, and the screen captures most of the legal saving.** Invoking
229.13(b) large deposits and 229.13(d) repeated overdrafts on every eligible
customer-day adds 20,559,434.21 dollars-days and 890 notices, and cuts loss by
$10,054.24 to $56,619.09 (37.17 percent of returned value). The observable screen
(prior return in 12 months or two negative days in six months) captures $8,350.45, 83.05
percent of that saving, for 6,989,997.94 extra dollars-days, 34.00 percent of the
maximum policy's float. The return-aware ceiling shows the limit: the same $10,054.24
saving at 233,548.03 extra dollars-days, 1.14 percent of the maximum's float. Per
dollar-day of extra hold the screen saves 0.1195 cents against 0.0489 cents for the
maximum policy, about 2.4 times the yield.

## Limits

- Synthetic book and synthetic return behavior. No real deposit, customer, bank or
  check data; every figure describes seed 20261218.
- Branch deposits only. ATM rules, mobile deposit cutoffs, redeposited checks
  (229.13(c)), emergency conditions (229.13(f)) and reasonable cause (229.13(e)) are
  not modeled.
- The new account schedule follows the common disclosure summary of 229.13(a)(1) (first
  $6,725 of all check deposits day 1, excess day 9). A narrower reading of the
  next-day check list would leave ordinary new-account checks without an explicit day-1
  deadline.
- Return loss is gross. No account balance offset, recovery, collection or chargeback
  credit is applied, so the dollar exposure is an upper bound and the ranking is the
  claim.
- One business day calendar and a 14:00 cutoff. The business day list is 229.2(g) as
  retrieved, including its omission of Juneteenth and its Sunday-only Monday rule. A
  different cutoff or bank calendar moves day 0 and can move deep numbers.
- Dollar thresholds are the 2025-07-01 values. The next indexed adjustment under
  229.11 is 2030-07-01, so the table would need new constants then.
- A single seed and one account per customer. 583 customer-days exceed the $6,725 cap
  and 197 are new-account days, enough for the exceptions to bind and for the screen to
  have something to screen, but absolute counts are not confidence intervals.
- Notice timing assumes the bank knows the exception at deposit time. A bank that learns
  of a repeated overdraft or large deposit later must mail within one business day of
  the facts, which this model does not exercise.
- Customer cost is reported in dollars-days, not priced in dollars. A bank with a 4
  percent deposit rate would value the blanket hold's 41,793,134.01 extra dollars-days
  differently, but no rate is assumed here.

## Next

1. Add 229.13(e) reasonable cause with observable paying-bank facts (prior return from
   the same routing number, payee mismatch, altered check) and compare its loss saving
   with the notice cost.
2. Model the ATM and mobile channels: 229.10(a)(2) second-day cash at the bank's own
   ATM, 229.12(f) fifth-day at a nonproprietary ATM, and mobile check cutoffs that move
   banking day 0.
3. Price the customer cost: a 4 percent deposit rate or a late-fee incidence model on
   the 6,989,997.94 screened dollars-days, to find where the screened policy stops
   being worth it.
4. Add a review capacity and notice production cost, so the screen has to choose which
   eligible customer-days to extend rather than holding every signal at once.
5. Run the whole table under the 2030-07-01 indexed thresholds and a 2027 holiday
   calendar, and confirm the ordering of policies and the binding controls hold.
