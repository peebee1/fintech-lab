# Beneficial ownership at 25 percent is a path problem

## Problem

A bank has to name every natural person who owns 25 percent or more of a company.
The ownership record for the customer lists its owners. Some of those owners are
other companies, and those companies have their own records. The 25 percent test
is therefore not a field on a form: it is a calculation over a graph, where a
person's share is the product of the percentages along the chain, and a person
who appears at two levels of the chain is the sum of both.

## Why it matters

A direct record check reads the customer's own ownership record and stops. On a
registry of 600 customer entities it reports 256 of the 1,134 beneficial owners
(22.57 percent) and finds nobody at all for 420 of the 600 customers. Every one
of those 420 is a filing that either has to be resolved by hand or goes in
incomplete. The gap is not an edge case. It is what a lazily owned company looks
like by default, because the layer that owns it is a company and the company's
record has to be pulled before any natural person can be tested.

## Design

A synthetic registry of 600 customer entities held through 1,357 holding
entities, 4,423 ownership edges, and 757 natural persons. Each customer sits
above a chain of holding entities of 0 to 6 layers. Every level has one holding
company owner plus zero to two natural persons, so the effective share of a
person at the top is the product of the shares along the chain, and the same
person can appear at more than one level.

A rule is defined by one parameter: how many holding layers beyond the
customer's own record it may open. `steps=0` reads the customer's record only.
`steps=k` pulls the records of every entity reached in `k` hops. `full` opens
every layer. For each rule the bench measures two things against the exact
closure:

- **Recall**, the share of true beneficial owners the rule reports. Every rule is
  a subset of the truth, so precision is 100 percent by construction and is
  printed in the results as a check, not as a headline.
- **Documents**, which is the number of holding company ownership records pulled
  plus one identity certification for each natural person reported. This is the
  customer effort the rule asks for, and it is the constraint that makes the
  choice between depths a tradeoff rather than a free improvement.

Ground truth is the exact rational closure of the same graph, not the float code
path the rules use. The float closure is cross-checked against it per customer
and person: the worst gap is 1.11e-16 and the worst error in the shares summing
to 100 percent is 2.22e-16.

### Decisions and tradeoffs

| Decision | Choice | What it costs | Why not the alternative |
|---|---|---|---|
| Test the share, not the record | Apply 25 percent to effective ownership | Every holding record pulled adds documents | Direct record only finds 22.57 percent and returns no owner for 420 customers |
| Combine every path | Sum each person's share across levels and paths | More persons cross the line than any single path suggests | A max-path rule misses a person at 20 percent direct plus 16 percent indirect, who is a 36 percent owner |
| Treat depth as a record budget | Report the full sweep from 0 hops to complete | Each extra layer is measured, not assumed free | A fixed "look two levels" rule still misses 190 customers' owners |
| At least 25 percent | Inclusive threshold, tolerance 1e-12 | 17 owners sit exactly on the line and must be kept | A strict greater-than rule silently drops those 17 |
| Exact truth | Fraction arithmetic for the answer key | A second implementation to keep in step | Labels from the generator would test the generator, not the closure |

## Run

```
cd artifacts/2026-12-21-beneficial-ownership
PYTHONPATH=$PWD uv run python -m ownergraph.cli bench
```

Writes `results/summary.json` and `results/summary.md` in under a second. Standard
library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-21-beneficial-ownership
```

29 tests pass in about 0.4 seconds. `tools/gate.py` runs the suite twice and
re-derives both results files from the committed command.

## Results

Measured on the committed book, seed 20261221.

| Policy | Owners found | Recall | Customers with no owner | Customers missing one | Entity records | Total documents | Extra documents |
|---|---|---|---|---|---|---|---|
| Direct record only | 256 | 22.57% | 420 | 490 | 600 | 856 | +0.0% |
| One hop | 591 | 52.12% | 201 | 345 | 1,114 | 1,705 | +99.2% |
| Two hops | 873 | 76.98% | 58 | 190 | 1,512 | 2,385 | +178.6% |
| Three hops | 1,056 | 93.12% | 6 | 65 | 1,769 | 2,825 | +230.0% |
| Four hops | 1,107 | 97.62% | 1 | 25 | 1,884 | 2,991 | +249.4% |
| Five hops | 1,131 | 99.74% | 0 | 3 | 1,941 | 3,072 | +258.9% |
| Full look through | 1,134 | 100.00% | 0 | 0 | 1,957 | 3,091 | +261.1% |

Precision is 100.00 percent on every row: no rule reports a person the exact
closure does not have at or above the line.

The first hop is the cheapest one. Opening the records of the customer's direct
company owners adds 335 owners and 849 documents, 2.5 documents per newly found
owner. The last 78 owners, the ones that need more than three hops, cost 266 more
documents (2,825 to 3,091), 9.4 percent more documents than the three hop rule.
A bank that stops at three hops misses 6.88 percent of the owners and 6 customers
have no reported owner at all.

Where owners become visible first:

| Policy | Owners first found |
|---|---|
| Direct record only | 256 |
| One hop | 335 |
| Two hops | 282 |
| Three hops | 183 |
| Four hops | 51 |
| Five hops | 24 |
| Full look through | 3 |

All 1,134 owners are attributed to exactly one layer, so the column adds up to
the truth by construction.

The line itself:

| Line | Persons flagged | Names beyond the legal line | Documents | Extra documents vs the 25 percent line |
|---|---|---|---|---|
| 5% | 1,570 | +436 | 3,527 | +14.1% |
| 10% | 1,495 | +361 | 3,452 | +11.7% |
| 15% | 1,386 | +252 | 3,343 | +8.2% |
| 25% | 1,134 | +0 | 3,091 | +0.0% |
| 50% | 422 | -712 | 2,379 | -23.0% |

On this book, 361 customer-person pairs sit between 10 and 25 percent and hold
10.74 percent of the equity at full look through. They are not beneficial owners
under the rule. A risk based line at 10 percent would name all 361 for 11.7
percent more documents than a complete look through at 25 percent.

## Limits

- The registry is synthetic and its chains are simple: one holding company owner
  per level, no shared holding companies, no cross-holdings, no trusts, no
  nominee arrangements, no cyclic structures, no voting versus economic share
  classes. Real registries have all of these, and shared holding companies in
  particular reduce the record cost per customer because one record serves many.
- Chains run to 6 layers. Deeper structures would raise the cost of full look
  through and would not change the shape of the curve.
- Ownership is modelled in exact basis points, so the 17 owners sitting exactly
  on 25.00 percent are cleaner than a real filing, where the same person might be
  reported at 24.999 percent by one registry and 25.001 percent by another.
- The control person prong is out of scope. A real filing also names one person
  with significant managerial control, which counts as a person record on every
  customer and is not modelled here.
- Documents count ownership records pulled and one certification per reported
  person. They do not price translation, certification, stale records, or the
  analyst time spent deciding whether a person already reported at one level is
  the same person at another.
- Precision is 100 percent by construction because the rule is exact on the
  graph. A production screen with name matching and fuzzy dates would have false
  positives that this bench cannot see.
- No claim is made about filing penalties or about which rule a regulator would
  accept. The measurement is recall and document cost against a defined truth.

## Next

- Add the control person prong and measure the filing as a whole, including the
  case where the control person is not an owner at all.
- Add shared holding companies and cross-holdings so one record can serve many
  customers, and see whether the per-customer document cost of full look through
  falls enough to change the recommendation.
- Test a pruning rule: stop opening records for a branch once no person reachable
  through it can cross the line given the remaining share. It should cut documents
  at full recall, and the bench can prove or refute that.
- Cache entity records across customer relationships and price a registry sync
  delay, so the 25 percent test runs on a record that may be months old.
