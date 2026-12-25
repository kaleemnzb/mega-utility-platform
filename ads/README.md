# GyanGem monetisation engine — phase 1

All placements are hidden, all providers disabled, and the master switch is
off. There are no live campaigns, tracking IDs, ad unit IDs, Google verification
tags, ads.txt entries, advertising requests or consent prompts in this phase.
A placement is only a candidate for future, separately reviewed activation.

## Placement inventory and eligible pages

The current site has 181 HTML files. The completed day-wise lessons (70 DyEO
and 45 Telangana Studies) already have the shared loader and study-intro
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

At most two placements per standalone lesson and one per other page can be
visible at a time, preferring end-of-content positions. These are conservative
GyanGem limits, not provider rules. No reserved white space is displayed for
disabled/missing/invalid entries. Individual games have no ads; do not activate
on the Brain Gym catalogue without an audience and child-safety review.

## Configuration and future activation

Edit ads-config.js in a reviewed pull request, never via a browser URL or
visitor query. The master enabled flag and relevant provider flag must both
be true. Every placement begins with an empty context map (hidden). Per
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
The test audits every current HTML file and verifies the inactive UI on
representative pages at desktop/tablet/mobile widths. Mock-only fixtures
exercise approved promotion rendering, exact context overrides, missing
approvals, invalid links/IDs, cap, duplicate initialization, consent,
single-loader behaviour, failed loading and unfilled slots. No real ad
impressions or affiliate purchases are generated.

Phase 2 needs only approved tracking IDs, partner links and reviewed campaign
copy. Phase 3 needs approved publisher and unit IDs plus actual verification,
consent and policy work. A merge of phase 1 does not itself request approval
or turn on any provider.
