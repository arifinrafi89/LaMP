# P7 · Revenue model, six-month plan and promotion

*Draft from the market brief (`LaMP-AppQuest-market.pdf`, 25 Nov) and build plan section 14. About one page. Numbers in brackets are the brief's sources, listed at the end.*

## Who pays, and for what

| Plan | Price | Who pays | What it adds |
|---|---|---|---|
| **LaMP Free** | BDT 0 | nobody | Today, Stock, Customers, History, 10 scans a month, the 8 AM SMS |
| **LaMP Plus** (Applink Subscription) | **BDT 50 a month** | the owner, from mobile balance | Cash, Plan, Approvals, Ask, scans with no limit |
| **Credit record** (Applink CaaS) | **BDT 10** each time | the owner | A record of paying suppliers on time, shared with one lender |
| **Families** | **BDT 0** | nobody | Their card, plan and reminders by SMS, and the web card |

- **Families never pay.** Charging people who already owe money would look bad and add a step for them.
- **Why BDT 50:** shop software here sells for BDT 3,000–22,000 up front [23]. BDT 50 a month is within Applink's subscription range, and the demo shop saves **BDT 11,040** in one month with Plus (Green Life Pharmacy, made-up figures that the tests reproduce).
- **Nothing to set up:** Banglalink takes it from the owner's mobile balance. There are no cards, no wallets and no bank forms.
- **Applink's share:** Applink's form says the developer gets 40%, so LaMP keeps **BDT 20** of each Plus month and **BDT 4** of each credit record. [TEAM: confirm with Applink whether the 40% is before or after VAT (Q16).]

## What it costs to run, and what it earns

Steady state with paid hosting. Assumptions: 1 in 4 shops on Plus; 1 in 20 buys a credit record each month; USD 1 = BDT 122; a scanned photo costs USD 0.00048 (measured in our tests); SMS free to LaMP (still to confirm). Phase 1 runs on Render's free plan, so hosting costs nothing until the pilot.

| BDT a month | 10 shops | 100 shops | 1,000 shops |
|---|---|---|---|
| Hosting (server, database, test server) | 6,950 | 6,950 | 18,550 |
| AI (BDT 13.3 per Plus shop, 0.6 per free shop) | 38 | 378 | 3,775 |
| **Total cost** | **6,988** | **7,328** | **22,325** |
| Cost per shop | 699 | 73 | 22 |
| **LaMP earns** (Plus and credit records) | 52 | 520 | 5,200 |
| **Result** | −6,936 | −6,808 | −17,125 |

**What the table says, plainly:**
- **Running costs per shop are small** once there are 100 shops or more: BDT 22–73 a month. AI is not the cost: a free shop uses under BDT 1 a month of it, a Plus shop about BDT 13.
- **Plus alone will not pay for the servers** until about **7,000 shops** (if 40% take Plus) or **13,000** (if 25% do). We don't promise profit from Plus alone.
- **What closes the gap:**
  1. **A fee from lenders.** Banks and wallets already lend shops up to Tk 50,000 [16, 18], and one bank and wallet together have lent over Tk 10,000 crore in small loans [17]. A shop's credit record is the cash-flow record lenders say is missing [20]. A fee of 1% on a BDT 8,200 loan is about **BDT 82**; at 1,000 shops, about 210 loans a month cover the gap. LaMP only shows offers from licensed lenders: it never lends, holds or moves money.
  2. **More owners on Plus** once they see what it saves them.
  3. **Owners with several shops**, one Plus for each shop.
- **The biggest unknown is SMS.** If Applink charges BDT 0.25 a message part, family texts would cost about BDT 40 a shop a month, more than Plus earns. Then families get reminders only, and check their balance on the free web card. [TEAM: Applink's answer to Q1.]

## The market we start in

- **About 190,000 registered pharmacies** [3], and many more without a licence [2]. Most keep 12–15% of each sale [6, 7].
- **About 38 million Banglalink subscribers** [8], about 20% of the country's mobile users. So about **38,000 shops** whose owner has a Banglalink number, likely more, since many carry two SIMs.
- **About 15,000** of those are town shops that sell on credit and have a smartphone (our estimate, to be tested in the pilot). Our first-year goal is **1,000 shops**.
- The medicine market was about **BDT 40,885 crore** in the year to June 2026, up 10.6% (an estimate from posts quoting IQVIA [4]).
- **Who else is here:** PulseTech supplies stock and software to 12,000–15,000 shops, but sells the stock it advises on [12, 13]. TallyKhata and Hishabee keep credit books for any shop [14, 15]. None plans a pharmacy's cash or gives families a card on a button phone.

## Six months after AppQuest

| Month | What we do | Target |
|---|---|---|
| **Dec 2026** | AppQuest finale; both apps approved on Applink; paid hosting before any real shop's data | Live app, 5 test shops |
| **Jan 2027** | Pilot in one district town (for example Bogura) with the local chemists' association | 30 shops, 300 family cards |
| **Feb 2027** | Fix what the pilot shows; measure real savings and real money lost to expiry | 80% of shops still active after 30 days |
| **Mar 2027** | Start charging for Plus; a second district; first talks with a lender, using real records | 150 shops, 60 on Plus |
| **Apr 2027** | Leaflets through one company's medical representatives; short videos in Bangla | 400 shops |
| **May 2027** | Owners with several shops; the first loan referrals | 1,000 shops, 400 on Plus |

**What we measure each month:** shops active each week; family cards joined and read; money saved per shop; expiry sent back versus thrown away; Plus sign-ups and cancellations.

## How shops find LaMP

| Channel | Why it works | What we do |
|---|---|---|
| **Banglalink** | Owns the customer and the airtime; AppQuest finalists get promotion | Ask for an SMS to Banglalink numbers in the pilot district, and a place in the Applink store |
| **Chemists' association, district chapters** | Every shop is a member, and members are angry about margins [6] | A demo at a monthly meeting; Plus free for members' first three months [TEAM: confirm a free period with Applink] |
| **Medical representatives** | They visit every shop every week [25] | One friendly company's reps hand out a leaflet with a QR code to the app |
| **Facebook and YouTube, in Bangla** | Owners learn there | 30-second videos: "Will I be short next week?", answered on a phone |
| **Families' own SMS** | Every family texted by a shop sees the shop's name | One line at the end of the card SMS: "Run a shop? Get LaMP free." |

## Rules we keep while growing

- **Data:** Bangladesh's Personal Data Protection Ordinance 2025 needs consent and a stated purpose, and extra care with health data [26]; data sent abroad must be protected as well as at home [27]. Families' messages show amounts only: never a name, never a medicine.
- **Prices:** essential medicine prices are set by the government; LaMP never suggests charging more.
- **Licences:** we serve every shop, but don't market LaMP as a way around DGDA rules.
- **Lending:** LaMP is not a lender and never holds money.

*Sources (full links in the market brief): [2] Daily Times of Bangladesh, June 2025 (DGDA); [3] MDPI Pharmacy 13(1):26, 2025; [4] posts quoting IQVIA, 2026; [6] Financial Express, chemists demand 25% commission; [7] Dhaka Tribune, drug retailers' ultimatum; [8] Daily Star and Ittefaq, BTRC operator figures, 2026; [12] Daily Star, PulseTech raises USD 3M; [13] Daily Sun, PulseTech and 15,000 pharmacies; [14] TBS, TallyKhata; [15] Hishabee, 2026; [16] Financial Express, BRAC Bank nano loans for bKash merchants; [17] Financial Express, City Bank and bKash nano loans; [18] Daily Star, banks cleared for e-loans up to Tk 50,000; [20] TBS, what banks still cannot see; [23] BDStall software listings; [25] Financial Express, medical representatives; [26] Daily Star, PDPO 2025; [27] Digital Policy Alert, PDP Amendment Ordinance 2026.*
