# P4 · The proposed solution

*Draft for Ayon. About one page with six screenshots. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one. The screenshots (Y3.5, `screenshots/`) are the app in English at 360×800, drawn from a real server's answers for the demo shop.*

## LaMP in one sentence

**The owner photographs the paper the shop already has; LaMP turns it into cash, stock and credit, shows the short day before it comes, finds the cheapest way through, and keeps the families who owe up to date by SMS on any phone.**

## The owner's day

| Step | What the owner does | What LaMP does |
|---|---|---|
| **Sign in** | Types a Banglalink number and the one-time code it gets by SMS | Applink OTP checks the number. No password, no card, no wallet |
| **First day** (about 10 minutes) | Names the shop, picks the main suppliers, enters the cash in the drawer, rent and salaries | Each step can be skipped; Today lists what is still missing |
| **Scan** | Photographs a supplier bill or a page of the sales book | AI reads every line, plain code checks the totals, and anything unsure is marked. The owner checks it and saves. Text on a photo that looks like instructions is ignored and flagged |
| **Today** | Opens the app | Cash now, the short day (**"Short BDT 19,000 on 26 Oct"**), stock expiring in 60 days and what can still go back, and **the one thing to do next** |
| **Cash and Plan** | Taps the short day | Why it happens, and every way through compared in taka: order 12 boxes of the slow seller instead of 30, send stock back before its cutoff, ask the supplier for 20 more days, and a loan only for what is left |
| **Approvals** | Says yes or no to each step | Nothing moves without the owner's yes. Two approvals take the gap to **BDT 0** and **save BDT 11,040** |
| **Ask** | Asks in Bangla or English: "When do I run short?" | Answers from the shop's own figures. It can suggest a step, which then waits in Approvals |
| **Credit record** | Pays BDT 10 by Applink CaaS | A PDF of years of paying suppliers on time, shared by link with one lender the owner chooses |
| **8 AM** | Reads one SMS, on any phone | Cash now, the short day ("Short BDT 19,000 on 26 Oct."), what expires this week, and how many steps wait in the app. Each sentence appears only if it applies |

| ![Today: short BDT 19,000 on Mon 26 Oct](screenshots/p4-1-today.png) | ![Scan: a supplier bill read and checked](screenshots/p4-2-scan.png) | ![Plan: two steps, and the plan costs BDT 0](screenshots/p4-3-plan.png) |
|---|---|---|
| **Today:** the short day, 10 days ahead | **Scan:** a bill read and checked | **Plan:** BDT 0, against BDT 422 to borrow it all |

## The family's side, on any phone

1. **At the counter.** The owner adds the amount owed and nothing else; the card is "Customer 003". LaMP gives a card code and a join text: *"Text LAMP GL7KQM4XPA to 21213 for free reminders of what you owe."*
2. **The family texts it** from their own phone. That text is their consent. LaMP subscribes them to its free Applink app, and the card SMS arrives: *"Green Life Pharmacy: you owe BDT 6,500 (card GL-7KQM-4XPA). Text LAMP to 21213 for your balance."*
3. **A plan they agree to.** At the counter, or on the web card (`/me/<code>`), the family picks one payment or weekly parts. *"4 weekly parts of BDT 1,625, first on Thu 29 Oct."*
4. **A reminder two days before each part**, a receipt when they pay, and their balance whenever they text `LAMP`. `LAMP STOP` stops it all.

Every message shows the pharmacy's name and amounts only: never the family's name, and never a medicine. A text can join, read a balance or stop. It can never change an amount.

| ![Customers: Customer 003 on 4 weekly parts, SMS on](screenshots/p4-4-customers.png) | ![The family's web card with their plan](screenshots/p4-5-family-card.png) | ![The drawn button phone with the 21213 thread](screenshots/p4-6-sms-phone.png) |
|---|---|---|
| **Customers:** a plan, and "SMS on" | **The family's web card:** what they owe and their plan | **A button phone:** the SMS from 21213, in Bangla |

## Free to start, paid by mobile balance

| | Free | LaMP Plus, BDT 50 a month |
|---|---|---|
| Today, Stock, Customers, History, Settings, Help | yes | yes |
| Scans | 10 a month | no limit |
| Family cards and SMS | yes, free for families | yes |
| Cash, Plan, Approvals, Ask | shown, with one "Start LaMP Plus" button | yes |
| Credit record | BDT 10 each | BDT 10 each |

LaMP Plus and the credit record are charged to the owner's Banglalink balance through Applink, so there is nothing to set up. Families never pay.

## Built for a small shop

- **Bangla and English**, with Bangla digits for amounts and dates (৳১৯,০০০).
- **Works offline:** the app opens with the last figures and says when they were updated.
- **A cheap Android phone or the web**, large touch targets, one main action per screen.
- **Photos are shrunk and stripped of location** before they leave the phone.

*How it is built is on P5; how each Applink API is used is on P6.*
