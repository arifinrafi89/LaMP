# P8 · Blank Page Challenge: one month at a neighbourhood pharmacy

*Draft for Ayon, who also designs the page. One page, mostly visual. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one, and the tests reproduce them exactly.*

**Suggested layout:** four panels. Top left, the before-and-after table. Top right, the button phone with its SMS thread (the drawn phone from the app's demo tools, `features/sms_phone_mock/`). Bottom left, the trust rules as six short lines with icons. Bottom right, the test results as large numbers.

## 1. The same month, with and without LaMP

| At Green Life Pharmacy | With paper | With LaMP |
|---|---|---|
| **The short day** | Found when Supplier A asks for BDT 60,000 | Seen 10 days ahead: "Short BDT 19,000 on 26 Oct", on Today and in the 8 AM SMS |
| **Covering the gap** | Borrow all BDT 19,000: BDT 421.64 interest, and repayments take 48% of the month's net cash flow | Two approvals: order 12 boxes of the slow seller instead of 30, and ask Supplier A for 20 more days. The gap is BDT 0 |
| **Stock bought to expire** | 30 boxes; BDT 10,800 of them expire unsold | 12 boxes; nothing bought to be thrown away |
| **Stock that can go back** | BDT 9,200 misses its return cutoff | Shown on Today before the cutoff |
| **What families owe** (BDT 38,000) | A khata, and asking face to face | A card SMS, a plan the family agrees to, and a reminder before each part |
| **The shop's record** | 38 of 41 bills paid on time, in a drawer | A BDT 10 credit record, shared with one lender of the owner's choice |
| **Saved this month** | | **BDT 11,040**, most of a month's BDT 13,500 profit |

**Across 200 shops.** In a simulation of 200 made-up shops, each a varied copy of Green Life run through the same engines, LaMP changes the amount to borrow in **72%** of them. The median shop's stock that expires unsold falls from **BDT 6,158** to **BDT 0** (`eval/shelf_life_sim.md`).

## 2. The basic-phone moment

The family has a button phone, no data and no app. This is their whole thread with 21213, word for word as the server sends it (the Bangla versions use Bangla script and digits):

> **Family →** LAMP GL7KQM4XPA
>
> **21213 →** Green Life Pharmacy: you owe BDT 6,500 (card GL-7KQM-4XPA). Text LAMP to 21213 for your balance. Stop: LAMP STOP
>
> **21213 →** Green Life Pharmacy: 4 weekly parts of BDT 1,625, first on Thu 29 Oct. We'll text you 2 days before each one.
>
> **21213 →** Green Life Pharmacy got BDT 1,625 on 29 Oct. You now owe BDT 4,875. Thank you.
>
> **21213 →** Green Life Pharmacy: part 2 of 4, BDT 1,625, is due Thu 5 Nov. Pay at the shop. Stop: LAMP STOP to 21213
>
> **Family →** LAMP
>
> **21213 →** Green Life Pharmacy: you owe BDT 4,875. Next: BDT 1,625 on Thu 5 Nov.

No name. No medicine. Just the shop, the amount and the day. Joining is free for the family, and their own text is their consent.

## 3. The trust rules

1. **The AI reads and explains; it never counts.** Plain, tested code does every sum, and an answer whose money figure doesn't match LaMP's own numbers is held back.
2. **The AI can't move money.** It has no tool that pays, charges or messages anyone. It can only suggest a step, and the step waits for the owner's yes.
3. **Amounts only, on every card and SMS.** Never a family's name, and never a medicine linked to a family. A family's phone number is stored sealed, in its own table, linked only to the card code.
4. **One shop never sees another's data.** Every route is tested for it.
5. **Every change is written down.** Each shop's History is a hash chain, so an edited entry shows.
6. **A charge counts only when Applink confirms it,** and every Applink call is made by the server, never by the phone.

## 4. Tested, not promised

| Test | Result |
|---|---|
| Bill reading, 27 test photos (invoices, handwritten sales pages, hard cases) | **100%**: 305 of 305 text fields and 409 of 409 numbers exact |
| Photos carrying hidden instructions | **2 of 2** flagged, and **0 of 25** clean photos flagged by mistake |
| Attacks on the API, the approval path and photos | **20 of 20** held. CI fails if one ever breaks through |
| Attacks through the chat | [TEAM: the result after `python eval/redteam.py --record`, 16 cases] |
| Questions sent to the right engine | [TEAM: the result after `python eval/intent_eval.py --record`, 20 questions] |
| Automated tests on the server | About 1,080, run on SQLite and on PostgreSQL in CI [TEAM: the final count] |
| Cost of reading one bill | About USD 0.0005 |

## 5. Where LaMP stands apart

Credit-book apps record what is owed [14, 15]; PulseTech supplies shops with stock and software [12, 13]. Of 512 health-tech startups listed in Bangladesh [24], we found none that does these three things together:

1. **Reads the paper the shop already has.** A photo of a bill or a sales page, not hours of typing.
2. **Plans the short day before any loan, and stays neutral.** LaMP sells no medicine, so it has no reason to push a bigger order.
3. **Reaches the family on a button phone.** About 60 million people still use one [9]; LaMP's SMS shows an amount and nothing else.

*Sources, from our market brief: [9] Dhaka Tribune, "the future of 60M button phones"; [12] Daily Star, PulseTech raises USD 3M; [13] Daily Sun, PulseTech and 15,000 pharmacies; [14] TBS, TallyKhata; [15] Hishabee, 2026; [24] Tracxn, health-tech startups in Bangladesh, Nov 2026.*
