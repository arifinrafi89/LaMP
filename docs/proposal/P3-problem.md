# P3 · The problem

*Draft for Ayon. About one page. Shop figures are the demo shop's (Green Life Pharmacy, made up); `docs/GOLDEN_NUMBERS.md` has every one, and the tests reproduce them.*

## Who has the problem

Bangladesh has about **190,000 registered pharmacies** [3]. Most are one-person shops in a neighbourhood or a market lane, keeping **12–15% of each sale** [6]. The owner is also the cashier, the stock-keeper and the bookkeeper. The books are a paper sales register, a drawer of supplier bills and a *khata*: the list of families who took medicine on credit.

The families who buy there often have no smartphone. Many people in Bangladesh still use button phones [9], and about 38 million are on Banglalink [8].

## Four problems a paper khata can't solve

**1. The owner can't see the short day coming.** Supplier bills fall due on different days, and one big stock-up order empties the till. At Green Life, a **BDT 60,000** order from Supplier A is due in 10 days. On that day the shop will have about **BDT 41,000**, so it will be **BDT 19,000 short**. Nothing in the drawer or the register shows this until the supplier is at the door.

**2. Money expires on the shelf.** Medicine has an expiry date, and a supplier takes it back only before a cutoff. Green Life has **6 batches** expiring within 60 days, worth **BDT 18,400** at cost, and **BDT 9,200** of them can still go back. The next order makes it worse: it has 30 boxes of a slow seller at BDT 600, but only 12 will sell before they expire. **BDT 10,800** of the order is bought to be thrown away.

**3. Credit runs both ways, and only one way is written down.** The shop owes 23 suppliers. At the same time, neighbourhood families owe the shop **BDT 38,000**, almost three days of sales. That debt lives in the khata with no plan to pay it back and no reminder. The owner has to ask face to face, which is awkward for a neighbour, and the family has no easy way to check what they owe.

**4. When cash runs short, the only answer is the most expensive one.** With no plan, the owner borrows the whole gap. A mobile-wallet loan of BDT 19,000 for 90 days costs **BDT 421.64**, and its repayments take **48% of the month's net cash flow** (BDT 13,500), far past a safe 35% limit. A bank loan is out of reach: the smallest is BDT 200,000. Yet the shop has a good record. It paid **38 of its last 41 supplier bills on time**, but that record sits in the drawer, where no lender can see it.

## Why the usual answers miss

- **Accounting apps** need a smartphone, a card or wallet to pay for them, and hours of typing. A one-person shop has none of these to spare, and an app for the owner alone does nothing for the family who owes.
- **Lenders** see a request for BDT 19,000. They can't see that part of it pays for stock that won't sell, or that a cheaper step (ordering less, asking the supplier for more days) would close most of the gap.
- **The family's side** has no channel at all. The family needs a reminder on the phone they already have, in Bangla, that shows an amount and nothing else.

- **The tools on the market each do one part.** PulseTech supplies stock and software to 12,000–15,000 shops, so its advice comes from the company selling the stock [12, 13]. TallyKhata and Hishabee keep a credit book for any shop, but know nothing of expiry, returns or orders [14, 15]. Desktop shop software costs BDT 3,000–22,000 up front [23]. None plans a pharmacy's cash, and none reaches the family on a button phone.

## What a fix has to do

1. Read the paper the shop already has (bills, the sales page) from a photo, so nobody types.
2. Show the short day before it comes, and why.
3. Find the cheapest way through, and borrow only what is left.
4. Reach the family on any phone, with amounts only: never a name, and never a medicine.
5. Cost the owner nothing to start, and bill through something they already pay: their Banglalink balance.

P4 shows how LaMP does each of these.

*Sources, from our market brief: [3] MDPI Pharmacy 13(1):26, 2025; [6] retailers' associations on the commission cut; [8] BTRC operator figures via the Daily Star, Q3 2026; [9] Dhaka Tribune, "the future of 60M button phones"; [12] Daily Star, PulseTech raises USD 3M; [13] Daily Sun, PulseTech and 15,000 pharmacies; [14] TBS, TallyKhata; [15] Hishabee, 2026; [23] BDStall software listings.*
