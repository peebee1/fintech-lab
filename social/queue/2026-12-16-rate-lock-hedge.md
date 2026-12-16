A rate lock is not a receivable. It is a free option the borrower holds against your hedge.

A borrower locks a rate. If yields fall before closing, they walk to a cheaper lender. If yields rise, they close at the rate you locked, against a short position you are carrying. Same book, opposite tails.

On 1,200 synthetic locks worth USD 435,615,789 over 75 days, the walk option costs USD 1,003,618, 23.04 bps of loan volume and 30.7 percent of a 75 bp origination margin. It is not a rounding error, and no hedge ratio removes it.

The hedge ratio only chooses which quarter pays. A 100 percent hedge turns a 100 bp selloff into a USD 5,451,481 gain and a 100 bp rally into a USD 25,029,493 loss, because 89.6 percent of the book walks and the short loses on every one of them. The 0.50 rung cuts the worst case to USD 10,871,980. The ratio that minimises variance in normal paths, 0.75, sits near the 80.2 percent expected pull-through and leaves USD 17,950,737 at risk.

Across 256 zero-drift paths, all four hedge policies carry a mean rate P&L within one standard error of the same USD 1.0M option premium. A daily delta hedge beats the static pull-through ratio by 3.8 percent of standard deviation, which at 256 paths is inside the noise.

The limit: synthetic book, constant 6.5 year duration, no convexity, one constant 175 bp spread, and borrower thresholds drawn from one distribution. It prices the shape of the option, not a particular lender's pipeline.

Code and numbers: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2026-12-16-rate-lock-hedge
