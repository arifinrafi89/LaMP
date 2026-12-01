# P5 · Technical implementation

*Draft for I3.5. About one page, with a diagram in the PDF: app → server → Applink and OpenAI, with the family's phone on Applink's side.*

## How it fits together

![The app talks only to the LaMP server; the server calls Applink and OpenAI; Applink carries SMS to the family's phone](diagrams/p5-architecture.svg)

## The app (Flutter, one code base)

- **Android** (the owner's APK) and **the web** (the judges' link). **Screens:** Today, Scan, Stock, Customers, Cash, Plan, Approvals, Ask, the credit record and LaMP Plus.
- **Bangla and English.** **Works on a weak network:** an offline cache; retries never record a payment twice.
- **The app never holds an Applink credential.** It talks only to our server, through one typed client tested in CI.

## The server (Python, FastAPI, PostgreSQL)

- **The money engines** (accounts, forecast, expiry, orders, the funding plan, dues): plain code; every demo figure is checked by a test to the taka.
- **The `applink` module:** one client for the four APIs, a mock for tests and demos, and four callback addresses for each of our two apps.
- **Jobs inside the web service:** the 8 AM SMS, the families' reminders, the nightly reconcile with Applink and the sweep for stuck charges, in Dhaka time; no job runs twice.
- **The AI**, through OpenAI: it reads bill and sales-book photos into rows the owner checks, and Ask answers from the shop's own figures. Its tools only read or *suggest* a step, which waits for the owner's approval, and every taka figure in an answer is checked against the books.

## Security and privacy

- **Sign-in:** a Banglalink number and Applink's one-time code; short-lived tokens, per device.
- **Many shops, kept apart:** every route takes the shop from the sign-in; tests try every route as the wrong shop.
- **Phone numbers are sealed** (AES-GCM) in their own table, linked only to a card code.
- **History:** every change goes in a hash-chained log per shop.
- **Secrets only in the server's environment,** with a secret scan on every push and over the whole history.

## Testing

- **About 1,075 automated tests**, run in CI on PostgreSQL 16 (as in production) and on SQLite.
- **No test calls Applink or OpenAI:** Applink is mocked, failed charges included; the AI uses recorded answers.
- **Evals:** bill reading is exact on 27 test photos (305 of 305 text fields, 409 of 409 numbers). The red team's attacks on the API, the approval path and photos all hold, and CI fails if one breaks through. [TEAM: the chat and intent results after `--record` with the OpenAI key.]

> **Declarations**
>
> - **Earlier work:** the server's engines, API, AI and eval come from our earlier LaMP.ai (`ishmam259/LaMP.ai` at `e8a4cec`): a FinTechathon 2026 team prototype co-built with Farhan Tahsin Khan, then an AIgnite Buildathon 2026 solo entry. They were copied in one import commit, listed file by file in `docs/PRIOR_WORK.md`. The app's design system is from our Blockchain Olympiad Bangladesh 2026 app (`docs/PRIOR_WORK_FLUTTER.md`).
> - **New during AppQuest:** the Flutter app, the whole Applink layer, phone sign-in, many shops, the jobs, hosting, and the families' ledger and SMS.
> - **AI tools:** OpenAI (`gpt-6-luna`) in the product; Claude Code and Codex while coding; the Applink AI Skill (unmodified, not redistributed).
> - **Open source and data:** licences listed in `THIRD_PARTY.md`; test data only, and no real subscriber data was used.
