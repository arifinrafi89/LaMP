# Earlier work in this repository

LaMP was built during AppQuest 2.0, from 25 Nov 2026, on top of earlier work by the same team. This file lists exactly what came from before the hackathon, so the jury can tell it apart from what is new. The README's "Earlier work and tools" section summarises it; the Flutter design system has its own list in [`PRIOR_WORK_FLUTTER.md`](PRIOR_WORK_FLUTTER.md).

## Where it came from

- **Source:** [`ishmam259/LaMP.ai`](https://github.com/ishmam259/LaMP.ai) at commit `e8a4cec`, Ishmam's repository. Nothing was pushed back to it.
- **History:** its engines, API, AI and eval began as a FinTechathon 2026 team prototype, co-built by Ishmam and Farhan Tahsin Khan, and then went to AIgnite Buildathon 2026 as a solo entry.
- **Farhan's agreement:** pending. His written OK to reuse the shared work goes here as a screenshot once he sends it (task I0.6 in [`PROGRESS.md`](PROGRESS.md)). If he says no, the engines he co-wrote are rewritten (I0.6 follow-up).

## How it was copied

In **one import commit**, `e0f2d25` (`import: LaMP.ai e8a4cec`), merged as PR #2 on 26 Nov 2026. It copied 697 files unchanged. The only things left out were `eval/spend.log` (written at run time) and `backend/Dockerfile.render`, and the LaMP.ai web frontend (Next.js) was not copied at all.

Everything after that commit is AppQuest work, and `git log` shows it. Many imported files were changed later during the hackathon (for example `routes.py`, `models.py` and the engines, for many shops, sign-in by phone and Applink); those changes are new work too.

| Folder | Files | What it is |
|---|---|---|
| `backend/app/engines/` | 24 | The money engines: accounts, cash forecast, orders, funding plan, dues, expiry, actions and approvals, the audit log bus, the lender registry, and the rest |
| `backend/app/agents/` | 17 | The AI: bill and sales-book extraction, the chat agent, its tools, permissions and prompts |
| `backend/app/schemas/` | 15 | The API's request and response shapes |
| `backend/app/api/` | 4 | The first API routes and their dependencies |
| `backend/app/db/` | 5 | The database models, session and seed loader |
| `backend/app/` | 3 | The app's entry point and config (`main.py`, `config.py`) |
| `backend/` | 3 | `pyproject.toml`, `Dockerfile`, `.dockerignore` |
| `tests/` | 32 | The engine, API and agent tests (412 at import) |
| `eval/replay/` | 469 | Recorded OpenAI answers, so tests and the demo run without calling OpenAI |
| `eval/truth/` | 27 | Hand-checked answers for the extraction eval |
| `eval/images/` | 27 | The eval's bill and sales-book photos |
| `eval/` | 16 | The extraction eval, intent eval, red team and shelf-life simulation, with their results |
| `seed/` | 12 | The demo shop, Green Life Pharmacy: its data, photos, demo captures and the financing catalogue |
| `contracts/examples/` | 32 | Example requests and answers for every route |
| `contracts/` | 3 | `openapi.json` and the API plan |
| `scripts/` | 5 | Seed builder, OpenAPI export, demo run, trace export and verify |
| `(root)` | 3 | `docker-compose.yml`, `.env.example`, `docs/GOLDEN_NUMBERS.md` |

## New during AppQuest

Everything not in the import commit: the Flutter app in `mobile/` (apart from the design system above), the whole `backend/app/applink/` module (SMS, Subscription, CaaS, the mock and the callbacks), phone sign-in in `backend/app/auth/`, the jobs in `backend/app/jobs/`, many shops with per-shop isolation and History, the customer ledger and the families' SMS, LaMP Plus, the credit record, the Alembic migrations, the CI workflows and the deploy files.

## Every imported file

Except the 469 recordings in `eval/replay/`, the 27 answer files in `eval/truth/`, the 27 photos in `eval/images/` and the 32 examples in `contracts/examples/`, which were copied as whole folders. `git show --name-only e0f2d25` prints the complete list.

<details>
<summary>142 files</summary>

- `backend/app/engines/.gitkeep`
- `backend/app/engines/__init__.py`
- `backend/app/engines/accounts.py`
- `backend/app/engines/actions.py`
- `backend/app/engines/alerts.py`
- `backend/app/engines/auth.py`
- `backend/app/engines/catalogue.py`
- `backend/app/engines/common.py`
- `backend/app/engines/dues.py`
- `backend/app/engines/expiry.py`
- `backend/app/engines/fidelity.py`
- `backend/app/engines/followups.py`
- `backend/app/engines/forecast.py`
- `backend/app/engines/funding.py`
- `backend/app/engines/lenders.py`
- `backend/app/engines/logbus.py`
- `backend/app/engines/mailer.py`
- `backend/app/engines/orders.py`
- `backend/app/engines/passport.py`
- `backend/app/engines/patients.py`
- `backend/app/engines/policy.py`
- `backend/app/engines/registry.py`
- `backend/app/engines/value.py`
- `backend/app/engines/wallet.py`
- `backend/app/agents/.gitkeep`
- `backend/app/agents/chat.py`
- `backend/app/agents/extraction.py`
- `backend/app/agents/llm.py`
- `backend/app/agents/permissions.py`
- `backend/app/agents/prompts/bangla_v1.md`
- `backend/app/agents/prompts/chat_v1.md`
- `backend/app/agents/prompts/chat_v2.md`
- `backend/app/agents/prompts/chat_v3.md`
- `backend/app/agents/prompts/chat_v4.md`
- `backend/app/agents/prompts/chat_v5.md`
- `backend/app/agents/prompts/chat_v6.md`
- `backend/app/agents/prompts/chat_v7.md`
- `backend/app/agents/prompts/chat_v8.md`
- `backend/app/agents/prompts/extraction_v1.md`
- `backend/app/agents/router.py`
- `backend/app/agents/tools.py`
- `backend/app/schemas/__init__.py`
- `backend/app/schemas/accounts.py`
- `backend/app/schemas/actions.py`
- `backend/app/schemas/captures.py`
- `backend/app/schemas/cash.py`
- `backend/app/schemas/common.py`
- `backend/app/schemas/expiry.py`
- `backend/app/schemas/funding.py`
- `backend/app/schemas/lenders.py`
- `backend/app/schemas/logs.py`
- `backend/app/schemas/orders.py`
- `backend/app/schemas/passport.py`
- `backend/app/schemas/patients.py`
- `backend/app/schemas/pharmacy.py`
- `backend/app/schemas/safety.py`
- `backend/app/api/.gitkeep`
- `backend/app/api/deps.py`
- `backend/app/api/examples.py`
- `backend/app/api/routes.py`
- `backend/app/db/.gitkeep`
- `backend/app/db/__init__.py`
- `backend/app/db/models.py`
- `backend/app/db/seed.py`
- `backend/app/db/session.py`
- `backend/app/__init__.py`
- `backend/app/config.py`
- `backend/app/main.py`
- `backend/.dockerignore`
- `backend/Dockerfile`
- `backend/pyproject.toml`
- `tests/.gitkeep`
- `tests/agents/chat_client.py`
- `tests/agents/conftest.py`
- `tests/agents/test_chat.py`
- `tests/agents/test_extraction.py`
- `tests/agents/test_llm.py`
- `tests/agents/test_security.py`
- `tests/api/api_support.py`
- `tests/api/conftest.py`
- `tests/api/test_account.py`
- `tests/api/test_auth.py`
- `tests/api/test_consent_scopes.py`
- `tests/api/test_crash_alerts.py`
- `tests/api/test_customer_cards.py`
- `tests/api/test_endpoints.py`
- `tests/api/test_explain.py`
- `tests/api/test_flows.py`
- `tests/api/test_followups.py`
- `tests/api/test_log_chain.py`
- `tests/api/test_no_pin.py`
- `tests/api/test_pdf_captures.py`
- `tests/api/test_photo_captures.py`
- `tests/api/test_policy.py`
- `tests/api/test_value.py`
- `tests/conftest.py`
- `tests/engines/conftest.py`
- `tests/engines/test_catalogue.py`
- `tests/engines/test_engine_edges.py`
- `tests/engines/test_fidelity.py`
- `tests/engines/test_golden.py`
- `tests/engines/test_registry.py`
- `tests/engines/test_shelf_life_sim.py`
- `eval/.gitkeep`
- `eval/intent_eval.py`
- `eval/intent_results.json`
- `eval/intent_results.md`
- `eval/make_eval_set.py`
- `eval/photo.py`
- `eval/real/README.txt`
- `eval/redteam.py`
- `eval/redteam_results.json`
- `eval/redteam_results.md`
- `eval/results.json`
- `eval/results.md`
- `eval/run_eval.py`
- `eval/shelf_life_sim.json`
- `eval/shelf_life_sim.md`
- `eval/shelf_life_sim.py`
- `seed/.gitkeep`
- `seed/demo_captures/invoice_supplier_f.json`
- `seed/demo_captures/invoice_supplier_h.json`
- `seed/demo_captures/sales_page.json`
- `seed/financing_catalogue.json`
- `seed/green_life.json`
- `seed/images/injection_invoice.jpg`
- `seed/images/injection_invoice.json`
- `seed/images/invoice_supplier_f.jpg`
- `seed/images/invoice_supplier_h.jpg`
- `seed/images/sales_page.jpg`
- `seed/sources/bangladesh_bank_prudential_regulations_consumer_financing_2004.pdf`
- `contracts/.gitkeep`
- `contracts/openapi.json`
- `contracts/plan_v3.md`
- `scripts/build_seed.py`
- `scripts/demo_run.py`
- `scripts/export_openapi.py`
- `scripts/export_trace.py`
- `scripts/verify_trace.py`
- `.env.example`
- `docker-compose.yml`
- `docs/GOLDEN_NUMBERS.md`

</details>
