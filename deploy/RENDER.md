# Moving `lamp-api` from the callback stub to the real API (A1.4)

`render.yaml` holds the settings. The service already exists, and its address (`lamp-api-k2xf.onrender.com`) is in both Applink apps' forms, so **change the existing service; don't create a new one from the Blueprint**, which would get a new address. Whoever does this needs the Render account (Arifin's, workspace "LaMP"). About 15 minutes.

## 1. Make the secrets (on your own computer)

Run this once for each of `JWT_SECRET`, `PHONE_PEPPER`, `PII_KEY`, `REGISTRY_KEY` and `JOBS_TICK_SECRET`, and keep each value in the team's password manager:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Never paste them into chat, an issue or a commit. `PII_KEY` seals the phone numbers: if it is lost, they can't be read again, so keep it safe.

## 2. Environment (Render → `lamp-api` → Environment)

Add every key in `render.yaml`'s `envVars`:
- **Fixed values:** copy them as written.
- **`sync: false` keys:** paste the values from step 1, or the ones below.
- **`DATABASE_URL`:** `lamp-db`'s **Internal** Database URL (Render → `lamp-db` → Connect).
- **`APPLINK_CALLBACK_SECRET`:** already there since 27 Nov. Leave it.
- **`DEMO_CODE`:** a short code for the judges, at least 6 characters. It goes in the proposal.
- **`APPLINK_ALLOWED_NUMBERS`:** the team's and testers' Banglalink numbers, plus `01999990020,01999990030,01999990031`. The mock's code is always 123456, so production on the mock refuses to start without this list (PR #64).
- **`CORS_ORIGINS`:** leave it unset until the web app has an address.
- **`OPENAI_API_KEY`, `APPLINK_CORE_PASSWORD`, `APPLINK_PLUS_PASSWORD`:** leave unset until there is a key and the apps are approved.

## 3. Build settings (Render → `lamp-api` → Settings)

| Setting | Value |
|---|---|
| Dockerfile path | `./deploy/api.Dockerfile` |
| Docker build context | `.` |
| Health check path | `/api/v1/health` |
| Auto-deploy | On |

Save, then **Manual Deploy → Deploy latest commit**. The start command runs the migrations, then the server.

## 4. Check it

- `https://lamp-api-k2xf.onrender.com/api/v1/health` gives `{"status": "ok"}`.
- `/api/v1/ready` gives 200 after about a minute: the database answers, the migrations are at head, and the job loop has run.
- The callback addresses still answer. Applink's own test, or a POST with a wrong secret, gets 404.
- The logs show no secret.
- "Open the demo shop" with `DEMO_CODE`: Today says **Short BDT 19,000 on 26 Oct**, as the proposal and the video do. If it says BDT 14,380, `DEMO_RESET_WITH_CAPTURES` isn't `true`: set it, then "Reset demo" (or wait for the nightly reseed at 03:00).

Then delete `deploy/callback-stub/` in a PR. Its README already says to.

## Not covered here

- **The web app (`lamp-app`):** `web-publish.yml` builds it in GitHub Actions and pushes the files to the `web-build` branch. In Render: **New → Static Site**, this repo, branch `web-build`, no build command, publish directory `.`. Then add two Redirect/Rewrite rules, in this order: `/api/*` → `https://lamp-api-k2xf.onrender.com/api/*` (Rewrite), and `/*` → `/index.html` (Rewrite). Set `CORS_ORIGINS` on `lamp-api` only if the browser reports a CORS error.
- **`tick.yml` and `backup.yml`** need GitHub Actions secrets (`JOBS_TICK_SECRET`, `RENDER_DB_EXTERNAL_URL`, the backup key). The job loop inside the service runs the jobs without them; the tick is a backstop.
- **UptimeRobot (A0.1e):** after the switch, point it at `/api/v1/ready`.
