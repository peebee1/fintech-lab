The compliance number your bank judges you on goes up when you decline risky payments.

An unauthorized return rate is unauthorized returns divided by debits initiated. Both sides are yours to move, and the cheap side is the denominator.

36,000 synthetic ACH debits and 562 come back unauthorized, 1.56 percent, from 253 payers. 309 of those returns are the same payer failing again, because a revoked mandate keeps getting debited until someone notices.

So I priced every lever on the same book. Blocking a payer after their first unauthorized return takes the rate to 0.72 percent and costs USD 17,960 of collections they would have made anyway: USD 213.81 per basis point. Adding three retries on insufficient funds takes it to 0.64 percent and earns USD 30,218, because a retry that fails is still a debit. Of the 15 basis points the retry buys, 10 come from attempts that collected nothing.

And the control that looks best is the one that hurts the number. An affordability screen that removes 4,263 insufficient funds debits makes the ratio 9 basis points worse, because new payers have not had time to revoke anything.

The limit: this is one synthetic book on one seed, the ceiling is a parameter rather than a citation, and a control that defers a debit instead of declining it would leave the ratio unchanged.

Code and the full table: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2026-12-07-ach-returns
