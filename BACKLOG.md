# Backlog

Ranked by the rubric, not by enthusiasm. Machine readable source is `state/backlog.json`.
Run `python3 tools/select.py` for the selector's pick, including the anti repetition penalties.

## Open

| Score | Item | Theme | Claim |
|---|---|---|---|

## Closed

| Status | Item | Theme |
|---|---|---|
| shipped | Spend policy engine for agent-initiated payments | agentic-commerce |
| shipped | Settlement reconciliation that balances to zero | money-movement |
| shipped | Agent-to-agent credit with exposure limits and netting | agentic-commerce |
| shipped | Idempotency conformance suite for payment APIs | reliability |
| shipped | Money allocation and FX rounding engine | money-movement |
| shipped | Sanctions screening that cuts false positives | risk |
| shipped | Authorization-rate aware payment routing | acquiring |
| shipped | Subscription mandate simulator across rails | recurring |
| shipped | Chargeback representment state machine | risk |
| shipped | Broker order, fill, and position reconciliation | market-infra |
| shipped | Append only ledger with a provable close | money-movement |
| shipped | LLM underwriting judged by calibration, not vibes | credit |
| parked | PAN vault with scoped detokenization | security |
| parked | Bank statement to normalized ledger | data |
| parked | Regulatory change watcher for PSD3, RBI, MiCA | compliance |
| shipped | Confirmation depth priced by ticket, not copied from a doc | stablecoin |
| shipped | Consent refresh timed against the debit, not the calendar | open-banking |
| shipped | Intraday liquidity buffer sized against the settlement clock | treasury |
| shipped | Capture windows matched to merchant class, not to the calendar | payments |
| shipped | Card fee qualification gap and repair ranking | acquiring |
| shipped | SCA exemption selection priced against the fraud rate it moves | authentication |
| shipped | ATM cash replenishment priced by trip, by balance, and by service | cash |
| shipped | Correspondent charge codes priced by what the beneficiary receives | cross-border |
| shipped | Seller payout reserves priced against the hold and the risk band | payouts |
| shipped | Deposit sweep priced in yield, insurance, and operational links | deposits |
| shipped | Duplicate invoice detection priced against the recurring bill it resembles | payables |
| shipped | Vendor bank change verified on the event, not the amount | fraud |
| shipped | Dunning retry timing priced against the payday and the card expiry | billing |
| shipped | An unauthorized return rate is a ratio, not a risk score | payments |
| shipped | Settlement exposure priced in hours, not notional | settlement |
| shipped | Settlement fails priced by carry, not by the fine | market-infra |
| shipped | Financial crime alert triage against mixed regulatory clocks | compliance |
| shipped | Rate lock hedging priced as a short option | mortgage |
| shipped | Funds availability schedule and the five day hold that breaks it | banking |
| shipped | Beneficial ownership at 25 percent is a path problem | kyc |
| shipped | Posting order is a small part of the overdraft bill | checking |
| shipped | Charged-off recovery priced as a sell clock | collections |
| shipped | Wage garnishment withholding engine audited against one wrong rule at a time | payroll |
| shipped | Wash sale cost basis engine audited against seven wrong rules | tax |
| shipped | Dividend due bills on a T+1 register | corporate-actions |
