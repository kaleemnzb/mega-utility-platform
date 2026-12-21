# GyanGem Local Content Studio

## Windows setup

1. Install [Python 3.10 or newer](https://www.python.org/downloads/windows/) with Tcl/Tk and the Python launcher, and [Node.js LTS](https://nodejs.org/) with npm.
2. In a local copy of the repository open tools/content_studio and double-click **Start-Studio.cmd**. The first launch needs internet access to install python-docx 1.2.0 in a dedicated environment under LocalAppData and the existing education test package’s pinned Ajv dependencies. Later processing is local.
3. Keep Word files, ZIP archives and reviews outside your website and any public or synced folders. Select trusted documents only. Each inventory starts a fresh private session. Keep the window open until you finish staging. Closing it leaves files for inspection, but a new session requires reprocessing and approval.

## Review a collection

- Select the programme. For the Telangana timetable enter **45**. This duration applies only to the private session.
- Choose **ZIP**, **Folder** or **Word files**. Word files supports multiple selection. Names such as Day 1.docx and Day-02.docx identify the day. The importer reads ZIP members without unpacking paths. Syllabus, timetable and schedule names are recognized automatically. Use **Schedule** after choosing sources to specify a different document.
- Click **Inventory** and choose a private parent folder. Review day labels, duplicates and missing numbers. Open **Schedule** to inspect the original including all detail tables. The first table and subsequent tables whose first header is Day, Day No or Day Number supply labels. When a Topic/Title column is named, it supplies the short day label; coverage columns and unit headings remain in the original schedule for review. Other detail tables are not interpreted as a timetable. A partial day selection is allowed. A supplied schedule must cover the configured duration without conflicts.
- Use **Process day** or **Process all**. Compare **Source**, **Report**, **Extracted**, **JSON** and **Preview** for each day. Source positions use the one-based Word body order. Blank paragraphs are retained as spacing. JSON files are inspection copies. Editing them externally does not edit the session. Correct source errors in Word and import again.
- In **Extracted**, the first number is the editable block number. The source ID beside it matches the report. Consecutive rectangular tab rows share one table block with the original paragraph numbers in source.rowParagraphs. Ambiguous rows remain text.
- **Show/hide** switches the visibility of a flagged block by number and clears its approval. Exact interface messages start hidden. Possible image-search remnants and source references stay visible pending review. Hidden text stays in the private draft and is removed from preview and staged JSON. Check all flags against the original, especially captions and references.
- **Assign section** adds or replaces references using the inclusive block numbers shown in Extracted. Include the entire question group. Only confirm PYQs after checking official provenance. Warnings require human review. A blocked day requires correction and reimport. **Reject day** excludes the day from bulk approval. Reprocessing or remapping clears approval.
- **Approve day** or **Approve reviewed batch** confirms you checked all selected sources, flags, titles, answers, mappings and previews. Batch approval covers every processed day marked Review. **Stage approved days** creates a new private snapshot. Rejection after staging does not change older snapshots. Discard superseded snapshots.

## Review before publication

The studio checks programme configuration with the existing Ajv schema and day content with the existing v2.0 Python publication checks. Draft files stay in draft status. Only isolated preview copies and approved staging copies pass through the production renderer as source-complete. No public programme is activated.

The staging folder contains a proposed active config, exact JSON bytes, day HTML and the existing dashboard generator’s output. Existing published days are retained unless explicitly replaced by an approved day. Check review-only.json for proposed navigation, sitemap URLs and replacements. This is a review package, **never publish the workspace or copy it wholesale**. No Git or deployment commands run. Dashboard fetches require HTTP and the configured site paths. The Preview button opens the daily HTML directly.

## Recognition and limits

**Rules** opens a JSON file selector. Cancel to view the defaults. Supply a JSON object mapping study section IDs to Python regular expressions for normalized lower-case heading text with punctuation replaced by spaces. The first matching rule wins. Ambiguous matches and possible outlines require review. With no match the importer uses Master Notes or the first configured section. PYQ assignment is manual. Empty tabs keep the dashboard’s existing empty state.

The Word body is authoritative. Headers, footers and visual page layout are outside the importer. All programmes use text-only publication. The importer omits embedded pictures without retrieving or creating replacements. The private report lists excluded picture locations. Check each original for essential information and review the retained caption before acknowledging the warning. If essential information is missing from the text, reject the day and obtain an approved textual version. Picture exclusion alone does not block approval.

Verified text-free VML horizontal dividers and non-text body bookmark-end markers are excluded from HTML with private warnings. Equations, tracked changes, text-input or unknown embedded objects and nested tables can block approval. No ActiveX binary is opened or executed. Merged cells retain span metadata and text in source order. The renderer displays flat rows. Check the preview for differences in indentation and emphasis. Direct bold and highlight run metadata is retained. Inherited formatting and numbering restarts may differ. Question recognition is heuristic, particularly for automatic numbering, non-English markers and combined sections. Never rely on matching alone to establish authenticity or completeness.

For development use Python with Tk and python-docx 1.2.0 plus the existing education test dependencies. Run from this directory with `python -B studio.py` or `python -B -m unittest -v test_studio`.

## Reading presentation

New imports use the same reading hints in the day page and dashboard. Reprocess older Word files to apply them. Private drafts retain original run metadata. Staged blocks contain only selected emphasis offsets, never the raw formatting records. The importer ignores whole-paragraph styling and uses literal markers, Word list properties or a short parallel sequence after a clear introduction for lists. Repeated part labels stay in the source blocks but display once.

A programme can use the existing config extensions object to set `extensions.reading.inferShortLists` to false or change `extensions.reading.maxEmphasisCharacters` (default 48). Set the limit to zero to disable inline emphasis. These settings are applied during import. Existing days without the reading flag keep their legacy presentation.

## Reviewing cleaning suggestions

The private report separates recommended hides from uncertain matches. Review each range in **Extracted** against the source. Use **Show/hide** with a block number or a range such as 12-15 to reverse a group with uniform visibility. Uncertain references remain visible. The existing day review confirms the proposed groups together. Changes clear approval. A report records initial recommendations, while the private draft records current visibility.

Under config extensions.reading, listIntroductions accepts additional literal lead-in phrases in any language. Short parallel phrases after a colon can form a list without a configured phrase. Optional emphasizeDates (four-digit years), emphasizeDefinitions (short labels before colons) and keyTerms (literal phrases) default to off or empty. At most one short configured match is emphasized in an eligible paragraph without usable source emphasis. Reimport after changing these settings.

## Recover missing answers offline

Process a day and select **Export questions**. Studio writes a new private UTF-8 JSON file beside the draft. Keep this file and any copies private. It includes the programme, day, Word and draft hashes, unanswered question groups, options with their original block IDs, and same-day notes and tables. Hidden blocks, cleaning candidates and question groups are excluded from the notes. Conflicting groups and ambiguous option sets are listed for review only.

Edit a copy in a local JSON editor. Under `proposals`, fill only the following fields of a supported question. Leave all other fields, hashes and source text unchanged.

- `answer` contains one exact uppercase option ID for an MCQ or the written response for a descriptive question.
- `explanation` contains the plain-text justification in the study language.
- `evidenceRefs` lists exact IDs from `notes`, for example `["d19-b12", "d19-b24"]`.

Leave unsupported entries blank or remove them from `proposals`. Use **Import and review…** in the same Studio session. Studio checks identities and references against the current private source and draft. The reviewer must decide whether the cited passages actually establish the answer. Compare the displayed notes, edit the response if necessary, and confirm support before accepting. Reject unsupported proposals or leave them unresolved. To change citations, edit the JSON copy and import again.

Decisions are applied together per day after you confirm the review table. Accepted responses become ordinary answer and explanation paragraphs and clear day approval. Review the updated preview and current warnings before approving again. The extraction report remains a record of the original import. Private recovery-review files record the decisions. Export a fresh packet after any draft change. Reprocessing rebuilds the draft from Word and discards incorporated responses. Nothing is sent to an external service.

Run the recovery tests with `python -B -m unittest test_enrichment`.

### Bulk answer review

1. Choose **Export all days (ZIP)** to save one JSON file per processed, valid day in a private archive. Studio lists any days it could not export. Keep the original archive private and edit copies of its JSON files.
2. Choose **Import and review…** and select one or more completed JSON files or ZIP archives. Studio reads JSON members in memory (up to 32 MiB per member). Each day is validated separately against the current draft. Duplicate days are skipped. Review the error list and correct any skipped files separately.
3. Highlight a row to read the full question, options, proposed answer, explanation and cited passages below the table. Click the **State** cell or press Space to toggle inclusion. Double-click another cell or use **Edit / review individually** for the original editor. Edits stay in the table until submission.
4. **Select All** includes pending rows and leaves rejected and deferred rows alone. **Clear selection** returns selected rows to pending. To reconsider a rejection or deferral, toggle that row. After verifying every selected answer against its evidence, tick the confirmation and choose **Accept Selected Verified Answers**. Changing the selection or editing resets confirmation. **Cancel** discards the entire review.
5. Studio rechecks each affected day before saving. Rejections are recorded privately. Pending and deferred rows stay unresolved. Only incorporated answers clear day approval. Inspect the per-day results and review changed previews before separately approving days.

## Numbered study parts and three-level cleaning

The private report distinguishes educational content (not a cleaning candidate), uncertain suggestions (visible), and recommended hides (not student-facing). The new whole-line workflow rules hide an explicit part/day-completion transition and a standalone acknowledgment immediately after it, not words such as “Go” found in educational notes. Mixed conversational text and file references stay visible for review unless a previously supported exact interface rule applies. Each initial suggestion logs the source block ID, position, reason, and group. Original Word documents and private draft text remain intact; Show/hide reverses recommendations and invalidates approval. No educational facts, answer keys, or missing content are generated.

A private configurable `extensions.studyStructure` profile supports `requiredParts` and `optionalParts` (arrays of integers), `partTabs` (part number string to study-tab ID), and `partTitles` (part number string to a case-insensitive heading regex). DyEO defaults to Parts 1–5 required, Part 6 optional. Other programmes can opt into a profile; an explicit false disables it. Combined day/part headings, “Part N of M”, split headings, and consecutive summary outlines are distinguished heuristically. Review missing/unusually short part warnings and repeated substantial parts; do not delete repeated notes unless you confirm no unique educational information would be lost. The private report lists recognized part heading IDs, block/word counts and potential outlines. Counts show structural evidence, not syllabus fact-checking.

Other-day section candidates start only at a short different-day title with adjacent numbered-part evidence. They remain visible and flagged for review; approval is blocked while flagged other-day material is visible. Compare the original and the intended destination day before changing anything. The **Other-day review** button displays the flagged text and tables. Cancel to inspect; after comparing, choose Yes to hide the flagged range from this day's preview or No to restore it. All changes are reversible, stay in the private draft, and invalidate approval. If a heading is merely mistitled, correct and reimport the source rather than hide valid study content. The tool never automatically moves or merges content between days.

The complete schedule (including unit headings and coverage) is retained in the private original. A public syllabus page is a separate reviewed publication step. No public routes or renderer files are changed by these import rules.

### Consolidated answer and introductory-text review

A Word text-input control (MSForms HTMLText, class ID ending in `D11A-5CC6-11CF-8D67-00AA00BDCE1D`) is not a checkbox. Its value may reside in an opaque persisted stream. The importer reports its one-based body paragraph, run and relationship ID and blocks publication. Inspect the original safely in Word, transcribe any meaningful value as ordinary text, and remove the control only in a separate working copy; reimport that copy. The importer never executes controls or inspects their binary state. Unknown objects remain blocking.

Question recognition uses adjacent, explicit source evidence for split numeric prompts, matching grids with labelled matching keys, and check-marked fill-in-the-blank responses. A prose answer after a standalone model-answer label is not a new section merely because it mentions a mnemonic or study-section keyword. Genuine headings and unanswered or inconsistent groups still require review. No answer is inferred from a search result, an unchecked control or a missing key.

Exact conversational requests and duplicate numbered commands immediately before a full part heading can be reversibly hidden. A bare split part heading is retained. Linked page titles remain review candidates, not automatically discarded citations. When a supplied schedule disagrees with an introductory title and the source explicitly corrects that title to the scheduled topic, the superseded opening title is recommended for hiding and the preceding mixed prose or roadmap is flagged for review. Otherwise a title disagreement remains a warning and the schedule supplies the public title. The complete private source, including tables, remains available for review.


### Copied image-search result labels

The importer inspects whole-paragraph Word hyperlink relationship metadata without visiting the URL. A verified inline thumbnail URL under the known image-result service is treated as a removable image-search label, and a following bare domain is grouped with it only when its own full-paragraph hyperlink points to that domain. No image is downloaded or reconstructed. The title and site label remain in the private draft and require review before publication. Mixed prose, headings, question-group content, explicit citations, ordinary links and uncertain standalone domains remain protected or visible for review; no language- or script-based removal is used.
