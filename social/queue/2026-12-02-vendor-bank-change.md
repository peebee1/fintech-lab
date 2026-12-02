The control most AP teams run on a bank change is an amount threshold, which means the attacker picks the amount.

On a synthetic book of 18,000 invoices worth USD 124,602,986, I injected 120 payment diversions across four classes and scored eight controls on the same rows. A callback above USD 50,000 caught 7.81 percent of the USD 2,870,443 in attempted theft, because the mean attempt was USD 23,920. Drop the threshold to USD 25,000 and it reaches 39.30 percent. Drop it to USD 10,000 and it reaches 83.57 percent at 179 callbacks.

Splitting removes the threshold altogether. Split every attempt into three payment rows and a USD 25,000 threshold sees nothing. Two rows kill a USD 50,000 threshold. The attacker does not have to be clever, only patient.

The domain check looks stronger and has a worse blind spot. It caught 69.84 percent and lost exactly one class: the payment that arrives from the vendor's real domain, inside the real thread, with a new bank account. That class is 30.15 percent of the value, USD 865,572, and no sender check can see it. A second approver caught nothing at all, because a second person reading the same email verifies nothing.

The control that works keys on the event, not the size: hold every bank change and every first payment for a callback to the number on file. It held 562 payments over 180 days, 3.1 a day, and cost USD 93,538 in total, counting the USD 63,464 it still lost, USD 26,702 of lost early payment discounts, and USD 3,372 of staff time. That is 30.7 times cheaper than releasing everything.

Limit, said out loud: the book is synthetic, and the callback is an assumption. It fails on the 55 vendor records whose phone number on file is stale, and on one new payee in twenty where there is no number on file to call. Four of the 120 attempts got through on this seed. A real programme probably does worse.

Code and results: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2026-12-02-vendor-bank-change
