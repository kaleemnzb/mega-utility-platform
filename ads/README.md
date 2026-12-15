# Ad placement and eligibility

AdSense remains disabled in `ads-config.js`. Publisher and unit IDs are placeholders. This folder does not implement a consent-management platform.

## Page eligibility

Eligibility is assigned explicitly on each page’s `<body>` element with `data-gg-ads-eligible="true"`. Missing or any other value means ineligible. The loader has no text-length or automatic eligibility rule. Eligibility is explicitly classified below from the current page content. An eligible page is only a future placement candidate; it does not turn advertising on.

Before changing a page’s eligibility, review its substantive content and layout, confirm placements are separated from navigation and interactive controls, and complete the required policy, consent, and publisher setup. Keep the central `enabled` setting false until a separate activation review is approved.

Current eligibility: homepage, utility directory, DyEO dashboard, and completed Day 1 page are eligible. Substantive utility pages are eligible where they provide an explanatory introduction and a complete working interface. Brief single-purpose utilities are excluded: `age-calculator.html`, `calendar-generator.html`, `case-converter.html`, `date-difference-calculator.html`, `discount-calculator.html`, `percentage-calculator.html`, `unit-converter.html`, and `word-counter.html`. Eligibility is a manually maintained page attribute, not inferred from a text-length rule.

## Placement rules

Utility pages have at most one slot, placed after the complete tool interface and its result area. No slot is placed before a utility tool’s controls. A second utility placement is not included because these pages do not currently have a separate substantial explanatory section that warrants one. Future pages may add fewer slots or none; do not add a slot solely to meet a page count.

The other slot keys identify homepage, utility directory, DyEO dashboard, and Day 1 study placements. The Day 1 source JSON and other educational source content are not changed by this infrastructure.

## Future consent signal

The loader checks `window.GyanGemConsent.adsAllowed` at initialization and listens for the `gyangem:consentchange` DOM event. A future genuine CMP integration may update that value and dispatch the event after granting permission; this PR does not provide or simulate a CMP. The loader rechecks the global `enabled` flag, publisher ID, consent value, and page eligibility before initializing. Duplicate script and per-slot initialization guards remain in place. With `enabled: false`, it makes no Google request regardless of page eligibility or consent.
