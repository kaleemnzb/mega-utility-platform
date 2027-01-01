# GyanGem monetisation engine — phase 3

The owner approved contextual Amazon.in Associates recommendation cards
using the public tracking ID `gyangem-21`. The master switch and affiliate
provider are enabled; sponsored and AdSense providers remain disabled.
No Google ad IDs, verification tags, advertising scripts or consent bypass
were added. Unconfigured placements remain hidden.

## Reviewed affiliate campaigns

| Campaign | Product code (ASIN) | Placement |
| --- | --- | --- |
| dyeo-foundations | 8175418265 | DyEO dashboard, syllabus and days 1–15 and 21–40 |
| telangana-gk | 9378166326 | Telangana dashboard, days 1–45 and district atlas |
| typing-keyboard | B0DXPHG886 | Typing Speed Test, after interface |
| cs-exam-guide | 9364377648 | Computer Science dashboard, syllabus, days 1–14, 26–32, 41–43, 46–50 and 60 |
| cs-algorithms | 8193245288 | Computer Science days 15–20 (data structures and algorithm design) |
| cs-database | 9390727502 | Computer Science days 21–25 (DBMS) |
| cs-machine-learning | 9364443535 | Computer Science days 51–53 (ML) |
| media-headphones | B00JMEEURO | Audio Cutter and Video Cutter, after instructional guide |

Each active page has a single optional, clearly disclosed card. Programme and
day cards now appear after the title and introduction, before the day-navigation
or learning sections. Tools still show the card after the interface/guide, and
syllabus and atlas cards remain after their content. There are 133 exact
placement rules (124 day pages, 3 programme dashboards, 2 syllabuses,
1 atlas and 3 utilities). The homepage, utility directory, unreviewed utilities,
Brain Gym and individual games stay promotion-free. Hindi Sahitya and 16
Computer Science days covering Java, Python, web and newer specialist topics
remain promotion-free pending relevant references. Day rules are explicit so
future days do not automatically inherit ads.

Product identity/code references checked:

- [J. C. Aggarwal foundations title and Amazon product code](https://pricehistory.app/p/psychological-philosophical-sociological-foundations-education-zgy1qmce).
- [Arihant's 2026 Telangana guide, ISBN 9789378166327](https://arihantbooks.com/products/know-your-state-telangana-general-knowledge-highly-useful-for-tgpsc-other-competitive-exams-with-important-map-flow-charts-tables-practice-mcqs-pyqs-budget-2026-27) and [direct Amazon listing linked by Anantam IAS](https://anantamias.com/tspsc/).
- [HP India K120 keyboard](https://www.hp.com/in-en/shop/products/accessories/hp-k120-wired-keyboard-ab3c9aa-acj) and [Amazon product code](https://pricehistory.app/p/hp-k120-wired-keyboard-LUPIPCIm).
- [Arihant Computer Science Paper 2 guide (publisher, ISBN 9364377648)](https://arihantbooks.com/products/nta-ugc-net-jrf-set-paper-2-computer-science-applications) and [matching Amazon product code](https://pricehistory.app/p/arihant-nta-ugc-net-jrf-set-paper-DT1FFv2h); supplementary overlapping topics, not a Degree Lecturer-specific book.
- [Karumanchi data structures book, ISBN 8193245288 (Google Books bibliographic entry)](https://books.google.com/books?id=DeMQ0AEACAAJ) and [matching Amazon product code](https://pricehistory.app/p/data-structures-algorithms-made-easy-y8PQiq2h).
- [Database System Concepts (McGraw Hill India)](https://www.mheducation.co.in/computer-science-engineering/databases/database-systems), [library ISBN record](https://library.uis.edu.my/Home/Details/189606) and [Amazon product code](https://pricehistory.app/p/database-system-concepts-7th-edition-abraham-silberschatz-TDef9sSj).
- [Machine Learning: For Business Applications (McGraw Hill India, ISBN 9364443535)](https://www.mheducation.co.in/machine-learning-for-business-applications-9789364443531-india), which links directly to the matching Amazon product page.
- [Sony India MDR-ZX110AP headset specifications](https://www.sony.co.in/electronics/headband-headphones/mdr-zx110-zx110a-zx110ap/specifications) and [matching Amazon product code](https://pricehistory.app/p/sony-mdr-zx110ap-ear-stereo-headphones-mic-U8KOmvyp).

Amazon's [manual-tag guidance](https://affiliate-program.amazon.in/help/node/topic/GGXJF6V8XHHJNQBY) and [disclosure guidance](https://affiliate-program.amazon.in/help/node/topic/GPXFHVYZMTGPUMPE) were checked. Each URL uses HTTPS, the exact Amazon India product code and the owner's tag;
each recommendation includes the Amazon Associate disclosure. Prices, stock,
ratings, product images and claims of endorsement are intentionally omitted.
No product photographs, book covers or Amazon logos were downloaded or
copied. The [Amazon India Operating Agreement](https://affiliate-program.amazon.in/help/operating/agreement/)
restricts use and storage of Product Advertising Content; any future actual
product imagery must come through a licensed, approved mechanism with
appropriate refresh/licence controls, or separately documented permission.
No API credentials are present in public code.
The direct Amazon listings could not be opened through public research (robot
restriction), so availability and commission attribution are not guaranteed;
use Associates Central's Link Checker to verify tags and periodically review listings.
No test clicks, impressions or purchases are generated.

To pause every promotion, change the master switch `enabled` to false (or
disable the affiliate provider); no HTML rebuild is required.

## Placement inventory and eligible pages

The completed day-wise lessons (70 DyEO, 45 Telangana Studies and 60
Computer Science) already have the shared loader and study-intro
placement. The loader adds one hidden study-end placement to the end of each
eligible standalone day article, including future subjects using the shared
day renderer. This is outside all source sections, questions and tables.
The existing Day 1 mid-content placement is also preserved. No lesson or
source JSON needs to be rewritten. The engine ignores nested legacy study-end
placements and will not insert a slot into an incomplete page.

| Page | Candidate placements |
| --- | --- |
| Homepage | Existing intro and after-content |
| Utility directory | Existing intro and after-content |
| Published programme dashboards | Existing intro and after-navigation (historical dyeo-* keys are universal) |
| Published day pages | Existing intro, new lesson-end, existing exceptional mid-content slot |
| Complete syllabus | One after the syllabus table |
| Interactive district map | One after the study notes and source documentation, outside the map and quiz |
| Substantive utilities | Existing single after-interface slots; audio/video cutters after their complete instructional guide |
| Brain Gym catalogue | One after the game cards, not inside any clickable card |
| Individual games, legal pages, backup, thin map catalogue, eight brief utilities | Not eligible |

The explicit body attribute data-gg-ads-eligible="true" is required. A hidden
slot on an explicitly ineligible page cannot activate. No generic insertion
around arbitrary controls, links, headings, cards or questions is performed.
The day and dashboard generators preserve eligibility/publication gates;
the syllabus generator creates the same hidden placement as the published
syllabus. New standalone tools/catalogues must be assessed before adding
the body flag, three local ads assets and a hidden slot.

Production phase 3 config selects at most one affiliate card per page.
The general engine still caps at two placements per standalone lesson and
one per other page, preferring end-of-content positions if ever configured. These are conservative
GyanGem limits, not provider rules. No reserved white space is displayed for
disabled/missing/invalid entries. Individual games have no ads; do not activate
on the Brain Gym catalogue without an audience and child-safety review.

## Configuration and future activation

Edit ads-config.js in a reviewed pull request, never via a browser URL or
visitor query. The master enabled flag and relevant provider flag must both
be true. Unconfigured context maps stay hidden. Per
placement, the context maps to a rule with one of these modes:

- hidden (or an absent rule)
- affiliate: { mode: "affiliate", campaignId: "reviewed-id" }
- sponsored: { mode: "sponsored", campaignId: "reviewed-id" }
- adsense: { mode: "adsense", unitId: "real approved numeric ad unit ID" }

Context selection uses only location.pathname (no query string, fragment,
referrer or private browsing history). Context examples:

- home, utility-directory, brain-gym
- education/dyeo or education/telangana-history-geography (programme)
- education/dyeo/day-01 or education/telangana-history-geography/day-23
- education/dyeo/syllabus
- education/telangana-history-geography/maps/districts
- utility/audio-cutter or utility/pdf-merger

A programme-wide rule applies to its eligible descendants with that
placement key, unless an exact page rule explicitly overrides it, including
mode: "hidden". Future active programmes use the same context scheme.
Unknown placements and contexts stay hidden. No user-specific targeting.

Affiliate and sponsor activation requires a manually reviewed campaign:
approved: true, mode matching the rule, title (max 160 characters),
description (400), linkLabel (80), the partner-approved HTTPS url, and
allowedHosts (array of exact authorised hostnames). Optional disclosure
(max 400) supplements the standard affiliate/paid-promotion disclosure.
If using Amazon, add its required Associate identification and follow current
partner linking/disclosure requirements. Only include public tracking IDs in
authorised links; no passwords, OTPs, bank details or private API keys.
Use approved text, no implied endorsements, unauthorised imagery, or
unverified prices. Links are explicit, keyboard accessible, labelled, and
rel="sponsored noopener noreferrer"; no background merchant requests,
automatic redirects, cookie reads, pixels or remote promotional images.
Visitors can show or hide contextual recommendations via the Privacy Policy.
The only local-storage value read by the promotion engine is that display
preference; it is never used for targeting or Google advertising consent.

Before AdSense: complete publisher/site approval and verification, privacy
contact and policy, ads.txt if required, current policy and audience review,
and a genuine CMP implementation wherever applicable. Obtain the real
ca-pub identifier and responsive unit IDs. The current consent interface
requires window.GyanGemConsent.adsAllowed === true, and listens to the
gyangem:consentchange DOM event. This interface is **not** a CMP and is not a
claim of compliance. It cannot be bypassed by configuration.

The default allowedPlacements list limits AdSense to study-end and
atlas-after-content. Directories, navigation, games and browser utility
interfaces are not approved AdSense surfaces by this framework. Before
expanding that list, review content value, placement safety, privacy and
offline/tool promises, and children-related requirements. Do not place
third-party advertising scripts on tools that promise zero tracking without
first addressing those promises and reviewing the privacy implications.
A real activation must include a separate test of consent and disclosures.
No automatic AdSense ads or script is installed at site level.

Google code is requested only if an eligible, configured unit has real-shaped
IDs, the provider and master flags are on, and the consent signal is true.
It is loaded once per document. Slots remain hidden if loading fails or an
explicit unfilled signal is received. Consent withdrawal hides existing
Google slots and blocks additional requests by this engine for the current
document. It cannot undo an earlier request or control all behaviour of
already loaded third-party code; the eventual CMP must implement Google
consent withdrawal/reload appropriately.

## Testing and maintenance

Run node tests/monetisation.browser.cjs with Playwright/Chromium installed.
Run node tests/monetisation.browser.cjs --static-only for the configuration
and published-page audit without a browser.
The test audits every current HTML file and verifies the reviewed active affiliate placements and the inactive UI elsewhere on
representative pages at desktop/tablet/mobile widths. Mock-only fixtures
exercise approved promotion rendering, exact context overrides, missing
approvals, invalid links/IDs, cap, duplicate initialization, consent,
single-loader behaviour, failed loading and unfilled slots. No real ad
impressions or affiliate purchases are generated.

Phase 3 is enabled only for the eight affiliate campaigns documented above. Future AdSense activation needs approved publisher and unit IDs plus actual verification,
consent and policy work. This change does not request publisher approval or enable AdSense.
