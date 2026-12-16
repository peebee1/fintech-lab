# Rate lock hedging: the borrower holds a free option

A mortgage rate lock is not a receivable. It is a promise to lend at a rate the
borrower can abandon. If yields fall before closing, the borrower walks to a cheaper
lender. If yields rise, the borrower closes at a rate the lender no longer wants to
own. The lender is short an option and hedges it with a short position in rates.

This artifact measures that option and the hedge ratios used against it. On a
synthetic book of 1,200 locks worth USD 435,615,789 over 75 days, with a 45 day lock
and a 6.5 year duration:

- The borrower's walk option costs USD 1,003,618, 23.04 bps of loan volume, which is
  30.7 percent of a 75 bp origination margin.
- A 100 percent hedge makes the 100 bp selloff cheap (+USD 5,451,481 total) and turns
  the 100 bp rally into a USD 25,029,493 loss. The rung that survives both tails is
  h=0.50, worst case USD 10,871,980.
- The hedge ratio that minimises variance in normal paths is 0.75, close to the 80.2
  percent expected pull-through. Its worst case across the same ladder is USD
  17,950,737, 65 percent worse than the 0.50 rung.
- No hedge ratio changes the expected loss. Across 256 zero-drift paths all four
  policies carry a mean rate P&L within one standard error of the same USD 1.0M
  option premium.

## Problem

A rate lock gives the borrower the right, not the obligation, to close. The lender
prices the loan at the lock and carries the rate exposure until the loan closes or
the borrower leaves. Two things happen when rates move:

- On a selloff, loans close at the locked rate and are worth less than par. A short
  Treasury position gains as yields rise and offsets the mark.
- On a rally, the loan is worth more than par, but the borrowers most in the money
  are the ones who leave. The lender keeps the loans that did not refinance and is
  still short the hedge it put on. The gain is capped, the hedge loss is not.

A hedge ratio has to answer both. The usual figure is expected pull-through: 80
percent of the pipeline. That number is a mean over paths, and a shock ladder has
two tails.

## Why it matters

Pipeline hedging is the control that stands between a mortgage originator and a
quarter of lost margin. After a 100 bp move, a USD 435M pipeline carries USD 28.3M of
duration exposure against USD 3.27M of origination margin. Yet the measurement a
product leader can point to is usually a vendor pull-through score, not a dollar
ladder and a stated limit.

The option is not small: 23.04 bps of volume sits in the walk right alone, before any
hedge cost, basis risk or operating expense. A lender that quotes a lock fee, or a
margin, without pricing that option is selling it for free. And because the hedge is
a martingale leg, no amount of hedging machinery removes the cost. It only chooses
which scenario pays: the quarter that rallies or the quarter that sells off.

## Design

The book is synthetic and seeded. Nothing here uses borrower, lender or market data.

- 1,200 locks, 16 a day over 75 business days, amount drawn lognormal with a USD
  340,000 median, clipped to USD 80,000 and USD 1,600,000. Median ticket USD
  335,764, total volume USD 435,615,789.
- Each lock lasts 45 business days. The note rate is the 10 year yield plus 175 bps,
  held at that spread.
- Each borrower has a switching threshold in rate terms: the improvement in the
  offered rate needed to leave. Lognormal with a 0.50 pp median and 0.55 sigma,
  clipped to 0.10 and 3.0 pp. Mean threshold 0.59 pp, median 0.50 pp, 11.42 percent of
  locks have a threshold at or below 25 bp.
- 10 percent of locks end in a rate invariant life event. The exit day is uniform
  over the lock. It is 101 locks in this book.
- 256 seeded zero-drift yield paths from 4.30 percent, 4 bp daily standard deviation.
  Paths end between 3.07 and 5.93 percent with intraday lows of 3.05 and highs of
  5.93 percent.

Accounting per lock, with modified duration D=6.5 years, amount A and rate change d
from lock to exit in percentage points:

- a closed loan marks at -A * D * d / 100 and earns a 0.75 percent origination margin;
- a fallen lock never becomes a loan, so its loan mark is zero;
- a short hedge of ratio h marks at +h * A * D * d / 100 for the days it is held.

This makes total rate P&L exactly affine in h. For a fixed path,
P&L(h) = base + h * unit, so the ex-post variance minimiser is a regression slope,
not a search. Two tests pin the identity and the accounting.

Policies:

| Policy | Hedge ratio |
|---|---|
| `unhedged` | 0 |
| `full` | 1.0 |
| `static_pull_through` | survival probability at lock, 0.8025 on this book |
| `delta` | survival probability given the rate path so far, rebalanced daily |

The delta policy never sees a borrower's threshold. It conditions the threshold
prior on survival (threshold above the best improvement seen so far) and the days
left, using a driftless Brownian first passage probability with Siegmund's 0.5826
daily monitoring correction. A rally shrinks the ratio as borrowers approach their
thresholds; a selloff raises it.

The shock ladder applies a parallel move to every lock at exit, from -100 to +100 bp
in 25 bp steps, for the five rungs 0, 0.25, 0.50, 0.75 and 1.0. The analytic option
value integrates the first passage density of a driftless Brownian motion with a
24 point tail quadrature, discounted for the life event preempting the walk.

Decisions and tradeoffs:

| Decision | Alternative | Why this one | What it costs |
|---|---|---|---|
| Duration held at 6.5 years, flat | Full reprice with convexity | Isolates the borrower's option as the only nonlinearity | The unhedged mark is linear in yield, so convexity of the loan itself is not measured |
| Constant 175 bp spread over the 10 year | Stochastic current coupon spread | One risk factor, exact attribution | No basis risk between Treasury hedge and loan yield is measured |
| Borrower threshold is a fixed rate gap | Dynamic life event and credit model | Deterministic, testable exit rule | Real borrowers also leave on credit, appraisal and moving dates |
| Daily monitoring with a continuity correction | Intraday monitoring | Matches the daily lock file and keeps the delta model consistent with the simulation | Intraday breaches are not seen |
| Parallel shocks at exit | Path dependent scenarios | Clean two tail table that separates the option from path noise | Path shape is covered separately by 256 paths |
| Zero drift in the paths | Rising or falling rate regime | Hedge ratios should not assume a forecast | A trending regime would move the mean of every policy together |
| One book, one seed | Multiple books and seeds | Results reproduce byte for byte | Book-specific thresholds drive the absolute numbers |
| 45 day lock, 1,200 locks | A year of production volume | Fits one build cycle and runs in seconds | Seasonality and volume mix are absent |

## Run

```
cd artifacts/2026-12-16-rate-lock-hedge
PYTHONPATH=$PWD uv run python -m ratelock.cli bench
```

Writes `results/summary.json` and `results/summary.md` in about 8 seconds. Requires
only the standard library.

```
PYTHONPATH=$PWD uv run python -m ratelock.cli ladder --shock -50
PYTHONPATH=$PWD uv run python -m ratelock.cli book
```

Tests, from the repo root:

```
uv run pytest artifacts/2026-12-16-rate-lock-hedge
```

34 tests, 0.2 seconds.

## Results

Every figure below is written by `python -m ratelock.cli bench` and re-derived by the
repo gate.

### The option

- Analytic value, continuous monitoring: USD 1,003,617.55, 23.04 bps of volume,
  30.7 percent of the USD 3,267,118 of origination margin.
- Unhedged mean rate P&L over 256 daily monitored paths: -USD 1,147,988.52, 26.35
  bps, with a standard error of USD 253,269. The two agree inside one standard error.
- Expected pull-through at lock: 80.2 percent. Realised pull-through over the paths:
  mean 81.5 percent, range 50.6 to 91.3 percent.

The wider simulated loss reflects discrete daily observation, where a crossing can
overshoot the threshold before it is seen.

### Shock ladder, total P&L in USD

| Shock bp | Pull-through | h=0.00 | h=0.25 | h=0.50 | h=0.75 | h=1.00 |
|---|---|---|---|---|---|---|
| -100 | 10.4% | 3,285,533 | -3,793,223 | -10,871,980 | -17,950,737 | -25,029,493 |
| -75 | 22.3% | 5,458,620 | 149,553 | -5,159,514 | -10,468,582 | -15,777,649 |
| -50 | 46.1% | 8,027,099 | 4,487,721 | 948,343 | -2,591,036 | -6,130,414 |
| -25 | 81.5% | 8,433,714 | 6,664,025 | 4,894,336 | 3,124,646 | 1,354,957 |
| 0 | 91.3% | 2,982,202 | 2,982,202 | 2,982,202 | 2,982,202 | 2,982,202 |
| +25 | 91.3% | -3,479,235 | -1,709,546 | 60,143 | 1,829,832 | 3,599,521 |
| +50 | 91.3% | -9,940,672 | -6,401,294 | -2,861,915 | 677,463 | 4,216,841 |
| +75 | 91.3% | -16,402,109 | -11,093,041 | -5,783,974 | -474,906 | 4,834,161 |
| +100 | 91.3% | -22,863,545 | -15,784,789 | -8,706,032 | -1,627,276 | 5,451,481 |

Worst total across the ladder by hedge ratio:

| h | Worst total, USD |
|---|---|
| 0.00 | -22,863,545 |
| 0.25 | -15,784,789 |
| 0.50 | -10,871,980 |
| 0.75 | -17,950,737 |
| 1.00 | -25,029,493 |

Read the two ends. At +100 bp the full hedge keeps USD 5,451,481: the closed loans
net to zero against the short, the hedge gains on the 8.7 percent that fall out on a
life event, and the book collects USD 2.98M of origination margin. At -100 bp the
same hedge loses USD 25,029,493: 89.6 percent of the book walks, and the short
position loses on every one of them. The unhedged book makes USD 3,285,533 on the
same rally because it only keeps the 10.4 percent that could not refinance. The
option is what makes the two ends of the same book asymmetric.

The 0.50 rung cuts the worst case to USD 10,871,980, 43 percent of the 1.00 rung and
48 percent of the unhedged rung. The rung chosen by normal-times variance, 0.75,
leaves USD 17,950,737 at risk.

### Hedge ratio sweep over 256 paths

| h | Mean rate P&L | Std rate P&L | Min | Max |
|---|---|---|---|---|
| 0.00 | -1,147,989 | 4,052,304 | -14,862,752 | 5,596,060 |
| 0.10 | -1,119,599 | 3,559,929 | -13,309,623 | 4,783,340 |
| 0.20 | -1,091,210 | 3,070,236 | -11,756,494 | 3,979,272 |
| 0.30 | -1,062,821 | 2,584,753 | -10,203,364 | 3,175,204 |
| 0.40 | -1,034,432 | 2,106,390 | -8,650,235 | 2,414,327 |
| 0.50 | -1,006,043 | 1,641,386 | -7,097,106 | 1,847,298 |
| 0.60 | -977,654 | 1,205,302 | -5,543,976 | 1,280,270 |
| 0.70 | -949,265 | 844,212 | -3,990,847 | 713,242 |
| 0.80 | -920,876 | 688,457 | -3,809,261 | 146,214 |
| 0.90 | -892,487 | 858,248 | -4,637,505 | -12,945 |
| 1.00 | -864,098 | 1,224,966 | -5,465,749 | 678,213 |

The standard deviation bottoms out around 0.75 to 0.80, near the 80.2 percent
pull-through. The ex-post variance minimiser is 0.747. The unhedged book has the
widest spread (USD 4,052,304) and the hedge ratio that halves it is nowhere near the
ratio that survives the ladder.

### Four named policies

| Policy | Mean rate P&L | Std | 5th pct | Worst path |
|---|---|---|---|---|
| unhedged | -1,147,989 | 4,052,304 | -7,979,929 | -14,862,752 |
| full | -864,098 | 1,224,966 | -3,494,963 | -5,465,749 |
| static_pull_through | -920,159 | 688,792 | -2,206,622 | -3,830,171 |
| delta | -888,316 | 662,474 | -2,261,246 | -3,697,044 |

Standard errors on the means are USD 253,269, 76,560, 43,050 and 41,405 in that
order. The means are the same number: hedging does not pay the option back, it
allocates the bill across rate scenarios.

The static pull-through hedge cuts the standard deviation from USD 4,052,304 to USD
688,792, 83 percent. The daily delta hedge reaches USD 662,474, 3.8 percent lower,
and its worst path is USD 3,697,044 against USD 3,830,171. Its 5th percentile is
slightly worse (-2,261,246 against -2,206,622). At 256 paths the standard deviation
carries roughly 4.5 percent relative error, so the delta edge is indistinguishable
from noise: the static ratio captures almost all of the hedge's value on this book.

## Limits

- Synthetic book and synthetic paths. No borrower, lender or market data.
- Duration is fixed at 6.5 years with no convexity and the spread over the 10 year is
  a constant 175 bp. The unhedged mark is linear in yields, so the loan's own
  convexity is not measured. Real pipelines also carry Treasury to current coupon
  basis risk.
- The borrower threshold is a fixed rate gap drawn from one prior. It does not vary
  with loan size, credit, time spent shopping or the size of the payment; real
  walk decisions respond to closing costs in dollars and to life events correlated
  with rates.
- The delta model knows the threshold prior but not the individual threshold. A
  lender that sees observables (loan size, prior coupon, lock extensions) would have
  a sharper hedge than the one measured here.
- Paths are zero drift with constant 4 bp daily volatility. Volatility clusters in
  real rate markets, and a vol regime that changes the option value would change
  every figure in the ladder.
- The 256 path sample pins the means only to about USD 0.25M for the unhedged book.
  The standard deviations carry about 4.5 percent relative error, which is why the
  delta hedge's 3.8 percent edge is reported as noise.
- One book seed. Threshold mix and volume determine the absolute dollar amounts; the
  shapes (the option premium, the two tails, the variance minimum near pull-through)
  are what should transfer.
- Daily monitoring. The 0.5826 continuity correction is an approximation, not a
  measurement of intraday breaches.
- No hedge transaction costs, margin calls, financing of the short or liquidity
  cost. The delta policy rebalances daily for free, which flatters it.
- Origination margin is 0.75 percent of the loan, an assumption. The option cost in
  bps of volume (23.04) does not depend on it, but the share of margin does.

## Next

1. Estimate the threshold from observables (loan size, prior note rate, number of
   locks at the same borrower) and measure how much of the delta hedge's edge
   returns once thresholds are partly known.
2. Add Treasury to current coupon basis risk and re-run the ladder: the hedge that
   survives a parallel move may not survive a spread move.
3. Price the lock fee. At 23.04 bps of volume and 4 bp daily volatility, what fee
   makes a 45 day lock neutral, and how does it scale with the volatility input?
4. Stress the threshold mix: a rally where 60 percent of borrowers hold thresholds
   under 50 bp, and the reverse.
5. Charge the hedge for margin and financing, then compare the static pull-through
   ratio with the delta policy again.
