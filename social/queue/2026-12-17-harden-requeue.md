My lab's own queue check had a hole on exactly one of its two queues, and the hole was the failure path.

The rule is simple: if a pick is recorded as parked or failed in the ledger, it cannot still sit queued in the file the selector reads. Otherwise the selector offers the same dead idea again the next day. That rule was enforced on the backlog and never on the hardening queue.

I proved it before touching anything. A scratch state directory with one harden item queued and the same id in ledger.failed printed PASS from the check, and the selector returned that id at priority 20.0. A pick that failed its gate twice would come back on the next harden day, forever, with every check green.

The fix is the same loop over the second queue, and the hardening markdown now prints each closed item's status instead of labelling everything Done, so a failed item can be recorded as failed without reading as a shipped fix.

The limit: this is a consistency check between three hand edited files. It catches a closed id that stayed queued. It does not stop a person from marking something parked when it should have been fixed.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/state_check.py
