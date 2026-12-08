My "every number is re-derived from code" gate only re-derived the files I remembered to list.

It compared each path a manifest declared and never looked at what else was sitting in results/. So a file the command writes, but nobody wrote down, was invisible to the only check in the repo that re-proves a number.

Four of 64 committed results files had shipped that way, across two artifacts, and the gate printed PASS on both. The FX rounding benchmark and the agent credit benchmark each held a summary and a table that no run ever re-derived. Copy them into a fresh repo, edit a number in one, nothing turns red.

The fix is a diff in both directions. Enumerate every file under results/, nested directories included, and require each one to be declared as byte, structure or volatile. A declared file that is not committed fails the same way. Because the check lives inside reproduce(), the CLI and the gate report it without a second code path.

I proved it binds before I fixed the data: G3 on both artifacts went from PASS to FAIL naming the exact two files each, then back to PASS once the four were declared. All four reproduce byte for byte, so they were under-declared, not stale.

After: 26 of 26 artifacts reproduce, 64 of 64 results files re-derived, 1,083 repo tests pass.

The limit: coverage follows the results/ convention. An output written outside results/ is still ungated, and this proves a file comes from code, not that the code is right.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/repro.py
