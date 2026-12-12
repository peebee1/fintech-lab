My reproducibility gate passed an artifact after I edited its published number by hand.

Not a bug in the comparison. A bug in what counted as a comparison. The manifest lets each output be declared byte (must match), structure (key tree must match, timings may drift), or volatile (produced, not compared). Volatile exists so a timing column does not make CI gate the runner. Nothing stopped an entry from declaring everything volatile.

So I wrote the probe I hoped would fail: one artifact, one summary file, committed value net 1234. Declared volatile. Edited the committed file to 999999. Ran the gate.

PASS. 0 files re-derived from code.

The gate was printing a contradiction and calling it green. Worse, a manifest key pointing at a renamed directory did not even reach the check: it raised inside the copy and killed `repro.py --all`.

The fix is three lines of refusal: an entry that declares no outputs fails, a missing artifact directory fails by name, and a run that compares zero files fails with the volatile count in the message.

After: the same tampered probe fails with "no committed file is compared: 2 output(s) declared volatile". All 28 committed artifacts still reproduce, each with 2 or more compared files. 1,181 tests.

The limit: a byte match proves the file came from the committed code, not that the code models the world correctly. A wrong assumption reproduces perfectly, every run, forever. Coverage also still follows the results/ convention, so an output written outside that directory is not enumerated.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/repro.py
