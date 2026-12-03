# P8 · Blank Page Challenge: one month at a pharmacy

*Draft for Ayon, who also designs the page. One page, mostly visual. Suggested layout: four panels: the before-and-after table top left, the button phone with its SMS thread top right (the drawn phone, `features/sms_phone_mock/`), the trust rules with icons bottom left, the test results as large numbers bottom right. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one, and the tests reproduce them exactly.*

## 1. The same month, with and without LaMP

| Green Life | With paper | With LaMP |
|---|---|---|
| **Short day** | Found when Supplier A asks for BDT 60,000 | Seen 10 days ahead: "Short BDT 19,000 on 26 Oct" |
| **The gap** | Borrow all BDT 19,000: BDT 421.64 interest; repayments take 48% of the month's net cash flow | Two approvals: 12 boxes of the slow seller instead of 30, and 20 more days from Supplier A. The gap is BDT 0 |
| **Stock** | BDT 10,800 bought to expire unsold; BDT 9,200 misses its return cutoff | Nothing bought to be thrown away; returns shown before the cutoff |
| **Families** | BDT 38,000 owed, in a khata | A card SMS, an agreed plan, a reminder before each part |
| **Record** | 38 of 41 bills paid on time, in a drawer | A BDT 10 credit record for one lender |
| **Saved** | | **BDT 11,040**, most of a month's BDT 13,500 profit |

**Across 200 made-up shops**, varied copies of Green Life run through the same engines, LaMP changes the amount to borrow in **72%**, and the median shop's stock that expires unsold falls from **BDT 6,158** to **BDT 0**.

## 2. The basic-phone moment

A button phone, no data, no app. The thread with 21213, word for word: no name, no medicine.

> **Family →** LAMP GL7KQM4XPA
>
> **21213 →** Green Life Pharmacy: you owe BDT 6,500 (card GL-7KQM-4XPA). Text LAMP to 21213 for your balance. Stop: LAMP STOP
>
> **21213 →** Green Life Pharmacy: 4 weekly parts of BDT 1,625, first on Thu 29 Oct. We'll text you 2 days before each one.
>
> **Family →** LAMP
>
> **21213 →** Green Life Pharmacy: you owe BDT 4,875. Next: BDT 1,625 on Thu 5 Nov.

## 3. The trust rules

1. **The AI reads and explains; it never counts or moves money.** Tested code does every sum, and a step it suggests waits for the owner's yes.
2. **Amounts only** on every card and SMS; a family's phone number is stored sealed.
3. **One shop never sees another's data,** and every change is written to a History that shows edits.
4. **A charge counts only when Applink confirms it.**

## 4. Tested, not promised

```stats
100% | of 409 numbers and 305 text fields read right, 27 bill photos
2 of 2 | photos with hidden instructions flagged; 0 of 25 clean ones
20 of 20 | attacks on the API, approvals and photos held
About 1,080 | automated server tests [TEAM: the final count]
USD 0.0005 | to read one bill
```

Attacks through the chat: [TEAM: `eval/redteam.py --record`, 16 cases]. Questions sent to the right engine: [TEAM: `eval/intent_eval.py --record`, 20 questions].

## 5. Where LaMP stands apart

Credit-book apps record what is owed [14, 15]; PulseTech supplies stock and software [12, 13]. Of 512 health-tech startups in Bangladesh [24], none we found **reads the shop's own paper**, **plans the short day before any loan while selling no medicine**, and **reaches the family on a button phone**, which about 60 million people still use [9].

*Sources (links in our market brief): [9] Dhaka Tribune; [12] Daily Star; [13] Daily Sun; [14] TBS; [15] Hishabee; [24] Tracxn, Nov 2026.*
