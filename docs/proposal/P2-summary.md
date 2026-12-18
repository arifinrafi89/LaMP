# P2 · Executive summary

*Draft for I3.5. About one page.*

<p class="lead">About 190,000 pharmacies in Bangladesh [3] run on paper. The owner can't see the short day coming, medicine expires on the shelf, and families owe the shop with no plan to pay back. <b>LaMP fixes all three, and reaches the family on any phone.</b></p>

## How LaMP works

![Snap a bill; AI reads it and code checks it; LaMP shows the short day 10 days ahead; the owner approves the cheapest way through; families get SMS on any phone](diagrams/p2-how-it-works.svg)

<div class="shots"><figure><img src="screenshots/bill-phone.png" alt="A paper bill"><figcaption><b>1 · The paper</b>a supplier bill</figcaption></figure><figure><img src="screenshots/p4-2-scan.png" alt="Scan"><figcaption><b>2 · Read and checked</b>every line, every total</figcaption></figure><figure><img src="screenshots/cash.png" alt="Cash"><figcaption><b>3 · The short day</b>and every short day after</figcaption></figure><figure><img src="screenshots/approvals.png" alt="Approvals"><figcaption><b>4 · Two approvals</b>the gap goes to BDT 0</figcaption></figure><figure><img src="screenshots/p4-6-sms-phone.png" alt="SMS phone"><figcaption><b>5 · The family</b>SMS on a button phone</figcaption></figure></div>

## One month at the demo shop

```stats
BDT 19,000 | short in 10 days, when a BDT 60,000 order falls due
BDT 0 | left to borrow after the owner's two approvals
BDT 11,040 | saved in the month, against BDT 13,500 profit
4 APIs | OTP, Subscription, CaaS and SMS, each doing a real job
```

*Green Life Pharmacy: made-up figures that the tests reproduce exactly.*

## Applink does real work in every flow

<div class="cards"><div class="card"><h4>OTP</h4>The owner signs in with a Banglalink number. No password.</div><div class="card"><h4>Subscription</h4>Families join free by text; LaMP Plus is BDT 50 a month.</div><div class="card"><h4>CaaS</h4>BDT 10 for the credit record, from the owner's balance.</div><div class="card amber"><h4>SMS</h4>Cards, plans and reminders on 21213, in Bangla or English.</div></div>

<div class="cards"><div class="card amber"><h4>Trust</h4>The AI reads and explains; tested code does every sum. Nothing moves without the owner's yes.</div><div class="card amber"><h4>Business</h4>Banglalink bills the owner's balance: no cards or wallets. Families pay nothing (P7).</div><div class="card amber"><h4>Where it stands</h4>Built and tested: 1,084 tests on PostgreSQL in CI. Both Applink apps approved on 30 Nov.</div></div>

```sources
Source, from our market brief:
[3] MDPI Pharmacy 13(1):26, 2025 | https://doi.org/10.3390/pharmacy13010026
```
