The vendor was paid twice, and the rule that would have caught it is the rule that flags your rent.

Matching supplier and invoice number is the control most AP teams run. On a synthetic book of 32,340 invoices worth USD 127,199,010.22 over 180 days, it caught USD 805,188.68 of the USD 1,798,470.55 in duplicate payments. Every one of its 219 flags was real. It also missed 55 percent of the money, because a duplicate re-keyed under a new number, or billed by a fraudster's supplier record sitting on a real vendor's bank account, never matches a number.

The obvious next rule, same supplier and same amount inside 30 days, recovered 64.46 percent. 51.82 percent of its queue was standing bills: 298 rent and subscription invoices worth USD 336,966.04, each one a review that could have gone to a duplicate.

The version that works needs three things. A bank account shared by two supplier records, which is the vendor master defect behind the fraud class (18.75 percent of the duplicate value, and the number rule sees none of it). A 120 day window, because 22.06 percent of duplicate dollars arrive more than a month later. And a monthly discount that only applies when the earlier invoice is itself one month after a matching bill, so a re-sent invoice a month later is not mistaken for a subscription.

That composite caught 93.77 percent of duplicate value with 77.44 percent precision. At three reviews a day, which is what a small AP team can actually spend, it caught 85.46 percent at 92.61 percent precision: USD 27.04 of duplicate value per review minute. Ordering that queue by score times amount instead of arrival was worth USD 235,353.48 at the same 379 reviews.

Limit, said out loud: the book is synthetic, and every duplicate keeps the original amount to the cent or inside 2 percent. A second payment of a different amount, which is what a partial credit or a split shipment produces, is not caught at all. The monthly discount also has a hole I did not close: a re-keyed duplicate that lands on a month of a real subscription series is discounted with it, and that is most of the 6.23 percent the rule misses.

Code and results: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2026-11-30-duplicate-invoices
