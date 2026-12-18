# LaMP on Applink: the 2-minute demo voice-over (as recorded)

AppQuest 2.0 · team IUT_GrandHackAuto · English · **1:38** as cut, never over **2:00**.

Draft 3 took Ishmam's notes on draft 2: a team intro at the start, and **keywords on screen instead of sentence captions**. The voice was recorded on 18 Dec in one take, then recorded again that evening in a clearer take (1:41 before cutting), and the film is cut to the second take. This version is what was said in it; the khata line went when recording.

**The feeling:** warm and lively, not a sales pitch. It's the story of one owner and the families who buy from the shop on trust: the worry, the relief, and the money kept.

## How the voice was recorded and cut

- **One take,** read straight through, on a phone, in a quiet room. Any format the phone makes.
- `video/transcribe_voice.py` gives each word's time. `video/voice_edit.py` then:
  - cleans the take: rumble below 90 Hz, mouth clicks in words, steady room noise. The second take has no hum, so no hum notches (the first take's would have cut into this voice's own pitch);
  - tidies the pauses: clicks, thumps and lip noises that stand alone in a pause go down to the room's level (23 in this take); a breath standing alone would go down 8 dB. Every word and its endings (the "s" of CaaS and SMS, the "f" of proof) are left as they are, and so are the breaths in this take, which all run into their phrase (the loudest, before "When a lender", is 24 dB under the voice);
  - cuts long pauses down in their middles, sets a 0.7 s breath between sections (1.5 s after the intro, while the logo moves into place), fills lengthened pauses with the room's own quiet from its cleanest stretch, and ends on that quiet after the last word;
  - masters it to -17 LUFS with a true-peak limiter at -1.5 dBTP that eases in and out (at -16 LUFS it would have worked too hard on this take).
  The voice is never sped up, slowed down or re-pitched; the picture is fitted to it, and every stretch of the app plays at its real speed.
- **The team name** is said "I-U-T Grand Hack Auto".

## Figures

From `docs/GOLDEN_NUMBERS.md`, which the server's tests check, rounded so they are easy to say:

| On screen | Said |
|---|---|
| Short ৳19,000 on Mon 21 Dec | about 19,000 taka, 21 December |
| This plan costs ৳0 · Borrowing it all would cost ৳422 | about 400 taka |
| Cut Montelukast from 30 to 12 boxes | twelve boxes of a slow seller, not thirty |
| ৳11,040 kept (10,800 of stock that would expire, not bought, plus 240 less interest) | about 11,000 taka |
| Short after the plan: ৳8,200, which Supplier A's 20 extra days cover | (shown, not said) |

**Dates:** the demo shop is moved to the current week for the recording, so its dates move but its amounts don't. Today says **"Short ৳19,000 on Mon 21 Dec"**.

## The script

The "Keywords" column is all the text the film puts beside the phone: the section's name and one or two keywords. No sentences, no subtitles, no footer. Times are the cut's; **bold** in "On screen" lands on the word in bold in "Said".

| Time | Keywords on screen | On screen | Said |
|---|---|---|---|
| 0:00–0:07 | **LaMP** · IUT_GrandHackAuto · AppQuest 2.0 | LaMP's logo draws itself in a circular sweep. The team line rises on **"team"**; **LaMP** rises letter by letter as it is said. Then the logo settles in the top-left corner (it stays there), "LaMP" slides left to become the heading, the team name becomes its keywords, and the phone glides up on the welcome screen. | "Hi, we are **team** I-U-T Grand Hack Auto, and this is our project: **LaMP**." |
| 0:07–0:17 | **Sign in** · Applink OTP | The terms are ticked; a made-up test number (`01999990025`) is typed on **"phone"**; the code goes in on **"code"**; the **OTP** pill lights on **"OTP"**; the shop's set-up opens on **"opens"**. | "A neighbourhood pharmacy runs on trust, and on a paper. LaMP puts it on the owner's **phone**. A Banglalink number, a **code** from Applink's **OTP**, and the shop **opens**." |
| 0:17–0:27 | **Today** · cash now · ৳19,000 short | Green Life Pharmacy's Today. On **"about"** the phone punches in on "Short ৳19,000 on Mon 21 Dec"; beside it, **৳19,000** counts up in amber on **"19,000"**. | "The Today section shows the worry the owner carries home. Green Life Pharmacy will be **about** **19,000** taka short on 21 December, when Supplier A is due." |
| 0:27–0:40 | **Scan** · AI reads the bill · owner checks | The Scan tab opens on **"Scan"**; the camera on **"photographs"**; the paper bill drops in beside the phone and a green scan line sweeps it while LaMP reads (from **"and"**); the rows appear on **"line"**; the owner scrolls through them and taps **Save this bill** on **"checks"**. | "No more typing after closing time. In the **Scan** section, the owner **photographs** a bill, **and** LaMP reads every **line**: product, batch, expiry, price, and nothing is saved until the owner **checks** it." |
| 0:40–0:56 | **Plan + Approvals** · cheapest money first · ৳0 | The Plan. **৳422** appears on **"cost"** and is struck through in red on **"cheaper"**; **৳0 · this plan** on **"first"**. The steps scroll in on **"Buy"**; **Send to Approvals** on **"ask"**; the two Approve taps on **"Two"** and **"Approvals"**; the drafted request to Supplier A; on **"11,000"** Today returns, now **Short ৳8,200**, and **৳11,040 kept** counts up beside it. | "Borrowing it all would **cost** about 400 taka. The Plan section finds **cheaper** money **first**. **Buy** 12 boxes of a slow seller, not 30, and **ask** the supplier for 20 more days. **Two** taps in **Approvals**, and the shop keeps about **11,000** taka." |
| 0:56–1:02 | **LaMP Plus** · Applink Subscription · ৳50/month | Plus: "LaMP Plus, BDT 50 a month + VAT from your mobile balance. Stop any time."; **Agree** and **৳50 · a month + VAT** on **"50"**; the code; "LaMP Plus is on" and the **Subscription** pill on **"subscription"**. | "That planning is LaMP Plus: **50** taka a month plus VAT, through an Applink **subscription**." |
| 1:02–1:11 | **Credit record** · Applink CaaS · ৳10 | "38 of 41 bills paid on time" (**38 of 41** beside it on **"lender"**); **Get my record for BDT 10** on **"buys"** (**৳10** on **"10"**); the code; **Pay** on **"through"**; "Your record is ready" and the **CaaS** pill on **"CaaS"**. | "When a **lender** asks for proof, the owner **buys** a credit record for **10** taka, paid from Banglalink's balance **through** the Applink's **CaaS**." |
| 1:11–1:29 | **Families** · Applink SMS · amounts only | The drawn basic phone: `LAMP GL7KQM4XPA` on **"LAMP"**, sent to 21213; the card SMS arrives in Bangla and the **SMS** pill lights on **"signs"**; Customers → Customer 003 → **4 weekly parts** just before **"four"** (**4 × ৳1,625** on it), saved on **"parts"**; back on the drawn phone the plan SMS arrives on **"SMS"**, and the phone leans in on it from **"Bangla"**. | "Families need no smartphone. They text **LAMP** and their card code to 21213, and Applink's subscription **signs** them up, free. The owner sets **four** weekly **parts**, and the plan arrives by **SMS**, in **Bangla**: amounts only, never a name or a medicine." |
| 1:29–1:38 | **৳11,040 kept** · 4 Applink APIs | Today, now **৳8,200 short, was ৳19,000**; the phone leans in on it from **"Less"**. On **"Four"** the four pills (OTP, Subscription, CaaS, SMS) glow one after another, and the film fades out on the app. | "**Less** worry for the owner, dignity for families, and about 11,000 taka kept. **Four** Applink APIs, each doing a real job." |

## The look

- **Frame:** 1920×1080 at 60 fps.
  - The app plays inside a drawn phone on the right, with a status bar, camera cut-out, side buttons and home bar.
  - On the left: the section's name in big type, one or two keyword chips under it, the big figures, and the four **Applink pills** along the bottom (OTP · Subscription · CaaS · SMS). Each pill lights with a tick the moment its API does its job, so the judges watch the integration add up.
  - LaMP's mark sits small in the top-left corner from the end of the intro to the last frame.
- **Colour and type:**
  - LaMP's own palette: deep green `#0B5D42` on a soft off-white, amber `#9A6206` for worry, red `#B92F36` for a cost struck out, green for money kept.
  - Words in Anek Latin, figures in IBM Plex Mono (the app's own fonts).
  - The background is a soft gradient with faint ruled lines drifting slowly, like a ledger page.
- **Transitions** (each half a second or less, eased, never a hard jump):
  - **Opening:** a short logo animation timed to the intro line, not a title card.
  - **Between sections:** the old name and keywords slide up and away; the new name rises in, and its keyword chips pop in one after the other. A thin green underline sweeps under the name, and the phone's screen cross-fades.
  - **Punch-ins:** on each key figure the phone leans in towards it, holds, and eases back.
  - **Big figures** count up beside the phone. The 422 taka loan is struck through with a drawn red line.
  - **Scan:** the paper bill drops in beside the phone, and a scan line sweeps down it while LaMP reads.
  - **Taps:** a fingertip dot with a ripple ring.
  - **Close:** the four pills glow in turn. The last frame is a real app screen, not an end card.
- **The app's own screens** carry labels, figures and actions only: no lines explaining what a screen does (PR #82).
- **Sound:** the cleaned voice alone, no music.

## Notes for the recording (not said)

- **OTP:** the demo shop has no phone number of its own. So the sign-in take shows a made-up Banglalink number and the mock's code (a new number opens the shop's set-up), and the film then cuts to the demo shop's Today, opened with "Open the demo shop" off camera.
- **No real-camera clips:** no real-phone SMS (Applink only accepts calls from our Render addresses).
- **Scan:** the photo shown large beside the phone is the bill whose reading is recorded in `eval/replay/extraction` (`eval/images/e01_invoice.jpg`, Supplier D), so the rows on screen are really that bill's.
- **The ৳11,040 figure:** the app has no screen that shows it. The server works it out (its value ledger: 10,800 + 239.67, checked by tests and quoted in the proposal), and the film shows it as a figure beside the phone, not as an app screen.
- **Plan and Approvals:** approve only the two steps (fewer slow boxes, and Supplier A's extra days). Approving the stock return too adds 9,200, which the voice doesn't say.
- **Plus and the credit record:** the demo shop's own fixed numbers (`01999990031` for Plus, `01999990030` for CaaS) always go to the mock; the code is `123456`.
- **Families:** check every frame of the drawn phone, and of Customers, for amounts only: no customer's name, no medicine.
- **Test data:** the whole film runs on the demo shop's test data with Applink in test mode. The film doesn't say so on screen; say it in the submission's description.
- **No QR code, no end card.**
