# Education schema validation

The foundation schemas use JSON Schema Draft 2020-12. The focused validator is **Ajv 8.20.0** with **ajv-formats 3.0.1** for URI formats. These are development-only dependencies scoped to this test package; they are not added to the website runtime.

From the repository root, install the pinned test dependencies and run the checks:

```sh
pnpm --dir education/shared/tests install --frozen-lockfile
pnpm --dir education/shared/tests test
```

The test compiles both schemas in Ajv's Draft 2020-12 implementation, validates all four programme configurations, and validates a representative topic-based lesson. Its negative cases cover missing lesson fields, unsupported content models, a wrong lesson schema version, an invalid Telangana track, an MCQ without options, duplicate MCQ option IDs, an answer referring to a missing option ID, invalid single-answer cardinality, a repeated answer ID, and a PYQ without official-PYQ provenance. It also confirms that absent answers and explanations are accepted and non-MCQ string/array answer formats remain valid.

## MCQ cross-field rules

The lesson JSON Schema enforces a minimum of two options and the answer mode:

- `answerMode: "single"`: when an answer is supplied, it is one option ID, represented by a string or a one-item array.
- `answerMode: "multiple"`: when an answer is supplied, it is an array containing at least two IDs.
- An answer and an explanation may both be omitted when absent from the source.

JSON Schema cannot portably enforce uniqueness of a nested property across option objects or membership of answer IDs in the sibling options array. `education/shared/validate-question-groups.mjs` checks those two cross-field constraints after schema validation. It also rejects repeated answer IDs. Non-MCQ question groups retain their existing string or string-array answer shape and do not require options or an answer mode.
