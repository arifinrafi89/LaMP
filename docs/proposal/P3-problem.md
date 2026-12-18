# P3 · The problem

*Draft for Ayon. About one page. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one, and the tests reproduce them.*

<div class="cols"><div class="main"><h2>Who has the problem</h2><p>About <b>190,000 registered pharmacies</b> [3], mostly one-person shops keeping <b>12–15% of each sale</b> [6]. The books are paper: a sales register, a drawer of supplier bills like this one, and a <i>khata</i> of families who owe. Many of those families use button phones [9]; 38 million people are on Banglalink [8].</p><h2>Four problems a paper khata can't solve</h2><ol><li><b>The short day comes unseen.</b> A BDT 60,000 order falls due in 10 days, when the till will hold BDT 41,000.</li><li><b>Money expires on the shelf.</b> Of BDT 18,400 expiring within 60 days, only BDT 9,200 can still go back.</li><li><b>Credit runs both ways,</b> and only the shop's side is written down.</li><li><b>The only answer is the costliest:</b> a loan for the whole gap, while a good record (38 of the last 41 bills paid on time) sits in a drawer.</li></ol></div><div class="side"><img src="screenshots/bill-photo.jpg" alt="A paper supplier bill"><p>The paper a shop runs on (a test bill)</p></div></div>

## The short day at Green Life

![Cash on 21 Dec is BDT 41,000; Supplier A's BDT 60,000 order is due that day; the shop is BDT 19,000 short](diagrams/p3-short-day.svg)

```stats
BDT 19,000 | short in 10 days, and nothing on paper shows it
BDT 10,800 | of the next order bought to expire unsold
BDT 38,000 | owed by families, with no plan or reminder
48% | of a month's cash flow to repay a loan for the gap
```

## Why the usual answers miss

<div class="cards"><div class="card"><h4>Credit-book apps</h4>TallyKhata, Hishabee [14, 15]: debts only; no expiry, orders or cash plan.</div><div class="card"><h4>Stock suppliers</h4>PulseTech, 12,000–15,000 shops [12, 13]: advice from the seller.</div><div class="card"><h4>Lenders</h4>See a BDT 19,000 request, not the cheaper steps that close most of it.</div><div class="card amber"><h4>The family</h4>Has no channel at all: no app, often no smartphone.</div></div>

**A fix has to:** read the paper the shop already has · show the short day before it comes · borrow only what is left · reach the family on any phone, amounts only · cost nothing to start.

```sources
Sources, from our market brief:
[3] MDPI Pharmacy 13(1):26, 2025 | https://doi.org/10.3390/pharmacy13010026
[6] Financial Express, chemists and druggists demand a 25% commission | https://today.thefinancialexpress.com.bd/print/chemists-druggists-demand-25pc-hike-in-commission-from-pharma-cos-1760032468
[8] Daily Star, internet use climbs in Q3 (BTRC operator figures) | https://www.thedailystar.net/business/news/internet-use-climbs-steadily-q3-4215836
[9] Dhaka Tribune, the future of 60M button phones | https://www.dhakatribune.com/feature/tech/423989/the-future-of-60m-button-phones-in-bangladesh
[12] Daily Star, PulseTech raises USD 3M | https://www.thedailystar.net/tech-startup/news/bangladeshi-startup-pulsetech-raises-3m-bid-tackle-counterfeit-medicines-4050016
[13] Daily Sun, PulseTech and 15,000 Dhaka pharmacies | https://www.daily-sun.com/scitech/837510/pulse-tech-enables-15-000-dhaka-pharmacies-to-source-genuine-medicines
[14] TBS, TallyKhata: digitising credit | https://www.tbsnews.net/feature/panorama/tallykhata-digitising-culture-buying-and-selling-credit-154465
[15] Hishabee, pharmacy software guide, 2026 | https://www.hishabee.io/blog/pharmacy-management-software-2026
```
