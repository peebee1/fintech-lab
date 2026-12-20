A book that reconciles to the broker alone is 844 shares and INR 27.2 lakh from the exchange tape, and it reports zero breaks the whole time.

This week I promoted that one out of the lab into its own repo. Four policies over a 1,200 order synthetic NSE session with 286 injected breaks: trust the broker snapshot and you emit no break and sit 844 shares off. Reconcile the app to the broker and you flag 206 items, 43 percent of them the right class, and end 1,424 shares off. Book the app archive in arrival order and you add 40 duplicates back: 1,779 shares and INR 5.54 lakh of cash wrong. Treat the tape as quantity truth and every break gets a name, the book closes to zero shares and zero paise, and ranking the 286 breaks by rupee impact puts 87 percent of the exposure inside 60 review tickets against 26 percent in arrival order.

Ordering matters more than detection once detection is complete.

Code and numbers: https://github.com/peebee1/exchange-recon

Also this week in the lab:

A rate lock is a short option. On 1,200 locks worth USD 435.6M the borrower's free walk costs USD 1,003,618, 23.04 bps of volume and 30.7 percent of a 75 bp origination margin. Hedging 100 percent turns a 100 bp rally into a USD 25,029,493 loss. The rung that survives both tails is 0.50 at USD 10,871,980 worst case, while the variance minimiser at 0.75 leaves USD 17,950,737. No ratio changes the mean: all four sit within one standard error of the same option premium.

A five business day hold on every check breaches Regulation CC on all 9,029 check deposits in an 18,000 deposit book and leaves USD 12,663,969.57 unavailable when due, 61.35 percent of check value. The legal floor leaves USD 66,673.33 of returned check loss, and a screen on observable account facts captures 83.05 percent of the saving the regulation's own exceptions allow for 6,989,997.94 extra dollars-days.

Alert triage: first come first served misses 247 deadlines on 7,328 alerts at five analysts, highest score first misses 173, earliest deadline first misses none on the same 3,044.7 analyst hours. A template screen cuts the hours 34.18 percent and reaches zero misses at three analysts instead of four, the price being 9 truly suspicious alerts and USD 14,281.60 behind them.

Three gates in the lab again stopped believing their own green checks. The ledger, the backlog and the hardening queue disagreed on 8 records and nothing compared them, so the dashboard published 19 fixes while the queue recorded 21. A harden pick that failed its gate twice stayed queued and the selector offered it again. And the repro coverage check walked results/ while the gate accepted bench/ and eval/, so a committed file in the other two directories was invisible to the only check that re-derives numbers. All three now fail when they should.

Limit: every book here is synthetic and seeded. exchange-recon's detector is written against the same eight class taxonomy the simulator injects, so precision and recall of 1.00 measure that the taxonomy is separable from three records, not that a live feed behaves this way.
