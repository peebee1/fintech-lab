My lab's ship record could count a ship with no code behind it, and both checks passed it.

The dashboard counts every row in state/ledger.json. A build row is meant to name its artifact directory, its suite and a number that re-derives.

I proved the hole before touching the fix. One phantom build row, path empty, added to the committed state: 57 ships and 33 build rows. state_check printed PASS, exit 0, zero disagreements. gate.py --ledger printed PASS, 32 of 32 published counts agree on 1,253 artifact tests, with the 33rd build row collected against nothing.

Two lines caused it. state_check checked a path only when the path was non-empty, and gate --ledger skipped any row outside artifacts/, the same way it skips a harden row.

Now both tools name it. A build row must point at a directory under artifacts/, and the same probe returns exit 1 from each, naming phantom-ship. The committed state still passes both, and six new tests pin it.

The limit: this proves a build row names an artifact directory. It does not prove the README quotes that directory's numbers correctly, which the per-artifact gate and repro tool cover.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/state_check.py
