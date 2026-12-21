# Beneficial ownership at 25 percent is a path problem

Synthetic registry of 600 customer entities held through 1,357 holding entities in chains up to 6 layers, 4,423 ownership edges, 757 natural persons named.
Rule under test: 25 percent or more effective ownership (31 CFR 1010.230 ownership prong).
The control person prong is out of scope and is not counted here.

## Book

| Item | Value |
|---|---|
| Customer entities | 600 |
| Holding entities | 1,357 |
| Ownership edges | 4,423 |
| Persons named in any record | 757 |
| Mean chain length | 2.26 layers |
| Longest chain | 6 layers |
| Beneficial owners (exact closure) | 1,134 |
| Owners per customer | 1.89 |
| Customers with no owner at or above 25 percent | 0 |
| Owners sitting exactly on 25.00 percent | 17 |
| Max error, shares sum to 1 | 2.22e-16 |
| Max gap, float vs exact closure | 1.11e-16 |

## Rules

| Policy | Owners found | Recall | Precision | Customers with no owner | Customers missing one | Entity records | Total documents | Extra documents |
|---|---|---|---|---|---|---|---|---|
| direct record only | 256 | 22.57% | 100.00% | 420 | 490 | 600 | 856 | +0.0% |
| one hop | 591 | 52.12% | 100.00% | 201 | 345 | 1,114 | 1,705 | +99.2% |
| two hops | 873 | 76.98% | 100.00% | 58 | 190 | 1,512 | 2,385 | +178.6% |
| three hops | 1,056 | 93.12% | 100.00% | 6 | 65 | 1,769 | 2,825 | +230.0% |
| four hops | 1,107 | 97.62% | 100.00% | 1 | 25 | 1,884 | 2,991 | +249.4% |
| five hops | 1,131 | 99.74% | 100.00% | 0 | 3 | 1,941 | 3,072 | +258.9% |
| full look through | 1,134 | 100.00% | 100.00% | 0 | 0 | 1,957 | 3,091 | +261.1% |

Total documents are entity ownership records pulled plus one identity certification per person reported. Extra documents are measured against the direct record only row.

## First layer where an owner becomes visible

| Policy | Owners first found |
|---|---|
| direct record only | 256 |
| one hop | 335 |
| two hops | 282 |
| three hops | 183 |
| four hops | 51 |
| five hops | 24 |
| full look through | 3 |

## Risk based lower lines, full look through

| Line | Persons flagged | Names beyond the legal line | Documents | Extra documents vs the 25 percent line |
|---|---|---|---|---|
| 5% | 1,570 | +436 | 3,527 | +14.1% |
| 10% | 1,495 | +361 | 3,452 | +11.7% |
| 15% | 1,386 | +252 | 3,343 | +8.2% |
| 25% | 1,134 | +0 | 3,091 | +0.0% |
| 50% | 422 | -712 | 2,379 | -23.0% |

## What the line leaves off

Persons between 10 and 25 percent effective: 361 customer-person pairs, holding 10.74 percent of the book's equity at full look through, none of whom is a beneficial owner under the 25 percent test.
