# GyanGem Education

The education section is a static, subject-oriented part of GyanGem. Its target public programme set contains exactly four main education cards:

1. **DyEO** — a 70-day examination programme using the existing day-based content model.
2. **Telangana Studies** — one parent programme with three internal tracks: Telangana History, Telangana Movement and Telangana Geography.
3. **Hindi Sahitya** — an independent topic-based programme organized around its literature syllabus.
4. **Computer Science** — an independent topic-based programme organized around its technical syllabus.

The Telangana tracks are navigation sections inside the single Telangana Studies programme, not separate main cards. The existing homepage and its current cards are unchanged in Phase 1; homepage card consolidation and links are a later, separately reviewed task. The existing `education/dsc/` scaffold is retained but is not one of these four configured programmes.

## Content models

- **Day-based:** DyEO keeps its `schemaVersion: "2.0"` JSON, source parts and subsections, ordered blocks, source references and seven study tabs. Its existing dashboard and generated Day 1 page remain authoritative.
- **Topic-based:** Telangana Studies, Hindi Sahitya and Computer Science use the shared topic-based lesson schema. Subject-specific configuration can select different navigation labels and levels without requiring identical syllabus structures.

Programme metadata lives in `config.json`. Configuration and topic-lesson JSON schemas are in `shared/schemas/`. The shared Python rendering engine now supports the DyEO v2.0 day-based model with exact Day 1 output parity. Phase 2B adds a shared topic renderer. Content Studio remains future work.

## Directory layout

```text
education/
  README.md
  _internal/
    ARCHITECTURE.md
    EDUCATIONAL-DESIGN-STANDARDS.md
  shared/
    python/gyangem_education/
      html_rendering.py
      dyeo_v2.py
      topic_v1.py
    python/render_topic_lesson.py
    schemas/
      programme-config.schema.json
      lesson-content.schema.json
    tests/
      test_day_renderer.py
      test_topic_renderer.py
      validate-topic-input.mjs
      validate-foundation.mjs
  dyeo/
    config.json
    README.md
    index.html
    content/day-01.json
    day-01/index.html
    scripts/render_day_page.py
  telangana-history-geography/
    config.json                 # parent programme: Telangana Studies
    content/
      telangana-history/
      telangana-movement/
      telangana-geography/
  hindi-sahitya/
    config.json
    content/
  computer-science/
    config.json
    content/
  dsc/                          # existing scaffold, unchanged
```

The subject content directories are independent. Telangana track IDs, canonical base URLs, content directories and navigation labels are nested under the one `telangana-studies` parent configuration.

## Shared architecture and publication

The shared schemas establish stable IDs, hierarchy, typed content blocks, source provenance and publication statuses. The shared Python renderer in `education/shared/python/gyangem_education/` provides safe HTML/content-block rendering; its DyEO v2.0 adapter preserves the existing parts, subsections, question references, student-facing rules and publication gate. The topic adapter uses unit, chapter and optional topic metadata. This keeps DyEO's tabs and day navigation intact while allowing chapter-based navigation elsewhere.

The site is static: public dashboards and lessons must be generated as HTML files before publication. `education/dyeo/scripts/render_day_page.py` remains the stable command-line entry point and delegates to the shared engine. Its default input/output paths and `--data`, `--root-url`, and `--out` options are unchanged. Day 1 rendering is tested byte-for-byte against the committed reference HTML. Topic programmes will receive static lesson pages only after their content is reviewed. Add only complete public pages to navigation and the sitemap. Do not create placeholder lesson pages.

Keep original Word/PDF source files in private local storage outside public content directories. The repository's existing DyEO source ignore rule is not a substitute for keeping originals outside the published tree. JSON and HTML under published paths are public and must not contain confidential material.

## Rendering a topic lesson locally

Use Python 3.10+ and Node with the [pinned validation dependencies](shared/tests/README.md).
From the repository root, replace the example input and output paths with local paths.
These examples require reviewed, published JSON and explicitly activated configurations.
All three topic programmes and the Telangana tracks currently remain planned.

```sh
python education/shared/python/render_topic_lesson.py --config education/hindi-sahitya/config.json --lesson lesson.json --out preview/index.html
python education/shared/python/render_topic_lesson.py --config education/telangana-history-geography/config.json --track telangana-history --lesson lesson.json --root-url https://www.gyangem.com --out preview/history/index.html
```

For Computer Science use `education/computer-science/config.json` and omit `--track`.
The output path is explicit. The canonical URL uses the selected programme or track base URL
and the lesson ID, independent of the preview directory. Validation failures exit nonzero
before creating directories or replacing output. No command publishes pages or updates navigation.
