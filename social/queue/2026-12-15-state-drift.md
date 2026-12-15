My lab's public ship count was wrong by two, and nothing in the repo could notice.

Three files describe the same work: the ledger is the public record of what shipped, the backlog and the hardening queue are where the work comes from. All three get edited by hand at the end of a run. Nothing had ever compared them.

They had drifted on 8 records. Two build ids in the ledger matched no backlog item. Two backlog items marked shipped had no ledger row. One hardening id had no queue item, and three shipped hardening items had no row. The dashboard counts the ledger, so it advertised 19 fixes while the hardening queue recorded 21 shipped. And a rejected idea stayed queued forever, because the selector never read the ledger's parked or failed list.

I wrote the check before I touched the data, so I could watch it fail: 8 disagreements, named one by one. Then I reconciled both sides. Two backlog items now point at the artifact they shipped as, one hardening id matches its row, and the two CI fixes from October 23 that never got logged are in the record, with the test counts and commits they already carried in the queue.

After: PASS, 50 ships before today's entry and 51 with it, 29 builds and 22 fixes. CI runs the check after the published test counts, and a test fails if that step is ever removed.

The limit: the check proves the three files agree with each other and with the tree. It cannot tell whether a shipped item was worth shipping. A row can be perfectly consistent and still be a bad idea.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/state_check.py
