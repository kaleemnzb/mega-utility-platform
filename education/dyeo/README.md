# DyEO preparation programme

This static section provides all 70 approved study days and the [complete day-wise syllabus](syllabus/) for the Deputy Educational Officer preparation programme and is the day-based programme in GyanGem's four-programme education architecture. Day content is stored in `content/day-NN.json`. A day is ready to publish only after its source content has been reviewed and its static page has been generated.

The reusable typography rules for all GyanGem educational sections are documented in [`education/_internal/EDUCATIONAL-DESIGN-STANDARDS.md`](../_internal/EDUCATIONAL-DESIGN-STANDARDS.md). Apply these rules when adding future subjects or DyEO days.


## Programme configuration

`config.json` identifies DyEO as programme `dyeo`, with `contentModel: "day-based"` and `contentSchemaVersion: "2.0"`. It records the 70-day navigation, the currently published day list, the existing seven study tabs, canonical base URL, content directory, SEO defaults and active publication status.

The seven tab IDs and labels are:

- `master-notes` — Master Notes
- `pyqs` — PYQs
- `analytical-questions` — Analytical Questions
- `mcq-practice` — MCQ Practice
- `revision-points` — Revision Points
- `mock-test` — Mock Test
- `practice-recall` — Practice & Recall

Only source-identified previous-year questions belong in PYQs. PYQ-style questions remain practice content.

## Day content format

Each JSON file uses `schemaVersion: "2.0"` and retains the original source hierarchy:

```json
{
  "schemaVersion": "2.0",
  "day": 1,
  "title": "Growth, Development, Maturation & Maturity",
  "parts": [
    {
      "id": "part-1",
      "number": "1",
      "title": "Original part title",
      "subsections": [
        {
          "id": "part-1-main",
          "number": null,
          "title": null,
          "blocks": [
            {
              "id": "stable-source-id",
              "sequence": 1,
              "type": "paragraph",
              "source": {
                "part": "1",
                "subsection": null,
                "reference": "Original source heading",
                "paragraph": "P0001",
                "elementIndex": 1
              },
              "text": "Source wording is retained verbatim.",
              "tabs": ["master-notes"]
            }
          ]
        }
      ]
    }
  ],
  "tabs": {
    "master-notes": { "title": "Master Notes", "blockRefs": ["stable-source-id"] }
  }
}
```

Blocks can be headings, paragraphs, source spacing, list items with Word numbering metadata, tables with rows and cells, or question groups that reference their original blocks. Question groups may identify a source-labelled PYQ, MCQ, analytical question, assertion–reason question, statement-based question, matching set, fill-in-the-blank, active recall item or short-answer question. The source block text remains the only copy; tabs point to block IDs. A question group never creates an answer or explanation.

The dashboard tabs are `master-notes`, `pyqs`, `analytical-questions`, `mcq-practice`, `revision-points`, `mock-test` and `practice-recall`. Only material explicitly labelled as PYQs by its source belongs in the PYQs tab. “PYQ-style” material remains practice content.

## Static page generation and indexing

The dashboard uses JavaScript for interactive tab and day selection. `scripts/render_day_page.py` remains the stable CLI wrapper and delegates to `education/shared/python/gyangem_education/dyeo_v2.py`. Shared safe HTML and content-block rendering live in `html_rendering.py`. The adapter reads the existing `parts → subsections → blocks` structure, preserves ordering, lists, tables, question references and student-facing rules, and enforces the original source-complete publication gate. It refuses to generate a page unless `source.contentStatus` is `source-complete` and the day has non-empty source blocks. The generated page includes day-specific metadata and student content in the initial HTML response. Do not generate or index empty placeholder days.

Example:

```powershell
python education/dyeo/scripts/render_day_page.py --data education/dyeo/content/day-01.json
```

The wrapper keeps its existing default paths and accepts `--data`, `--root-url`, and `--out`. A byte-for-byte parity test compares the shared renderer's Day 1 output with the committed page; the committed page is not overwritten during tests.

Run the validation and renderer suites from the repository root:

```sh
pnpm --dir education/shared/tests test
python -m unittest discover -s education/shared/tests -p "test_*.py" -v
```

The project is hosted as a static site. Search pages must therefore be generated before publication; there is no server-side rendering service. Update the root sitemap and robots file carefully when new public pages are eligible. Keep the homepage and root utility tools independent of the DyEO programme.

## Source document privacy

Keep original DOCX sources in private/local project storage. The repository is public, and the ignored path `education/dyeo/source/` must not contain published copies of source documents.
