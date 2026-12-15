# Ad placement and eligibility

AdSense remains disabled in `ads-config.js`. Publisher and unit IDs are placeholders. This folder does not implement a consent-management platform.

## Page eligibility

Eligibility is assigned explicitly on each page’s `<body>` element with `data-gg-ads-eligible="true"`. Missing or any other value means ineligible. The loader has no text-length or automatic eligibility rule. Every page in this branch is deliberately set to `false`; no page has been approved for ads.

Before marking a page eligible, review the page’s substantive content and layout, confirm the placements are well separated from navigation and interactive controls, and complete the required policy, consent, and publisher setup. Then change only that page’s body attribute. Keep the central `enabled` setting false until the separate activation review is approved.

## Placement rules

Utility pages have at most one slot, placed after the complete tool interface and its result area. No slot is placed before a utility tool’s controls. A second utility placement is not included because these pages do not currently have a separate substantial explanatory section that warrants one. Future pages may add fewer slots or none; do not add a slot solely to meet a page count.

The other slot keys identify homepage, utility directory, DyEO dashboard, and Day 1 study placements. The Day 1 source JSON and other educational source content are not changed by this infrastructure.
