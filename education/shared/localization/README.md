# Academic Telugu pilot (offline; not ready for publication)

GyanGem's English day-wise programmes remain authoritative and unchanged.
This is an offline complete-coverage translation review tool, **not** an
approved production language switch. It does not create routes under the public site,
update dashboards, change advertising or alter the sitemap.

## Preview the two Day 1 samples

From the repository root, with Python 3:

```sh
python education/shared/localization/preview.py --out /tmp/gyangem-telugu-preview
```

On Windows use an absolute directory outside the checkout, for example
`--out C:\Users\Public\gyangem-telugu-preview`. Open the generated
`dyeo-day-01/en.html` or `telangana-day-01/en.html` in a browser, and select
**తెలుగు** or **English** in the sticky language toolbar. Both links work
without JavaScript, sign-in or internet. Local JavaScript keeps the current
study section when switching languages and shows the same bottom-right
floating Top control as the live English lesson after scrolling 500 pixels.
In Telugu the control reads పైకి; both support reduced motion and keyboard
focus. No live-site navigation files have changed.
Both languages contain exactly the same selected block ranges, including
comparison tables, practice questions, answers and revision notes. Section links
are grouped according to the original source parts.

Current offline pilot coverage (not publication-ready):

- DyEO: 836 of 839 visible source blocks translated. All substantive foundation
  and detailed theory notes, exam-focused concepts, practice, master test and
  revision content are included. The three unselected blocks are an internal
  coverage-audit heading/table and an irrelevant dummy formula. Some other
  audit headings/tables remain in the preview because they are erroneously
  included in source question-group boundaries; remove these from both
  language variants only after reviewing those boundaries.
- Telangana: 867 of 891 visible source blocks translated. All ten textbook
  topics, advanced notes, 28 question-answer revision items, 20 high-yield
  MCQs with option explanations, five self-assessment questions and revision
  content. The 24 unselected source IDs are documented individually as
  reference/image/merchant fragments, an artifact numeral or source-production
  commentary. Retain meaningful reference provenance in reviewed source
  metadata, not as loose study text. The multilingual terminology glossary
  retains original English, Telugu and Urdu/Persian terms exactly.
- Both manifests document every unselected visible block. This is a complete
  translation coverage **review milestone**, not a declaration of academic
  correctness or permission to publish. Exclusions require review and no
  existing English files are changed.

Run the validation tests:

```sh
cd education/shared/localization
python -m unittest -v test_preview
node --test test_preview_navigation.cjs
```

## Translation approach

Translate meaning in the register of Telugu-medium academic and competitive
examination material. Preserve conceptual distinctions, names, uncertainty,
dates, units, question numbering, option order, correct answer and rationale.
Use established Telugu terminology and retain English terms in parentheses
where useful for examinations. Do not fabricate references, add new facts,
or make changes to the English source during translation. The source's
attributed definitions are rendered as Telugu translations, not new quotations.

Academic glossary (exam-aligned terms; subject review still required):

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
| Cognitive development | సంజ్ఞానాత్మక వికాసం |
| Assimilation | సాంద్రీకరణం |
| Accommodation | అనుగుణ్యం / అనుగుణత్వం |
| Equilibration | సమతౌల్యత |
| Concrete operational stage | మూర్త ప్రాత్యక్షిక దశ |
| Formal operational stage | అమూర్త ప్రాత్యక్షిక దశ |
| Socio-cultural theory | సాంఘిక-సాంస్కృతిక సిద్ధాంతం |
| Zone of Proximal Development | వికాస సమీప మండలం / వికాస సామీప్య మండలం (ZPD) |
| Scaffolding | స్కాఫోల్డింగ్ – తాత్కాలిక అభ్యసన మద్దతు |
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
answer letters, matching-pair or labelled assertion truth changes, empty
translation strings, changed table dimensions and unaccounted source blocks.
Structural metadata remains unchanged; English character-offset emphasis is
removed from localized blocks rather than applied to the wrong characters.
The checks cannot guarantee semantic accuracy. A documented exclusion must refer to an existing visible, unselected source
block with a reason. The complete-coverage review gate requires exact accounting
for all source blocks in both manifests. A human subject review is still needed. Formula segments, illustration/caption localization,
and all complete-day UI and metadata are not yet supported.

## Terminology references and academic review flags

Telangana TET/department examination Telugu papers corroborate terminology
used in the pilot. They are terminology references, not evidence that the
GyanGem practice questions are verbatim PYQs:

- [TGTET January 2026 Paper I, final key (growth, development, maturation)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Paper%20I%20Telugu%2011th%20Jan%202026%20Shift%201.pdf#page=2)
- [TGTET January 2026 Paper I, final key (cognitive development)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Paper%20I%20Telugu%2008th%20Jan%202026%20Shift%201.pdf#page=8)
- [TGTET January 2026 Mathematics and Science, final key (Piaget concepts)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Mathematics%20and%20Science%20Telugu%2003rd%20Jan%202026%20Shift%201.pdf#page=8)
- [TGTET January 2026 Social, final key (scaffolding and ZPD)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Social%20Telugu%2006th%20Jan%202026%20Shift%201.pdf#page=10)
- [In-service TGTET November 2026 Social initial key (Piaget stage terminology)](https://tgtet.aptonline.in/TGTET-In-Service-II/Documents/InitialKeys/Social%20Telugu%2022nd%20November%202026%20Shift1.pdf#page=5)

Source review flags, especially DyEO Day 1:

- b276, b306 and probability tables b327, b331, b335, b339: past-paper
  frequency and probability are not substantiated in the source packet.
  Treat these as exam-oriented practice rather than verified frequencies.
- b363–367: the first statement is overbroad. Piaget did acknowledge social
  interaction/environment; the distinction is relative emphasis on social
  interaction compared with Vygotsky. Preserve the supplied key in this
  offline preview but correct the English source and its localized version
  together before publication.
- b404–412: the assertion and reason concern related ideas but the reason
  as written does not clearly establish an explanatory relationship.
  Subject review should clarify the reason or the key.
- b571 and b920: the categorical claim that growth stops after maturity
  needs qualification to distinguish typical physical growth from all forms
  of physical change.
- b758–840: several source MCQs include an answer but no explanation.
  b856–861 and b875–881 depend on options shown with previous questions.
  Supply explicit choices and reasoned explanation if needed after source review;
  do not imply these missing explanations existed in the source.
- Oversized question groups beginning b285, b415, b715 and b939 attach
  revision material and internal audits to a preceding question. Review the
  source grouping so these sections can be presented normally and
  housekeeping blocks can be excluded from student-facing pages.

## Publication gate / subsequent work

1. Review both source and localized lessons in context, with Telugu-medium
   subject review; resolve the listed source issues and provenance candidates,
   verify factual claims/answers, and confirm educational exclusions.
2. Apply the complete-day gate to reviewed production fields (day, study
   sections, UI and syllabus/schedule labels, metadata, questions and
   illustrations). Never expose a Telugu page with an English content
   fallback or unsupported math or images.
3. Integrate the language selector into the existing day-wise dashboard,
   only enabling Telugu where an approved complete counterpart exists. Keep
   English URLs and metadata intact; preserve day and study-section context.
4. Produce actual static Telugu pages at separate URLs, with lang="te",
   localized title/description, self-canonical URLs and reciprocal English/
   Telugu hreflang annotations. Include only complete published alternatives
   in the sitemap. Test study navigation, search, accessibility, SEO, ads
   and mobile/desktop layout.
5. Expand in batches across the remaining 44 Telangana and 69 DyEO days,
   only after both pilot days are complete and approved.

The preview generator deliberately refuses a "complete" publication status
and any output directory inside the site checkout. Do not merge this draft
as if it were an active bilingual website.
