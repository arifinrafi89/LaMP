# P6 · Applink integration: APIs and user flows

*Draft for A3.5. About one page: the APIs, the owner's flow in screenshots, the family's flow as a diagram.*

<p class="lead"><b>Four Applink APIs on two Applink apps:</b> LaMP (<code>APP_019205</code>, free) and LaMPPlus (<code>APP_019207</code>, BDT 50 a month). Every call is made by our server, never by the phone app.</p>

| API | Calls | What it does in LaMP |
|---|---|---|
| **OTP** | `/otp/request`, `/otp/verify` | Owner sign-in; on the Plus app, starts LaMP Plus |
| **Subscription** | `/subscription/send`, the subscription notification, `getSubscriberChargingInfo` | Families join free; Plus at BDT 50 a month; a nightly reconcile |
| **CaaS** | `/caas/direct/debit`, `/caas/otp/verify`, the charging notification | The BDT 10 credit record, from the owner's balance |
| **SMS** | `/sms/send`, incoming SMS on 21213 (keyword `lamp`), delivery reports | Join, balance and help replies; cards, plans, reminders; the 8 AM summary |

## The owner's flow, on Applink

<div class="shots"><figure><img src="screenshots/signin-number.png" alt="Sign-in"><figcaption><b>OTP</b><code>/otp/request</code></figcaption></figure><figure><img src="screenshots/signin-code.png" alt="The code"><figcaption><b>OTP</b><code>/otp/verify</code>, no password</figcaption></figure><figure><img src="screenshots/plus.png" alt="LaMP Plus"><figcaption><b>Subscription</b>its notification unlocks Plus</figcaption></figure><figure><img src="screenshots/credit-record.png" alt="Credit record"><figcaption><b>CaaS</b><code>/caas/direct/debit</code></figcaption></figure><figure><img src="screenshots/credit-record-paid.png" alt="Credit record paid"><figcaption><b>CaaS</b>unlocked only on S1000</figcaption></figure></div>

## The family's flow (any Banglalink phone, no app)

![The family texts LAMP and their code to 21213, joins free, gets a plan and reminders by SMS, and can ask for the balance or stop at any time](diagrams/p6-family-flow.svg)

## Rules the server follows

<div class="cards"><div class="card"><h4>Status codes</h4>Applink answers HTTP 200 even for errors: only S1000 (and P1003 on a debit) is success.</div><div class="card"><h4>Charges</h4>A state machine; the charging notification has the last word; stuck charges are swept.</div><div class="card"><h4>Callbacks</h4>Secret paths, the app id must match, and a repeat changes nothing.</div><div class="card amber"><h4>Modes</h4><code>mock</code>, <code>sandbox</code>, <code>live</code>. Approved on 30 Nov; the demo runs on the mock.</div></div>
