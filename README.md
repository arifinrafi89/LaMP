# LaMP

**LaMP helps small pharmacies in Bangladesh keep track of their bills, stock, cash and what customers owe.** The owner photographs a supplier's bill or a page of the sales book, and LaMP reads it, checks it and keeps the books. It warns when cash will run short and what to do about it. Customers' families get their balance and payment reminders by SMS on any phone, through Banglalink's Applink.

Built by team **IUT_GrandHackAuto** (Track A, Islamic University of Technology) for **AppQuest 2.0**: Ishmam Tahmid (team lead; AI and the server core), Arifin Rafi (the Applink layer and its testing), Farhan Ishraq Ayon (the Flutter app and releases) and Md. Ashraful Islam.

## What it does

- **For the owner (Android app, and the web):** sign in with a Banglalink number and a code by SMS. Photograph bills; Today shows cash now and the next shortfall. Stock shows expiry. Customers holds each family's card and payment plan.
- **LaMP Plus (BDT 50 a month):** the cash forecast, a plan to cover a shortfall, approvals for each money action, and Ask, a chat about the shop's own numbers.
- **The credit record (BDT 10):** a shop's track record as a PDF, and a 7-day link for one lender.
- **For families:** free, on any phone. They text `LAMP <card code>` to 21213 to join, and get their balance and reminders by SMS, in Bangla or English. Every SMS shows amounts only, never a name or a medicine.

## How it uses Applink

| Applink API | What it does in LaMP |
|---|---|
| **OTP** | The owner's sign-in code, and the code that starts LaMP Plus |
| **SMS** | The families' join and balance replies, their reminders and plan texts, and the owner's 8 AM summary |
| **Subscription** | Families join the free LaMP app by text; owners start LaMP Plus on a second app (LaMPPlus) |
| **CaaS** | The owner buys the credit record (BDT 10) from their own Banglalink balance, confirmed with a code |

Every Applink call is made by the server, never by the app, and the credentials live only in the server's environment. Applink's callbacks (delivery reports, subscription and charging notifications, incoming SMS) arrive on secret paths and are checked before anything changes. Tests and the demo shop use an in-process mock (`APPLINK_MODE=mock`).

## What's in the repository

| Folder | What it is |
|---|---|
| `backend/` | The server: FastAPI, SQLAlchemy and Alembic on PostgreSQL. `app/applink/` is the Applink client, mock, callbacks and SMS texts; `app/auth/` is sign-in; `app/jobs/` the daily jobs; `app/engines/` the money engines; `app/agents/` bill reading and Ask |
| `mobile/` | The Flutter app, for Android and the web |
| `tests/` | The server's tests (about 1,075), on SQLite and, in CI, on PostgreSQL |
| `eval/` | The extraction eval, the intent eval and the red team, with their results |
| `contracts/` | `openapi.json`: the API the app calls |
| `seed/` | The demo shop, Green Life Pharmacy (test data only) |
| `docs/` | The build plan, the progress tracker, and the earlier-work lists |

## Running it

**On an Android phone**, from Linux, macOS or Windows: [`docs/ANDROID_TESTING.md`](docs/ANDROID_TESTING.md) (two scripts in `scripts/phone-test/` start a test server and put the app on the phone).

**The server** (Python 3.12 or later, from `backend/`):

```bash
pip install -e ".[dev]"
export DATABASE_URL=sqlite:////tmp/lamp.db DEV_MODE=true APPLINK_MODE=mock LLM_MODE=replay
alembic upgrade heads
uvicorn app.main:app --port 8000
```

`.env.example` lists every setting. With `DEV_MODE=true` the secrets fall back to development values and the demo controls are on; anywhere else each secret must be set. The mock's sign-in code is `123456`.

**The tests:**

```bash
cd backend && LLM_MODE=replay APPLINK_MODE=mock pytest -q
```

Set `TEST_DATABASE_URL` to a PostgreSQL test database to run them there, as CI does. Tests never call Applink or OpenAI.

**The app** (Flutter 3.50.1, from `mobile/`):

```bash
flutter run --dart-define=LAMP_API_URL=http://10.0.2.2:8000/api/v1
```

Without `LAMP_API_URL`, Android builds talk to the production service and the web build to `/api/v1` on its own address.

## Earlier work and tools

**Earlier work.** LaMP was built during AppQuest 2.0, from 25 Nov 2026, on top of two earlier projects by the same team:

- **The server's engines, API, AI and eval** come from [`ishmam259/LaMP.ai`](https://github.com/ishmam259/LaMP.ai) at `e8a4cec`. They began as a FinTechathon 2026 team prototype, co-built with Farhan Tahsin Khan, and then went to AIgnite Buildathon 2026 as a solo entry. They were copied in **one import commit**, `e0f2d25`, and every file it brought is listed in [`docs/PRIOR_WORK.md`](docs/PRIOR_WORK.md).
- **The app's design system, fonts and logo** come from our Blockchain Olympiad Bangladesh 2026 app, [`ishmam259/lamp-flutter`](https://github.com/ishmam259/lamp-flutter) at `cf5d520`, listed in [`docs/PRIOR_WORK_FLUTTER.md`](docs/PRIOR_WORK_FLUTTER.md).

**New during AppQuest** (every commit after the import): the Flutter app, the `applink` module, sign-in by phone, many shops with each one's data kept apart, the jobs, the hosting, the customer ledger and the families' SMS, LaMP Plus, and the credit record.

**AI tools.**

- **In the product:** OpenAI (`gpt-6-luna`) reads bill and sales-book photos and answers Ask. Tests and the demo use recorded answers.
- **While building:** coding assistants (Claude Code, Codex) and the Applink AI Skill (hSenid, used unmodified, not redistributed).

**Open source.** FastAPI, SQLAlchemy, Alembic, Pydantic and PydanticAI, httpx and the rest of the server's packages; Flutter and its packages; the Anek and IBM Plex Mono fonts (SIL Open Font License). [`THIRD_PARTY.md`](THIRD_PARTY.md) lists each one with its licence.

**Data.** Test data only. No real subscriber data was used during the hackathon.
