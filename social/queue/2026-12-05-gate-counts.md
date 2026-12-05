My gate ran every test suite twice and could not tell you how many tests it ran.

It printed a row of dots where the count belongs.

The cause was two flags, not a chain of bugs. The project sets `addopts = "-q"`, the gate passed another `-q`, and pytest stacked them into `-qq`, which suppresses the summary line entirely. So the check that compares two runs to catch nondeterminism was comparing two progress bars. It compared whether the dots looked the same.

That is the failure mode I keep finding in this repo, one call deeper each time. The dashboard published "48 passed" for every artifact, typed by hand into a JSON ledger, and no committed command had ever read that number back.

The fix is small. The gate now reads the summary, compares passed, failed, skipped and errors across the two runs instead of a line that carries the duration, and a new `--ledger` mode re-collects all 25 artifact suites and compares them with what is published: 25 of 25 agree, 989 artifact tests.

To prove it binds rather than assume it, I changed one ledger count from 48 to 47. The check exits 1 and names the entry: "dunning-timing: ledger publishes 47 tests, suite collects 48". The old code would have stayed green, because it never read a count.

The limit worth stating: this checks that the number of tests matches, not that any test is good. A suite of 48 assertions on nothing still passes both runs. Counting is the floor, not the proof.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/gate.py
