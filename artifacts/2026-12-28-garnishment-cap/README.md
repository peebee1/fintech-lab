# The 25 percent garnishment cap is two caps, and neither is on gross

## Problem

A garnishment order arrives at payroll and the employer has to decide how much
of this week's check to hand over. The rule is federal statute, 15 U.S.C. 1673
(Title III of the Consumer Credit Protection Act), and it is four decisions:
what counts as disposable earnings, the lesser-of formula for a consumer debt
(25 percent of disposable earnings, or the excess over 30 times the federal
minimum wage), a separate 50 to 65 percent ceiling for support orders, and
whether competing orders share one ceiling. The statute is short. Implementations
disagree at the edges, and the edges are where the money is.

This bench implements the statute on a synthetic weekly payroll of 2,500 workers
and scores seven policies that each break one rule: the cap priced on gross, on
take-home pay, or without the floor; the cap applied per order instead of in
aggregate; one 25 percent cap applied to every order, support included; and
orders served with no cap at all.

## Why it matters

Pricing the 25 percent cap on gross pay over-withholds $31,760.00 from 105
workers, 16.0 percent above the $198,476.00 the statute allows. Applying one 25
percent cap to every order leaves $318,939.92 of court-ordered child support
unwithheld across 88 workers, 37.6 percent of the support the statute would
withhold. Dropping the 30 times minimum wage floor takes $17,515.32 from 32
workers. Capping each consumer debt order separately over-withholds $7,017.40
from 10 workers who carry two orders. None of these is a coding bug; each is one
wrong assumption about the rule.

The fifth result is the one a payroll product manager should remember. A support
order and a consumer debt order are two separate caps, so they do not share a
ceiling. On the 436 paychecks where both apply, the statutory engine withholds a
mean 65.3 percent of disposable earnings and as much as 85.0 percent, and on 372
of those paychecks it withholds more than half. 36 workers have both orders
active in the same week. Federal law permits it; some states are tighter, which
this bench does not model.

## Design

### The book

- 2,500 workers, 52 weekly paychecks, 130,000 checks, $91,243,011.05 of gross
  pay, $78,198,507.69 of disposable earnings, $70,657,135.24 of take-home pay.
- Hourly wages drawn from five bands from $7.25 to $60.00. Hours are full time
  (40), part time (16 to 32) or variable (6 to 40 a week). Optional 401(k)
  deferrals of 2 to 8 percent and health premiums of $20 to $150 a week.
- 173 workers carry a consumer debt order (201 orders; 28 workers carry two),
  103 a support order (103 orders), 46 both.
- A request is either a percentage of disposable earnings or a fixed weekly
  amount. Consumer debt orders also carry a balance which the statutory engine
  pays down. Support orders are ongoing.

### The rule engine

```
disposable = gross - FICA (7.65 percent) - federal income tax (2025 single filer)
creditor headroom = min(25 percent of disposable, max(0, disposable - 30 * $7.25))
support cap = 50 / 55 / 60 / 65 percent of disposable
```

The support tier is 50 percent when the worker supports another spouse or child
and 60 percent otherwise, rising by 5 points when the order is more than 12 weeks
in arrears (15 U.S.C. 1673(b)(2)). The minimum wage floor does not apply to
support orders. Consumer debt orders share one headroom in aggregate; support
orders share one tier cap. Competing orders are paid in service order. The
formula, the floor and the tier table come from 15 U.S.C. 1673, 29 CFR 870.10
and DOL Fact Sheet 30; the worked bands ($217.50, $290, 25 percent) are pinned
in tests.

Every policy is scored on a frozen schedule: the weeks each order is active and
what it requests, as the statutory engine would run it. A policy that withholds
more cannot shorten an order and one that withholds less cannot stretch it, so a
check-by-check difference is the rule and not a change in the order book. The
tradeoff is stated in Limits.

### The policies

| Policy id | What it changes |
|---|---|
| `as_served` | No cap; withholding is the sum of orders, capped only at gross pay |
| `creditor_gross` | Support statutory; consumer debt cap is 25 percent of gross, no floor |
| `creditor_takehome` | Support statutory; consumer debt cap is 25 percent of take-home pay, no floor |
| `creditor_no_floor` | Support statutory; consumer debt cap is 25 percent of disposable, no floor |
| `creditor_per_order` | Support statutory; consumer debt cap per order instead of in aggregate |
| `single_cap_floor` | One 25 percent cap on disposable, with the floor, support included |
| `single_cap` | One 25 percent cap on disposable, no floor, support included |
| `statutory` | Separate support and consumer debt caps; one aggregate consumer debt headroom |

### Decisions and tradeoffs

| Decision | Choice | What it costs | Why not the alternative |
|---|---|---|---|
| Pay period | Weekly paychecks | The floor is one multiple (30); biweekly is 60, monthly 130 | A weekly book isolates the rule; the multiples are arithmetic |
| Disposable earnings | Gross minus FICA and federal income tax | No state or local tax, which is also legally required | One tax table keeps the arithmetic auditable |
| Voluntary deductions | 401(k) and health premium are added back | Their size is assumed | This is the gap between take-home pay and disposable earnings, and the `creditor_takehome` row needs it |
| Order schedule | Frozen at the statutory run for every policy | A policy that withholds less does not show a longer collection | One rule per policy, no path dependence in the audit |
| Support caps | 50/55/60/65 percent by another dependent and 12 week arrears | State child support rules are separate and not modelled | These are the federal CCPA tiers the statute states |
| Consumer debt floor | Federal $7.25 minimum wage only | A state with its own floor would exempt more | Swept from $7.25 to $15.00 instead of asserted |
| Allocation across orders | Service order, including inside the single-cap policies | Which creditor is paid is state law | Totals do not depend on the allocation among consumer debt orders |
| Amounts | Integer cents, 25 percent floored | At most one cent conservative per check | No float drift in the identities |

## Run

```
cd artifacts/2026-12-28-garnishment-cap
PYTHONPATH=$PWD uv run --project ../.. python -m garnish.cli bench
```

Writes `results/summary.json` and `results/summary.md` in under a second.
Standard library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-28-garnishment-cap
```

42 tests pass in about 2.5 seconds. `tools/gate.py` runs the suite twice and
re-derives both results files with the committed command.

## Results

Measured on the committed book, seed 20261228. Full generated tables are in
`results/summary.md`.

### Policy ladder

| Policy | Withheld | Support | Consumer debt | Net vs statutory |
|---|---|---|---|---|
| Orders as served, no cap | $1,265,200.51 | $955,698.66 | $309,501.85 | +$219,000.05 |
| Support fixed; creditor cap on gross | $1,077,960.46 | $847,724.46 | $230,236.00 | +$31,760.00 |
| Support fixed; creditor cap on take-home | $1,046,030.94 | $847,724.46 | $198,306.48 | -$169.52 |
| Support fixed; creditor cap without the floor | $1,063,715.78 | $847,724.46 | $215,991.32 | +$17,515.32 |
| Support fixed; creditor cap per order | $1,053,217.86 | $847,724.46 | $205,493.40 | +$7,017.40 |
| One 25 percent cap, with the floor, support included | $702,117.09 | $528,784.54 | $173,332.55 | -$344,083.37 |
| One 25 percent cap, no floor, support included | $731,415.89 | $544,085.10 | $187,330.79 | -$314,784.57 |
| Statutory | $1,046,200.46 | $847,724.46 | $198,476.00 | ground truth |

Taking the cap on take-home pay moves withholding in both directions and lands
within $169.52 of the statutory total: it is short $14,181.80 on 869 paychecks
where voluntary deductions shrink the base, and over $14,012.28 on 484 paychecks
where the floor binds. The net number is almost zero and the redistribution is
the finding.

### Error direction

Parentheses are paychecks. Short means less than the statutory engine; over
means more than the statutory maximum.

| Policy | Support short | Support over | Consumer debt over | Consumer debt short |
|---|---|---|---|---|
| Orders as served, no cap | - | $107,974.20 (895) | $114,419.58 (1,232) | $3,393.73 (66) |
| Support fixed; creditor cap on gross | - | - | $31,760.00 (1,334) | - |
| Support fixed; creditor cap on take-home | - | - | $14,012.28 (484) | $14,181.80 (869) |
| Support fixed; creditor cap without the floor | - | - | $17,515.32 (577) | - |
| Support fixed; creditor cap per order | - | - | $7,017.40 (109) | - |
| One 25 percent cap, with the floor, support included | $318,939.92 (3,372) | - | - | $25,143.45 (260) |
| One 25 percent cap, no floor, support included | $303,639.36 (3,343) | - | $13,978.62 (450) | $25,123.83 (260) |

The worst single check under the gross cap is W0318 in week 37: $568.94
withheld against $458.83, a difference of $110.11. Under the one-cap policy it
is W2222 in week 7: $199.02 withheld against $565.23, short $366.21 of a support
order.

### The floor and the support tier

| Disposable band | Paychecks | Workers | Requested | Statutory withheld | With no floor |
|---|---|---|---|---|---|
| At or below $217.50 | 272 | 17 | $33,654.56 | $0.00 | $10,145.63 |
| $217.50 to $290.00 | 330 | 29 | $53,448.52 | $12,808.96 | $20,178.65 |
| $290.00 and above | 1,655 | 158 | $257,109.77 | $185,667.04 | $185,667.04 |

The floor removes $17,515.32 of statutory consumer debt withholding across 602 of
the 2,257 paychecks that carry a consumer debt order. Raising the minimum wage
moves the floor: at $15.00 the floor is $450.00 a week, 1,469 paychecks are fully
exempt, and consumer debt withholding falls to $97,624.93 from $198,476.00.

| Minimum wage | Floor | Fully exempt paychecks | Partial paychecks | Consumer debt withheld |
|---|---|---|---|---|
| $7.25 | $217.50 | 272 | 330 | $198,476.00 |
| $10.00 | $300.00 | 622 | 520 | $167,771.82 |
| $12.00 | $360.00 | 1,008 | 593 | $139,503.83 |
| $15.00 | $450.00 | 1,469 | 346 | $97,624.93 |

Support orders: 103 workers, 3,906 paychecks, $1,011,924.82 requested, $847,724.46
withheld. The tier cap binds on 895 paychecks, removing $164,200.36 from what the
orders ask. Tier mix: 38 workers at 50 percent, 6 at 55, 52 at 60, 7 at 65. The
highest support withholding is 65.0 percent of disposable earnings, and the floor
never applies to it.

### Two orders on one worker

| Measure | Value |
|---|---|
| Paychecks with both a support order and a consumer debt order | 436 |
| Workers | 36 |
| Mean combined withholding, share of disposable earnings | 65.3% |
| Maximum combined withholding, share of disposable earnings | 85.0% |
| Paychecks above 50 / 60 / 65 / 75 percent | 372 / 238 / 202 / 121 |
| Withheld on those paychecks | $109,062.51 |

The highest observed share is 85.0 percent: a 60 percent support tier plus the 25
percent consumer debt cap. The theoretical ceiling is 90 percent if a 65 percent
tier also fills the consumer debt cap; this book did not produce that pair. 46
workers carry both kinds of order at some point in the year and 36 have both
active in the same week.

### The consumer debt cap in isolation

Consumer debt orders request $344,212.85 over the year. The statute allows
$198,476.00 and blocks $145,736.85 on 1,334 paychecks where the request exceeded
the headroom. Raising the cap above 25 percent adds 8.3 percent at 30 and a
further 4.2 percent at 35, because requests top out at 35 percent of disposable
earnings on this book:

| Cap | Consumer debt withheld | Highest combined share | Paychecks over 50 percent |
|---|---|---|---|
| 15 percent | $136,807.02 | 75.0% | 794 |
| 20 percent | $173,014.03 | 80.0% | 838 |
| 25 percent | $198,476.00 | 85.0% | 872 |
| 30 percent | $215,039.52 | 90.0% | 872 |
| 35 percent | $223,965.62 | 90.0% | 870 |

121 paychecks carry two consumer debt orders; 118 of them hit the aggregate
headroom. Capping each order separately over-withholds $7,017.40 on 109 paychecks
across 10 workers.

Invariants across 8 policies and 130,000 paychecks: 0 breaks in the disposable
identity, 0 in the net identity, 0 in the per-order split, 0 where withholding
exceeds an order, 0 where the statutory engine exceeds a cap or the floor.
Controls that bit: 272 fully exempt and 330 partial floor paychecks, 1,334
consumer debt cap bindings, 895 support cap bindings, 118 multi-order headroom
bindings, 436 stacked paychecks.

## Limits

- The book is synthetic and one seed. Wages, hours, order rates, request
  percentages and balances are modelling assumptions, not a survey of any
  payroll portfolio or court data.
- Federal law only. States may cap garnishment lower, raise the exemption, set
  a floor on their own minimum wage, or set their own support rules; the
  federal CCPA is a ceiling, not a promise that a state allows this much.
- No state or local income tax, no tax credits, no filing status other than
  single, no FICA wage cap (the highest modelled annual wage is $124,800, below
  the Social Security base). Disposable earnings are therefore a little higher
  than a real weekly calculation, and every cap is a little higher with them.
- Not modelled: tax levies and bankruptcy orders (both outside the 25 percent
  cap), lump sums, bonuses, commissions, tips, pay periods other than weekly,
  multiple concurrent support orders, and employer-requested proof of arrears.
- Every policy is scored on the statutory order schedule. A real engine that
  withholds less leaves consumer debt balances open longer, so its yearly
  requested dollars and its collection cost would differ; this bench measures
  the withholding rule, not the collection path.
- The two "one 25 percent cap" policies are a common reading of the statute, not
  an audit of any vendor's payroll code. No real payroll product was tested.
- Requests are synthetic and include amounts above the caps so the caps bind;
  the cap-binding counts are properties of this book.
- Integer cents floor the 25 percent and the floor arithmetic. At most one cent
  per paycheck.

## Next

- Add state overlays as a second table: state cap, state floor, state support
  rules, and count the rows where the state is stricter than the federal rule.
- Let the order schedule respond to each policy and measure how much longer a
  lower withholding rule leaves consumer debt outstanding over a year.
- Add tax levies and bankruptcy orders, which are outside the 25 percent cap and
  have their own exemption tables, so the ladder covers the other order classes.
- Sweep pay periods (weekly, biweekly, monthly) to price the 30, 60 and 130
  multiples and check that the implementation applies them per pay period.
- Check the engine against a published garnishment calculator from a state court
  or the DOL, with a small fixture set, so the rule is verified by a third party.
