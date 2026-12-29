Two different ship ids can point at one artifact directory, and both of my lab's state checks called it a pass.

The lab publishes one ship as one directory of code, one suite and one number. state_check.py checked duplicate ids in the ledger and gate.py --ledger checked each artifact path by itself, so nothing compared the paths to each other. A probe on the committed state plus one extra build row pointing at the existing garnishment-cap artifact returned PASS from both: 63 ships counted for 62 artifact directories, and the gate line read "36 of 35 published counts agree, 1406 artifact tests collected", because the duplicate row pulled the same 42 tests in again.

Same gap on the queues: two hardening items sharing an id passed state_check, and the selector would offer the id twice.

The fix makes state_check name build rows that share an artifact path and ids that repeat in either queue, and gate.py --ledger fails the second row naming both ids and stops counting its tests. The same probe now fails both checks, and the committed state still prints 35 of 35 agree on 1364 artifact tests. 1475 tests pass.

The limit: paths are compared after stripping a trailing slash, so two spellings of one directory that differ in case would still read as two ships, and the gate only enforces this for paths under artifacts/, because harden rows that point at tool files are skipped by design.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/state_check.py
