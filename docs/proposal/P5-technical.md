# P5 · Technical implementation

*Draft for I3.5. About one page, with a diagram in the PDF: app → server → Applink and OpenAI, with the family's phone on Applink's side.*

## How it fits together

```
Flutter app (Android + web)  ──HTTPS──►  LaMP server (Python, FastAPI)  ──►  Applink: OTP, SMS, Subscription, CaaS
   Bangla / English                         │            ▲                        │
                                            ▼            └── Applink's callbacks ◄┘──── the family's phone (SMS to 21213)
                                  PostgreSQL · OpenAI (bill photos, Ask)
```

## The app (Flutter, one code base)

- **Android** (the APK on the owner's phone) and **the web** (the judges' link), from one code base.
- **Screens:** sign-in by code, Today, Scan, Stock, Customers, Cash, Plan, Approvals, Ask, the credit record, LaMP Plus, Settings and Help. A drawn basic phone shows the family's SMS thread in the demo.
- **Bangla and English throughout**, with Bangla digits when Bangla is chosen.
- **Works on a weak network:** an offline cache, retries that never record a payment twice (each money request carries a key the server remembers), and clear error and empty states.
- **The app never holds an Applink credential.** It talks only to our server, through one typed client; a test runs that client against a real local server in CI, so a renamed field fails the build.

## The server (Python, FastAPI, PostgreSQL)

- **The money engines** (accounts, forecast, expiry, orders, the funding plan, dues): plain, tested code. Every figure in the demo is checked by a test to the taka.
- **The `applink` module:** one client for the four APIs, with a mock for tests and demos; the four callback addresses for each of our two apps (incoming SMS, delivery reports, subscription and charging notifications); and tables for subscribers, charges, SMS sent and the families' contacts.
- **Jobs inside the web service:** the owner's 8 AM SMS, the families' reminders two days before each part, the nightly reconcile with Applink, and the sweep for stuck charges. They are plain code, run in Dhaka time, and keyed so that no job runs twice.
- **The AI**, through OpenAI: it reads bill and sales-book photos into rows the owner checks, and Ask answers from the shop's own figures. Its tools only read or *suggest* a step, which waits for the owner's approval. Every taka figure in an answer is checked against the books before it is shown.

## Security and privacy

- **Sign-in:** a Banglalink number and Applink's one-time code; 15-minute tokens and a rotating refresh token, per device.
- **Many shops, kept apart:** every route takes the shop from the sign-in, and another shop's data answers "not found". Tests try every route as the wrong shop.
- **Phone numbers are sealed** (AES-GCM) and looked up by a keyed hash, in their own table, linked only to a card code. Every SMS shows amounts only.
- **History:** every change is written to a hash-chained log per shop, which the owner can verify.
- **Secrets only in the server's environment.** A secret scan runs on every push, and has been run over the whole history.

## Testing

- **About 1,075 automated tests**, run in CI on PostgreSQL 16 (as in production) and on SQLite. Migrations are tested up, down and up again.
- **No test calls Applink or OpenAI:** Applink is mocked (its error codes, a wrong charge code, a repeated callback, a failed charge), and the AI uses recorded answers.
- **Evals:** bill reading is exact on 27 test photos (305 of 305 text fields, 409 of 409 numbers). The red team's attacks on the API, the approval path and photos all hold, and CI fails if one breaks through. [TEAM: the chat and intent results after `--record` with the OpenAI key.]

> **Declarations**
> - **Earlier work:** the server's engines, API, AI and eval come from our earlier LaMP.ai (`ishmam259/LaMP.ai` at `e8a4cec`): a FinTechathon 2026 team prototype co-built with Farhan Tahsin Khan, then an AIgnite Buildathon 2026 solo entry. They were copied in one import commit, listed file by file in `docs/PRIOR_WORK.md`. The app's design system is from our Blockchain Olympiad Bangladesh 2026 app (`docs/PRIOR_WORK_FLUTTER.md`).
> - **New during AppQuest:** the Flutter app, the whole Applink layer, phone sign-in, many shops, the jobs, hosting, and the families' ledger and SMS.
> - **AI tools:** OpenAI (`gpt-6-luna`) in the product; Claude Code and Codex while coding; the Applink AI Skill (unmodified, not redistributed).
> - **Open source:** listed with licences in `THIRD_PARTY.md`.
> - **Data:** test data only. No real subscriber data was used.
