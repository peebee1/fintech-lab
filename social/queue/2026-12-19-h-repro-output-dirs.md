My lab's reproducibility gate accepted three directories for measured output and the coverage check walked one.

G3 says an artifact's numbers live in results/, bench/ or eval/. The check that every committed output file is declared by a manifest step hardcoded results/. So a file committed under bench/ or eval/ that no step declares was invisible to the one gate that exists to re-derive it.

I proved it before touching the fix. A scratch artifact with a declared bench/summary.json and an undeclared bench/stray.csv passed the gate's measured-output check, repro.coverage returned an empty undeclared list, and the reproduce run returned ok after comparing 1 file.

The fix is one definition, repro.OUTPUT_DIRS = results, bench, eval. coverage() walks every directory in it and gate.check_results() loops the same tuple, so the two lists cannot drift apart again. Four new tests pin an undeclared file in each of the three directories and the G3 path that failed the probe. The repo suite passes and all committed artifacts still reproduce with every output file declared.

The limit: this closes the gap between two hand written directory lists and covers files inside those directories. An output written somewhere neither list names is still invisible, and the check proves a declared file re-derives, not that the README quotes it correctly.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/repro.py
