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

**The PDF:** `python scripts/build_proposal.py` compiles the 8 pages into [`LaMP-proposal.pdf`](LaMP-proposal.pdf), one A4 page each, and lists every `[TEAM: …]` still open (they show highlighted in the PDF). It needs `pip install markdown` and Chrome or Edge. Each page must fit on one sheet; on 30 Nov, P4, P6 and P8 still run onto a second.

**Rules for every page:**
- Describe what is built and on `main`, not the idea PDF: USSD was dropped on 27 Nov, and families join by texting `LAMP <code>` to 21213.
- Shop figures are the demo shop's (Green Life Pharmacy, made up); say so once on each page that quotes them. `docs/GOLDEN_NUMBERS.md` has every one, and the tests check them.
- Market figures are the cautious ones from `LaMP-AppQuest-market.pdf`, with its source numbers: about 190,000 registered pharmacies [3], about 38 million Banglalink subscribers [8].
- `[TEAM: …]` marks what only the team can fill in: full names, the demo link and code, final eval numbers.
