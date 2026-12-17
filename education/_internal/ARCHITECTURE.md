# GyanGem Education Architecture

## Purpose and phase boundary

This document describes the Phase 1 education foundation for the static GyanGem website. The configured programme set is exactly four main education programmes: DyEO, Telangana Studies, Hindi Sahitya and Computer Science. Telangana History, Telangana Movement and Telangana Geography are internal tracks of the single Telangana Studies programme.

Phase 1 established programme configurations and JSON Schema contracts. Phase 2A adds a shared Python rendering engine for DyEO v2.0 with a thin CLI compatibility wrapper and exact Day 1 HTML parity tests. It does not add dashboards, topic-based lesson pages, Content Studio, imported content or homepage links. The existing DyEO dashboard, source JSON and committed Day 1 page remain unchanged.

The root website is a collection of static HTML pages. The separate Next.js app is not the education publishing route. Public dashboards and lessons must be available as static files; Python tools run locally during authoring/build and are not server dependencies. The Phase 2A shared Python renderer supports DyEO v2.0 day pages; Phase 2B adds topic-based rendering.

## Programme configuration

Each programme has an `education/<programme-directory>/config.json` file validated against `shared/schemas/programme-config.schema.json`.

Common configuration fields:

- `id`: stable, unique machine ID.
- `displayName` and `description`: student-facing programme identity.
- `contentModel` and `contentSchemaVersion`: select the day-based or topic-based data contract.
- `language`: default BCP-47 language tag for the programme.
- `baseUrl`: canonical programme URL.
- `contentDirectory`: programme-specific content location.
- `navigation`: model-specific structure.
- `seoDefaults`: fallback title and description for generated pages.
- `publicationStatus`: planned, draft, active or archived.
- `extensions`: namespaced room for future metadata without adding ad hoc top-level fields.

The schema distinguishes three navigation shapes: a day list with a day count, published-day list and tab definitions; a topic hierarchy with configurable level labels; or a track parent whose child tracks each have their own ID, route, content directory, publication status and topic navigation.

The schemas validate field shapes. A future validator must also check cross-file rules that JSON Schema cannot express reliably: unique programme and track IDs, published-day numbers within the configured range, valid track references, unique block IDs and ordering, and valid links between content and navigation.

## Day-based DyEO model

DyEO is configured with `id: "dyeo"`, `contentModel: "day-based"` and `contentSchemaVersion: "2.0"`. It retains `content/day-NN.json`, the existing `parts → subsections → blocks` hierarchy, source references, tab `blockRefs` and the Python page generator.

The current dashboard continues to provide the 70-day navigation and these seven study sections: Master Notes, PYQs, Analytical Questions, MCQ Practice, Revision Points, Mock Test, and Practice & Recall. The seven existing tab IDs remain unchanged in the DyEO config. A day is publishable only after its source is complete and reviewed. The current published-day list contains Day 1 only.

The static route pattern remains `day-NN/index.html`, preserving `/education/dyeo/day-01/`. The existing CLI path remains the stable interface; its wrapper delegates generation to the shared DyEO v2.0 adapter after byte-for-byte parity tests.

## Topic-based model

Telangana Studies, Hindi Sahitya and Computer Science use `contentModel: "topic-based"` and the lesson schema in `shared/schemas/lesson-content.schema.json`. A lesson records programme ID, optional track ID, language, unit, chapter, optional topic, sequence order, publication status, ordered blocks and optional source references.

The topic lesson blocks support headings, paragraphs, definitions, examples, ordered and unordered lists, tables, question groups, revision notes, callouts and quotations. Question groups distinguish `pyq` from `practice`; MCQs carry options, and answer/explanation fields are optional so missing source answers are not fabricated. A PYQ must carry official-PYQ provenance. Block and document extension objects allow future typed additions while keeping the core contract explicit.

Each topic programme controls its own navigation labels and hierarchy. The schemas do not require identical syllabi, tab sets or dashboard layouts across subjects.

## Telangana Studies parent and tracks

`education/telangana-history-geography/config.json` defines one parent programme with ID `telangana-studies` and display name `Telangana Studies`. The parent has one programme base URL and one content model. Its nested tracks are:

| Track ID | Display name | Content directory | Navigation labels |
|---|---|---|---|
| `telangana-history` | Telangana History | `content/telangana-history/` | Historical periods → topics → lessons |
| `telangana-movement` | Telangana Movement | `content/telangana-movement/` | Movement phases → events and topics → lessons |
| `telangana-geography` | Telangana Geography | `content/telangana-geography/` | Themes or regions → topics → lessons |

Each track has its own stable route and publication status. These IDs are nested children, not main programme IDs or main homepage cards. The existing directory is reused; no duplicate Telangana programme directory is needed. Navigation labels can be adjusted when the approved syllabus and source materials are available; they do not create lessons or assert a syllabus sequence.

## Content hierarchy and provenance

Topic content follows this hierarchy:

```text
programme
  └── optional track
      └── unit
          └── chapter
              └── optional topic
                  └── ordered lesson blocks
```

Stable IDs and explicit order values support deterministic updates and comparison. Source references may identify a document by a stable local document ID and point to its original part, subsection, paragraph, table or element. They must not store private machine paths or copies of source document text beyond approved educational content.

The topic schema does not replace or convert DyEO v2.0. An adapter can normalize both models into a shared render view while leaving source JSON in its original model.

## Publication workflow

1. Author or import content into a draft file with source references.
2. Validate the programme config, content schema, unique IDs/orders, references, required question provenance and internal links.
3. Review the content against its original source; resolve ambiguous extraction and verify tables, options and answers.
4. Preview the static page at desktop and mobile widths, then mark it approved/published.
5. Generate a static `index.html` at its stable route.
6. Add only that complete page and its internal links to the sitemap/navigation.
7. Review the exact file diff before merge and deployment.

A planned programme or track may have configuration without public lesson pages. Do not generate empty placeholders or add incomplete pages to the sitemap. `robots.txt` is a crawler directive, not access control.

## Static page generation

GitHub Pages does not execute the Python renderer. The local build process must generate the HTML before publishing. `education/dyeo/scripts/render_day_page.py` remains the public CLI and delegates to `education/shared/python/gyangem_education/dyeo_v2.py`. The shared `html_rendering.py` module owns HTML escaping, selective highlighting, source block rendering, list grouping and safe handling of unknown block types. The DyEO adapter owns its v2.0 source hierarchy, publication gate, page metadata and static page assembly. The CLI keeps its existing default paths and `--data`, `--root-url` and `--out` options. Generated HTML contains the student-facing text in the initial response, with existing metadata, canonical URL, breadcrumbs and links intact.

The dashboard may enhance navigation using JavaScript, but core titles, descriptions and links should be available in static HTML. Do not make student-facing lesson text discoverable only after a client-side fetch.

## Shared rendering engine and adapters

The shared Python package at `education/shared/python/gyangem_education/` uses only Python's standard library. `html_rendering.py` provides escaping, selective term emphasis, source block rendering, list grouping and question-group reference handling. Unknown block types render no source-provided HTML. `dyeo_v2.py` adapts the existing `parts → subsections → blocks` hierarchy, preserves source order and student-facing visibility, and applies the source-complete publication gate.

The CLI remains `education/dyeo/scripts/render_day_page.py` with its existing defaults and `--data`, `--root-url`, and `--out` options. Its test suite checks exact UTF-8 byte parity against the committed Day 1 HTML and covers publication checks, rendering behavior and CLI behavior. Run it with:

```sh
python -m unittest discover -s education/shared/tests -p "test_*.py" -v
```

Run the existing Draft 2020-12 schema validation suite with `pnpm --dir education/shared/tests test`. Tests generate CLI output in temporary directories; they do not replace the committed Day 1 page. The existing hidden ad bootstrap/slot markup and legal footer links are part of the parity reference and are emitted unchanged. The AdSense configuration and implementation are not changed.

### Topic v1

`topic_v1.py` shares escaping and document metadata with DyEO. It renders the ten block
types listed above in array order and requires unique IDs and increasing order values.
The lesson language determines the HTML language. Keep original numbering in the prompt
because v1 has no separate question number. Classification controls the question label.
Source and exam references remain visible even for practice derived from official material.
Extensions and content hashes are metadata, outside the student-facing block model.

Both Python and the [CLI](../README.md#rendering-a-topic-lesson-locally) send the same
in-memory JSON to the local Node helper on stdin for Draft 2020-12 and Phase 1 question checks.
The adapter then checks programme identity, track selection, active status, published status,
substantive content and table widths. Only existing parent index files become links.
The schema has no independent review flag. Editors must verify completeness and provenance
before marking content published. Site-wide route uniqueness and deployment remain separate checks.

The future local Content Studio should batch-import documents to draft JSON, preserve source ordering and references, validate schemas, produce previews and generate review reports. Original DOCX/PDF files must remain in private local storage outside public content directories. Only reviewed JSON and generated HTML are exported to the repository. No backend, database, login or paid service is part of this design.
## Preservation and release gates

- Keep DyEO's current routes, dashboard, seven tabs and v2.0 JSON unchanged. The existing CLI path and options are retained, with generation delegated through the parity-tested shared adapter.
- Do not rewrite Day 1 into the topic schema.
- Publish only lessons with reviewed content and `publicationStatus: "published"`.
- Validate unique canonical URLs and sitemap membership; unpublished tracks and days must not be indexed.
- Keep original documents outside the public repository. Files under public paths are directly accessible regardless of `robots.txt`.
- Before a future deployment change, confirm the repository's GitHub Pages publishing source and Jekyll behavior; repository files alone do not establish the Pages setting.
