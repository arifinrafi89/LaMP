# The proposal: 8 pages in English

AppQuest's fixed order (participant guide, Part A). One file per page; Ishmam compiles them into the PDF (I4.3). Build plan 11.2 says who owns each page and where its content comes from.

| Page | Content | Owner | Draft |
|---|---|---|---|
| P1 | Project, short description, team | Ishmam (I3.5) | [`P1-project.md`](P1-project.md) |
| P2 | Executive summary | Ishmam (I3.5) | [`P2-summary.md`](P2-summary.md) |
| P3 | Problem statement | Ayon | [`P3-problem.md`](P3-problem.md) |
| P4 | Proposed solution, with screenshots (Y3.5) | Ayon | [`P4-solution.md`](P4-solution.md), with the six screenshots in [`screenshots/`](screenshots/) |
| P5 | Technical implementation, with the declarations box | Ishmam (I3.5) | [`P5-technical.md`](P5-technical.md) |
| P6 | Applink integration: APIs and user flows | Arifin (A3.5) | [`P6-applink.md`](P6-applink.md) |
| P7 | Revenue model, 6-month plan, promotion | Arifin | [`P7-revenue.md`](P7-revenue.md), from the market brief |
| P8 | Blank Page Challenge | Ayon, all content | [`P8-blank-page.md`](P8-blank-page.md); the page's design still to do |

**The PDF:** `python scripts/build_proposal.py` compiles the 8 pages into [`LaMP-proposal.pdf`](LaMP-proposal.pdf), one A4 page each, and lists every `[TEAM: …]` still open (they show highlighted in the PDF). It needs `pip install markdown` and Chrome or Edge. Each page must fit on one sheet; since 1 Dec all 8 do, in Times New Roman at 10.5 pt. A ```` ```stats ```` block draws figure cards (one per line, `figure | what it means`), a ```` ```sources ```` block lists a page's sources with their links (a first line, then `[n] name | https://link` per source), and an SVG in `diagrams/` is drawn full width.

**Rules for every page:**
- Describe what is built and on `main`, not the idea PDF: USSD was dropped on 27 Nov, and families join by texting `LAMP <code>` to 21213.
- Shop figures are the demo shop's (Green Life Pharmacy, made up); say so once on each page that quotes them. `docs/GOLDEN_NUMBERS.md` has every one, and the tests check them.
- Market figures are the cautious ones from `LaMP-AppQuest-market.pdf`, with its source numbers: about 190,000 registered pharmacies [3], about 38 million Banglalink subscribers [8].
- `[TEAM: …]` marks what only the team can fill in: full names, the demo link and code, final eval numbers.

## Logos (`logos/`)

Used only to name the services LaMP works with, in the diagrams on P5 and P6.

- `lamp-*.png`: LaMP's own logo, copied from `mobile/assets/images/`.
- `applink.png`: Applink's wordmark, taken from its store site (applink.com.bd) on 1 Dec 2026.
- `banglalink.svg`: Banglalink's logo, from Wikimedia Commons ("Banglalink Logo 2025.svg", marked public domain), with the editor's metadata removed.
- `flutter.svg`, `fastapi.svg`, `postgresql.svg`, `openai.svg`: brand marks from Simple Icons 13.21.0 (CC0), filled with each brand's colour.

The diagrams carry their own copy of each logo (as data inside the SVG), because a browser won't load other files from an SVG shown as an image. After changing a logo here, embed it in the diagram again.
