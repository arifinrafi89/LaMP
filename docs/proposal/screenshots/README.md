# The proposal's screenshots (Y3.5)

Screenshots of the real app, in English, on a 360 × 800 phone screen at 3× (1080 × 2400), taken on 18 Dec 2026 by [`scripts/proposal_screenshots.py`](../../../scripts/proposal_screenshots.py). It opens the web build against a local server in test mode (the Applink mock, recorded AI answers) and reaches each screen with taps, as an owner does. The demo shop (Green Life Pharmacy, made up) is moved to the week the demo film shows, so the figures are the golden numbers and the dates are the film's: "Short ৳19,000 on Mon 21 Dec".

| File | Screen | Where |
|---|---|---|
| `p4-1-today.png` | Today: "Short ৳19,000 on Mon 21 Dec", cash now, what expires and what can go back | P4, first row |
| `p4-2-scan.png` | Scan: a supplier bill read and checked, before saving | P4, first row |
| `p4-3-plan.png` | Plan: cut the slow seller from 30 to 12 boxes, ask Supplier A for 20 more days; "This plan costs ৳0", against ৳422 to borrow it all | P4, first row |
| `p4-4-customers.png` | Customers: Customer 003 on 4 weekly parts with "SMS on" | P4, second row |
| `p4-5-family-card.png` | The family's web card (`/me/GL-7KQM-4XPA`): what they owe and their plan | P4, second row |
| `p4-6-sms-phone.png` | The drawn button phone (the demo's SMS phone): the card, plan and balance SMS from 21213, in Bangla | P4, second row; P8's basic-phone moment |

## Taking them again (after a screen changes)

Set up as for the film (`video/README.md`, step 2: `.phone-test/venv`, the web build for `http://127.0.0.1:8010/api/v1`, Playwright), then:

```bash
python scripts/proposal_screenshots.py   # docs/proposal/screenshots/p4-*.png
```

The older drawn versions (`mobile/test/screenshots/`, Flutter goldens from recorded answers) are no longer used for the proposal.
