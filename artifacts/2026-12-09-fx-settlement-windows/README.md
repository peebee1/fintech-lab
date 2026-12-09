# Settlement exposure is a calendar, not a ratio

Every FX desk reports a settlement risk number, and almost none of them quotes
it in hours. This artifact prices it as time: the minutes between the leg you
pay and the leg you receive, valued in dollars, on a book where both legs settle
at mid so the only risk left is the calendar.

The claim: a free change to payment timing removes 97 percent of the exposure,
and the 3 percent it cannot remove sits in one corridor where the currency you
owe closes before the counter leg can arrive.

## Problem

A spot FX trade is two payments in two countries. The yen leg settles in Tokyo
in the morning, the dollar leg settles in New York in the afternoon. In between,
one side has paid and the other has not, which is Herstatt risk: the loss is not
a rate move, it is a counterparty that fails at 10:00 with your money and before
their money arrives.

Desks model this as a notional limit per counterparty. That treats a two hour gap
and a nine hour gap as the same risk, and it hides which trades can be made safe
by simply waiting.

## Why it matters

The failure mode is rare and total. On this book, one counterparty defaulting at
its worst unpaid instant costs USD 30.18M against a fee of USD 10.6k to cover
the trades that cannot be held. A ratio of 2,834 to one is not a risk appetite
question, it is a pricing question: cover is nearly free and the exposure is not.

The other half matters more for a product team. Most of the exposure is not
tail risk at all, it is a queue that closes at the wrong hour, and the control
that removes it is a line of code rather than a contract.

## Design

Five policies over the same 2,400 trades. Receipt times are exogenous and
identical in every policy: our policy can move our leg and can never move
theirs, which is what makes the rows comparable.

| Policy | Our leg goes | Exposure | Fee |
|---|---|---|---|
| early_run | at the desk's morning batch in each currency | full timing gap | none |
| hold | when the receipt lands, forced out at the currency close | only where the close comes first | none |
| pvp_forced_only | PvP only where the hold cannot work | zero | per covered leg |
| pvp_gap_180 | PvP where the raw gap is 3 hours or more | partial | per covered leg |
| pvp_all | PvP every trade | zero | per leg |

Decisions and tradeoffs:

| Decision | Choice | Why | What it costs |
|---|---|---|---|
| Value the legs | USD at mid | funding is then pure timing, never P&L | a rate move between legs is a second risk, not modelled |
| Settlement windows | published RTGS hours, rounded | the gap is a real clock, not a parameter | holidays and cut-off changes are out |
| Receipts | counterparty batch plus a 20 to 80 minute lag | our policy must not move their leg | late receipts are clamped to the close instead of rolling |
| `hold` rule | pay at receipt plus 15 minutes, else at the window close | one line, testable, no fee | a forced payment is still exposed |
| PvP minute | 30 minutes into the shared window | both legs can exchange | ignores settlement service sessions and membership cost |
| Default stress | three largest names, worst instant under `early_run` | an upper bound, not an average | not a random draw and not an expected loss |
| Funding | each value date starts each currency at zero | measures the intraday need only | real nostros carry balances across dates |

Exposure is cents times minutes, so an average dollar of notional sitting unpaid
for one hour is one dollar hour. Funding is measured separately: a peak negative
balance per currency, and the time weighted shortfall that an intraday overdraft
would charge. PvP sets exposure to zero and leaves the currency debit alone,
which is why the funding column does not collapse with it.

## Run

```
cd artifacts/2026-12-09-fx-settlement-windows
PYTHONPATH=. uv run python -m fxsettle.cli bench   # rewrites results/
PYTHONPATH=. uv run python -m fxsettle.cli show     # prints, writes nothing
uv run pytest                                     # 34 tests
```

Stdlib only. No network, no wall clock, no paid key. The seed is fixed, and the
book is identical under any `PYTHONHASHSEED`, which is pinned by a test.

## Results

Book: 2,400 trades over 60 value dates, USD 5.41B notional at mid, median ticket
USD 1.52M, 14 counterparties.

| Policy | Peak exposure | Mean hours at risk | Peak funding | PvP legs | Fee | Default loss |
|---|---|---|---|---|---|---|
| early_run | USD 74.45M | 1.92 | USD 75.53M | 0 | USD 0 | USD 30.18M |
| hold | USD 12.38M | 0.06 | USD 59.14M | 0 | USD 0 | USD 0 |
| pvp_forced_only | USD 0 | 0.00 | USD 59.14M | 110 | USD 10.6k | USD 0 |
| pvp_gap_180 | USD 35.62M | 0.36 | USD 60.68M | 739 | USD 83.4k | USD 16.69M |
| pvp_all | USD 0 | 0.00 | USD 59.14M | 2,400 | USD 270.7k | USD 0 |

Timing alone: exposure falls 97.01 percent, peak exposure 83.4 percent, and the
carrying cost of the intraday shortfall falls from USD 114,756 to USD 69,546
over the 60 days, because the payment leaves later in the same window. That is
free.

What is left is 100 trades, all of them USD/INR. The rupee window closes at
11:00 UTC while Fedwire runs to 22:00. A dollar receipt can therefore land after
the rupee leg has closed for the value date, so no amount of holding helps.
Covering those 100 trades costs USD 10,646, takes exposure to zero, and avoids
USD 30.18M in the injected default year.

The pair table is the ordering that a notional limit gets wrong:

| Pair | Share of notional | Share of exposure | Mean raw gap |
|---|---|---|---|
| EUR/USD | 19.05% | 34.60% | 3.5 h |
| GBP/USD | 11.92% | 19.65% | 3.2 h |
| JPY/EUR | 9.10% | 0.00% | 0.0 h |
| JPY/USD | 26.90% | 1.63% | 0.1 h |
| USD/GBP | 11.10% | 7.39% | 1.3 h |
| USD/INR | 21.92% | 36.73% | 3.2 h |

The yen leg is 36 percent of notional and carries 1.6 percent of the exposure,
because Tokyo closes at 08:00 while the dollar window runs to 22:00, so the
receipt usually precedes the payment. The dollar leg against the rupee is 22
percent of notional and carries 37 percent of the exposure.

Two sweeps price the alternatives:

- Paying later inside the same window is a slope, not a step: offset 0 percent
  gives USD 26.84B of exposure, 100 percent gives USD 310.16M, and peak funding
  stops falling at 50 percent (USD 59.14M from there on).
- Covering by gap size is a proxy that cannot distinguish. A 30 minute threshold
  covers 1,230 trades to catch the 100 that matter, pays USD 139,250 against the
  USD 10,646 the exact hold test costs, and wastes a fee on 1,130 trades that a
  coffee break would have fixed.

At a 0.50 bp fee, total expected cost of the batch policy is USD 115,334. The
exact cover is USD 79,635, which is cheaper on expectation as well as on tail.
Covering the whole book is USD 306,575: 25.4 times the fee for the same zero
exposure.

## Limits

- Windows are published RTGS hours rounded to the hour, with no holidays and no
  cut-off changes. An Indian bank holiday makes the rupee corridor worse, not
  better, so the residual is a floor rather than an exaggeration.
- Receipts are clamped to the window close instead of rolling to the next value
  date, which understates both exposure and funding on the days it happens.
- Legs are valued at mid and the rate never moves. The second risk in an FX
  trade, that the rate at receipt differs from the rate at payment, is out of
  scope and would not change the ordering of the policies.
- The PvP fee is a swept assumption (0.10 to 3.00 bp), not a vendor price, and
  membership, credit lines and settlement service sessions are not modelled.
- The default stress picks the worst instant under `early_run` for the three
  largest names. It is an upper bound on one event, not an expected loss; the
  probability based expected loss is under USD 600 for the whole book.
- Funding is USD equivalent per currency per value date. Real nostros carry
  balances across dates and the peak would move with them.
- Five currencies and six pairs. A book that is mostly G10 pairs with overlapping
  windows would show a smaller gap and a smaller prize.

## Next

- Add the FX rate move between legs, so the model prices translation risk next to
  settlement risk instead of only the latter.
- Add the next value date roll and Indian holidays, then re-measure the residual
  corridor. The interesting question is how much of the USD 30.18M tail sits on
  a day the rupee window is closed.
- Replace the swept fee with a per instruction price and a fixed membership cost,
  which changes the break-even from a rate to a volume threshold.
- Model the counterparty's hold policy. If both sides wait, the trade never
  settles, and the equilibrium is probably a shared cut-off rather than one
  desk moving first.
