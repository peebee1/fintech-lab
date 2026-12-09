Settlement risk is not a notional limit. It is the number of hours between your leg and theirs.

A spot FX trade is two payments in two countries. You pay the rupee leg while the dollar leg is still queued in New York, and for that window you are lending the counterparty your full ticket with no collateral. The exposure never appears on a P&L because the trade is booked. It appears when someone defaults at 06:43.

I built a 2,400 trade synthetic book, USD 5.41B over 60 value dates, and valued both legs at mid so the book nets to zero and every dollar of risk is the calendar. Under a normal morning batch, an average dollar of notional sits unpaid for 1.92 hours. Peak exposure is USD 74.45M.

Then I changed one thing: hold the payment until the receipt lands, forced out at the currency close. Exposure fell 97.01 percent. Peak fell to USD 12.38M. Fee: zero. The carrying cost of the intraday shortfall fell from USD 114,756 to USD 69,546, because paying later in the same window is cheaper.

The 100 trades left are all USD/INR. The rupee window closes at 11:00 UTC while Fedwire runs to 22:00, so the dollar can land after the rupee leg has closed for the value date. No amount of holding fixes that. Covering exactly those 100 trades costs USD 10,646 and removes USD 30.18M of loss when the three largest names fail at their worst unpaid instant.

The obvious proxy is worse than it looks. Cover any trade whose raw gap is over 30 minutes: it catches all 100, plus 1,130 that a hold would have fixed for free, for USD 139,250. The exact test is one line of code and 13 times cheaper.

The limit: windows are rounded published RTGS hours with no holidays and no next-day roll, and rates never move, so this prices settlement risk and not translation risk. The rupee number is a floor, since an Indian holiday only widens the gap.

Code: https://github.com/peebee1/fintech-lab/tree/main/artifacts/2026-12-09-fx-settlement-windows
