# LaMP on Applink: the 2-minute demo voice-over (draft 1, for approval)

AppQuest 2.0 · team IUT_GrandHackAuto · English · aim **1:50**, never over **2:00**. About 140 words a minute: the voice below is **216 words, about 1:33** at that pace, or about 1:45 with a short pause between sections.

**How to record it:**
- Read the "Say" column on your phone, one section at a time, with a short pause between sections. The cutter finds the pauses (silencedetect) and fits each section's picture to its line.
- Don't rush: the voice is never sped up; the picture is.

**Figures** come from `docs/GOLDEN_NUMBERS.md`, which the server's tests check, rounded so they are easy to say:

| On screen | Said |
|---|---|
| BDT 19,000 short | about 19,000 taka |
| Borrowing it all: BDT 421.64 | about 400 taka |
| 30 boxes trimmed to 12: BDT 10,800 of stock that would expire | almost 11,000 taka |
| Saved in all: BDT 11,040 | about 11,000 taka |

**Dates:** the demo shop moves to the current week, so its dates move but its amounts don't. Recorded between 11 and 17 December, Today says it is short on **21 December**. Recorded later, read the date off the Today take and say that.

| Time | Section (caption) | On screen | Say |
|---|---|---|---|
| 0:00–0:04 | *(optional clip `01_khata.mp4`)* | A paper khata and a drawer of bills, real camera | *(no voice; if the clip is missing, the film starts at 0:04)* |
| 0:04–0:16 | **Sign in · OTP** — "A Banglalink number and a one-time code. No password." | Welcome; the number is typed; the code screen; `123456` goes in; Today opens | "This is LaMP, the books for a neighbourhood pharmacy. The owner signs in with a Banglalink number. Applink's OTP texts a code, and the shop opens." |
| 0:16–0:28 | **Today** — "Cash now, and the next day it runs short." | Green Life Pharmacy, Bogura: cash now; "short BDT 19,000 on 21 Dec"; what expires soon | "The Today section shows Green Life Pharmacy in Bogura will be about 19,000 taka short on 21 December, the day Supplier A's order is due." |
| 0:28–0:46 | **Scan** — "A photo of a bill becomes checked rows." | The camera opens; a printed bill is photographed; "reading"; the rows appear, with the bill's photo large beside the phone; the owner checks a row and saves | "In the Scan section, the owner photographs a supplier's bill. LaMP reads every line: product, batch, expiry and price. The owner checks each row before anything is saved." |
| 0:46–1:06 | **Plan and Approvals** — "The cheapest money first. Nothing moves without the owner." | Plan: order 12 slow boxes instead of 30; ask Supplier A for 20 more days; a loan only for what's left. Approvals: two taps. The value shows about BDT 11,040 | "The Plan section looks for the cheapest money first. Borrowing it all would cost about 400 taka. Instead: order fewer of a slow seller, and ask Supplier A for twenty more days, which costs nothing. The owner approves both, and the shop keeps about 11,000 taka." |
| 1:06–1:15 | **LaMP Plus · Subscription** — "50 taka a month, from mobile balance." | Plus: the price word for word; agree; the code; Plus is on | "The plan, Cash and Ask are LaMP Plus: 50 taka a month, through an Applink subscription." |
| 1:15–1:25 | **Credit record · CaaS** — "10 taka once, paid from the Banglalink balance." | Credit record: the preview; buy for BDT 10; the code; "paid"; the record ready to share with one lender | "For a lender, the owner buys a credit record for 10 taka. Applink's CaaS takes it from the Banglalink balance, confirmed with a code." |
| 1:25–1:43 | **Families · SMS and Subscription** — "Any phone. Amounts only, never a name or a medicine." | The drawn basic phone: `LAMP` and a card code to 21213; the card SMS; the owner sets 4 weekly parts; the plan SMS arrives; Customers shows "SMS on". *(optional clip `02_sms_on_phone.mp4`: a real SMS on a real Banglalink phone)* | "Families need no smartphone. They text LAMP and their card code to 21213, and Applink's subscription signs them up for free. The owner sets four weekly parts, and the plan arrives by SMS." |
| 1:43–1:50 | **What it's for** — "Four Applink APIs, each doing a real job." | The value screen: about BDT 11,000 kept | "One month at Green Life: about 11,000 taka kept, and four Applink APIs, each doing a real job." |

## Notes for the recording (not said)

- **OTP:** the demo shop has no phone number of its own. So the sign-in take shows a number and the mock's code, and the film cuts to the demo shop's Today, opened with "Open the demo shop" (PR #79) off camera. The caption names the API; the voice says what it does.
- **Scan:** the photo shown large beside the phone must be the bill whose reading is recorded in `eval/replay/extraction`, so the rows on screen are really that bill's.
- **Plan and Approvals:** approve only the two steps (fewer slow boxes, and Supplier A's extra days). The value then reads BDT 11,040 (10,800 + 240), as in the proposal. Approving the stock return too adds 9,200 and shows 20,240, which the voice doesn't say.
- **Plus and the credit record:** the demo shop's own fixed numbers (`01999990031` for Plus, `01999990030` for CaaS) always go to the mock; the code is `123456`.
- **Families:** check every frame of the drawn phone, and of Customers, for amounts only: no customer's name, no medicine.
- **No intro, no QR code, no end card:** the last line is said over the last real screen.
