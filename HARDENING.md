# Hardening queue

Fixes to the repos people already see. Priority is impact x confidence / effort, per
`RUBRIC.md` section 5. Machine readable source is `state/hardening.json`.

| Priority | Repo | Fix | Defect |
|---|---|---|---|
| 15.0 | fintech-lab | A new public repo passes the surface check until someone declares it | repo_meta.py --live walked only the repos declared in state/repo_meta.json, so a repo created today (correspondent-fees) reported live ok with no description and no topics until it was added by hand. The guard catches a rename or a delete because a declared repo goes missing from GitHub, but it cannot catch an addition, which is the other half of the same drift. |

## Done

| Repo | Fix |
|---|---|
| peebee1 | Add the profile README on the peebee1 account |
| shopping-concierge | Fix the wall-clock test that broke on its own |
| angelone-smartapi | Make the test suite runnable from a clean checkout |
| agentic-commerce-protocol-poc | Add CI to the ACP proof of concept |
| shopping-concierge | Add CI to shopping-concierge |
| agent-bazaar | Add CI and a frozen mock benchmark to agent-bazaar |
| all | Add repository topics and sharper descriptions |
| angelone-smartapi | Rewrite the Angel One README around risk, not returns |
| agentic-commerce-protocol-poc | Make the ACP benchmark a committed results file |
| shopping-concierge | Refresh the stale catalog and eval numbers |
| angelone-smartapi | Decide what the public main branch of the trading agent should show |
| angelone-smartapi | Decide what leaves the machine before the mandate branch is public |
| angelone-smartapi | Stop the SDK from writing bearer tokens into logs |
| shopping-concierge | Make the README's keyless evaluation number a gate |
| fintech-lab | Make the lab re-derive its own committed numbers in CI |
