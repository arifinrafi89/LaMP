# P6 · Applink integration: APIs and user flows

*Draft for A3.5. About one page; in the PDF, the two flows become diagrams and the integration-log screenshot (sandbox) goes at the bottom.*

LaMP uses **four Applink APIs on two Applink apps**, and each does a job the product needs. **LaMP** (`APP_019205`, free) carries sign-in, SMS and the families' subscription; **LaMPPlus** (`APP_019207`) is the owner's BDT 50 a month subscription. Every call is made by our server, never by the phone app, because each request carries the app's password.

| API | Calls | What it does in LaMP |
|---|---|---|
| **OTP** | `/otp/request`, `/otp/verify` | The owner signs in with a Banglalink number and a 6-digit code; the same, on the Plus app, starts LaMP Plus |
| **Subscription** | `/subscription/send`, the subscription notification, `getSubscriberChargingInfo` | Families join LaMP for free by text; owners pay BDT 50 a month for Plus. The notification turns features on and off; a nightly reconcile checks every subscriber |
| **CaaS** | `/caas/direct/debit`, `/caas/otp/verify`, the charging notification | The BDT 10 credit record, charged to the owner's mobile balance and confirmed with a code |
| **SMS** | `/sms/send`, incoming SMS on 21213 (keyword `lamp`), delivery reports | The families' join, balance and help replies, their card, plan and reminder texts, and the owner's 8 AM cash summary |

## The owner's flow (the Flutter app)

1. **Sign in.** The owner enters a Banglalink number; Applink texts a code (`/otp/request`). The code is good for 5 minutes and 5 tries (`/otp/verify`). Sign-in needs no password.
2. **Use it free.** Today, Stock, Customers and 10 photo scans a month. From the next morning, an **8 AM SMS**: cash now, the next shortfall and what expires this week.
3. **Start LaMP Plus.** The owner reads the price word for word ("BDT 50 a month from your mobile balance") and agrees; the Plus app texts its own code. When the owner types it, Applink confirms the subscription, and **the subscription notification unlocks** Cash, Plan, Approvals and Ask. A failed renewal or a cancel locks them again at once.
4. **Buy the credit record.** "Your record for a lender costs BDT 10 once." `/caas/direct/debit` makes Banglalink text the owner a code (P1003); the owner types it (`/caas/otp/verify`, same reference, up to 3 tries). **The record unlocks only when the charging notification says S1000 and the full amount was paid.** No answer never means a second charge.
5. **Add a family's card.** The owner records what a family owes. LaMP gives a card code and a join text to read out, share or print.

## The family's flow (any Banglalink phone, no app)

1. The family texts **`LAMP GL7KQM4XPA`** (their card code) to **21213**.
2. LaMP subscribes that phone to the free LaMP app (`/subscription/send`). When Banglalink confirms (the subscription notification), the card turns on, and the **card SMS** arrives: the shop's name and the amount owed, never a name or a medicine.
3. When the owner sets a plan with them (all at once, or 2 or 4 weekly parts), the **plan SMS** arrives, and a **reminder two days before** each part. Messages wait for the morning if it's night.
4. Any time: **`LAMP`** for the balance, **`LAMP STOP`** to stop (it unsubscribes them), **`LAMP HELP`** for help. A text can only join, read a balance or stop; it can never change an amount.

## Rules the server follows

From Applink's documentation and its AI Skill, each with tests:

- **Read the status code, not the HTTP status.** Applink answers HTTP 200 even for errors; only S1000 (and P1003 on a debit) is success. Each error code has its own outcome and a plain message.
- **A charge is two calls**, saved as a state machine. Money moves only at `/caas/otp/verify`, and the charging notification has the last word. A stuck charge is swept and the team alerted.
- **Callbacks are checked:** each app's four addresses carry a secret path; the application id must match; a repeated callback is recognised and changes nothing. Their bodies are never logged.
- **Numbers in Applink's format** (`tel:8801…`), and numbers masked by Applink are handled: owners are keyed by the id the OTP returns.
- **Credentials only in the server's environment:** never in the app, the code or the logs.
- **Three modes:** `mock` (tests and the judges' demo shop, which never reaches Applink), `sandbox` and `live`.

Applink approved both apps on 30 Nov. [TEAM: the integration-log screenshot from the sandbox run (A2.4), and the live approval date if it has come.]
