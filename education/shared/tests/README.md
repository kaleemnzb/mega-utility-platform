# Education schema validation

The foundation schemas use JSON Schema Draft 2020-12. The focused validator is **Ajv 8.20.0** with **ajv-formats 3.0.1** for URI formats. These are development-only dependencies scoped to this test package; they are not added to the website runtime.

From the repository root, install the pinned test dependencies and run the checks:

```sh
pnpm --dir education/shared/tests install --frozen-lockfile
pnpm --dir education/shared/tests test
```

The test compiles both schemas in Ajv's Draft 2020-12 implementation, validates all four programme configurations, and validates a representative topic-based lesson. Its negative cases cover missing lesson fields, unsupported content models, a wrong lesson schema version, an invalid study duration, an MCQ without options, duplicate MCQ option IDs, an answer referring to a missing option ID, invalid single-answer cardinality, a repeated answer ID, and a PYQ without official-PYQ provenance. It also confirms that absent answers and explanations are accepted and non-MCQ string/array answer formats remain valid.

## MCQ cross-field rules

The lesson JSON Schema enforces a minimum of two options and the answer mode:

- `answerMode: "single"`: when an answer is supplied, it is one option ID, represented by a string or a one-item array.
- `answerMode: "multiple"`: when an answer is supplied, it is an array containing at least two IDs.
- An answer and an explanation may both be omitted when absent from the source.

JSON Schema cannot portably enforce uniqueness of a nested property across option objects or membership of answer IDs in the sibling options array. `education/shared/validate-question-groups.mjs` checks those two cross-field constraints after schema validation. It also rejects repeated answer IDs. Non-MCQ question groups retain their existing string or string-array answer shape and do not require options or an answer mode.

## DyEO renderer parity and behavior tests

The shared day renderer and DyEO compatibility adapter use Python's standard library only. From the repository root, run:

```sh
python -m unittest discover -s education/shared/tests -p "test_*.py" -v
```

The suite includes a byte-for-byte UTF-8 parity check against `education/dyeo/day-01/index.html`, source-complete publication gate cases, escaping/highlighting, list grouping and numbering, table order, question-group references, student-facing visibility, source spacing, safe handling of unknown blocks, and CLI compatibility. CLI tests run in temporary directories so the committed Day 1 page is never overwritten.

The parity baseline includes the existing hidden AdSense tags/slots and legal footer links present in the committed HTML. These are preserved solely to reproduce the existing page; the renderer work does not change AdSense configuration or legal content. The renderer writes stable LF line endings so the output matches the committed HTML bytes across platforms.

## Legacy topic compatibility and regression tests

After installing the pinned dependencies above, run from the repository root with Python 3.10+ and Node.

```sh
python -m unittest discover -s education/shared/tests -p "test_topic_renderer.py"
node education/shared/tests/validate-foundation.mjs
python -m unittest discover -s education/shared/tests -p "test_day_renderer.py"
```

The topic suite supplies legacy navigation in memory and exercises all block types,
track selection, Unicode, escaping, metadata, publication gates and CLI output protection
in temporary directories. The renderer calls `validate-topic-input.mjs` with a JSON pair
of configuration and lesson on stdin. It reuses Ajv and `validateQuestionGroupInvariants`.
Node is needed locally for topic validation only. Static pages have no runtime dependency.


## Per-day study-section availability

Every generated day-based dashboard uses the same read-only study projection to
display only sections with readable approved content. Empty, hidden-only,
spacing-only and repeated-heading-only sections do not appear as buttons.
Section mappings and source data remain unchanged; a future published PYQ,
mock test or custom section automatically becomes visible when populated.
An existing deep link to an empty section selects Master Notes (or the first
populated section), replacing the current history entry without adding another.

```sh
node education/shared/tests/test_study_deep_links.cjs
node education/shared/tests/test_study_projection.cjs
```
The tests verify actual section visibility for all 115 published days,
old links, navigation between populated and empty days, stale fetch protection,
future custom sections, and exact source-block coverage.
