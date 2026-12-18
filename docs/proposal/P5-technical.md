# P5 · Technical implementation

*Draft for I3.5. About one page, with the architecture diagram.*

## How it fits together

![The app talks only to the LaMP server; the server calls Applink and OpenAI; Applink carries SMS to the family's phone](diagrams/p5-architecture.svg)

<div class="cards"><div class="card"><h4>The app (Flutter)</h4><ul><li>Android and the web, one code base</li><li>Bangla and English; works offline</li><li>Holds no Applink credential: it talks only to our server</li></ul></div><div class="card"><h4>The server (FastAPI, PostgreSQL)</h4><ul><li>Money engines in plain code, tested to the taka</li><li>One Applink client for four APIs, with a mock</li><li>Daily jobs in Dhaka time: 8 AM SMS, reminders, nightly reconcile</li></ul></div><div class="card"><h4>The AI (OpenAI)</h4><ul><li>Reads bill photos into rows the owner checks</li><li>Ask answers from the shop's own figures</li><li>Can only read or suggest; the owner approves</li></ul></div></div>

<div class="cards"><div class="card amber"><h4>Security and privacy</h4><ul><li><b>Sign-in</b> by Applink's one-time code; short-lived tokens, per device</li><li><b>Shops kept apart:</b> every route is tested as the wrong shop</li><li><b>Phone numbers sealed</b> (AES-GCM), linked only to a card code; a hash-chained History per shop</li><li><b>Secrets only in the server's environment,</b> with a secret scan on every push</li></ul></div></div>

## Tested, not promised

```stats
1,084 | automated tests, in CI on PostgreSQL 16 and SQLite
100% | of 305 text fields and 409 numbers, on 27 bill photos
20 of 20 | red-team attacks on the API, approvals and photos held
0 | tests that call Applink or OpenAI: mocked and recorded
```

> **Declarations**
>
> - **Earlier work:** the server's engines, API, AI and eval come from our LaMP.ai (`ishmam259/LaMP.ai` at `e8a4cec`), a FinTechathon 2026 prototype co-built with Farhan Tahsin Khan, then an AIgnite Buildathon 2026 solo entry; copied in one import commit, listed in `docs/PRIOR_WORK.md`. The app's design system is from our Blockchain Olympiad Bangladesh 2026 app (`docs/PRIOR_WORK_FLUTTER.md`).
> - **New during AppQuest:** the Flutter app, the whole Applink layer, phone sign-in, many shops, the jobs, hosting, and the families' ledger and SMS.
> - **AI tools:** OpenAI (`gpt-6-luna`) in the product; Claude Code and Codex while coding; the Applink AI Skill (unmodified).
> - **Open source and data:** licences in `THIRD_PARTY.md`; test data only, no real subscriber data.
