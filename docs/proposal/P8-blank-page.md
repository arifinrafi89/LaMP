# P8 · Blank Page Challenge: one month at a pharmacy

*Draft for Ayon. One page, mostly visual. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one, and the tests reproduce them exactly.*

## 1. The same month, with and without LaMP

| Green Life | With paper | With LaMP |
|---|---|---|
| **Short day** | Found when Supplier A asks for BDT 60,000 | Seen 10 days ahead: "Short BDT 19,000 on 21 Dec" |
| **The gap** | Borrow all BDT 19,000: BDT 421.64 interest, 48% of the month's cash flow | Two approvals: order 12 boxes, not 30; 20 more days from Supplier A. **Gap: BDT 0** |
| **Stock** | BDT 10,800 bought to expire unsold | Nothing bought to be thrown away |
| **Families** | BDT 38,000 owed, in a khata | A card SMS, a plan, a reminder before each part |
| **Saved** | | **BDT 11,040**, most of a month's BDT 13,500 profit |

**Across 200 made-up shops,** LaMP changes the amount to borrow in **72%**, and the median shop's unsold expiry falls from **BDT 6,158** to **BDT 0**.

## 2. The basic-phone moment

<div class="cols"><div class="side" style="flex: 0 0 24%"><img src="screenshots/p4-6-sms-phone.png" alt="The SMS thread on the drawn button phone, in Bangla"><p>The same thread, in Bangla</p></div><div class="main"><p>A button phone, no data, no app. The thread with 21213, word for word: no name, no medicine.</p><blockquote><p><b>Family →</b> LAMP GL7KQM4XPA</p><p><b>21213 →</b> Green Life Pharmacy: you owe BDT 6,500 (card GL-7KQM-4XPA). Text LAMP to 21213 for your balance. Stop: LAMP STOP</p><p><b>21213 →</b> Green Life Pharmacy: 4 weekly parts of BDT 1,625, first on Fri 11 Dec. We'll text you 2 days before each one.</p><p><b>Family →</b> LAMP</p><p><b>21213 →</b> Green Life Pharmacy: you owe BDT 4,875. Next: BDT 1,625 on Fri 18 Dec.</p></blockquote><div class="cards"><div class="card"><h4>AI never moves money</h4>Tested code does every sum; the owner says yes.</div><div class="card"><h4>Amounts only</h4>On every card and SMS; numbers sealed.</div><div class="card amber"><h4>Applink confirms</h4>A charge counts only on its yes.</div></div></div></div>

## 3. Tested, not promised

```stats
100% | of 409 numbers and 305 text fields read right, 27 bill photos
2 of 2 | photos with hidden instructions flagged; 0 of 25 clean ones
20 of 20 | attacks on the API, approvals and photos held
1,084 | automated server tests, run on PostgreSQL in CI
USD 0.0005 | to read one bill
```

## 4. Where LaMP stands apart

Of 512 health-tech startups in Bangladesh [24], none we found **reads the shop's own paper**, **plans the short day before any loan while selling no medicine**, and **reaches the family on a button phone**, which about 60 million people still use [9].

```sources
Sources, from our market brief:
[9] Dhaka Tribune, the future of 60M button phones | https://www.dhakatribune.com/feature/tech/423989/the-future-of-60m-button-phones-in-bangladesh
[24] Tracxn, health-tech startups in Bangladesh, Nov 2026 | https://tracxn.com/d/explore/healthtech-startups-in-bangladesh/__aA2UNIfBCLiWMXsaQKZbrLTpltfvnFU7qQb7FFdBmA8
```
