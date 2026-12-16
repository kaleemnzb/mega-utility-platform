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

Programme metadata lives in `config.json`. Configuration and topic-lesson JSON schemas are in `shared/schemas/`. The schemas describe the foundation; a shared rendering engine and local Content Studio are future phases and are not implemented here.

## Directory layout

```text
education/
  README.md
  _internal/
    ARCHITECTURE.md
    EDUCATIONAL-DESIGN-STANDARDS.md
  shared/
    schemas/
      programme-config.schema.json
      lesson-content.schema.json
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

The shared schemas establish stable IDs, hierarchy, typed content blocks, source provenance and publication statuses. Future shared renderers can consume the existing DyEO v2.0 model through an adapter and topic-based lessons through their own adapter. This keeps DyEO's tabs and day navigation intact while allowing chapter-based navigation elsewhere.

The site is static: public dashboards and lessons must be generated as HTML files before publication. DyEO already uses `scripts/render_day_page.py`; topic programmes will receive static lesson pages only after their content is reviewed. Add only complete public pages to navigation and the sitemap. Do not create placeholder lesson pages.

Keep original Word/PDF source files in private local storage outside public content directories. The repository's existing DyEO source ignore rule is not a substitute for keeping originals outside the published tree. JSON and HTML under published paths are public and must not contain confidential material.
