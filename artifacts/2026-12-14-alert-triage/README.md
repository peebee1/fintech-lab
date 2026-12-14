# Alert triage: the queue that ignores the clock

A financial crime operations desk works one queue. Some alerts block a payment and
have to be released in two days. Others are filings with a thirty day clock. The
desk sorts by arrival, or by risk score, and the short clocks pass while the queue
looks healthy.

This artifact measures what the ordering costs. On a synthetic book of 7,328 alerts
over 120 days, with the same 5 analysts and the same 3,044.7 analyst hours:

- first come, first served: 247 deadlines missed
- highest score first: 173 deadlines missed
- earliest deadline first: 0 missed

Every one of the 247 first come, first served misses is a blocked payment on a two
day clock, completed on average 2.1 days after the payment should have been
released.

## Problem

An alert is created when a rule or a model fires on a transaction. An analyst has to
review it and decide: close, or escalate to a case. The work is bounded by two
things at once, capacity and a clock, and the clocks are not the same length.

- A blocked payment has a two day release clock. The customer is waiting.
- A structuring or velocity alert has a thirty day filing clock.
- A mule network alert has ten days.
- A geography anomaly has fifteen days.

Queues are usually ordered by arrival or by risk score. Neither is the same as the
deadline when the clocks differ, and a late release on a blocked payment is a
customer incident while a late filing is a regulatory one. The same desk owns both.

The question this artifact answers: at a fixed desk size, how many deadlines does
each ordering miss, what does the miss cost in truly suspicious activity, and what
does a risk based screen buy.

## Why it matters

Alert backlog is usually discussed as a headcount problem. Add analysts, clear the
queue. The measurement here says the ordering is worth between one and four analysts
before anyone is hired:

- worst ordering (first come, first served): needs 8 analysts to miss nothing
- best ordering without screens (deadline first): needs 4
- deadline first with a low score screen: needs 3

Nothing about the alerts changed between those runs. The book, the review times, the
capacity and the clocks are identical. Only the order and the cost of a low score
review changed.

The intuitive fix, rank by model score, is better than arrival order (173 misses
against 247) and still misses 48 blocked payments, because a score says how
suspicious an alert looks, not how soon its clock expires. It also misses 125 long
clock alerts by deferring them behind high scores, and those complete a mean of 5.94
days after their deadline.

## Design

Four policies, one simulation, one capacity knob.

| Policy | Order | Review cost |
|---|---|---|
| `fifo` | arrival day, then shuffled sequence | full review |
| `score` | highest score first, then arrival | full review |
| `deadline` | earliest deadline first, then score | full review |
| `tiered` | earliest deadline first, then score | full review, except a 3 to 6 minute template screen when the clock is over 10 days and the score is under 0.35 |

The engine is a day by day loop. At the start of a day, alerts detected that day join
a heap. Alerts are popped in the policy's order while minutes remain in the day's
budget. A review cannot be split, so leftover minutes are lost and reported as idle
time rather than padded into a fake finish.

An alert is late if it is finished after `detection day + clock`, whether or not it
is finished at all. The horizon runs thirty days past the last deadline so the bench
can tell "late but done" from "never done" instead of scoring both as unfinished.

Decisions and tradeoffs:

| Decision | Alternative | Why this one | What it costs |
|---|---|---|---|
| One desk, one queue, mixed clocks | Separate payment hold and filing queues | The contention is the artifact. Separate queues hide the fact that a release clock loses to a filing backlog | A real bank often has a specialist payments queue, so the measured conflict is the worst case, not every desk |
| Thirty day horizon past the last deadline | Stop at the last deadline | Late completions vanish if the run stops on the deadline | More days simulated, so utilisation is averaged over a longer window |
| Score is drawn from the true label with overlap | A perfect score | A perfect score would make the ordering question trivial | Catch rates here are better than a real model, which flatters the score policy |
| Template screen only above 10 days | Screen every low score alert | Screening a blocked payment on a template is not a real control | The screen saves less capacity than it could |
| Fixed 330 productive minutes per analyst day | Hours from a time and motion study | Synthetic and stated | No meeting or training load |
| Daily capacity, indivisible reviews | Fractional reviews | Analysts do not hand over half a review at 5pm | Up to one review's minutes per day are lost |

The book: five alert classes with class specific clocks, review times, amounts and
suspicious base rates, weekday volume, and ring bursts that triple a day's arrivals
for three days. Records are generated without ids, shuffled, then numbered, so no
tie break can read the label from position.

## Run

```
cd artifacts/2026-12-14-alert-triage
PYTHONPATH=$PWD uv run python -m alerttriage.cli bench
```

Writes `results/summary.json` and `results/summary.md`. Under one second.

```
PYTHONPATH=$PWD uv run python -m alerttriage.cli show --analysts 4
```

Prints the book totals and one line per policy at a given capacity.

Tests, from the repo root:

```
uv run pytest artifacts/2026-12-14-alert-triage
```

## Results

Book: 7,328 alerts over 120 days, 864 truly suspicious (11.79 percent), USD
22,780,934 of underlying transactions. Capacity is 330 review minutes per analyst
day. All figures below are produced by `python -m alerttriage.cli bench` and
re-derived by the repo gate.

At 5 analysts (1,650 minutes a day):

| Policy | Deadlines missed | Share of book | Suspicious caught before clock | Analyst hours | Mean queue wait |
|---|---|---|---|---|---|
| first come, first served | 247 | 3.37 percent | 90.39 percent | 3,044.7 | 1.83 days |
| highest score first | 173 | 2.36 percent | 100 percent | 3,044.7 | 2.10 days |
| earliest deadline first | 0 | 0 percent | 100 percent | 3,044.7 | 2.06 days |
| deadline first, low score screen | 0 | 0 percent | 98.96 percent | 2,004.0 | 0.37 days |

Misses by class at 5 analysts:

- first come, first served: `payment_hold` 247, nothing else
- highest score first: `geo_anomaly` 56, `payment_hold` 48, `mule_network` 36,
  `velocity` 22, `structuring` 11
- earliest deadline first: none
- deadline first, low score screen: none

What the order buys, holding capacity and work fixed:

| Analysts | first come | score | deadline | tiered | tiered misses |
|---|---|---|---|---|---|
| 3 | 4,834 | 2,884 | 5,021 | 0 | 0 |
| 4 | 1,290 | 1,186 | 0 | 0 | 0 |
| 5 | 247 | 173 | 0 | 0 | 0 |
| 6 | 48 | 30 | 0 | 0 | 0 |
| 7 | 4 | 16 | 0 | 0 | 0 |
| 8 | 0 | 8 | 0 | 0 | 0 |
| 9 | 0 | 2 | 0 | 0 | 0 |

Zero misses is reached at 8 analysts for arrival order, beyond 9 for score order, at
4 for deadline order, and at 3 with the screen.

The screen's price. The tiered policy closes 3,527 of 7,328 alerts (48.13 percent) on
a template, which saves 1,040.7 analyst hours, 34.18 percent, and removes every
deadline miss at 5 analysts. Nine truly suspicious alerts land under the 0.35 threshold
on a long clock and get closed by that template: 1.04 percent of the 864 suspicious
alerts, USD 14,281.60 behind them. The exhaustive queue misses none of them and the
arrival queue misses 83, with USD 591,461.46 behind those.

So the honest comparison is not "screening is free". It is: the screen trades 9 known
cases, USD 14,281.60, for 1,040.7 hours and zero deadline misses. Across the five
development seeds the screen closed 9 to 17 suspicious alerts and used 1,905 to 2,004
hours against 3,045 for the exhaustive queue, so that trade is the same shape every
time, with the case count moving and the hours staying near 2,000. Whether that is a
good trade depends on what an hour of analyst time costs and what the filing exposure
is, and this artifact does not price either.

## Limits

- Synthetic book. The 11.79 percent suspicious rate is high for a real alert book,
  chosen so the catch rates are computed over hundreds of alerts rather than a handful.
  A lower rate would make the screen's miss count smaller and the ordering results
  noisier, not different in sign.
- One undifferentiated desk. Real banks route sanctions and payment holds separately,
  and specialist queues would absorb the short clock contention shown here.
- Review time depends on the class and noise, not on the analyst, the time of day or
  the queue depth. Real desks slow down under backlog, which would make every policy
  worse and would penalise the long queues more.
- The score is a function of the true label plus noise, tempered by class. A real
  model has drift, feedback loops and a score distribution that moves. Here it is
  stationary by construction.
- The screen threshold of 0.35 is a choice, not a tuned parameter. No sweep of it is
  reported, so the frontier between hours saved and cases missed is not mapped.
- No money cost per analyst hour and no penalty per late filing, so the tradeoff is
  presented as counts and hours, not as a single number.
- One book, one seed in the committed results. The direction is stable across the
  five seeds run during development (7, 19, 41, 99, 123): at 5 analysts, arrival
  order missed 158 to 378 deadlines, score order 82 to 355, deadline order and the
  tiered queue 0. The screen closed 9 to 17 suspicious alerts depending on the seed,
  so the 9 reported here is the favourable end of that range.

## Next

1. Sweep the screen threshold from 0.1 to 0.6 and publish the frontier: hours saved
   against suspicious alerts closed by template. The current single point says a trade
   exists but not where it stops being worth it.
2. Add quality sampling on screened alerts, which is how a real desk would bound the
   miss count without reviewing everything.
3. Model analyst slowdown under backlog and see whether the screen's advantage grows.
4. Price an hour and a late filing, then report one expected cost per policy so the
   tradeoff collapses to a number a budget owner can argue with.
