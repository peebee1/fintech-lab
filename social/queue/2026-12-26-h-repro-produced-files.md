My lab's reproducibility gate re-derives every committed number from code, and for one whole class of drift it had never looked at the run's own output.

Every artifact commits its results. A manifest step says how to regenerate them, the tool copies the artifact to a scratch directory, deletes the declared outputs, runs the command and compares bytes. Two earlier fixes closed one side at a time: the gate used to check only the paths it was told about, then it checked only the committed files under results/ while the gate also accepted bench/ and eval/.

The third side was what the command actually wrote. I proved it with a probe: an artifact whose command writes results/summary.json and results/extra.json, with only the first one committed and declared, came back ok comparing 1 file, no failures. Start writing a new results file, forget to commit it, and the published record is missing a number the code produces while the gate prints PASS.

The fix is one helper that enumerates output files under the same three directories the gate accepts, and the scratch run's files are now diffed against both the declared set and the committed set. The same probe now fails naming results/extra.json. All 34 committed artifacts still reproduce, 1322 artifact tests, so the wider check added coverage and no false positive. 4 new tests cover it, suite at 1429 passed.

The limit: the produced check only sees files that land under results/, bench/ or eval/. A command that writes a results file somewhere else in the artifact is still invisible.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/repro.py
