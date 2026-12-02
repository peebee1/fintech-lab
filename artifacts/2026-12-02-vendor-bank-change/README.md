# Vendor bank change: verify the event, not the amount

A synthetic accounts payable book with 120 injected payment diversions, scored against
eight controls on the same data. The measure is net cost: fraud lost, plus early payment
discount given up, plus late fees, plus the staff time the control consumes.

## Problem

Business email compromise does not steal a card number. It changes the bank account on an
invoice, usually by replying inside a real thread, and the next payment run sends the money
to the attacker. The controls that most ERPs offer are the wrong shape for it:

- a name match, which the attacker copies exactly;
- a domain check, which the attacker defeats by compromising the vendor's real mailbox;
- an amount threshold, which the attacker defeats by splitting one payment into three.

None of those controls verifies the one fact that changed. A bank change and a first payment
to a new payee are events, and an event has to be confirmed on a channel the requester does
not control.

## Why it matters

The loss is the whole payment, not a fee, and it lands before anyone sees an error. A control
that holds 3 percent of payments for a phone call costs a few thousand dollars a year in delay
and staff. A control that misses the compromised mailbox class loses the class that carries the
real vendor's domain, which is exactly the class a domain check cannot see.

## Design

The unit is one payment request: sender domain, payee name, account, amount, scheduled pay
date, and the vendor master facts the control is allowed to read. A control returns a verdict
(`release`, `callback`, `block`) and names the rule that fired, so tests pin the signal rather
than only the outcome.

The generator builds 1,100 vendors and 18,000 invoices over 180 business days, then injects
120 theft attempts in four classes:

- `lookalike_domain`: a registered domain one edit from the vendor's own;
- `display_spoof`: the exact vendor name from a free mail provider;
- `compromised_mailbox`: the real vendor domain, the real thread, a new account;
- `new_payee`: a fictional vendor with no record to compare against.

Each attempt is split into one to three payment rows. Every row is labelled. Legitimate bank
changes (71 of them land inside the book) look identical to the compromised mailbox rows in the
inbox, which is the problem stated as data.

### Decisions and tradeoffs

| Decision | Alternative | Why |
|---|---|---|
| Key the control on the event (bank change, new payee) | Gate on payment size | A threshold is a function of how the attacker splits, not of the risk |
| Call back on the number on file | Reply to the email, or call the number in the signature | The email and the signature are the attack surface |
| Hold unknown domains for a callback | Block them | Portal and factor domains are legitimate; a block becomes a re-issued invoice |
| Fail the callback on a stale vendor phone | Assume verification always works | 55 of 1,100 vendor records carry a number the vendor no longer uses |
| Price the delay, not only the fraud | Compare catches alone | A one day hold on a 2/10 invoice gives up the 2 percent discount |
| Score net cost | Score recall | A control that holds 20 percent of the book can win recall and lose money |

## Run

```bash
cd artifacts/2026-12-02-vendor-bank-change
PYTHONPATH=. python -m bankchange.cli bench
PYTHONPATH=. python -m bankchange.cli show
uv run pytest            # from the lab root, or point pytest at this directory
```

`bench` writes `results/summary.json` and `results/summary.md`. No network, no wall clock, one
seed, integer cents.

## Results

Book: 1,100 vendors, 18,000 invoices, USD 124,602,986 over 180 days, median invoice
USD 4,788. Injected diversions: 120 attempts on 182 payment rows, USD 2,870,443, 2.30 percent
of invoice value, mean USD 23,920 an attempt. 29.67 percent of invoices carry a 2/10 discount
window. 158 first payments and 71 bank changes fall inside the period.

| Control | Holds | Hold precision | Fraud lost | Recall | Delay | Staff | Total |
|---|---|---|---|---|---|---|---|
| Release everything | 0 | n/a | USD 2,870,443 | 0.00% | USD 0 | USD 0 | USD 2,870,443 |
| Name matches the vendor record | 3,650 | 0.49% | USD 2,338,593 | 18.52% | USD 147,639 | USD 21,954 | USD 2,508,186 |
| Sender domain matches the record | 202 | 47.02% | USD 865,572 | 69.84% | USD 14,378 | USD 1,818 | USD 881,768 |
| Callback above USD 50,000 | 5 | 80.00% | USD 2,646,073 | 7.81% | USD 0 | USD 30 | USD 2,646,103 |
| Callback above USD 25,000 | 43 | 74.41% | USD 1,742,307 | 39.30% | USD 1,197 | USD 258 | USD 1,743,762 |
| Callback on every bank change | 279 | 56.27% | USD 595,314 | 79.26% | USD 5,362 | USD 1,674 | USD 602,350 |
| Second approver above USD 100,000 | 4 | 0.00% | USD 2,870,443 | 0.00% | USD 0 | USD 60 | USD 2,870,503 |
| Callback on change, unknown domain, or new payee | 562 | 31.13% | USD 63,464 | 97.78% | USD 26,702 | USD 3,372 | USD 93,538 |

Three findings, each visible in one row:

1. **The amount threshold is defeated by the ticket size before anyone splits it.** A
   USD 50,000 callback catches 7.81 percent of the value, because the mean attempt is
   USD 23,920. Lowering it to USD 25,000 reaches 39.30 percent, and USD 10,000 reaches
   83.57 percent, at 179 callbacks.
2. **Splitting removes the threshold entirely.** With every attempt split into three rows, a
   USD 25,000 threshold sees nothing and a USD 50,000 threshold stopped working at two rows.
3. **The domain check's entire miss is the class that carries the real domain.** It catches
   69.84 percent and loses exactly the `compromised_mailbox` class, USD 865,572, 30.15 percent
   of the value. Its 202 holds are 47 percent precise because invoice portals send from domains
   the vendor master does not know.

The event keyed control holds 562 payments over 180 days, 3.1 a day, at 31 percent hold
precision, and leaves USD 63,464 of the USD 2.87M on the table. Its total cost is USD 93,538
against USD 2,870,443 for releasing everything, 30.7 times cheaper. The second approver control
catches nothing at all: a second person reading the same email verifies nothing.

## Limits

- The callback's success is an assumption, not a measurement. It fails on the 55 vendors whose
  phone number on file is stale and on one new payee in twenty, which leaves 4 of 120 attempts
  through on this seed. A real callback programme has a different and probably worse rate.
- Fraud is generated, not observed. Real attempts are longer lived, use phone calls and
  invoices as well as email, and vary the ticket size within an attempt.
- Delay is one business day per callback and two per block. That is a model, not an SLA.
- The discount cost is 2 percent of the invoice when the hold crosses the 10 day window and the
  late fee is 1.5 percent, flat. Neither is contract specific.
- Staff time is USD 0.75 a minute for every hold, whether or not fraud is present.
- One book, one seed, no confidence intervals. The threshold sweep uses the book's own split
  pattern; the split table re-splits every attempt and is arithmetic, not a second simulation.
- The control assumes the number on file reaches the vendor. A compromised phone defeats it,
  and nothing in this model prices that.

## Next

- Drive the policies from the same generator with a callback that costs a day but fails when
  the vendor record was last verified more than a year ago, to price contact data hygiene.
- Add an inbound invoice channel where the bank change never arrives by email at all, which is
  the case no inbox control can see.
- Replace the synthetic books with a published BEC loss distribution and re-run the ladder, so
  the threshold result is stated against observed ticket sizes.
