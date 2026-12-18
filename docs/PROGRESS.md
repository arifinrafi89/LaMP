# LaMP progress tracker

*How much of the build plan is done. Task ids and details are in [`LaMP-Build-Plan.md`](LaMP-Build-Plan.md), section 7 (the stages) and its Applink track. Last updated: 18 Dec 2026 (I3.2, the credit record; A3.2, LaMP Plus; I3.1, Ask behind Plus; I3.3, Approvals and loans retired; A3.3, the daily jobs and the demo reseed; steps 17 and 18; the Plus gate; Plus's renewal date; the app against a local server; handover; I4.1, the red team on Postgres; A4.3, the history scan; evening handover; the app's server host; the first start on Postgres; sign-in on the production mock; I4.2, the README declarations; A1.4, render.yaml and the Render image; I3.5, proposal drafts P1, P2, P5; A3.5, proposal draft P6; night handover; proposal drafts P3, P4, P8; the demo's golden figures on Render; Y3.5, the proposal's screenshots; 30 Nov: proposal draft P7; both Applink apps approved; the proposal PDF; testing on a phone; 4 Dec handover; the demo shop button; 18 Dec: the proposal final, with screenshots of the real app; the real API live on Render; the callback secret kept out of the logs; the team and its members at the top of the proposal; the test code shown in test mode; the proposal's sources with their links)*

**How we work (since 28 Nov)**

- **One flow, not three lanes.** The [I]/[A]/[Y] tags below say who the plan first gave a task to. They no longer decide who builds it. Whoever is working (a teammate or their coding agent) takes the **first open task in "The flow"** below.
- **One task at a time, one branch and one pull request per task.** Nobody pushes to `main` directly, not even for docs. The full loop is in [`CLAUDE.md`](../CLAUDE.md):
  1. pull `main`, then branch off it: `<name>/<task>`, for example `ayon/I2.2-core-routes`;
  2. build the task and its tests;
  3. run the whole server suite (`cd backend && pytest -q`), and `flutter analyze` and `flutter test` for `mobile/` changes, and see them pass;
  4. tick the task here, on the same branch;
  5. read your own diff, push the branch and open a PR to `main`;
  6. merge once CI is green on the PR and a teammate has approved it, then delete the branch.
- **Superpowers skills are optional.** Use one when a task needs it (planning a big task, debugging a failure with no obvious cause, reviewing a large diff). `CLAUDE.md` lists them.
- **Ticks:** tick `[x]` in the task's own PR, written as **on `main` (PR #n)**, so the tick reaches `main` with the work. For a setting or form, tick once it is done and checked. Update the summary table and the "Last updated" date in the same PR.
- **Hand over before you stop.** When a limit is near, commit what you have to the task's branch, push it, and open the PR as a draft if it isn't finished. Never merge anything red. Then rewrite "Where to pick up" (in that PR) for the next person: the branch, the PR, what's done and what's next.
- **Rules that stay:** no AI attribution in commits; never commit `.env` or keys (gitleaks checks every push); tests never call Applink or OpenAI (`APPLINK_MODE=mock`, `LLM_MODE=replay`); no customer names or medicines anywhere, amounts only.

## Where to pick up (4 Dec handover)

- **The state of `main`:** CI is green, and every PR up to #77 is merged; none is open. Flow steps 1–11, 13 and 15–18 are done, and every route in the contract is built.
  - **Both Applink apps were approved on 30 Nov.**
  - **The proposal PDF** is compiled (`scripts/build_proposal.py`, PRs #72, #73).
  - **Release builds** are signed with the upload key from `key.properties` (#74).
- **Testing on Android phones (PRs #75–#77):** `docs/ANDROID_TESTING.md` takes a tester on Linux, macOS or Windows to the app on their own phone, over wireless debugging or USB, against a test-mode server on their computer:
  - `scripts/phone-test/start-server.sh` (`.ps1` on Windows), then `run-on-phone.sh` (`.ps1`), through `adb reverse`;
  - debug builds may use `http` to 127.0.0.1, localhost and 10.0.2.2 only (#75);
  - #77 fixed the server walk-through test, which failed every evening from 18:00 to 24:00 UTC: it used the runner's date, not Dhaka's.
  - **Not done yet:** a run on a real phone. Pair one and follow the guide.
- **"Open the demo shop" is in the app (PR #79, plan D12).** The phone guide found it missing on 4 Dec.
  - On the welcome screen, after the terms consent, a button asks for the demo code and signs in through `POST /auth/demo`: no number, no SMS.
  - The demo shop then has the drawn family phone under More.
  - CI's "the app against a local server" job opens it through the app's own client and texts the drawn phone (`DEMO_CODE` is set in that job).
- **The real API is still not deployed.** Render's `lamp-api` still runs the callback stub (`/api/v1/*` is 404). Whoever has the Render login follows `deploy/RENDER.md` (about 15 minutes).
- **Fixed on 29 Nov (cross-testing, P0s):**
  - **#60:** the app's default server was someone else's (`lamp-api.onrender.com`); ours is `lamp-api-k2xf`.
  - **#62:** the first start on a fresh Postgres hung for ever.
  - **#64:** production on the mock let anyone sign in.
  - **#69:** the Render demo's figures.
- **Half done:**
  - **Step 12 (MP3):** a person runs the app against a server for 10 minutes (Flutter 3.50.1). Best done on the Render service once it's deployed: that is also MP3's "production service in mock mode".
  - **Step 14 and I4.1 need the OpenAI key:** `python eval/redteam.py --record` and `python eval/intent_eval.py --record`, then commit the results with the new `eval/replay/chat` files. Until then 16 chat cases and 20 intent questions show "not run", and P5 has a `[TEAM]` gap for them.
  - **Y4.2:** a device or emulator `integration_test`, the web build's hosting and the signed APK (its key goes in GitHub secrets).
  - **The proposal:** P3, P4 and P8 are drafted (PR #68), from the repo only: they quote the demo shop's golden numbers, the eval results and the SMS texts as the server sends them, and only the market figures P1 and P2 already cite. P7 is drafted (PR #71) from `LaMP-AppQuest-market.pdf`, with Applink's 40% share as in build plan 14; P3's "what the usual tools miss" and P8's "where LaMP stands apart" also wait on that brief's part 3. Fill every `[TEAM: …]` in P1–P8.
- **Next for whoever picks up:** the AppQuest demo video (its brief is outside the repo); deploying the API on Render; then the cross-testing pass on phones (`docs/ANDROID_TESTING.md`). Before the repo goes public for submission, get Farhan's answer (I0.6): `docs/PRIOR_WORK.md` and the README declare the import with his OK marked pending.
- **Only a person can do these:** deploying on Render, the MP3 app check, the `--record` runs, Farhan's OK, the video, submitting, and the other website dashboards (the Applink portal, UptimeRobot, GitHub settings).
- **Before the final push (Stage 5, Step 3):** run the A4.3 history scan again; the commands are on A4.3's line below.
- **Traps:**
  - **Fedora's Java has no compiler,** so Gradle fails with `[JAVA_COMPILER]`. Point Flutter at a full JDK: `flutter config --jdk-dir <jdk>`.
  - **Dates in tests are Dhaka's.** A test that takes "today" from the machine's clock breaks on a UTC runner from 18:00 to 24:00.
  - **SQLite hides lock waits.** Code that reads in one session and then runs DDL or a wipe through the engine (`db.get_bind()`) opens a second connection; on Postgres the second waits on the first for ever. Start the real image on Postgres (`DOCKER=podman deploy/smoke-image.sh <image> <url>`) when you touch start-up.
  - **The mock in production is a real login.** Its code is always `123456`; only `APPLINK_ALLOWED_NUMBERS` keeps strangers out, and it must list the demo's three numbers too (`01999990020`, `01999990030`, `01999990031`), or the demo's Plus, credit record and drawn phone fail.
  - **`lamp-api.onrender.com` and `lamp-app.onrender.com` are other people's.** Ours have Render's suffix, `-k2xf` for the API.
  - From the evening: `gitleaks dir` must run from the repo root; `gitleaks git` skips merge commits; eval runs rewrite their committed results (`git checkout -- eval/*_results.*`).

### Notes from each step (written as each one landed; a later step can supersede an earlier note)

- **The Plus gate on Cash, Plan and Approvals, PR #54:** `deps.require_plus` (`routes.PLUS`) answers 403 `plus_required` unless the owner's Plus mirror is REGISTERED or TRIAL. It's read at each call, so a cancel or a failed renewal locks the screens at once.
  - **Gated:** `/forecast`, `/orders`, `/orders/{oid}/trim`, `/funding-plan`, `/actions` (list, propose, approve, reject) and `/followups`: the routes the app's Cash, Plan and Approvals screens call.
  - **Not gated:** `/pause` (a safety switch must always work), the free screens, and LaMP.ai's older reads (`/accounts`, `/dues`, `/alerts`, `/expiry`, `/passport`), which free screens use.
  - **Every shop alike, the demo shop included:** a judge starts Plus through the mock (code 123456), as `scripts/demo_run.py` now does.
  - **Tests:** the API and tenancy fixtures put the owner on Plus (`on_plus` in `tests/api/conftest.py`), and the free-plan tests ask for the `free_plan` fixture.
- **Safe retries on the money POSTs, PR #39** (plan 2.1, not a flow step of its own): customer cards, sales and payments; supplier payments; sales days; suppliers, opening cash, stock and expenses; and capture confirm all take the app's `Idempotency-Key`. A retry with the same key and body records nothing twice and gets the first answer; another body or route with that key gets 422; a refused request isn't remembered. In a new money route, wrap the work: `idempotency.once(db, pid, idempotency_key, route, body, work)`, with `idempotency_key: str | None = idempotency.header()`.
- **Earlier, 28 Nov:** Ishmam's setup was merged (Alembic with `core` and `applink` branches, the `owner` table and shop kinds, contract v1, real Dhaka dates, the job stubs), then flow steps 1–3.
- **How owners sign in now:**
  - `POST /auth/otp/request` and `/auth/otp/verify` on the Applink mock (the code is `123456`), then a 15-minute bearer token and a rotating refresh token;
  - every `/pharmacies/{pid}/*` route takes its shop from the token (`api/deps.py`), and another shop's id answers 404;
  - LaMP.ai's PIN unlock (`/pharmacies/{pid}/session`, `owner_session`) is gone; the PIN is only asked at loan approval, until I3.3 retires loan applications.
- **I2.2 Core routes (flow step 4) is on `main`** (PRs #26, #27, #28). `/usage` and `/me` export and delete followed in flow step 17.
- **Per-shop History (flow step 5), PR #29 (`ayon/per-shop-history`):**
  - History moved under the shop, as build plan 2.2 writes it: `GET /pharmacies/{pid}/logs`, `/logs/export`, `/logs/verify`, `/logs/stream`. The global `/logs*` routes are gone.
  - Every event gets its shop in `audit_log.pharmacy_id`, and each shop has its own hash chain from GENESIS. Events with no shop (system errors) form their own chain and show in no shop's History.
  - The shop comes from `pharmacy=` in the event, or else from the session: `require_owner` calls `logbus.set_shop(db, pid)`. So do the chat router, `propose_action`, `set_plan` (the family card), the supplier-reply simulator, the lender decision and the seed.
  - `scripts/export_trace.py` now signs in through `POST /auth/demo` (set `DEMO_CODE`) and exports the demo shop's own History.
- **Open question for the team:** build plan 2.2 says payments and sales days "replace the simulated wallet" but not how a real shop's cash moves after the opening. Today `cash_on_hand` changes only with the opening, so `cash_now` stays at the opening figure. Decide before MP3 (flow step 12).
- **A1.3 Jobs (flow step 6), PR #30 (`ayon/A1.3-jobs`, stacked on #29):**
  - `app/jobs/`: the `job` table (applink migration a002); `@job(kind, max_attempts)` and `enqueue(db, kind, payload, run_at, dedupe_key)` in `registry.py`; `runner.py`; `scheduler.py` (`daily(kind, "HH:MM")` in Dhaka time); `config.py`.
  - **The runner:** jobs are claimed with `FOR UPDATE SKIP LOCKED`. Each runs in its own transaction, with retries after 1, 4 and 16 minutes, then `failed`. A job left `running` is put back after 10 minutes.
  - **Where it runs:** the loop runs inside the web service every `JOBS_POLL_SECONDS`. `POST /api/v1/internal/jobs/tick` with `X-Tick-Secret: $JOBS_TICK_SECRET` is the backstop; a missing or wrong secret answers 404.
  - `GET /api/v1/ready`: database, migrations at head, and the loop's heartbeat under 2 minutes; 503 otherwise.
  - **For handlers:** a handler is `fn(db, payload)`, so its work and the job's `done` commit together. A handler that logs for a shop calls `logbus.set_shop(db, pid)` first.
  - **Not yet:** no job kinds exist; A3.3 adds them (flow step 16), together with the demo reseed that replaces `_auto_reset` in `main.py`. `tick.yml` is a parked A1.4 item (GitHub settings).
  - **Secrets:** a server with `DEV_MODE=false` now needs `JOBS_TICK_SECRET` (32+ characters) to start. Tests set `JOBS_LOOP=false`.
- **A1.4 part 2 (flow step 7), PR #31:** `server.yml` now runs the migration check on Postgres 16 (up to every head, `alembic check`, down one on each branch, up again) and the whole server suite on Postgres (`TEST_DATABASE_URL`). The test database runs on Dhaka time with a 10-second `lock_timeout`, and the job stops after 20 minutes.
- **A2.1 Callbacks (flow step 8), PR #32:** `app/applink/callbacks.py` and `subscriptions.py`; migration `a003` (`subscription_event`).
  - **The four routes:** `POST /applink/{core|plus}/{secret}/sms/receive`, `/sms/report`, `/subscription/notify`, `/caas/notify`. They are hidden from the OpenAPI schema.
  - **Checks, in order:**
    - a wrong path secret, or no `APPLINK_CALLBACK_SECRET` set, answers 404, and so does a source IP outside `APPLINK_CALLBACK_IPS` (empty: the list is off, plan Q9);
    - a body over 16 KB answers 413, one that isn't a JSON object 400;
    - another app's `applicationId`, a notification whose `password` doesn't match the app's, or a missing field is answered `S1000` and dropped, with the reason in the log.
  - **What is kept:** the `password` is removed and never stored or logged. The rest is sealed (`crypto.seal`, purpose `applink.callback`) into a job; `callbacks.opened(payload)` reads it back. The dedupe key (plan 2.3) is an HMAC with `PHONE_PEPPER`, and a repeat is answered and queued once.
  - **The mirror:** the `applink.subscription_notify` job calls `subscriptions.apply_notification`. One `subscription_event` row per notification; an older notification arriving late is kept but not applied; an unknown subscriber gets an unlinked `subscriber` row (plan 3.4 step 5); an unknown status is kept, not applied. `plan_of` reads the mirror, so Plus turns on and off at the next token refresh.
  - **For A2.2 and A3.2:** react to a status change with `@subscriptions.on_change`: `fn(db, subscriber, old, new)`, in the same transaction. The jobs `applink.sms_receive`, `applink.sms_report` and `applink.caas_notify` only log the arrival for now; A2.2 and A3.1 replace their handlers at the bottom of `callbacks.py`. Their sealed bodies stay in the `job` table.
  - **Tests:** `tests/applink/test_applink_callbacks.py` drives the mock's own callbacks (`MockClient.drain()`) through the routes, then runs the jobs.
- **A2.2 part 2a, families join by text (flow step 9, first half), PR #33:** `app/applink/sms.py`, `family/join.py`, `services.py` (the facade, started); migration `a004` (`family_contact`, `sms_message`, `sms_inbound`).
  - **A text to 21213** (the `applink.sms_receive` job, once per `requestId`; plan 3.5):
    - `LAMP <code>` from a new phone: PENDING, a consent row (channel `sms`), and `/subscription/send` on the core app; from the phone already on the card: the balance; while another phone has the card: refused, with the "taken" reply, and the owner's History says so;
    - a wrong code is answered twice a day, then not at all;
    - `LAMP` alone: the balance per card, up to 3, once a day; `LAMP STOP`: every card of that phone STOPPED, the consent withdrawn, `action "0"`; anything else: the help text, once a day.
  - **Banglalink's answer** (`family_side`, a `subscriptions.on_change` listener): REGISTERED turns PENDING cards ON and queues `family.card_sms` (08:00 Dhaka if it's between 21:00 and 08:00); UNREGISTERED stops them. A phone that subscribed before texting gets one help SMS, and its code then links without a second subscribe. PENDING over 48 hours shows NONE, and the card is free again.
  - **Delivery reports** (`applink.sms_report`): normalised to DELIVERED / UNDELIVERABLE; three UNDELIVERABLE in a row turn the card FAILED (History: `family_sms_failed`).
  - **Privacy:** a family's address is kept only in `family_contact`, sealed (`ref_enc`, purpose `family.address`) with a keyed hash (`ref_hash`) to find it; SMS rows hold the hash, never the address or the text. Replies to families are in Bangla.
  - **Mock mode:** `callbacks.deliver_mock(db, client)` puts the mock's REGISTERED notifications and delivery reports through the callback path, so a demo shop's family flow runs end to end without Applink.
  - **Customers:** `GET /customers` now shows each card's real `sms_status` (`services.family_sms_statuses`).
  - **Known gaps:** `subscriber.subscriber_ref` (A1.2) is stored as Applink gives it. That's a masked id today, but a plain number if masking is ever turned off, so seal it before that happens (Phase 2). Tenancy item 6, "a text with B's code links only B's card", has no test of its own yet; join looks the card up by code alone. Add it with I3.4.
- **A2.2 part 2b, the owner's side (flow step 9, second half), PR #34:** the rest of the family facade in `services.py`, and three routes in `api/customers.py`.
  - `POST /customers/{code}/phone`, the counter route: 403 `join_by_text` while masking is on (today). Once `APPLINK_MASKING=false` and `FAMILY_JOIN_ROUTES=text,counter`, it checks the number (Banglalink only) and the consent's `wording_version`, seals the number (`phone_enc`, purpose `family.phone`), records a consent (channel `counter`), then subscribes, answering 202 PENDING. One phone per card (409 for a second one), and at most 5 cards per phone.
  - `DELETE /customers/{code}/phone`: STOPPED. It unsubscribes the phone only if it follows no other card.
  - `POST /customers/{code}/remind`: the next plan part, at most once a day (429 `rate_limited` after that), at 08:00 if it's night. 409 if the family isn't ON or the card has no plan. The `family.reminder` job sends it.
  - A payment at the counter queues the receipt SMS (`family.receipt`) when the family is ON.
- **A2.3, the plan SMS and the drawn phone (flow step 10), PR #35:**
  - **The plan SMS:** `patients.set_plan` calls `services.send_plan_sms`, so both the owner's `PUT /customers/{code}/plan` and the family's `POST /cards/{code}/plan` text the plan to a family that is ON (`family.plan_sms`, 08:00 if it's night). The same plan set twice is texted once.
  - **The drawn phone** (`app/applink/demo.py`, plan 5.7), for demo and team-test shops only (404 for any other shop, 401 without a token):
    - `POST /demo/sms {text}` puts the text through `join.handle_text` as the phone `sms.DEMO_NUMBER`, then runs the jobs it started (`runner.run_due(..., kinds=("applink.", "family."))`, a few passes), so the card SMS comes back in `replies`;
    - `GET /demo/sms/thread` lists both directions, from the `demo_sms` table (migration `a005`);
    - `POST /demo/reset` (204) forgets the phone in that shop: its links, consents, SMS rows, daily limits and thread, and its subscription once no other shop's card uses it. Re-seeding the shop's own figures is A3.3's nightly demo reseed.
  - **Safety:** `sms.client(kind, address)` always gives the drawn phone the mock, even in sandbox or live mode, and the phone has no quiet hours. A test makes the HTTP client raise to prove it.
  - **Traps:**
    - `runner.run_due` returns after a short batch, so jobs queued by the jobs it ran wait for the next pass. Loop if you need them now.
    - SQLite reuses a deleted row's id unless the table has `sqlite_autoincrement`. `family_contact` has it now, because job dedupe keys name a contact id.
- **I2.3 Capture changes (flow step 11), PR #36:** core migration `0006`; `api/idempotency.py`, `engines/usage.py`; `POST /captures` in `api/routes.py`.
  - **Limits:**
    - over 8 MB answers 413;
    - the free plan reads 10 photos a Dhaka month and LaMP Plus 300; past that, 403 `scan_limit_reached` with `resets_on` (the 1st of next month). Demo and team-test shops aren't counted.
  - **`Idempotency-Key`:** the same key with the same photo and kind within 48 hours gets the first answer, with no second scan or second charge; with a different body, 422. Keys belong to one shop. The money POSTs use it too, since PR #39 (below).
  - **The photo:** kept in `stored_file` (`kind=bill_photo`, at most 2 MB), rotated and shrunk to 1,600 px by `llm.preprocess_image`, which also removes its metadata (GPS, camera). The capture gets `file_id`, `image_sha256`, `idempotency_key` and `cost_usd`. Capture ids are random now (`cap-` + 12 hex), not a count across shops. `image_url` is still null: there is no signed-link route yet.
  - **Trap:** SQLite in the tests doesn't enforce foreign keys, but Postgres does. Without a `relationship()`, SQLAlchemy may insert a child row before its parent, so flush the parent first (as for `stored_file` before `capture`). The Postgres CI job catches this.
  - **AI cost:** `with llm.meter() as spent:` adds up the live calls inside the block, and `usage.record_ai` writes `ai_usage` (shop, Dhaka month, component). Replayed answers cost nothing. Chat (I3.1) can use the same meter. The per-shop USD budgets of plan 6.4 are still to enforce, with I3.1.
- **MP3, the server half (flow step 12), PR #37:** `tests/api/test_mp3_walkthrough.py` walks a brand-new owner through the API in mock mode:
  - sign in with OTP `123456`, consents, create the shop, suppliers, opening cash, stock, expenses, setup complete;
  - scan a demo bill, retry it with the same `Idempotency-Key`, confirm it; Today shows the shop's own cash;
  - add a customer, the family texts the join code, and the card shows SMS ON and gets its card SMS (at 08:00 if it's night);
  - the shop's History chain is intact.

  It runs on SQLite and Postgres in CI. `mobile/` hasn't changed since its last green CI run (`mobile.yml`, PR #27). The app needs Flutter 3.50.1: a laptop with an older SDK can't resolve its packages, so upgrade Flutter before running it.
  - **Still to do by a person (10 minutes):** run the app against a local server (`cd backend && uvicorn app.main:app`, then `flutter run --dart-define=LAMP_API_URL=http://<laptop IP>:8000`) and walk the same path on a phone. Step 12 gets its tick after that.
- **A3.1, the BDT 10 charge (flow step 13, first half), PR #38:** `app/applink/caas.py`, migration `a006` (`charge`, `charge_event`), and `api/credit_record.py`:
  - `POST /credit-record/purchases`, with an `Idempotency-Key`, answers 201 `ChargeOut`;
  - `POST /purchases/{charge_id}/otp` takes `{otp}`;
  - `GET /purchases/{charge_id}` is what the app polls.
  - **The state machine of plan 3.7:**
    - the `externalTrxId` is saved and committed before the debit, and the amount comes from `PRICE_CREDIT_RECORD`;
    - P1003 or S1000 moves to OTP_SENT, with the `requestCorrelator` sealed;
    - E1326, E1308 or E1317 mean FAILED, and no answer means UNKNOWN (never a second debit);
    - 3 wrong codes or 10 minutes mean EXPIRED;
    - only the charging notification (the `applink.caas_notify` job) decides PAID, PARTIAL or FAILED, and a later failure never undoes PAID. With no notification in 30 minutes, the team gets one alert (`charge_unsettled` in History, plus an error log).
    - A new purchase starts only after FAILED or EXPIRED; a purchase under way is answered again; once PAID, 409.
  - **The app's six states:** AWAIT_RESULT shows as VERIFYING; CREATED, GEN_SENT and PARTIAL show as UNKNOWN.
  - **Who pays:** the owner's own core-app subscriber id (`owner.subscriber_ref`, from sign-in); the demo shop pays from the mock's `caas.DEMO_PAYER`. A real shop whose owner has no id gets 409 `charge_failed`.
  - **`caas.on_paid(db, charge)`** calls the core's `credit_record.on_paid` (I3.2, below), then logs `credit_record_paid` and tells the owner.
- **I3.2, the credit record (flow step 13, second half), PR #41:** core migration `0007` (`credit_record`, `credit_share`); `engines/credit_record.py`, `engines/credit_pdf.py`; the owner routes in `api/credit_record.py`; the lender's page in `api/lender_page.py`.
  - `GET /credit-record`: the free preview from the passport engine (90 days of paid supplier bills): `bills_total`, `paid_on_time`, `months` (1–3, or 0 with no paid bills), `purchased` (`services.credit_record_paid`), and `shares`, the open link if there is one.
  - **On PAID:** `credit_record.on_paid` makes the `credit_record` row in the notification's transaction and draws the PDF into `stored_file` (`kind=credit_pdf`). The figures are frozen in `credit_record.figures`, so the PDF and the lender's page always agree. If drawing fails, PAID still stands (`credit_record_build_failed` in History), and the first `GET /pdf` draws it.
  - `GET /credit-record/pdf`, `POST /shares {lender_name, expires_in_days}` and `DELETE /shares/{id}`: 409 `not_purchased` until PAID. One open link at a time (409 `share_active`); revoking twice is fine; another shop's share is 404.
  - **The link** is `<PUBLIC_URL>/r/<token>`, a 256-bit token. Only its SHA-256 finds it; a sealed copy (purpose `credit.share`) lets the app show the link again. `PUBLIC_URL` is new in `.env.example`; Render needs `https://lamp-api-k2xf.onrender.com` there (a parked dashboard item). Left empty, the link uses the request's own address.
  - **`/r/{token}` and `/r/{token}/pdf`** (hidden from the OpenAPI schema; tenancy class `share`): no sign-in; an unknown, expired or revoked link gets the same 404 page. Each view adds 1 to `views` and writes `credit_record_viewed` to the owner's History. The page is `no-store`, `noindex`, `no-referrer`, with a strict CSP (not on the PDF, since a CSP breaks PDF viewers), and escapes everything the owner typed.
  - **Privacy:** the record holds only the shop's payments to its suppliers (bill number, supplier, due, paid, on time, confirmed). Tests check the PDF has no card codes and no customer labels.
  - **Known gap:** the PDF uses fpdf2's core fonts (Latin-1), so a shop or supplier name written in Bangla shows as "(name in Bangla)". The web page shows it as typed. A Bangla font needs text shaping (`uharfbuzz`); that's Phase 2.
- **A3.2 LaMP Plus (flow step 14, part 1), PR #42:** `app/applink/plus.py`; routes in `api/plus.py`; `services.plus_status`, `plus_view`, `start_plus`, `submit_plus_otp`, `stop_plus`.
  - `POST /plus/subscribe {consent: {price_text, wording_version}}`: the words must be `legal.PLUS_WORDING` and `PRICE_PLUS_TEXT`, or 422 `invalid`. It records an `applink_consent` (purpose `plus`, channel `app`, the price text), then sends `/otp/request` **on the Plus app** to the owner's number (the demo owner's goes to the mock's `plus.DEMO_NUMBER`), and answers 202 OTP_SENT. Already ACTIVE, PENDING or BLOCKED: nothing is sent. A second tap within 30 seconds keeps the first code. Sign-in's per-number OTP limits apply.
  - `POST /plus/otp {otp}`: `otp.check` (purpose `plus`, the owner's own challenge), then `signin.mirror(db, "plus", …)` keys the Plus `subscriber` row on the Plus app's id. Wrong and expired codes answer as at sign-in.
  - `GET /plus` and `/me`'s `plus_status` read one function, `plus.status_of`: the mirror (REGISTERED/TRIAL is ACTIVE, REG_PENDING/INITIAL is PENDING and turns NONE after 48 hours, TEMPORARY_BLOCKED is BLOCKED, UNREGISTERED is STOPPED), or OTP_SENT while a code is open. `renews_on` stays null: we have no charging date yet (the nightly `getSubscriberChargingInfo` check, A3.3).
  - `POST /plus/cancel`: `/subscription/send action "0"` on the Plus app, the mirror UNREGISTERED at once, the consent withdrawn. Starting again needs a new consent and a new code.
  - **The app's consent versions were wrong:** it sent `plus_v1` and `family_sms_v1`, and the server only accepts `plus-2026-11-28` and `family-sms-2026-11-28`. Both constants are fixed in `mobile/`, and `tests/applink/test_plus.py` reads the Dart files so they can't drift apart again.
- **I3.1 Ask behind LaMP Plus (flow step 14, part 2), PR #43:** `agents/router.py`, `engines/usage.py`.
  - `POST /chat` reads the owner's Plus mirror at each question (`sessions.plan_of`), so a cancel locks Ask at once: 403 `plus_required` on the free plan, BLOCKED and PENDING included. The shop still comes only from the session (step 3).
  - **The allowance:** every live model call a question makes goes into `ai_usage` (component `chat`) through `llm.meter()`, wrapped around the stream (`router.metered`). LaMP Plus gets USD 0.10 of Ask a Dhaka month (`usage.PLUS_ASK_USD`); past it, 403 `ai_budget_reached` with `resets_on`. Demo and team-test shops have no monthly cap. `LLM_DAILY_BUDGET_USD` stays the global daily breaker. Replayed answers cost nothing.
  - **Held answers** were already logged as `answer_blocked_untraced` with the figures and not the text, so that event stays.
  - **`eval/redteam.py` runs again:** it had signed in through the retired PIN unlock and crashed at case A1. It now signs in with a bearer token on Plus. New model-free cases: A11 (another shop's id in the chat body: 404) and A12 (Ask on the free plan: 403). B2 now guesses the approval PIN. In replay, all 20 model-free cases hold.
  - **The chat attacks need recording.** C1–C8 (from LaMP.ai) and the plan's eight new ones, C9–C16, have no recordings in `eval/replay/chat`, here or in LaMP.ai, so they show "not run". Someone with the OpenAI key runs `python eval/redteam.py --record` once (team test data only) and commits the recordings and `eval/redteam_results.*`. The committed results files are still LaMP.ai's recorded run (26 of 26); they weren't overwritten with "not run".
- **I3.3 part 1 (flow step 15), PR #44:**
  - **Approving a request for more days** returns `result.share_text_en`, `share_text_bn` and `supplier_phone`, which the app's Approvals screen already reads. The owner sends the message from their own phone; LaMP never messages a supplier. The text names the supplier, the shop, the order and the amount (never more than the order), and the new date 20 days later. It says nothing about customers. `actions.extension_texts` writes both languages.
  - **Not mounted in production:** `/dev/*`, `/lenders`, `/lenders/{lid}/*` and `/pharmacies/{pid}/consents*` are included only when `DEV_MODE=true` at startup (`routes.py`: `lenders_demo`, `consents_demo`), and `dev_only` still checks each call. `tests/api/test_approvals_i33.py` imports the app in a subprocess with `DEV_MODE=false` and finds none of them.
  - `scripts/export_openapi.py` now sets `DEV_MODE` before importing the app, so the contract still describes the demo routes. Regenerating it only reorders those paths, so `contracts/openapi.json` wasn't changed.
  - **Not built:** an owner route to record the supplier's answer in one tap (plan 1.3). The app has no button for it yet, and the demo still uses `/dev/simulate/supplier-reply`.
- **I3.3 part 2, loans retired for real shops (flow step 15), PR #45:** `actions.RETIRED_KINDS = {"loan_application"}` and `actions.retired(kind)`, which is true only without `DEV_MODE`. The demo and its golden tests keep LaMP.ai's simulated lenders.
  - **Without `DEV_MODE`:** proposing a loan answers 422 (it points to the credit record); an old loan proposal fails at approval with reason `retired`; the chat's `propose_action` tool answers `proposed: false` with the same words; and a follow-up after a supplier says no proposes nothing. Instead it tells the owner what the loan would cost and links to `/credit-record`.
  - The funding plan still lists the loan step with its cost. The app shows it as "if that doesn't work" and never proposes it (`plan_models.dart`, `retiredKinds`).
- **A3.3 part 1, the 8 AM brief and the reminders (flow step 16), PR #46:** `app/applink/daily.py`, imported by `applink/routes.py` so its jobs register.
  - `daily("brief.morning", "08:00")` queues one `brief.send` per real shop that finished setup (`brief.pharmacies_for_brief`). Each sends the owner's `brief` SMS on the core app to `owner.subscriber_ref`, in the owner's language, once a day (dedupe key `brief:<pid>:<date>`). It skips owners with no number.
  - `daily("family.reminders", "10:00")` queues a `family.reminder` for each family of a real shop that is ON and has a plan part due in two days, with a balance left. It uses the same dedupe key as the owner's Remind button (`services.reminder_key`), so a family gets at most one reminder a day. Demo and team-test shops are left out, since their dates are fixed.
  - **Trap:** the schedule is a module-level list, so any test that counts what `scheduler.tick` queues must start from an empty one. `tests/jobs/test_jobs.py`'s autouse fixture clears it and puts it back.
- **A3.3 part 2, the reconcile and the charge sweep (flow step 16), PR #47:**
  - **`scheduler.every(kind, minutes)`:** a job queued once per slot of N minutes (dedupe key `<kind>:<slot start>`), next to `daily`.
  - **`caas.sweep` every 5 minutes:** `caas.sweep(db)` runs `_expire_if_stale` on every OTP_SENT, AWAIT_RESULT and UNKNOWN charge. An untyped code expires after 10 minutes, and a charge with no charging notification for 30 minutes alerts the team once (`charge_unsettled`), even when no app is polling.
  - **`applink.reconcile` at 02:00 Dhaka:** every `subscriber` row not confirmed for 7 days goes to `getSubscriberChargingInfo`, 10 at a time, on its own app. The drawn phone's rows are left alone. A changed status goes through `subscriptions.apply_notification`, so the listeners run (a family's card stops, Plus locks) and History gets `subscription_reconciled`. An answer that isn't S1000 changes nothing. `last_confirmed_at` is set on each row that was answered.
- **A3.3 part 3, the demo reseed (flow step 16), PR #49:** `app/db/reseed.py`.
  - `reseed_shop(db, pid)` deletes only that shop's rows: every table with a `pharmacy_id`, the rows hanging off them by foreign key (a charge's events), and the registry locks of its loan applications. Then it loads the seed into the same shop through `seed.fill`, which is `load_seed` split in two.
  - The shop's owner, `auth_session`, `subscriber` and `applink_consent` stay, so the signed-in demo stays signed in. The demo shop's History restarts its own chain.
  - Only the seed's own demo shop can be reseeded, because the seed's order ids are global keys. A real shop raises `ValueError`.
  - `demo.reseed` runs at 03:00 Dhaka. `_auto_reset` in `main.py` (DEV_MODE with `DEMO_AUTO_RESET_MINUTES`) now reseeds the demo shop alone instead of `load_seed`, which emptied every table, real shops included.
  - `/dev/reset` still empties everything: it's for tests and a dev laptop, and isn't mounted in production.
  - **Trap:** `seed.fill` commits, so the reseed job commits before the runner marks the job done.
- **Flow step 17 part 1, PR #50:** `api/support.py`; core migration `0008` (`support_report`, `telemetry_daily`).
  - `GET /app/config` needs no sign-in. It reads `APP_MIN_VERSION`, `APP_LATEST_VERSION`, `PLAY_URL` (Play's `bd.lamp.shop`), `MAINTENANCE` and `APP_FLAGS` (a JSON object).
  - `GET /pharmacies/{pid}/usage`: the plan, scans this month, the scan limit (none for demo shops), and AI spent and allowed this month in BDT (`USD_TO_BDT`, 120). The free plan's allowance is USD 0.01 and Plus's is USD 0.10.
  - `POST /support/reports`: 5 an hour per IP. It names the shop and owner when the caller is signed in; a stale token still files the report, anonymously. The message is kept for the team and never logged. History gets `support_report`, and the admin is notified.
  - `POST /telemetry/events`: 120 batches an hour per IP. It keeps only daily counts by name, screen and app version (`X-App-Version`). A name that isn't one of the app's own lower-case words is dropped, so no free text is ever stored.
- **Flow step 17 part 2, `/me` export and delete, PR #51:** `engines/account.py`, `api/account.py`, `services.on_owner_deleted`; core migration `0009` (`data_export`, `deletion_request`).
  - **Export:** `POST /me/export` answers 202, and the `account.export` job builds a zip into `stored_file` (`kind=export`). It holds one CSV per shop table plus `credit-record.pdf`, but no `family_contact` or SMS rows, and no hashes, sealed values, tokens or Applink ids.
  - **The link:** `GET /me/export/{id}` gives `download_url`, a sealed token (purpose `export.link`) that names the export and expires after 10 minutes. `/me/export/{id}/file?t=` needs no bearer token. Another owner's export is 404.
  - **Delete:** `POST /me/delete {confirm: "DELETE"}` answers 202 `{erase_on}`. Every session ends at once, and the owner and shop are marked deleted. `on_owner_deleted` stops the families' SMS, cancels Plus and unsubscribes the owner's core app, best effort. The demo shop can't be deleted (409).
  - **Undo:** signing in again before `erase_on` cancels the request and brings the shop back (`signin.owner_for` calls `account.undo_delete`). Families must text LAMP again.
  - **Erase:** `account.erase` runs at 04:00 Dhaka (`account.erase`). It removes the shop's rows (`reseed.wipe_shop`), then the owner's consents, sessions, OTP challenges, mirror rows, exports and reports, then the owner and the shop. The `deletion_request` row stays as the record.
  - **Trap:** `wipe_shop` deletes every table with a `pharmacy_id`, so tables that must survive go in `reseed.KEEP`: `deletion_request` and `support_report`.
- **I3.4, tenancy tests for every route (flow step 18), PR #52:**
  - **Item 3, the child ids** (`tests/tenancy/test_tenancy_swapped_ids.py`): every built owner route that takes an id besides `pid` is called with A's token, A's shop and B's capture, action, order, card code, charge, share, consent or supplier. Each answers 404 with nothing of B's in the body; the counter route answers its usual 403 `join_by_text` while masking is on. 15 routes today, and a new one is picked up on its own.
  - **Item 6, callbacks and jobs** (`test_tenancy_jobs.py`): a text with B's code links only B's card, which closes the A2.2 gap noted above. The 8 AM SMS reaches each owner with their own shop's cash.
  - Items 1, 2 and 4 were already covered (`test_tenancy_routes.py`), on Postgres too in CI. Item 5 is Phase 2 (row-level security). The chat half of item 4 is red-team case C9, waiting for `--record`.
- **Plus's renewal date, PR #55:** applink migration `a007` adds `subscriber.last_charged_on`. The nightly reconcile keeps Banglalink's `lastChargedDate` when `lastChargedAmount` is above 0, and `GET /plus` shows `renews_on` a month later (clamped to the month's last day) while Plus is ACTIVE. Until the first reconcile after a charge, `renews_on` stays null.
- **Y4.2, the app against a local server, PR #56:** `mobile/test/server/live_server_test.dart`, tagged `server` and skipped unless `LAMP_LIVE_API` is set.
  - It walks a new owner through a real server in mock mode, using the app's own `ApiClient` (real HTTP) and model parsers: sign-in, consents, the shop's setup, Today, Stock, a customer with a plan, LaMP Plus with the mock's code, Cash, Plan, Approvals, the credit record's preview, and the devices.
  - A new CI job in `server.yml`, "the app against a local server", starts uvicorn on SQLite and runs it on every PR. To run it locally: `cd backend && alembic upgrade heads && uvicorn app.main:app --port 8765` (with `DEV_MODE=true APPLINK_MODE=mock LLM_MODE=replay` and a SQLite `DATABASE_URL`), then `LAMP_LIVE_API=http://127.0.0.1:8765/api/v1 flutter test test/server`.
  - **Not covered:** a Flutter `integration_test` on a device or emulator (screens and taps). This machine has neither, and it's still part of Y4.2, with the web build and the signed APK.
- **Traps hit on 28–29 Nov:**
  - **Tests with a fixed clock go stale.** Run job passes at a far-future time (`runner.run_due(factory, datetime(2100, 1, 1))`), never at a fixed "now" that the real clock will pass. That is what turned `main` red (PR #40).
  - `pytest tests/engines` alone fails `test_parts_due_lists_each_part_on_its_day` (no `family_contact` table): the engines' `db` fixture only gets the applink tables once some other test has imported their models. It passes in the whole suite, and the same happens on `main`.
  - An editable install (`pip install -e`) points at the first checkout's `backend/`, so in a second worktree set `PYTHONPATH=<worktree>/backend`, or pytest tests the first checkout's code.
  - The clone path "Applink Hackathon" has a space. `alembic.ini` now lists migration folders one per line; keep it that way.
  - FastAPI here wraps included routers lazily (`_IncludedRouter`). To list every route, walk them the way `tests/tenancy/test_tenancy_routes.py` does.
  - Errors go through `app/api/problems.py` (`raise ApiProblem(status, code, detail)`). Wrong codes answer 400, never 401: the app treats 401 as "refresh and retry".
  - In tests, `owner_headers(db, pid)` (in `tests/conftest.py`) signs in any shop's owner. The API `client` fixture already carries green-life's token.
  - Test helper modules need unique names (`api_support.py`, `tenancy_support.py`): there are no `__init__.py` files, so `from conftest import …` picks the wrong folder's conftest.
  - With `DEV_MODE=true`, the empty `JWT_SECRET`, `PHONE_PEPPER` and `PII_KEY` fall back to dev values. Without it, the server won't start until they are set (`.env.example`).
  - **Store times as naive UTC** (`datetime.now(timezone.utc).replace(tzinfo=None)`). Our columns are `timestamp without time zone`: Postgres turns an aware time into the database's local time, which broke every History hash on a Dhaka-time database. CI's test database runs on Dhaka time to catch this.
  - **On Postgres, end a test's read before a call that drops tables** (`/dev/reset`, `load_seed`): `api_db.rollback()`. An open read holds a lock, and the DROP waits for it; CI's `lock_timeout` turns that hang into an error after 10 s.
- **Parked, for later:** everything on a website dashboard: Render, the Applink portal, UptimeRobot, GitHub settings. Until then, everything is built and tested in mock mode on a laptop.

**For a coding agent picking up**

- **Read first:**
  - the task's lines in [`LaMP-Build-Plan.md`](LaMP-Build-Plan.md): section 2.2 for routes, 3 for Applink, 4.3 for tables;
  - `backend/app/api/contract.py`: the routes not built yet, with their shapes. Building one means deleting its line there;
  - `backend/app/applink/client/base.py` and `client/mock.py`: the rules for every Applink call, and the test scenarios keyed on a number's last two digits.
- **Run the tests:** `cd backend && pytest -q`.
- **Secrets:** never print them. The user pastes them from their clipboard.

## The flow: what to build next, in order

Each step needs the ones before it. Tick here and in the stage lists below.

1. [x] **Contract for the 27 Nov plan:** `/demo/sms` and `GET /demo/sms/thread`; `join: {text, to}` on new customers and customer rows; `family_join_routes` in `/me`; `POST /plus/otp` and `OTP_SENT`; the `join_by_text` error. Ayon's app already calls these. · on `main` (28 Nov)
2. [x] **A1.2 Sign-in:** OTP sign-in (mock), tokens, refresh rotation, devices, demo sign-in, rate limits, `current_owner`; `POST /me/consents`. The `applink` migration branch starts here. · on `main` (28 Nov): `app/auth/`, `applink/otp.py`, migration `a001`
3. [x] **I2.1 One shop per session:** a shared dependency gives every owner route its `pharmacy_id` from the token (404 for another shop's id); tenancy test harness. · on `main` (28 Nov): `api/deps.py`, `tests/tenancy/`; the PIN unlock retired (core migration `0003`)
4. [x] **I2.2 Core routes:** `/me`, create and set up a shop, suppliers, opening, stock, expenses, `/today`, payments, sales days, customers. · on `main` (PRs #26, #27, #28)
5. [x] **Per-shop History:** every audit event carries its shop (`audit_log.pharmacy_id`), one hash chain per shop, and `/logs*` (list, export, verify, stream) show only the caller's shop. Then remove the strict xfail in `tests/tenancy/test_tenancy_routes.py`. · on `main` (PR #29)
6. [x] **A1.3 Jobs:** table, runner inside the web service, scheduler (Asia/Dhaka), tick endpoint; `/ready`. · on `main` (PR #30)
7. [x] **A1.4 part 2, CI:** server tests on Postgres, and the migration check (up, down one, up). · on `main` (PR #31)
8. [x] **A2.1 Callbacks:** the four Applink callbacks (answer first, dedupe, secret, IP list, redaction) and the subscription mirror. · on `main` (PR #32)
9. [x] **A2.2 part 2, families by SMS:** the facade (`applink/services.py`), `join.py`, both join routes, delivery reports. · on `main` (PRs #33, #34)
10. [x] **A2.3 The plan SMS; `/demo/sms`**, the drawn phone's thread, `/demo/reset`. · on `main` (PR #35)
11. [x] **I2.3 Capture changes:** `stored_file`, idempotency, the free plan's 10 scans, `ai_usage`. · on `main` (PR #36)
12. [ ] **MP3 locally:** sign in (mock OTP), set up a shop, scan a demo bill, and Today shows the figures, with the app against a local server. · server half on `main` (PR #37, an API walk-through test); the app run by a person is still to do
13. [x] **A3.1 + I3.2 Credit record:** the CaaS state machine and charging notification; preview, PDF, shares, `/r/{token}`, `on_paid`. · on `main` (PRs #38, #41)
14. [ ] **A3.2 + I3.1 LaMP Plus and Ask:** consent, the OTP on the Plus app, cancel, entitlements; chat with `pid` from the session, the Plus gate, per-shop budget. · A3.2 on `main` (PR #42); I3.1's code on `main` (PR #43); the new recordings and the red team's `--record` run need a person with the OpenAI key
15. [x] **I3.3 Approvals;** `/dev`, `/lenders` and `/consents` not mounted in production. · on `main` (PRs #44, #45)
16. [x] **A3.3 Jobs that run every day:** 8 AM brief, reminders, nightly reconcile, stuck charges, demo reseed. · on `main` (PRs #46, #47, #49); Plus's `renews_on` still open
17. [x] **Account and support routes:** `/me` export and delete, `/app/config`, `/support/reports`, `/telemetry/events`, `/usage`. · on `main` (PRs #50, #51)
18. [x] **I3.4 Tenancy tests for every route.** · on `main` (PR #52)
19. [ ] **Stage 4 checks:** cross-testing pass (9.5) and P0/P1 fixes; I4.1 eval, red team and golden tests on Postgres; A4.3 secret scan of the whole history; Y4.2 integration tests against a local server. · I4.1's code on `main` (PR #57): the golden tests and the red team run on Postgres in CI; the new chat recordings need the OpenAI key. A4.3 on `main` (PR #58): no leaks in the whole history
20. [x] **Words:** I4.2 README declarations; proposal drafts (I3.5, A3.5), screenshots (Y3.5), proposal compiled (I4.3). · I4.2 on `main` (PR #61); drafts P1, P2, P5 (PR #65), P6 (PR #66), P3, P4, P8 (PR #68), and P7 (PR #71); final, with no placeholders and screenshots of the real app (PR #83)

**Done by people, not code:** I0.6 Farhan's written OK; the video (11.1); submitting (Stage 5).

**Parked (website dashboards), for later:** A0.0b Ishmam made an admin, A0.0c protecting `main`, A0.1e UptimeRobot, A1.4 `render.yaml`, `backup.yml` and `tick.yml`, A2.4, A3.4, A4.1 and A4.2 (sandbox), Y4.2's web build on Render and signed APK, and the Applink track. Both Applink apps were approved on 30 Nov, so the sandbox items (A2.4, A3.4, A4.1, A4.2 and the Applink track from 3b) can start; the judges' demo shop stays on the mock.

## Summary

| Stage | Done | Of those, on `main` | Total |
|---|---|---|---|
| Stage 0: repo, accounts, Applink forms | 18 | 10 | 21 |
| Stage 1: foundations | 12 | 12 | 16 |
| Stage 2: core flows in mock mode | 11 | 11 | 13 |
| Stage 3: money, Plus, AI, families | 13 | 13 | 16 |
| Stage 4: test, fix, record | 4 | 4 | 11 |
| Stage 5: submit | 0 | 0 | 5 |
| Applink track | 3 | 0 | 9 |
| **All** | **61** | **50** | **91** |

## Stage 0: the repo, accounts and Applink forms

- [x] **I0.1** Import commit (D14), pytest workflow, `CODEOWNERS` · **[I]** · on `main` (PR #2)
- [x] **I0.2** Defaults in 0.2 accepted · **[I]** · on `main` (merged 28 Nov)
- [x] **I0.3** Stage 0 dependencies, Alembic skeleton · **[I]** · on `main` (merged 28 Nov)
- [x] **I0.4** Contract v0 · **[I]** · on `main` (merged 28 Nov, as contract v1)
- [x] **I0.5** `main.py` mounts Arifin's packages · **[I]** · on `main` (merged 28 Nov)
- [x] **A0.0a** Ishmam and Ayon added to the repo · **[A]** · done (both have write access)
- [ ] **A0.0b** Ishmam made an admin · **[A]**
- [ ] **A0.0c** `main` protected (tell the others first) · **[A]**
- [x] **A0.1a** Render web service `lamp-api` running the callback stub · **[A]** · on `main` (PR #7)
- [x] **A0.1b** Render Postgres `lamp-db` · **[A]** · done (free, Singapore, PostgreSQL 16)
- [x] **A0.1c** Render's outbound addresses in the Applink forms · **[A]** · done (508 single IPs)
- [x] **A0.1d** `APPLINK_CALLBACK_SECRET` in Render · **[A]** · done 27 Nov: `lamp-api` is live; all five callback addresses answer S1000, a wrong secret gets 404, and the log holds no secret
- [ ] **A0.1e** UptimeRobot keep-awake on `/health` · **[A]** · next: Arifin signs in at dashboard.uptimerobot.com, then an HTTP check every 5 minutes
- [x] **A0.2a** Both Applink apps filled in and saved as drafts (LaMP `APP_019205`, LaMPPlus `APP_019207`) · **[A]** · done
- [x] **A0.2b** Both apps sent for approval · **[A]** · done: both approved on 30 Nov
- [x] **A0.2c** Both approval emails sent from the team lead's address · **[I]** · done: both approved on 30 Nov
- [x] **A0.3** Sign-in endpoint shapes to Ishmam · **[A]** · agreed: Ishmam's contract v1 (on his branch) matches plan 2.2 for every `/auth` route
- [x] **A0.4** Empty `applink/`, `auth/`, `jobs/` packages with their routers · **[A]** · on `main` (PR #10)
- [x] **Y0.1** `mobile/` created, design system copied, design lint tests green · **[Y]** · on `main`
- [x] **Y0.2** `mobile.yml` · **[Y]** · on `main`
- [x] **MP0** New repo ready: tests pass in CI, CODEOWNERS in, the empty modules mounted, `mobile/` builds · signed off by **[I]** · checked 28 Nov: `pytest`, `server` and `mobile` green on `main`; `auth`, `applink` and `jobs` mounted

## Stage 1: foundations

- [x] **I1.1** Alembic baseline 0001 + 0002 (`owner`, `pharmacy_id` on child tables, `patient_ledger`) · **[I]** · on `main` (merged 28 Nov)
- [x] **I1.2** Real Dhaka date, `on_date`, demo seed shifted by whole weeks · **[I]** · on `main` (merged 28 Nov)
- [x] **I1.3** Contract v1 for every Phase 1 screen · **[I]** · on `main` (merged 28 Nov)
- [x] **I1.4** Stubs for the core functions in 1.4 B · **[I]** · on `main` (merged 28 Nov)
- [ ] **I0.6** Farhan's written OK, screenshot in `docs/PRIOR_WORK.md` · **[I]**
- [x] **A1.1** Applink config, phone helpers, status-code table, client and mock · **[A]** · on `main` (PRs #11 and #12)
- [x] **A1.2** `auth/`: OTP sign-in, tokens, refresh, devices, rate limits · **[A]** · on `main` (28 Nov)
- [x] **A1.3** `jobs/`: table, runner inside the web service, scheduler, tick endpoint · **[A]** · on `main` (PR #30)
- [ ] **A1.4** `render.yaml`, `backup.yml`, `tick.yml`, `server.yml` · **[A]** · `server.yml` on `main`: the secret scan (PR #14), the migration check and the server suite on Postgres (PR #31), and the Render image (PR #63). `render.yaml` and `deploy/api.Dockerfile` on `main` (PR #63): the image builds from the repo root, and CI starts it as production does on an empty Postgres (`deploy/smoke-image.sh`). **Deployed on 18 Dec:** Render's `lamp-api` runs the real API (`deploy/RENDER.md`), with `render.yaml`'s settings, the five secrets generated by Render, and `DATABASE_URL` linked to `lamp-db`'s internal address. `/api/v1/ready` answers 200 (database, migrations, jobs), and the demo code opens the demo shop on "Short BDT 19,000 on 26 Oct". The free `lamp-db` expires around 26 Dec: recreate it or upgrade. `deploy/callback-stub/` can go now. `tick.yml` and `backup.yml` still wait for their GitHub secrets; the job loop inside the service runs the jobs without them
- [x] **Y1.1** App shell: go_router, theme, ARB en and bn, digits, `ApiClient` · **[Y]** · on `main`
- [x] **Y1.2** Welcome, number, code, token store (app side; server sign-in is A1.2) · **[Y]** · on `main`
- [x] **Y1.3** Today · **[Y]** · on `main` (PR #1)
- [x] **G3** Terms, privacy policy and consent wordings in English and Bangla; `/legal/current` · **[A]** · on `main` (PR #24)
- [x] **MP1** Contract v1 frozen (approved by Ayon and Arifin) · signed off by **[I]** · checked 28 Nov: every API path the app calls is in `contracts/openapi.json`, and the 27 Nov changes are in
- [ ] **MP2** Interfaces in 1.4 merged as stubs · signed off by **[A]** and **[I]**
- [ ] **I0.6 follow-up** If Farhan says no: engines rewritten (cut order 15.1) · **[I]** · only if needed

## Stage 2: the core flows, end to end in mock mode

- [x] **I2.1** One shared `pharmacy_id` dependency; tenancy harness · **[I]** · on `main` (28 Nov)
- [x] **I2.2** New routes: `/me`, setup, suppliers, opening, stock, expenses, `/today`, payments, sales days, customers · **[I]** · on `main` (PRs #26, #27, #28)
- [x] **I2.3** Capture changes (`stored_file`, idempotency, free-plan count, `ai_usage`) · **[I]** · on `main` (PR #36)
- [x] **A2.1** The four Applink callbacks and the subscription mirror · **[A]** · on `main` (PR #32)
- [x] **A2.2** Families by SMS: `family/commands.py`, `join.py`, both join routes, templates, delivery reports · **[A]** · on `main` (PRs #13, #33, #34)
- [x] **A2.3** The plan SMS; `/demo/sms` and the drawn phone's thread · **[A]** · on `main` (PR #35)
- [ ] **A2.4** Sandbox items 1–7 as soon as the apps are approved · **[A]**
- [x] **Y2.1** Setup flow · **[Y]** · on `main` (PR #3)
- [x] **Y2.2** Scan · **[Y]** · on `main` (PR #17)
- [x] **Y2.3** Stock · **[Y]** · on `main` (PR #17)
- [x] **Y2.4** Offline cache, error and empty states · **[Y]** · on `main` (PR #17)
- [x] **Y-card** The family's web card `/me/<code>`: what they owe and a plan they choose · **[Y]** · on `main` (PR #23)
- [ ] **MP3** First end-to-end on the production service in mock mode · signed off by **[I]** and **[Y]**

## Stage 3: money, Plus, AI and families

- [ ] **I3.1** Chat: session `pid`, Plus gate, budget, recordings, red-team cases · **[I]** · code on `main` (PR #43): session `pid`, the Plus gate, the monthly allowance, 8 new red-team cases; the recordings wait for the OpenAI key
- [x] **I3.2** Credit record: preview, PDF, shares, `/r/{token}`, `on_paid` · **[I]** · on `main` (PR #41)
- [x] **I3.3** Approvals; `/dev`, `/lenders`, `/consents` unmounted in production · **[I]** · on `main` (PRs #44, #45)
- [x] **I3.4** Tenancy tests for every route · **[I]** · on `main` (PR #52)
- [x] **I3.5** Proposal P1, P2, P5 drafts · **[I]** · on `main` (PR #65): `docs/proposal/P1-project.md`, `P2-summary.md` and `P5-technical.md` (with the declarations box), and `docs/proposal/README.md`, the 8 pages' index and the rules for each page. They describe what is built, not the idea PDF (no USSD; families join by text). `[TEAM: …]` marks what only the team can fill in: full names, the demo link and code, the final eval numbers
- [x] **A3.1** CaaS state machine and charging notification · **[A]** · on `main` (PR #38)
- [x] **A3.2** LaMP Plus: consent, OTP on the Plus app, cancel, entitlements · **[A]** · on `main` (PR #42)
- [x] **A3.3** Jobs: 8 AM brief, reminders, reconcile, stuck charges, demo reseed · **[A]** · on `main` (PRs #46, #47, #49)
- [ ] **A3.4** Sandbox checklist run 1 · **[A]**
- [x] **A3.5** Proposal P6 draft · **[A]** · on `main` (PR #66): `docs/proposal/P6-applink.md`, the four APIs on our two Applink apps with the calls each makes, the owner's flow and the family's flow as built, and the rules the server follows. The sandbox integration-log screenshot (A2.4) goes in once the apps are approved
- [x] **Y3.1** Customers: add with the join text, sale, payment, plan, SMS status · **[Y]** · on `main` (PR #18)
- [x] **Y3.2** Cash, Plan, Approvals · **[Y]** · on `main` (PR #19)
- [x] **Y3.3** Ask with the stream parser · **[Y]** · on `main` (PR #21)
- [x] **Y3.4** Credit record and LaMP Plus screens · **[Y]** · on `main` (PR #20)
- [x] **Y3.5** Screenshots for P3, P4, P8 · **[Y]** · on `main` (PR #70): six in `docs/proposal/screenshots/` (Today, Scan, Plan; Customers, the family's web card, the drawn SMS phone, which is also P8's basic-phone moment), drawn by the app from a real server's answers for the demo shop, so they show the golden numbers. `mobile/test/screenshots/` records the answers and draws them again; its README says how. The drafts they illustrate, P3, P4 and P8, are on `main` (PR #68)
- [ ] **MP4** Phase 1 feature freeze; proposal drafts in · signed off by **[I]**

## Stage 4: test, fix and record

- [ ] **Cross-testing pass** (9.5) and P0/P1 fixes · all · P0 found and fixed on 29 Nov (PR #60): an app built without `LAMP_API_URL` (CI's APK, any local build) talked to `lamp-api.onrender.com`, which is someone else's service, so sign-in codes and tokens would have gone to a stranger. It now defaults to ours, `lamp-api-k2xf.onrender.com`, and `mobile/test/api_config_test.dart` holds it there. Found at the same time: that Render service still runs the callback stub (`/health` answers, `/api/v1/*` is 404), so the real API isn't deployed yet (A1.4's `render.yaml`, parked). Also P0 found and fixed on 29 Nov (PR #62): the server's first start on a fresh, migrated PostgreSQL database hung for ever. `_seed_if_empty` counted shops in one session, then `load_seed`'s `drop_all` ran on a second connection and waited on that session's read lock. So the first Render deploy would never have come up. A fresh database now gets the demo shop from `seed.add_demo_shop`, which wipes nothing (migrations own the schema); `tests/migrations/test_first_start.py` holds it. Found by starting the Render image on Postgres (A1.4). Also P0 found and fixed on 29 Nov (PR #64): production on the Applink mock (Phase 1, until approval) let anyone sign in as any number with the mock's code 123456, because `APPLINK_ALLOWED_NUMBERS` applied only in sandbox. It now applies to the mock too when `APP_ENV=production`, and production on the mock refuses to start without the list. `ApplinkSettings.problems()` was checked by no one at start-up (no `applink.config.check()`); it is now, so a sandbox or live setup without credentials won't start either. Also P1 found and fixed on 29 Nov (PR #69): the judges' demo shop on Render would have shown "Short BDT 14,380 on 26 Oct", while the proposal, the video script and the golden tests say BDT 19,000. The golden numbers are the seed plus its three confirmed demo captures, which the server loads only with `DEMO_RESET_WITH_CAPTURES=true` (default false), and `render.yaml` didn't set it. It does now; `tests/deploy/test_render_demo.py` holds it, and `deploy/smoke-image.sh` checks the image's demo Today shows BDT 19,000. Found while recording the proposal's screenshots from a local server. Still different from plan 10.5: the demo shop starts on the free plan, not with Plus on; a judge starts Plus with the mock's code. **Testing on a phone (PRs #75, #76):** `docs/ANDROID_TESTING.md` takes a tester on Linux, macOS or Windows from nothing to the app on their own Android phone (wireless debugging or USB), against a server on their computer in test mode: `scripts/phone-test/start-server.sh|.ps1` and `run-on-phone.sh|.ps1` (`adb reverse`, so nothing is open to the Wi-Fi). The "Open the demo shop" gap it found is closed by PR #79 Also P0 found and fixed on 18 Dec, right after the Render switch: uvicorn's access log prints every request's path, and Applink's callback paths hold the callback secret (`/applink/{app}/{secret}/...`), so every real callback would have written the secret into Render's logs; the 500 handler also put the raw path into the audit log and the admin email. The stub had its access log off; the real API's start command didn't. `app/logsafe.py` now replaces the secret with `***` in uvicorn's access and error logs and in crash alerts; `tests/applink/test_callback_secret_logs.py` holds it, including a real uvicorn server. No real callback had arrived yet, so nothing leaked.
- [ ] **A4.1** Production to sandbox; Sentry and UptimeRobot alerts; backup checked · **[A]**
- [ ] **A4.2** Sandbox checklist run 2 · **[A]**
- [x] **A4.3** Secret scan of the whole history · **[A]** · on `main` (PR #58). Run on 29 Nov with gitleaks 8.28.0 and `deploy/gitleaks.toml`: all 85 non-merge commits on every branch and tag (`gitleaks git --config deploy/gitleaks.toml --redact --log-opts="--all" .` after `git fetch --prune`), the one merge with its own conflict resolution (53896d9, its `git diff-tree --cc -p` through `gitleaks stdin`), and `main`'s files (`gitleaks dir`, run from the repo root so the allowlists' relative paths match): no leaks. Run it again at Step 3, before the final push
- [x] **Y4.1** Settings, Help, report a problem, the SMS phone mock-up · **[Y]** · on `main` (PR #22: Settings, Help, the update gate, the drawn SMS phone)
- [ ] **Y4.2** Web build on Render, signed APK, integration tests · **[Y]** · the app's client against a local server in CI (PR #56); device tests, the web build and the APK still to do
- [ ] **I4.1** Eval, red team, golden tests on Postgres · **[I]** · code on `main` (PR #57): the golden tests run on Postgres with the server suite, and the red team runs there after it and fails CI if an attack breaks through. Replay reruns on 29 Nov: extraction eval 100%; red team 20 of 20 held, but its 16 chat cases and all 20 intent-eval questions are "not run", because I3.1 changed the chat and the old recordings no longer match. Still to do: `python eval/redteam.py --record` and `python eval/intent_eval.py --record` with the OpenAI key, then commit the results
- [x] **I4.2** README declarations · **[I]** · on `main` (PR #61): `README.md` (what LaMP is, the four Applink APIs, running it, and "Earlier work and tools" as plan 11.3 words it), `docs/PRIOR_WORK.md` (every file the import commit `e0f2d25` brought, and what's new), `THIRD_PARTY.md` (every package with its licence, the fonts and the outside services), and IBM Plex Mono's OFL file next to the font. Farhan's OK is still pending (I0.6): its screenshot goes in `docs/PRIOR_WORK.md`, and the repo should not go public with the declaration until he has answered
- [x] **I4.3** Proposal compiled · **[I]** · on `main` (PRs #72, #73, #83): `scripts/build_proposal.py` prints the 8 pages; no `[TEAM: …]` left; P4's screenshots are of the real app (`scripts/proposal_screenshots.py`), in the film's week
- [ ] **Video recorded** (11.1) · all
- [ ] **MP5** Release candidate `v0.1.0-rc1` · signed off by **[I]**

## Stage 5: submit

- [ ] **Step 1** P0 fixes; final video cut · **[I]**
- [ ] **Step 2** Proposal final, 8 pages · **[I]**, checked by **[A]** and **[Y]** · the final PDF is on `main` (PR #83), `docs/proposal/LaMP-proposal.pdf`; still to be checked
- [ ] **Step 3** Code freeze, tag `v0.1.0`, final deploy and smoke test · **[A]**, **[Y]** · first, the A4.3 history scan again
- [ ] **Step 4** Submitted, at least 6 hours before the deadline · **[I]**
- [ ] **MP6** AppQuest's 22-item checklist ticked · signed off by **[I]**

## The Applink track (beside the stages)

- [x] **1a** Both drafts finished (LaMP's description and stop text updated on 27 Nov) · **[A]** · done
- [x] **1b** Both apps sent for approval, approval emails the same hour · **[A]**, **[I]** · done
- [ ] **2** `APPLINK_CALLBACK_SECRET` in Render (done 27 Nov); UptimeRobot (open) · **[A]**
- [x] **3a** Approval arrived · Applink · both apps, 30 Nov. Next: 3b, then 4 (production to `sandbox`)
- [ ] **3b** Ayon texts `LAMP test` to 21213; the stub's log shows whether it arrived · **[A]**, **[Y]**
- [ ] **4** Production to `sandbox`; sandbox items 1–7; `FAMILY_JOIN_ROUTES` and the subscribe method set · **[A]**
- [ ] **5** Questions sent to Applink in one message (`APPLINK_QUESTIONS.md`) · **[A]**
- [ ] **6** Full sandbox checklist, runs 1 and 2 · **[A]**
- [ ] **7** Live approval requested; `docs/GO_LIVE.md` · **[A]**
