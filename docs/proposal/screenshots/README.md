# The proposal's screenshots (Y3.5)

Drawn by the app itself, in English, as a 360 × 800 phone at 3× (1080 × 2400). The figures are what a real server answered for the demo shop (Green Life Pharmacy, made up), recorded in `mobile/test/screenshots/recorded/`. So they match the golden numbers and the proposal.

| File | Screen | Where |
|---|---|---|
| `p4-1-today.png` | Today: "Short ৳19,000 on Mon 26 Oct", cash now, what expires and what can go back | P4, first row |
| `p4-2-scan.png` | Scan: a supplier bill read and checked, before saving | P4, first row |
| `p4-3-plan.png` | Plan: cut the slow seller from 30 to 12 boxes, ask Supplier A for 20 more days; "This plan costs ৳0", against ৳422 to borrow it all | P4, first row |
| `p4-4-customers.png` | Customers: Customer 003 on 4 weekly parts with "SMS on" | P4, second row |
| `p4-5-family-card.png` | The family's web card (`/me/GL-7KQM-4XPA`): what they owe and their plan | P4, second row |
| `p4-6-sms-phone.png` | The drawn button phone: the card, plan and balance SMS from 21213, in Bangla | P4, second row; P8's basic-phone moment |

## Drawing them again (after a screen changes)

1. Start a fresh local server with the demo's golden numbers, and record what it answers (`mobile/test/screenshots/record_test.dart` has the commands; it needs `DEMO_RESET_WITH_CAPTURES=true`).
2. From `mobile/`: `flutter test test/screenshots/screenshots_test.dart --run-skipped --update-goldens`.

Both files are tagged `screenshots`, so the normal `flutter test` skips them.
