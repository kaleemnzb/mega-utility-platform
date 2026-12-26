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
comparison tables and an original practice question for each programme.

Current offline pilot coverage (not publication-ready):

- DyEO: 408 of 839 visible source blocks. Foundation and substantive
  detailed-theory notes, plus complete Part 4 practice set: 15 PYQ-style
  questions, 15 analytical questions, 15 fill-in-the-blanks, 10 active recall
  questions and a revision drill. Remaining exam-intelligence and master-test
  material still needs translation.
- Telangana: 867 of 891 visible source blocks. All ten textbook topics,
  advanced notes, 28 question-answer revision items, 20 high-yield MCQs
  with option explanations, five self-assessment questions and all
  educational revision content. The remaining 24 exact source IDs are
  documented in the manifest as reference/image/merchant fragments,
  a standalone artifact numeral and source-production commentary. The
  original English, Telugu and Urdu/Persian terms in the multilingual
  glossary are preserved exactly. Telugu explanations are required.
  This is not an independently reviewed or publication-approved exclusion
  decision; the source references need to be retained as appropriate
  reference provenance rather than loose study text.

DyEO source-cleanup candidates (not removed from English source): internal
coverage audit b103–104, dummy formula b151, remaining question/audit area
after b274, practice-set audit blocks that are included in the current
preview because of source group boundaries. Review these before publishing;
do not silently remove educational content.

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
| Maturity | పరిపక్వ స్థితి |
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
| Cognitive development | జ్ఞానాత్మక వికాసం |
| Socio-cultural theory | సాంఘిక-సాంస్కృతిక సిద్ధాంతం |
| Zone of Proximal Development | సమీప వికాస మండలం (ZPD) |
| Scaffolding | తాత్కాలిక అభ్యసన మద్దతు |
| Psychosocial development | మానోసాంఘిక వికాసం |
| Moral development | నైతిక వికాసం |
| Archaeology | పురావస్తు శాస్త్రం |
| Palaeolithic Age | పురాతన రాతియుగం |
| Mesolithic Age | మధ్య రాతియుగం |
| Neolithic Age | నూతన రాతియుగం |
| Megalithic culture | బృహత్ శిలా సంస్కృతి |

Each sample pins the exact Git blob hash of the English source. The validator
fails closed for stale sources, missing or unexpected selected blocks,
partial question groups, changed numeric tokens, changed explicit option or
answer letters, empty translation strings and changed table dimensions.
Structural metadata remains unchanged; English character-offset emphasis is
removed from localized blocks rather than applied to the wrong characters.
The checks cannot guarantee semantic accuracy. A documented exclusion must refer to an existing visible, unselected source block with a reason; a test enumerates every missing Telangana block. A human academic terminology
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
