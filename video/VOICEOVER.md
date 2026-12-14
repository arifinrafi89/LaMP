# LaMP on Applink: the 2-minute demo voice-over (draft 2, for approval by Arifin and Ishmam)

AppQuest 2.0 · team IUT_GrandHackAuto · English · aim **1:50**, never over **2:00**.

**Length:** the voice below is **233 words**. That is about 1:40 at 140 words a minute, or 1:52 at a calmer 125. With a short breath between sections it lands at about 1:45 to 1:55.

**The feeling:** warm and calm, not a sales pitch. It's the story of one owner and the families who buy from her shop on trust: the worry, the relief, and the money kept. Speak as if telling a friend.

## How to record the voice

- **Read** the "Say" column on your phone, one section at a time. Leave a short pause (about one breath) between sections: the cutter finds the pauses and fits each section's picture to its line.
- **Don't rush.** The voice is never sped up or slowed down; the picture is.
- **Where:** a quiet room with soft things around (a bedroom beats a bare classroom). Hold the phone about a hand's width from your mouth, a little to the side. Record in one take if you can, and redo only a section you stumble on.
- **Mood marks:** *italics* in the "Say" column show where to smile or slow down.

## Figures

From `docs/GOLDEN_NUMBERS.md`, which the server's tests check, rounded so they are easy to say:

| On screen | Said |
|---|---|
| BDT 19,000 short | about 19,000 taka |
| Borrowing it all: BDT 421.64 | about 400 taka |
| 30 boxes trimmed to 12 | twelve boxes instead of thirty |
| Saved in all: BDT 11,040 (10,800 of stock that would expire, not bought, plus 240 less interest) | about 11,000 taka |
| Short after the plan: BDT 8,200, which Supplier A's 20 extra days cover | — (shown, not said) |

**Dates:** the demo shop is moved to the current week for the recording, so its dates move but its amounts don't. Checked on 14 Dec: Today says **"Short ৳19,000 on Mon 21 Dec"**.

## The script

| Time | Section (caption title · line) | On screen | Say |
|---|---|---|---|
| *before 0:00* | *(optional clip `01_khata.mp4`: a paper khata and a drawer of bills, real camera, 3 to 4 seconds)* | If it's there, the first line is said over it, and the phone glides in on "LaMP puts it on the owner's phone". If not, the film opens straight on the app. | — |
| 0:00–0:13 | **Sign in · Applink OTP** · "A Banglalink number and a one-time code. No password to forget." | Welcome; a made-up test number (`01999990025`) is typed; the code screen; the code goes in and the shop opens. The **OTP** pill lights. | "A neighbourhood pharmacy runs on *trust*, and on a paper khata. LaMP puts it on the owner's phone: a Banglalink number, a code from Applink's OTP, and the shop opens." |
| 0:13–0:25 | **Today** · "Cash now, and the day it runs short." | Green Life Pharmacy, Bogura. The phone **punches in** on the shortfall card; beside it, **৳19,000 short · 21 Dec** counts up in amber. | "The Today section shows the worry the owner *carries home*: Green Life Pharmacy will be about 19,000 taka short on 21 December, when Supplier A is due." |
| 0:25–0:41 | **Scan · AI reads the bill** · "A photo of a bill becomes rows the owner checks." | The camera opens. The **paper bill drops in** large beside the phone, slightly tilted, and a green **scan line sweeps** down it while LaMP reads. The rows appear; the owner checks one and saves. | "*No more typing after closing time.* In the Scan section, the owner photographs a bill, and LaMP reads every line: product, batch, expiry, price. Nothing is saved until the owner checks it." |
| 0:41–1:03 | **Plan and Approvals** · "The cheapest money first. Nothing moves without the owner." | The Plan: "Cut Montelukast from 30 to 12 boxes" and "Ask Supplier A for 20 more days"; "This plan costs ৳0 · Borrowing it all would cost ৳422". Beside the phone, **Borrow it all: ৳422** appears and a red line **strikes it through**. Two taps in Approvals; LaMP drafts the polite request to Supplier A. Today now says **Short ৳8,200** instead of 19,000, and **৳11,040 kept** counts up in green beside the phone. | "Borrowing it all would cost about 400 taka. The Plan section finds cheaper money first: buy twelve boxes of a slow seller, not thirty, and ask Supplier A for twenty more days. Two taps in Approvals, and the shop keeps *about 11,000 taka*." |
| 1:03–1:10 | **LaMP Plus · Applink Subscription** · "50 taka a month + VAT, from mobile balance. Stop any time." | Plus: "BDT 50 a month + VAT from your mobile balance. Stop any time."; agree; the code; "LaMP Plus is on". The **Subscription** pill lights. | "That planning is LaMP Plus: 50 taka a month plus VAT, through an Applink subscription." |
| 1:10–1:21 | **Credit record · Applink CaaS** · "10 taka once, from the Banglalink balance." | Credit record: **"38 of 41 bills paid on time, over 3 months"**; "Get my record for BDT 10"; the code; "Your record is ready", to share with one lender for 7 days. The **CaaS** pill lights. | "When a lender asks for proof, the owner buys a credit record for 10 taka, paid from the Banglalink balance through Applink's CaaS." |
| 1:21–1:41 | **Families · Applink SMS + Subscription** · "Any phone. Amounts only, never a name or a medicine." | The drawn basic phone: `LAMP GL7KQM4XPA` to 21213; the card SMS **pops in**, in Bangla (shop name, amount, card code); the owner sets 4 weekly parts of ৳1,625; the card shows **SMS on**; the plan SMS arrives on the drawn phone. The **SMS** pill lights. | "*Families need no smartphone.* They text LAMP and their card code to 21213, and Applink's subscription signs them up, free. The owner sets four weekly parts, and the plan arrives by SMS, in Bangla: amounts only, never a name or a medicine." |
| 1:41–1:50 | **What it's for** · "Four Applink APIs, each doing a real job." | Today, now short only ৳8,200; **৳11,040 kept** beside the phone. The four pills (OTP, Subscription, CaaS, SMS) glow one after another. | "Less worry for the owner, *dignity* for families, and about 11,000 taka kept. Four Applink APIs, each doing a real job." |

## The look

- **Frame:** 1920×1080 at 60 fps.
  - The app plays inside a drawn phone on the right, with a status bar, camera cut-out, side buttons and home bar.
  - On the left: the section title, its one-line caption, the big figures, and the four **Applink pills** along the bottom (OTP · Subscription · CaaS · SMS). Each pill lights with a tick the first time its API does its job, so the judges watch the integration add up.
- **Colour and type:**
  - LaMP's own palette: deep green `#0B5D42` on a soft off-white, amber `#9A6206` for worry, red `#B92F36` for a cost struck out, green for money kept.
  - Captions in Anek Latin, figures in IBM Plex Mono (the app's own fonts).
  - The background is a soft gradient with faint ruled lines drifting slowly, a nod to the paper khata.
- **Transitions** (each half a second or less, eased, never a hard jump):
  - **Opening:** no title card. The phone glides up into place as the first caption slides in.
  - **Between sections:** the old caption slides up and away, and the new title and line rise in one after the other. A thin green underline sweeps under the title, and the phone's screen cross-fades.
  - **Punch-ins:** on each key figure the phone leans in (about 1.25×) towards it, holds, and eases back.
  - **Big figures** count up beside the phone. The 400 taka loan is struck through with a drawn red line.
  - **Scan:** the paper bill drops in beside the phone, and a scan line sweeps down it while LaMP reads.
  - **Taps:** a fingertip dot with a ripple ring.
  - **Close:** the four pills glow in turn. The last frame is a real app screen, not an end card.
- **Honesty line:** a small, quiet footer the whole way through: "Demo shop · test data · Applink in test mode". The judges know they are watching a demo, and it keeps us straight about the mock.
- **Sound:** your cleaned voice. A soft music bed under it is optional, only if you give me a track we're allowed to use.

## Notes for the recording (not said)

- **OTP:** the demo shop has no phone number of its own. So the sign-in take shows a made-up Banglalink number and the mock's code, and the film then cuts to the demo shop's Today, opened with "Open the demo shop" off camera. The caption names the API; the voice says what it does.
- **No real-phone SMS clip this time:** Applink only accepts calls from our Render addresses, so the real SMS needs the server deployed there. If that happens later, `02_sms_on_phone.mp4` in `video/footage/` drops into the Families section; until then the drawn phone carries it.
- **Scan:** the photo shown large beside the phone must be the bill whose reading is recorded in `eval/replay/extraction`, so the rows on screen are really that bill's.
- **The ৳11,040 figure:** the app has no screen that shows it. The server works it out (its value ledger: 10,800 + 239.67, checked by tests and quoted in the proposal), and the film shows it as a figure beside the phone, not as an app screen. Building a screen for it would be a new feature, so not without asking.
- **Plan and Approvals:** approve only the two steps (fewer slow boxes, and Supplier A's extra days). The value then reads BDT 11,040 (10,800 + 240), as in the proposal. Approving the stock return too adds 9,200 and shows 20,240, which the voice doesn't say.
- **Plus and the credit record:** the demo shop's own fixed numbers (`01999990031` for Plus, `01999990030` for CaaS) always go to the mock; the code is `123456`.
- **Families:** check every frame of the drawn phone, and of Customers, for amounts only: no customer's name, no medicine.
- **No intro, no QR code, no end card.**
