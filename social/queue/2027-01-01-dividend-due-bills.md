A dividend is paid twice: once on the register, once on the contract. Under T+1 the two disagree every time a delivery fails.

Since May 2024 the ex-dividend date is the record date (FINRA Rule 11140(b)(1)). That means the last cum-dividend trade settles on the record date itself. If that delivery fails and settles two days later, the seller is still on the register, gets the cash, and the buyer, who bought the dividend, holds a due bill nobody booked.

On 400 synthetic holders, 47,997 trades and 12 quarterly dividends worth $354,000,000.00, an engine that pays the register misallocates $313,138.00 to 302 of the 400 recipients while every control balances. That money is exactly the net value of the 291 due bills the engine never booked. The calendar traps are larger: snapshotting positions the night before the record date, which was correct under T+2, costs $1,193,892.00, and pricing the ex-date one day early costs $969,304.00. Both still fire with zero failed deliveries, so they are a different bug from the fails.

The fix is small: pay the register, book a due bill from each failed delivery's seller to its buyer, and the identity entitled = register + receivable - payable holds to the cent for every holder on every dividend. Per-holder netting turns 291 obligations into 269 payments and saves $10,544.00.

The limit: one synthetic security, weekday calendar with no exchange holidays, all-or-nothing delivery fails, no buy-ins or cancellations after the record date, no interest on due bills, and due bills assumed collected in full. The 5 percent fail rate is a stress setting; the sweep from 0 to 10 percent is in the results.

Code and numbers: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2027-01-01-dividend-due-bills
