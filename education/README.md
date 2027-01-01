# GyanGem Education

Every programme uses the same static day-wise v2.0 model. [DyEO](dyeo/) has 70 published study days and a [70-day syllabus](dyeo/syllabus/). [Telangana History, Geography and Movement](telangana-history-geography/) has 45 published days under the programme ID `telangana-studies`. [Computer Science](computer-science/) and [Hindi Sahitya](hindi-sahitya/) each have 60 published days and a day-wise syllabus. Hindi Sahitya uses four consolidated study sections, preserving its approved source mappings with empty study sections omitted.

## Adding a programme

1. Copy a planned programme directory’s config.json. Set a unique id, displayName, language, description, SEO defaults, HTTPS baseUrl and contentDirectory. Keep the existing day route pattern and reuse the seven study sections as appropriate.
2. Set navigation.dayCount when the schedule is known. Keep publishedDays empty during planning.
3. Prepare content/day-NN.json using the existing [v2.0 day structure](dyeo/content/day-01.json). Preserve source order, block IDs and references. Review the source before marking it source-complete.
4. Only after publication approval, set the programme to active and list reviewed day numbers in navigation.publishedDays. Use the shared command below with the appropriate paths.

## Rendering locally

From the repository root, render a separate copy of the existing Day 1 page with Python 3.10+.

```sh
python education/shared/python/render_day.py --config education/dyeo/config.json --data education/dyeo/content/day-01.json --out /tmp/gyangem-day-01.html
```

Always specify --out for previews. Without it, the shared command writes day-NN/index.html beside the programme config. The original DyEO script remains available.

See the [architecture](_internal/ARCHITECTURE.md) and [regression checks](shared/tests/README.md).

## Generating a study dashboard

Run from the repository root with a fresh temporary output directory.

```sh
preview=$(mktemp -d)
python education/shared/python/render_dashboard.py --config education/dyeo/config.json --out "$preview/index.html"
```

The generator reads the stable shared dashboard template at shared/templates/dashboard.html.template. It never overwrites an existing file. Use the standard education/<folder>/config.json layout. Set the programme base URL, contentDirectory relative to the site root, dayCount, publishedDays and studyTabs. Match tab IDs to the keys in each v2.0 day’s tabs object. The template uses English interface controls and displays the configured language and Unicode content.

Serve the preview over HTTP at the programme path in a temporary site tree with the configured JSON paths, full day pages and shared assets. The command writes only the dashboard. It requires an active programme with at least one approved day. Every listed file must pass the day renderer’s publication checks. Regenerate after any JSON byte change because browsers check each file against its build-time SHA-256 digest. Keep drafts outside the public site. Disabled navigation cannot restrict direct access to files published on GitHub Pages.

## Shared study-tab reading and numbering

The dashboard uses `shared/templates/study_projection.js` and `study_rendering.js` for all programmes. The approved day JSON and publication integrity hash never change: an ordered reading projection places explicitly labelled concept-linking explanations under Master Notes, revision material under Revision Points, mnemonic and recall exercises under Practice & Recall, and recognized MCQs under MCQ Practice (mock test sets remain available in Mock Test). If a day has no ordinary MCQ group in Practice, its recognized mock MCQs are also accessible there. Previous-year question provenance and intentionally excluded source blocks are unchanged. A clear new study-section heading can end an incorrectly extended question group; unclassified material retains its approved assignment unless an explicit section context applies. Numbered items in contiguous Word lists use one native list, with their original ordinal on each item. Shared Assertion–Reason answer codes are highlighted once, in a separate panel immediately before their question set (including assertion/reason tables). The reading aid uses only a complete existing source legend and preserves the letter-to-answer mapping verbatim; it does not add rules where the source is missing or repeat individual MCQ options. If a legend and its questions landed in different tabs, only that identified legend is projected into the question set’s tab. The shared asset also enhances existing full study pages.

Run the full published-content regression with Node.js (no additional packages):

```sh
node education/shared/tests/test_study_projection.cjs
```

It exercises every published day and study section, verifies exact approved visible block coverage and source order, checks text and table cell preservation, and validates source list ordinals. These automated checks do not establish the correctness of every ambiguous educational classification; the original source remains available on each full study page.

## Optional content protection

Set `"contentProtection": true` in a day-wise programme configuration to disable ordinary text selection, context menus and copying on both generated day pages and the dashboard, including dynamically rendered study sections. Editable fields, scrolling, and navigation remain usable. Regenerate the dashboard and all published day pages after changing the setting. This is a browser-level deterrent only: publicly served HTML and JSON remain accessible, and users may bypass it or take screenshots. Leave the setting absent or false to retain the original behaviour.

## Enhanced study navigation

New day-wise programmes automatically use the shared navigation controls. The dashboard reads each published title from the approved day JSON at generation time (no extra requests), displays it with the day number, and offers an expandable/collapsible day list. Unpublished days remain disabled. A floating Top button appears after scrolling on both dashboard and full day pages. Controls retain keyboard focus behaviour and respect reduced-motion preferences. Set `"enhancedNavigation": false` to opt out. DyEO explicitly opts in to enhanced navigation. An optional syllabusPath of "syllabus/" enables the link to a day-wise syllabus. Regenerate pages after changing configuration; no Word reprocessing is needed.

## Consistent site branding

The shared site-brand helper defines the approved GyanGem.com tagline and stylesheet. Generated day pages render it directly; dashboards inherit it from the DyEO reference header and validate that reference. Static utility and legal page headers use the same caption and `/assets/site-brand.css`. New static pages must include the same brand name and caption. The site-wide branding regression check verifies every public HTML header; backup HTML is not a published page.

## Shareable dashboard routes and crawlable day links

Each published day is emitted into the dashboard's initial HTML as a real link to its existing canonical day page (for example, `/education/dyeo/day-22/`). Unpublished days are disabled and have no link. Ordinary same-tab clicks enhance those links into interactive dashboard navigation; modified clicks and navigation without JavaScript can still open the standalone study page.

The interactive dashboard uses a distinct shareable state URL such as `/education/dyeo/?day=22&section=mcq-practice`. The History API updates the address without reloading the page, and refresh, bookmarked addresses, and browser backward/forward navigation restore the selected published day and configured section. Invalid parameters fall back to the first published day and/or default section. Unrelated query parameters are preserved, and legacy dashboard `index.html` addresses are normalized to the programme directory. The sidebar reveals the selected day without moving the reading page.

This design retains the clean, indexable day URLs, existing canonical metadata and sitemaps without requiring redirects or changing standalone publication. A dashboard state URL remains canonical to the dashboard; selecting another day or section does not manually refresh advertising slots or manufacture ad impressions. For reporting, integrate analytics separately if needed.

Run the dependency-free navigation integration regression after regenerating the dashboards:

```sh
node education/shared/tests/test_study_deep_links.cjs
```

## Generating a day-wise syllabus

Where a programme has approved day-wise syllabus rows, set `syllabusPath` to `syllabus/` and render the rows:

```sh
python education/shared/python/render_syllabus.py --config education/dyeo/config.json --data education/dyeo/syllabus/content.json --out education/dyeo/syllabus/index.html
```

Regenerate the dashboard to show its syllabus link. The syllabus is one ordered day list; unit names from the source are contextual information, not a second navigation model.

## Optional interactive atlas

For a day-wise programme with published geographical resources, optionally set
`"mapsPath": "maps/"` in its programme config. Provide `maps/index.html` and
`maps/catalog.json` with a `maps` array. Each published entry has `path` (a
single relative directory such as `districts/`), `published: true`, title and
description; the entry must have a real `index.html`. The dashboard only
advertises the atlas when these conditions hold. Future subjects without
published maps retain their existing navigation. Never add empty map tabs or
change source lesson JSON just to integrate map pages.

The shared, dependency-free `education/shared/atlas/atlas.js` and
`atlas.css` implement local GeoJSON rendering, year/layer switches,
search, zoom/pan, original-boundary overlays, relationship highlighting,
identification practice and shareable year/district URLs. Each map's
configuration specifies its eras, dataset sources, expected counts, optional
polygon replacements, palette and aliases; data is downloaded only when
visiting the map, not while studying the day notes. The district page's static
history and source links are readable without JavaScript. Use distinct,
canonical URLs and add only real published map pages to the sitemap.

Telangana's first map has ten-district and 33-district source layers, plus two
true merged polygon replacements for the reconstructed 31-district view.
See `maps/districts/data/SOURCES.txt` under Telangana for licenses, provenance,
limitations and notifications. Do not describe the reconstruction as an
independently verified survey of October 2016. Before adding more layers,
verify the source permissions, dates, names and geography; retain license
notices and avoid external runtime downloads.

Regression commands:
```sh
python -m unittest discover -s education/shared/tests -p 'test_atlas.py'
node education/shared/tests/test_atlas_interaction.cjs
```
For polygon validity and union/coverage checks, also run `test_atlas.py` with
Python GDAL/GEOS bindings installed. The GIS test is skipped when unavailable.
