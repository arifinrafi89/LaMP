# P2 · Executive summary

*Draft for I3.5. About one page.*

**The problem.** Bangladesh has about 190,000 registered pharmacies [3], most of them one-person shops keeping 12–15% of each sale [6]. The owner can't see the bills coming due or the medicine about to expire, one big stock-up order empties the till, and credit runs both ways: the shop owes its suppliers while neighbourhood families owe the shop, on a paper khata with no plan to pay back.

**What LaMP does.** The owner photographs a supplier bill or a page of the sales book. AI reads every line, plain code checks the totals, and the owner confirms before anything is saved. From those books LaMP shows cash now, the day it runs short and why, and every way through the gap compared in taka: order less of a slow seller, send stock back before its return cutoff, ask the supplier for more days, and a loan only for what is left. Nothing moves without the owner's approval.

**Families on any phone.** The shop gives each family a card code. The family texts `LAMP <code>` to 21213, joins LaMP's free Applink app, and gets their balance, the payment plan they agree with the shop, and a reminder two days before each part falls due, by SMS, in Bangla or English. Every message shows amounts only: never a name, and never a medicine.

**One month at the demo shop** (Green Life Pharmacy, made-up figures that the tests reproduce exactly):

```stats
BDT 19,000 | short in 10 days, when a BDT 60,000 order falls due
BDT 0 | left to borrow after the owner's two approvals
BDT 11,040 | saved in the month, against BDT 13,500 profit
4 APIs | OTP, Subscription, CaaS and SMS, each doing a real job
```
- A BDT 60,000 order is due in 10 days, and the shop will be **BDT 19,000 short**.
- Without LaMP, the owner borrows it all and buys stock that will expire.
- With LaMP, two approvals cover it: order 12 boxes of a slow seller instead of 30, and ask the supplier for 20 more days. That **saves BDT 11,040**, most of a month's BDT 13,500 profit, and the shelves stay full.

**Applink does real work in every flow.**
- **OTP** signs the owner in with a Banglalink number.
- **Subscription** lets families join for free by text, and takes LaMP Plus (BDT 50 a month) from the owner's balance.
- **CaaS** charges BDT 10 for the credit record: years of paying suppliers on time, shared with one lender of the owner's choice.
- **SMS** carries the morning cash summary, the families' cards, plans and reminders.
- Every call is made by the server, and every charge waits for Applink's own confirmation.

**Trust is built in.** The AI reads photos and explains figures; plain, tested code does every sum. The AI has no tool that pays, charges or messages anyone. Each shop's data is kept apart, every change is written to a tamper-evident History, and phone numbers are stored sealed, apart from any name.

**The business.** Banglalink bills the owner's mobile account, so there are no cards or wallets to set up. Families pay nothing. LaMP Plus and the credit record pay from the first shop. A fee from lenders for each loan made through LaMP is what pays for growth (P7).

**Where it stands.** It is built and tested: the Flutter app, the server, and 1,084 automated tests, run on PostgreSQL in CI. Applink approved both of our apps on 30 Nov. The demo shop and the video run on the server's Applink mock, so anyone can try every flow without a charge; the same server moves to Applink's sandbox and then to live by its settings alone.

*Sources: [3] MDPI Pharmacy, 2025; [6] retailers' associations on the commission cut, via the market brief.*
