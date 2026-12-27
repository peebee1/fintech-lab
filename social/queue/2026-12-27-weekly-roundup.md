A cap on what an agent sends is the wrong number to cap. A cap on what it still owes admits 4.6 times the market at the same worst case loss.

This week I promoted that one out of the lab into its own repo. The book is 3,000 synthetic obligations over 20 windows between 12 agents. A $200 cap on gross outflow admits 21.26 percent of the value and still ends with a $196.67 worst case loss. A $200 cap on net debit admits 97.84 percent at $197.14. Multilateral netting removes 94.59 percent of the flow, $11,687.43 moving against $215,945.19. The defaulting agent's mean net debit is $217.20 while its mean gross outflow is $935.80, 4.81 times, which is the whole argument for netting and the whole risk of it in one ratio.

Code and numbers: https://github.com/peebee1/agent-credit

Also this week in the lab:

Beneficial ownership at 25 percent is a calculation on a graph, not a field. On 600 synthetic customer entities held through 1,357 holding companies, reading the customer's own record found 256 of the 1,134 beneficial owners, 22.57 percent, and found nobody at all for 420 customers. A complete look through found all 1,134 for 3,091 documents, 261.1 percent more than the direct check, and the last 78 owners cost 266 of those documents.

Posting order is 2.3 percent of the overdraft bill. High to low costs $1,540.00 more than arrival order on the same 12,318,387.42 dollars of presented debits, $69,580.00 against $68,040.00, for 44 more fees. A $150 buffer removes 74.1 percent of fees, and a 36 percent annual line on the same negative balances costs $420.32 against $68,040.00 of fees, 161.9 times less.

A charged-off card account is worth working and the sell date is a clock. On 15,000 synthetic accounts and $32,194,670.63 of face value, selling at charge-off collects 4.00 percent. Working each account with a 34 percent agency and selling it in the month its remaining value crosses the buyer's price collects 6.86 percent, $2,208,738.71 against $1,287,786.83. The cheaper 26 percent agency never wins at any age.

Three gates in the lab stopped believing their own green checks again. A build ship with no artifact path passed both the state check and the ledger count, so the published ship total could grow with no code behind it. G6, the gate that bans network clients, read one import form, so `from urllib import request` and two dynamic import spellings passed. And the repro gate compared the committed tree and the manifest but never the files the command actually produced, so a results file written but not committed left the published record short while the gate printed PASS. All three now fail when they should.

Limit: every book here is synthetic and seeded. agent-credit's 21.26 against 97.84 is a two point comparison on one parameter, a $200 cap, and the gross rule's admission rate climbs to 63.98 percent at $600, so read the level as this book's number. The netting gain depends on a cycle share set at 18 cycles per 150 obligations; a market of one way payments would net far less. The beneficial ownership numbers assume chains with one holding company per level, no trusts and no cross holdings, and documents are counted as records pulled plus one certification per person, not analyst time.
