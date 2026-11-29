# Third-party software, fonts and services

LaMP uses these open-source packages, fonts and outside services. Each package is used as published, without changes, and keeps its own licence. The versions are the ones the lock files and CI resolved on 29 Nov 2026; `backend/pyproject.toml` and `mobile/pubspec.yaml` give the ranges.

## Server (`backend/`, Python)

| Package | Version | Licence | Used for |
|---|---|---|---|
| FastAPI | 0.165 | MIT | The API |
| Uvicorn | 0.55 | BSD-3-Clause | The web server |
| Pydantic, pydantic-settings | 2.14, 2.16 | MIT | Request shapes and settings |
| PydanticAI (`pydantic-ai-slim`) | 2.77 | MIT | The Ask agent and its tools |
| OpenAI Python SDK | 3.60 | Apache-2.0 | Bill reading and Ask |
| SQLAlchemy | 2.1 | MIT | The database layer |
| Alembic | 1.20 | MIT | Migrations |
| psycopg | 3.3 | LGPL-3.0 | The PostgreSQL driver (used as an unmodified library) |
| httpx | 0.29 | BSD-3-Clause | Calls to Applink |
| PyJWT | 2.15 | MIT | Sign-in tokens |
| cryptography | 50.0 | Apache-2.0 or BSD-3-Clause | Sealing phone numbers and other personal data (AES-GCM) |
| python-multipart | 0.0.34 | Apache-2.0 | Photo uploads |
| Pillow | 13.0 | MIT-CMU | Photo handling |
| pypdfium2 | 5.15 | BSD-3-Clause and Apache-2.0 | Reading PDF bills |
| fpdf2 | 2.9 | LGPL-3.0 | The credit record's PDF (used as an unmodified library) |
| SciPy | 1.18 | BSD-3-Clause | The credit passport's score (a beta distribution) |
| sentry-sdk | 3.0 | MIT | Error reports (installed; wired in with A4.1) |
| tzdata | 2026.6 | Apache-2.0 | Dhaka time |

**Tests only:** pytest 9.2 (MIT), pytest-cov 7.1 (MIT), Schemathesis 4.34 (MIT), time-machine 3.6 (MIT).

## App (`mobile/`, Flutter)

| Package | Licence | Used for |
|---|---|---|
| Flutter and its SDK packages (`flutter_localizations`, `flutter_web_plugins`, `flutter_test`) | BSD-3-Clause | The app |
| `material_ui` | BSD-3-Clause | Material widgets |
| `go_router` | BSD-3-Clause | Screens and links |
| `http`, `http_parser` | BSD-3-Clause | Calls to the server |
| `fetch_client` | ISC | Streaming Ask's answers on the web |
| `intl` | BSD-3-Clause | Dates, numbers, Bangla digits |
| `provider` | MIT | App state |
| `shared_preferences` | BSD-3-Clause | Small settings |
| `flutter_secure_storage` | BSD-3-Clause | The sign-in token |
| `hive_ce` | BSD-3-Clause | The offline cache |
| `path_provider` | BSD-3-Clause | Where the cache lives |
| `image_picker`, `file_picker` | BSD-3-Clause, MIT | Photographing and picking bills |
| `image` | MIT | Shrinking photos before upload |
| `share_plus` | BSD-3-Clause | Sharing a family's join text |
| `url_launcher` | BSD-3-Clause | Opening links |
| `flutter_lints` (dev) | BSD-3-Clause | Lint rules |

## Fonts

| Font | Licence | File |
|---|---|---|
| Anek Latin, Anek Bangla (The Anek Project Authors) | SIL Open Font License 1.1 | `mobile/assets/fonts/Anek-OFL.txt` |
| IBM Plex Mono (IBM Corp.) | SIL Open Font License 1.1 | `mobile/assets/fonts/IBMPlexMono-OFL.txt` |

## Outside services

| Service | What for |
|---|---|
| Banglalink Applink (hSenid Mobile) | SMS, Subscription, CaaS and the sign-in code. The Applink AI Skill was used as a reference while building, unmodified and not redistributed |
| OpenAI (`gpt-6-luna`) | Reading bill and sales-book photos, and Ask. Tests and the demo use recorded answers (`LLM_MODE=replay`) |
| Render | Hosting the API and its PostgreSQL database |
| Sentry | Error reports, without personal data (planned, A4.1) |
| GitHub Actions | CI |
| gitleaks 8.28 (MIT) | The secret scan in CI |
