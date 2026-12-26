# Academic Telugu pilot — Day 1 website trial

The two Day 1 language pairs have been prepared for a controlled public-site
review. English URLs, dashboard navigation, other days/programmes, existing
advertising and the sitemap are retained. Only Day 1 is enabled via the two
programme configs. Telugu test routes are `day-01/te/`, explicitly labelled as
under review, noindex/follow, and have no ad scripts. Indexable Telugu pages
and reciprocal head-level hreflang will be enabled only after academic
and live mobile/desktop approval. English remains indexable.

## Generate and test

From the repository root:

```sh
python education/shared/localization/render_live_pilot.py
python education/shared/localization/preview.py --out /tmp/gyangem-telugu-preview
python -m unittest discover -s education/shared/localization -p 'test_*.py'
node --test education/shared/localization/test_preview_navigation.cjs education/shared/localization/test_live_navigation.cjs
python -m unittest discover -s education/shared/tests -p 'test_seo.py'
```

Rebuild the two English Day 1 pages and dashboards using the normal
`education/shared/python/render_day.py` and `render_dashboard.py`
commands (use a fresh dashboard output path and replace the approved
generated file). The English reading dashboard's selector appears only
when Day 1 is selected. The full study pages contain the sticky bilingual
selector, equivalent part anchors, and the existing production floating
Top control (500-pixel threshold). The dashboard switch opens the matching
full-day language page at the first source part for the selected study tab.
The static language links still work without JavaScript.

## Coverage and source review

- DyEO: 822/822 visible source blocks translated after hiding 17 documented
  audit/dummy-formula blocks. Telangana: 867/867 after hiding 24 documented
  reference/image/merchant fragments and process commentary. All 41 hidden
  records remain in their original source JSON; see each manifest's
  `reviewedHiddenSourceBlocks` inventory. Original source history is retained.
- All substantive sections, questions, tables and revision content remain.
  English Day 1 and Telugu use the updated same-day source. Dashboard fetch
  integrity hashes are regenerated. Other days retain their exact HTML.
- Targeted known source problems were corrected in both languages. This
  remains a review pilot, not a certification of every academic claim.
- The two test pages are deliberately absent from the sitemap and have a
  separate self-canonical locale URL. No reciprocal head-level hreflang
  points to a non-indexable test page.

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
The checks cannot guarantee semantic accuracy. A documented review exclusion must refer to an existing source block with a reason; live generation requires zero untranslated visible blocks. The complete-coverage review gate requires exact accounting
for all source blocks in both manifests. A human subject review is still needed. Translation adapters for math, illustrations and future numbered subsections are not enabled for this pilot.

## Terminology references and academic review flags

Telangana TET/department examination Telugu papers corroborate terminology
used in the pilot. They are terminology references, not evidence that the
GyanGem practice questions are verbatim PYQs:

- [TGTET January 2026 Paper I, final key (growth, development, maturation)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Paper%20I%20Telugu%2011th%20Jan%202026%20Shift%201.pdf#page=2)
- [TGTET January 2026 Paper I, final key (cognitive development)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Paper%20I%20Telugu%2008th%20Jan%202026%20Shift%201.pdf#page=8)
- [TGTET January 2026 Mathematics and Science, final key (Piaget concepts)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Mathematics%20and%20Science%20Telugu%2003rd%20Jan%202026%20Shift%201.pdf#page=8)
- [TGTET January 2026 Social, final key (scaffolding and ZPD)](https://tgtet.aptonline.in/tgtet/viewFinalKey/Social%20Telugu%2006th%20Jan%202026%20Shift%201.pdf#page=10)
- [In-service TGTET November 2026 Social initial key (Piaget stage terminology)](https://tgtet.aptonline.in/TGTET-In-Service-II/Documents/InitialKeys/Social%20Telugu%2022nd%20November%202026%20Shift1.pdf#page=5)

## Targeted source fixes for the live review

- DyEO b109/b276/b288/b306/b309/b311/b319/b326/330/334/338 and related
  tables: replaced unverified past-exam-frequency and probability claims
  with practice/revision priority wording; no verified PYQs are promised.
- b356, b363–367, b408, b571 and b920: clarified typical physical height
  growth, relative emphasis on social interaction, and language-mediated
  cognition so the existing answer keys are defensible.
- b285, b404, b415, b715 and b939: shortened oversized question-group
  boundaries. Preserved independent revision headings and material.
- b763/770/777/784/791/798/805/812/819/826/833/840: added concise
  rationales to the previously answer-only MCQs. b860/880: included
  explicit choices; b869/870 and b879: clarified the assertion-reason
  convention and explanatory relation. The source answer letters are preserved.
- Telangana b996/1003/1010/1017/1024: linked the existing reviewed
  explanations to corroborating earlier same-day material (not fabricated
  evidence references).

Review references (for specific conceptual corrections, not full syllabus
verification):

- OpenStax, [Lifespan Development, major theories](https://openstax.org/books/lifespan-development/pages/1-3-major-theories-and-theorists)
- OpenStax, [Physical growth and development in adolescence](https://openstax.org/books/lifespan-development/pages/9-1-physical-growth-and-development-in-adolescence)
- UNESCO, [Mudumal Megalithic Menhirs tentative-list submission](https://whc.unesco.org/en/tentativelists/6802/)
- Telangana State Portal, [State profile](https://www.telangana.gov.in/about/state-profile/)
- Karimnagar district government, [Archaeology & museums](https://karimnagar.telangana.gov.in/archaeology-museums/)

## Next gate

Review the live trial on mobile and desktop, complete subject-level semantic
review, then lift Telugu noindex, enable reciprocal head-level hreflang and
add the locale URLs to the sitemap. Expand in reviewed batches across the
remaining 113 days; no incomplete language fallback should ever be linked.
