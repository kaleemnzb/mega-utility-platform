# Academic Telugu localization — approved Day 1 and staged expansion

After the owner's live review, both Day 1 Telugu pages are approved for
search eligibility. English and Telugu use independent self-canonical URLs,
reciprocal en/te head-level hreflang, and the Telugu URLs are included in the
existing sitemap. English URLs, structured data, other programmes/days and
existing English ads are retained. Telugu ads remain off pending localized
affiliate/advertising review.

Each programme now specifies extension `academicTelugu.publishedDays`
(approved, indexable) and `academicTelugu.reviewDays` (complete but noindex,
not in sitemap). A language switch is offered only for these explicit days.
Live generation fails if a configured manifest is missing, stale, incomplete,
or not explicitly approved for indexing. Drafts are not lesson routes.

## Generate and test

From the repository root:

```sh
python education/shared/localization/render_live_pilot.py
python education/shared/localization/render_live_pilot.py --check
python education/shared/localization/preview.py --out /tmp/gyangem-telugu-preview
python -m unittest discover -s education/shared/localization -p 'test_*.py'
node --test education/shared/localization/test_preview_navigation.cjs education/shared/localization/test_live_navigation.cjs
python -m unittest discover -s education/shared/tests -p 'test_seo.py'
```

Rebuild the two English Day 1 pages and dashboards using the normal
`education/shared/python/render_day.py` and `render_dashboard.py`
commands (use a fresh dashboard output path and replace the approved
generated file). The English reading dashboard's selector appears only
only when a configured Telugu-enabled day is selected. The full study pages contain the sticky bilingual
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
  does not constitute certification of every academic claim.
- Only the two approved Day 1 Telugu routes are indexed-eligible. Actual
  Google indexing depends on crawling and indexing decisions. Review-only
  days are excluded from sitemap and reciprocal head-level hreflang.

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
| Aptitude | సహజ సామర్థ్యం |
| Intelligence | ప్రజ్ఞ / బుద్ధి సామర్థ్యం |
| Intelligence quotient | ప్రజ్ఞా లబ్ధి (IQ) |
| Heredity | అనువంశికత / వంశపారంపర్యత |
| Environment | పర్యావరణం / పరిసరాలు |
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

## Day 2 draft progress and next gate

Both initial drafts are source-hash pinned in `drafts/`:
DyEO 158/1,434 visible blocks (foundation notes and overview; three source
housekeeping exclusions are candidates only), Telangana 15/1,271 (overview).
They are validated as **partial drafts**, not enabled or linked as student
lessons. DyEO source flags include unverified definition attributions,
unsupported exam-frequency claims, misleading genetic determinism and
symbolic development formulas that must not be presented as quantitative
equations. Synchronize corrections in English and Telugu after review.

Extract next source-bound batches into a scratch directory, preserving
question-group boundaries:

```sh
python education/shared/localization/translation_batches.py --programme dyeo --day 2 --out /tmp/dyeo-next.json
python education/shared/localization/translation_batches.py --programme telangana-history-geography --day 2 --out /tmp/telangana-next.json
```

Use the official Telugu [TGTET November 2026 Paper I terminology reference](https://tgtet.aptonline.in/TGTET-In-service-II/Documents/InitialKeys/Paper%20I%20Telugu%2022nd%20November%202026%20Shift2.pdf#page=6) for the distinction between aptitude, interest and IQ.
Complete all visible blocks, resolve educational exclusions, verify source
facts and question answers, then move the full manifest to `samples/` and
explicitly enable its review day. Publish only after approval. Repeat across
the remaining 113 days. No incomplete language fallback should ever be linked.


## Resumable bulk Telugu translation (local Gemini API)

Run `Start-Telugu-Translation.cmd` on Windows (Python 3 required), or use
the command line below from this directory. Existing Day 2 drafts are used
as starting checkpoints. Day 1 is never retranslated.

1. Create an API key in [Google AI Studio](https://aistudio.google.com/apikey).
   Check your project's [quota](https://aistudio.google.com/rate-limit?timeRange=last-28-days)
   and [pricing](https://ai.google.dev/gemini-api/docs/pricing). The default
   model is Gemini 3.1 Flash-Lite. A free tier may be available; quota varies
   and free-tier submitted content may be used to improve Google products.
   The tool does not enable billing or guarantee free usage.
2. Select the programme, day range and request cap; start with one request.
   For the initial DyEO Day 2 pilot, select 2,000 source characters. The
   dry run preflights the exact planned request without consuming quota.
   If a later batch contains source production wording (including prompt/
   schedule filenames or coverage-audit headings), the tool stops before
   sending it. Do not exclude a block within an indivisible question group;
   review its grouping and content first.
   Only type YES if you authorize sending visible study text to Gemini.
   Enter the key in the hidden local prompt (or set `GEMINI_API_KEY` locally).
   Never paste the key into chat, commit it, or include it in a draft archive.
3. Validated batches are saved atomically under
   `%USERPROFILE%/GyanGem-Telugu-Work`. Relaunch with the same directory to
   resume; only still-untranslated study blocks are sent. Choose a larger
   request cap after checking the first output. A quota/error or invalid
   result stops the run; retry with a smaller batch if necessary, or review
   the flagged group. No automatic retries or duplicate billing attempts.
4. Share the reviewed JSON drafts (not credentials) for integration.
   Exact block coverage, numbers, option/answer letters, question grouping,
   table shape and source hashes are checked. The checker cannot prove
   semantic accuracy or factual correctness. Review Telugu terminology,
   original source quality and academic claims, including any recorded
   candidate exclusions and review flags, before publication. Neither
   the English source, locale configuration, sitemap nor live pages
   are modified by this tool.

Dry run (no key required, no network calls, no writes):

```sh
python bulk_translate.py --programme dyeo --start-day 2 --end-day 2 --max-chars 2000
```

Explicit local API run (one request, prompts for key if unset):

```sh
python bulk_translate.py --programme dyeo --start-day 2 --end-day 2 --max-chars 2000 --run --max-requests 1
```

For longer runs select a larger `--max-requests` and day range; use
`--programme both --end-day 70` to cover both programmes (Telangana stops
at day 45). `--max-chars`, `--max-output-tokens`, `--delay` and `--work-dir`
are adjustable. Indivisible question groups are never split. Source changes
invalidate a checkpoint instead of silently mismatching translations.
Request limits are per invocation, not a spending guarantee. Token usage
and an indicative paid-tier price for the default model are shown after
each API response. All API tests are offline simulations; the first real
one-request pilot is required to check live Gemini behavior and quality.
