# Wage garnishment withholding audit: generated results

Seed 20261228. Every number is produced by `python -m garnish.cli bench` and written to `results/summary.json`. The book is synthetic.

## Book

- 2,500 workers, 52 weekly paychecks, 130,000 checks.
- Gross pay $91,243,011.05, disposable earnings $78,198,507.69, take-home pay $70,657,135.24.
- Median weekly gross $572.00, median disposable $506.83.
- Median disposable earnings are 88.4% of gross; median take-home pay is 90.8% of disposable earnings.
- 173 workers carry a consumer debt order (201 orders), 103 a support order (103 orders), 46 both. 28 workers carry two consumer debt orders.
- Federal minimum wage $7.25 an hour, so the weekly floor is $217.50 (30 times the wage).

## Policy ladder

Each policy is scored on the statutory order schedule, so only the rule differs.

| Policy | Withheld | Support | Creditor | Net vs statutory |
|---|---|---|---|---|
| Orders as served, no CCPA cap | $1,265,200.51 | $955,698.66 | $309,501.85 | +$219,000.05 |
| Support statutory, creditor cap on gross | $1,077,960.46 | $847,724.46 | $230,236.00 | +$31,760.00 |
| Support statutory, creditor cap on take-home pay | $1,046,030.94 | $847,724.46 | $198,306.48 | -$169.52 |
| Support statutory, creditor cap on disposable earnings, no floor | $1,063,715.78 | $847,724.46 | $215,991.32 | +$17,515.32 |
| Support statutory, creditor cap applied per order | $1,053,217.86 | $847,724.46 | $205,493.40 | +$7,017.40 |
| One 25 percent cap on disposable earnings with the floor, support included | $702,117.09 | $528,784.54 | $173,332.55 | -$344,083.37 |
| One 25 percent cap on disposable earnings, no floor, support included | $731,415.89 | $544,085.10 | $187,330.79 | -$314,784.57 |
| Statutory: separate caps, one aggregate creditor cap | $1,046,200.46 | $847,724.46 | $198,476.00 | ground truth |

### Error direction

Parentheses are paychecks. Short means less than the statutory engine. Over means more than the statutory maximum.

| Policy | Support short | Support over | Creditor over | Creditor short |
|---|---|---|---|---|
| Orders as served, no CCPA cap | - | $107,974.20 (895) | $114,419.58 (1,232) | $3,393.73 (66) |
| Support statutory, creditor cap on gross | - | - | $31,760.00 (1,334) | - |
| Support statutory, creditor cap on take-home pay | - | - | $14,012.28 (484) | $14,181.80 (869) |
| Support statutory, creditor cap on disposable earnings, no floor | - | - | $17,515.32 (577) | - |
| Support statutory, creditor cap applied per order | - | - | $7,017.40 (109) | - |
| One 25 percent cap on disposable earnings with the floor, support included | $318,939.92 (3,372) | - | - | $25,143.45 (260) |
| One 25 percent cap on disposable earnings, no floor, support included | $303,639.36 (3,343) | - | $13,978.62 (450) | $25,123.83 (260) |
| Statutory: separate caps, one aggregate creditor cap | - | - | - | - |

Workers touched: as_served over 121, short 0; creditor_gross over 105, short 0; creditor_takehome over 29, short 91; creditor_no_floor over 32, short 0; creditor_per_order over 10, short 0; single_cap_floor over 0, short 88; single_cap over 26, short 88.

### Worst single check

| Policy | Direction | Worker | Week | Policy withheld | Statutory withheld | Difference |
|---|---|---|---|---|---|---|
| as_served | over | W1263 | 36 | $425.00 | $97.55 | $327.45 |
| creditor_gross | over | W0318 | 37 | $568.94 | $458.83 | $110.11 |
| creditor_takehome | over | W0434 | 23 | $54.32 | $0.00 | $54.32 |
| creditor_takehome | short | W0846 | 23 | $154.50 | $197.33 | $42.83 |
| creditor_no_floor | over | W0434 | 23 | $54.32 | $0.00 | $54.32 |
| creditor_per_order | over | W1504 | 23 | $240.55 | $125.29 | $115.26 |
| single_cap_floor | short | W2222 | 7 | $199.02 | $565.23 | $366.21 |
| single_cap | over | W0434 | 23 | $54.32 | $0.00 | $54.32 |
| single_cap | short | W2222 | 7 | $199.02 | $565.23 | $366.21 |

## The floor

At a $7.25 minimum wage the floor is $217.50; 25 percent binds from $290.00 of disposable earnings upward.

| Disposable band | Checks | Workers | Creditor requested | Statutory withheld | With no floor |
|---|---|---|---|---|---|
| At or below the floor | 272 | 17 | $33,654.56 | $0.00 | $10,145.63 |
| Floor to 4/3 of the floor | 330 | 29 | $53,448.52 | $12,808.96 | $20,178.65 |
| 4/3 of the floor and above | 1655 | 158 | $257,109.77 | $185,667.04 | $185,667.04 |

The floor removes $17,515.32 of statutory creditor withholding across 602 paychecks.

| Minimum wage | Floor | Fully exempt checks | Partial checks | Creditor withheld | With no floor |
|---|---|---|---|---|---|
| $7.25 | $217.50 | 272 | 330 | $198,476.00 | $215,991.32 |
| $10.00 | $300.00 | 622 | 520 | $167,771.82 | $215,991.32 |
| $12.00 | $360.00 | 1008 | 593 | $139,503.83 | $215,991.32 |
| $15.00 | $450.00 | 1469 | 346 | $97,624.93 | $215,991.32 |

## Support orders

103 workers, 3,906 paychecks, $1,011,924.82 requested, $847,724.46 withheld at the statutory caps.

| Cap | Workers |
|---|---|
| 65 percent | 7 |
| 60 percent | 52 |
| 55 percent | 6 |
| 50 percent | 38 |

The tier cap binds on 895 paychecks: $341,206.04 requested, $177,005.68 withheld, $164,200.36 above the cap. The highest support withholding is 65.0% of disposable earnings.

## Both orders on one worker

436 paychecks across 36 workers carry a support order and a consumer debt order together.

- Mean combined withholding: 65.3% of disposable earnings.
- Maximum combined withholding: 85.0% of disposable earnings.
- Paychecks above 50 percent: 372; above 60 percent: 238; above 65 percent: 202; above 75 percent: 121.
- Withheld on those paychecks: $109,062.51, of which $75,789.07 support and $33,273.44 consumer debt.

## The 25 percent creditor cap

Consumer debt orders ask for $344,212.85. The statutory engine withholds $198,476.00, blocking $145,736.85 on 1,334 paychecks where the request exceeded the headroom.

| Creditor cap | Creditor withheld | Highest combined share | Paychecks over 50 percent |
|---|---|---|---|
| 15 percent | $136,807.02 | 75.0% | 794 |
| 20 percent | $173,014.03 | 80.0% | 838 |
| 25 percent | $198,476.00 | 85.0% | 872 |
| 30 percent | $215,039.52 | 90.0% | 872 |
| 35 percent | $223,965.62 | 90.0% | 872 |

## Two consumer debt orders

121 paychecks across 11 workers carry two consumer debt orders; 118 hit the aggregate headroom. Capping each order separately instead of in aggregate over-withholds $7,017.40.

## Invariants and binding controls

- disposable_identity_breaks: 0
- net_identity_breaks: 0
- withheld_above_requested_breaks: 0
- split_breaks: 0
- statutory_creditor_over_cap_breaks: 0
- statutory_support_over_cap_breaks: 0
- statutory_floor_violations: 0
- statutory_above_requested_breaks: 0
- policy_runs: 8
- floor_exempt_checks: 272
- floor_partial_checks: 330
- creditor_cap_binding_checks: 1334
- support_cap_binding_checks: 895
- multi_creditor_checks: 121
- multi_creditor_headroom_binding_checks: 118
- stacked_support_creditor_checks: 436
