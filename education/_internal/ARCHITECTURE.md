# GyanGem Education Architecture

## One day-wise model

All programmes use the existing DyEO v2.0 day format. The static site serves generated HTML directly. Python runs locally, with no server or browser dependency. A new subject needs configuration and reviewed content only.

Each education programme has a config.json validated by shared/schemas/programme-config.schema.json. The stable id identifies the programme independently of its directory. For example, telangana-studies retains the telangana-history-geography URL. Use day-based contentModel, contentSchemaVersion 2.0 and days navigation. The programme config itself remains version 1.0.

A planned programme may omit dayCount until its schedule is known. The renderer requires an active programme, a positive duration, a listed day within that duration, matching v2.0 content, source-complete status and populated blocks. If supplied, programmeId must match the config. Unpublished days stay outside the public output.

## Day structure and rendering

Each content/day-NN.json preserves the ordered parts, subsections and blocks of its source. Academic topics are headings within a day. Keep source references, question groups, presentation rules and tab blockRefs intact. The seven reusable study sections are Master Notes, PYQs, Analytical Questions, MCQ Practice, Revision Points, Mock Test and Practice & Recall. The static day page uses source order. The existing DyEO dashboard uses the study tabs separately.

The shared entry point is shared/python/render_day.py. The day_v2 module builds the contents list, metadata, navigation and HTML, using html_rendering for escaping, highlighting, lists, tables and question references. The configured language sets the document language. The canonical route appends day-NN/ to baseUrl. The optional root URL override supports local previews.

The dyeo_v2 module preserves the old Python API and script. Keep the seven tab IDs, approved source JSON, legal footer and advertising configuration stable. The shared dashboard template is independent of the generated DyEO dashboard. Byte comparisons in shared/tests/test_day_renderer.py are the release gate.

## Compatibility

Phase 2B topic navigation and tracks are retired from programme configuration and new authoring. The v1 CLI, renderer, schema definitions and question validator remain available for existing callers with legacy inputs. Compatibility tests use synthetic navigation. No day page imports the topic adapter or needs Node.

Keep private source documents outside public directories. Check canonical uniqueness and review generated output before any publication. Rendering a file does not deploy it.
