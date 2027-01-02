# Hardening queue

Fixes to the repos people already see. Priority is impact x confidence / effort, per
`RUBRIC.md` section 5. Machine readable source is `state/hardening.json`.

| Priority | Repo | Fix | Defect |
|---|---|---|---|

## Closed

| Status | Repo | Fix |
|---|---|---|
| shipped | peebee1 | Add the profile README on the peebee1 account |
| shipped | shopping-concierge | Fix the wall-clock test that broke on its own |
| shipped | angelone-smartapi | Make the test suite runnable from a clean checkout |
| shipped | agentic-commerce-protocol-poc | Add CI to the ACP proof of concept |
| shipped | shopping-concierge | Add CI to shopping-concierge |
| shipped | agent-bazaar | Add CI and a frozen mock benchmark to agent-bazaar |
| shipped | all | Add repository topics and sharper descriptions |
| shipped | angelone-smartapi | Rewrite the Angel One README around risk, not returns |
| shipped | agentic-commerce-protocol-poc | Make the ACP benchmark a committed results file |
| shipped | shopping-concierge | Refresh the stale catalog and eval numbers |
| shipped | angelone-smartapi | Decide what the public main branch of the trading agent should show |
| shipped | angelone-smartapi | Decide what leaves the machine before the mandate branch is public |
| shipped | angelone-smartapi | Stop the SDK from writing bearer tokens into logs |
| shipped | shopping-concierge | Make the README's keyless evaluation number a gate |
| shipped | fintech-lab | Make the lab re-derive its own committed numbers in CI |
| shipped | fintech-lab | A new public repo passes the surface check until someone declares it |
| shipped | fintech-lab | The dashboard measures its streak against the ledger, not against the clock |
| shipped | fintech-lab | The gate could not read the test count it ran |
| shipped | fintech-lab | The repro gate only re-derived the results files somebody listed |
| shipped | fintech-lab | The secret scan skipped every file it exists to catch |
| shipped | fintech-lab | A manifest entry could declare every output volatile and compare nothing |
| shipped | fintech-lab | The three state files were never compared, and had drifted on 8 records |
| shipped | fintech-lab | A harden pick that failed its gate twice stayed in the hardening queue |
| shipped | fintech-lab | The repro coverage check walked results/ while the gate accepted bench/ and eval/ |
| shipped | fintech-lab | A build ship with no artifact path passed both checks |
| shipped | fintech-lab | The portability gate read one import form, and no test called it |
| shipped | fintech-lab | The repro gate never looked at what the command produced |
| shipped | fintech-lab | Two ledger rows can claim one artifact and both checks call it a pass |
| shipped | fintech-lab | The portability gate read only the Python and never the page the lab ships |
| shipped | fintech-lab | The portability gate read imports with a line regex the same import could walk past |
