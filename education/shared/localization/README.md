# Academic Telugu pilot (offline; not ready for publication)

GyanGem's English day-wise programmes remain authoritative and unchanged.
This is a first-stage review tool, **not** a complete-day translation or a
production language switch. It does not create routes under the public site,
update dashboards, change advertising or alter the sitemap.

## Preview the two Day 1 samples

From the repository root, with Python 3:

```sh
python education/shared/localization/preview.py --out /tmp/gyangem-telugu-preview
```

On Windows use an absolute directory outside the checkout, for example
`--out C:\Users\Public\gyangem-telugu-preview`. Open the generated
`dyeo-day-01/en.html` or `telangana-day-01/en.html` in a browser, and select
**తెలుగు** or **English**. Neither requires JavaScript, sign-in or internet.
Both languages contain exactly the same selected block ranges, including
the comparison table and an original practice question for each programme.
A notice explicitly identifies the partial coverage.

Run the validation tests:

```sh
cd education/shared/localization
python -m unittest -v test_preview
```

## Translation approach

Translate meaning in the register of Telugu-medium academic and competitive
examination material. Preserve conceptual distinctions, names, uncertainty,
dates, units, question numbering, option order, correct answer and rationale.
Use established Telugu terminology and retain English terms in parentheses
where useful for examinations. Do not fabricate references, add new facts,
or make changes to the English source during translation. The source's
attributed definitions are rendered as Telugu translations, not new quotations.

Initial glossary (to refine in academic review):

| English | Telugu |
| --- | --- |
| Growth | పెరుగుదల |
| Development (educational psychology) | వికాసం |
| Maturation | పరిపక్వత చెందే ప్రక్రియ |
| Maturity | పరిపక్వత |
| Quantitative change | పరిమాణాత్మక మార్పు |
| Qualitative change | గుణాత్మక మార్పు |
| Holistic development | సమగ్ర వికాసం |
| Individual differences | వ్యక్తిగత భేదాలు |
| Educational implications | విద్యాపరమైన ప్రాముఖ్యత |
| Geographical region | భౌగోళిక ప్రాంతం |
| Deccan Plateau | దక్కన్ పీఠభూమి |
| Archaeological evidence | పురావస్తు ఆధారాలు |
| Historical interpretation | చారిత్రక వ్యాఖ్యానం |
| Linguistic evolution | భాషాపరమైన పరిణామం |
| Cultural diversity | సాంస్కృతిక వైవిధ్యం |

Each sample pins the exact Git blob hash of the English source. The validator
fails closed for stale sources, missing or unexpected selected blocks,
partial question groups, changed numeric tokens, changed explicit option or
answer letters, empty translation strings and changed table dimensions.
Structural metadata remains unchanged; English character-offset emphasis is
removed from localized blocks rather than applied to the wrong characters.
The checks cannot guarantee semantic accuracy. A human academic terminology
review is still needed. Formula segments, illustration/caption localization,
and all complete-day UI and metadata are not yet supported.

## Publication gate / subsequent work

1. Finish both pilot days, including every student-facing source block,
   titles, syllabus/schedule entries, question groups and diagrams. Review
   the translations in context, with a Telugu-medium subject reviewer.
2. Add a strict complete-day gate with explicit per-field coverage and
   source-version tracking. Never expose a Telugu page with an English
   content fallback or with unsupported math or images.
3. Integrate the language selector into the existing day-wise dashboard,
   only enabling Telugu where a complete counterpart exists. Keep the
   English URL and its metadata intact; preserve day and study-section
   context when switching.
4. Produce actual static Telugu pages at separate URLs, with lang="te",
   localized title/description, self-canonical URLs and reciprocal
   English/Telugu hreflang annotations. Include only complete published
   alternatives in the sitemap. Test existing study navigation, search,
   accessibility, SEO, ads and mobile/desktop layout.
5. Expand in batches across 45 Telangana and 70 DyEO days, and only after
   both pilot days are complete and reviewed.

The preview generator deliberately refuses a "complete" status and any
output directory inside the site checkout. Do not merge this draft as if it
were an active bilingual website.
