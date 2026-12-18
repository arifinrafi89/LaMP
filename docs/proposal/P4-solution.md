# P4 · The proposed solution

*Draft for Ayon. One page with six screenshots in one row. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one. The screenshots (Y3.5, `screenshots/`) are the app in English at 360×800, drawn from a real server's answers for the demo shop.*

**The owner photographs the paper the shop already has; LaMP turns it into cash, stock and credit, shows the short day before it comes, finds the cheapest way through, and keeps the families who owe up to date by SMS on any phone.**

## The owner's day

| The owner… | What LaMP does |
|---|---|
| **Signs in** with a Banglalink number and an SMS code, then spends about 10 minutes on the shop, suppliers, cash, rent and salaries | No password, card or wallet. Every step can be skipped; Today lists what is missing |
| **Scans** a supplier bill or a page of the sales book | AI reads every line, plain code checks the totals, and anything unsure is marked for the owner to check. Instructions hidden in a photo are ignored and flagged |
| **Opens Today** | Cash now, the short day (**"Short BDT 19,000 on 21 Dec"**), stock expiring in 60 days and what can still go back, and **the one thing to do next** |
| **Taps the short day**, then says yes or no to each step in **Plan** and **Approvals** | Every way through in taka: order 12 boxes of the slow seller instead of 30, send stock back before its cutoff, ask the supplier for 20 more days, a loan only for what is left. Nothing moves without the owner's yes. Two approvals take the gap to **BDT 0** and **save BDT 11,040** |
| **Asks** in Bangla or English: "When do I run short?" | Answers from the shop's own figures; a step it suggests waits in Approvals |
| **Buys a credit record** for BDT 10 | A PDF of years of paying suppliers on time, shared with one lender the owner chooses |
| **Reads one SMS at 8 AM**, on any phone | Cash now, the short day, what expires this week, and how many steps wait |

## The family's side, on any phone

1. **At the counter** the owner adds the amount owed and nothing else: the card is "Customer 003". LaMP gives a join text: *"Text LAMP GL7KQM4XPA to 21213 for free reminders of what you owe."*
2. **The family texts it** from their own phone; that text is their consent. The card SMS arrives: *"Green Life Pharmacy: you owe BDT 6,500."*
3. **A plan they agree to**, at the counter or on the web card: one payment or weekly parts, *"4 weekly parts of BDT 1,625, first on Fri 11 Dec"*, with a reminder two days before each. `LAMP` gives the balance; `LAMP STOP` stops it all.

Every message shows the shop's name and amounts only: never the family's name, never a medicine.

| ![Today: short BDT 19,000 on Mon 21 Dec](screenshots/p4-1-today.png) | ![Scan: a supplier bill read and checked](screenshots/p4-2-scan.png) | ![Plan: two steps, and the plan costs BDT 0](screenshots/p4-3-plan.png) | ![Customers: Customer 003 on 4 weekly parts, SMS on](screenshots/p4-4-customers.png) | ![The family's web card with their plan](screenshots/p4-5-family-card.png) | ![The drawn button phone with the 21213 thread](screenshots/p4-6-sms-phone.png) |
|---|---|---|---|---|---|
| **Today:** short in 10 days | **Scan:** a bill read and checked | **Plan:** BDT 0, not BDT 422 of interest | **Customers:** a plan, "SMS on" | **Web card:** what they owe | **Button phone:** SMS in Bangla |

**Free to start.** Today, Stock, Customers, History and 10 scans a month are free; **LaMP Plus** (BDT 50 a month) adds Cash, Plan, Approvals, Ask and unlimited scans, charged with the credit record to the owner's Banglalink balance. Families never pay.

**Built for a small shop:** Bangla or English, with Bangla digits (৳১৯,০০০); opens offline with the last figures; a cheap Android phone or the web; photos shrunk and stripped of location before they leave the phone.
