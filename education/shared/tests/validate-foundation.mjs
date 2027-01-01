import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";
import { validateQuestionGroupInvariants } from "../validate-question-groups.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const readJson = async (relativePath) => JSON.parse(await readFile(resolve(root, relativePath), "utf8"));
const ajv = new Ajv2020({ allErrors: true, strict: true });
addFormats(ajv);

const programmeSchema = await readJson("education/shared/schemas/programme-config.schema.json");
const lessonSchema = await readJson("education/shared/schemas/lesson-content.schema.json");
const validateProgramme = ajv.compile(programmeSchema);
const validateLessonSchema = ajv.compile(lessonSchema);

function errors(validate) {
  return (validate.errors ?? []).map(({ instancePath, keyword, message }) => `${instancePath || "/"} ${keyword}: ${message}`);
}

function assertValid(validate, value, label) {
  assert.equal(validate(value), true, `${label} should be valid:\n${errors(validate).join("\n")}`);
}

function assertInvalid(validate, value, label) {
  assert.equal(validate(value), false, `${label} should be rejected by JSON Schema`);
}

function assertLessonValid(value, label) {
  assertValid(validateLessonSchema, value, label);
  const failures = validateQuestionGroupInvariants(value);
  assert.deepEqual(failures, [], `${label} should satisfy question cross-field constraints:\n${failures.join("\n")}`);
}

function assertLessonInvalid(value, label) {
  const schemaValid = validateLessonSchema(value);
  const crossFieldFailures = validateQuestionGroupInvariants(value);
  assert.ok(!schemaValid || crossFieldFailures.length > 0, `${label} should be rejected`);
}

const programmePaths = [
  "education/dyeo/config.json",
  "education/telangana-history-geography/config.json",
  "education/hindi-sahitya/config.json",
  "education/computer-science/config.json",
];
const programmes = new Map();
for (const path of programmePaths) {
  const config = await readJson(path);
  assertValid(validateProgramme, config, path);
  programmes.set(config.id, config);
}
assert.equal(programmes.size, 4, "all four unique programme configurations should validate");

const telangana = programmes.get("telangana-studies");
assert.ok(telangana, "Telangana must remain one parent programme");
for (const config of programmes.values()) {
  assert.equal(config.contentModel, "day-based");
  assert.equal(config.contentSchemaVersion, "2.0");
  assert.equal(config.navigation.mode, "days");
  if (config.id === "telangana-studies") {
    assert.equal(config.publicationStatus, "active");
    assert.equal(config.navigation.dayCount, 45);
    assert.deepEqual(config.navigation.publishedDays, Array.from({ length: 45 }, (_, i) => i + 1));
  } else if (["computer-science", "hindi-sahitya"].includes(config.id)) {
    assert.equal(config.publicationStatus, "active");
    assert.equal(config.navigation.dayCount, 60);
    assert.deepEqual(config.navigation.publishedDays, Array.from({ length: 60 }, (_, i) => i + 1));
  } else if (config.id !== "dyeo") {
    assert.equal(config.publicationStatus, "planned");
    assert.deepEqual(config.navigation.publishedDays, []);
  }
}
assert.equal(telangana.contentProtection, true);
const invalidProtection = { ...telangana, contentProtection: "true" };
assertInvalid(validateProgramme, invalidProtection, "non-boolean content protection");
assertValid(validateProgramme, {...telangana, enhancedNavigation: true}, "opt-in navigation");
assertValid(validateProgramme, {...telangana, enhancedNavigation: false}, "opt-out navigation");
assertInvalid(validateProgramme, {...telangana, enhancedNavigation: "true"}, "non-boolean navigation");
const invalidDuration = structuredClone(telangana);
invalidDuration.navigation.dayCount = 0;
assertInvalid(validateProgramme, invalidDuration, "zero study days");

// Retain v1 lesson validation for existing consumers.
const validLesson = {
  schemaVersion: "1.0",
  id: "representative-topic-lesson",
  programmeId: "legacy-programme",
  language: "hi",
  title: "Representative Topic Lesson",
  unit: { id: "unit-one", title: "Unit One", order: 1 },
  chapter: { id: "chapter-one", title: "Chapter One", order: 1 },
  topic: { id: "topic-one", title: "Topic One", order: 1 },
  order: 1,
  publicationStatus: "draft",
  source: { sourceType: "source-document", documentId: "sample-source" },
  blocks: [
    { type: "heading", id: "overview", order: 1, level: 2, text: "Overview" },
    { type: "paragraph", id: "overview-text", order: 2, text: "Representative source-backed lesson text." },
    {
      type: "questionGroup",
      id: "mcq-single",
      order: 3,
      questionType: "mcq",
      classification: "practice",
      answerMode: "single",
      prompt: "Select the correct option.",
      options: [
        { id: "option-a", text: "Option A" },
        { id: "option-b", text: "Option B" },
      ],
      answer: "option-a",
    },
    {
      type: "questionGroup",
      id: "mcq-multiple",
      order: 4,
      questionType: "mcq",
      classification: "practice",
      answerMode: "multiple",
      prompt: "Select all correct options.",
      options: [
        { id: "option-c", text: "Option C" },
        { id: "option-d", text: "Option D" },
      ],
      answer: ["option-c", "option-d"],
    },
    {
      type: "questionGroup",
      id: "official-pyq",
      order: 5,
      questionType: "short-answer",
      classification: "pyq",
      prompt: "Representative official previous-year question.",
      source: { sourceType: "official-pyq", documentId: "official-paper-2024" },
    },
  ],
};
assertLessonValid(validLesson, "representative valid topic-based lesson");

const noAnswerLesson = structuredClone(validLesson);
noAnswerLesson.blocks[2].answer = undefined;
delete noAnswerLesson.blocks[2].answer;
noAnswerLesson.blocks[4].explanation = undefined;
delete noAnswerLesson.blocks[4].explanation;
assertLessonValid(noAnswerLesson, "source questions without supplied answers or explanations");

const nonMcqAnswerFormats = structuredClone(validLesson);
nonMcqAnswerFormats.blocks[2] = {
  type: "questionGroup",
  id: "short-answer-array",
  order: 3,
  questionType: "short-answer",
  classification: "practice",
  prompt: "Give the key points.",
  answer: ["First point", "Second point"],
};
assertLessonValid(nonMcqAnswerFormats, "non-MCQ array answer format");

const missingFields = structuredClone(validLesson);
delete missingFields.title;
assertLessonInvalid(missingFields, "missing required lesson field");

const invalidContentModel = structuredClone(programmes.get("hindi-sahitya"));
invalidContentModel.contentModel = "calendar-based";
assertInvalid(validateProgramme, invalidContentModel, "invalid content model");

const wrongSchemaVersion = structuredClone(validLesson);
wrongSchemaVersion.schemaVersion = "99.0";
assertLessonInvalid(wrongSchemaVersion, "wrong lesson schema version");

const noMcqOptions = structuredClone(validLesson);
noMcqOptions.blocks[2].options = [];
assertLessonInvalid(noMcqOptions, "MCQ without options");

const duplicateMcqOptionIds = structuredClone(validLesson);
duplicateMcqOptionIds.blocks[2].options[1].id = duplicateMcqOptionIds.blocks[2].options[0].id;
assertLessonInvalid(duplicateMcqOptionIds, "MCQ with duplicate option IDs");

const nonexistentAnswerOption = structuredClone(validLesson);
nonexistentAnswerOption.blocks[2].answer = "not-an-option";
assertLessonInvalid(nonexistentAnswerOption, "MCQ answer referencing nonexistent option");

const repeatedAnswerOption = structuredClone(validLesson);
repeatedAnswerOption.blocks[3].answer = ["option-c", "option-c"];
assertLessonInvalid(repeatedAnswerOption, "MCQ answer repeating an option ID");

const pyqWithoutProvenance = structuredClone(validLesson);
delete pyqWithoutProvenance.blocks[4].source;
assertLessonInvalid(pyqWithoutProvenance, "PYQ without official-PYQ provenance");

const invalidSingleMcq = structuredClone(validLesson);
invalidSingleMcq.blocks[2].answer = ["option-a", "option-b"];
assertLessonInvalid(invalidSingleMcq, "single-answer MCQ with multiple correct option IDs");

console.log(`PASS: programme-config schema compiled with Ajv 8.20.0 (Draft 2020-12)`);
console.log(`PASS: lesson-content schema compiled with Ajv 8.20.0 (Draft 2020-12)`);
console.log(`PASS: ${programmePaths.length} programme configurations validated; all use v2.0 days`);
console.log("PASS: representative valid topic-based lesson; missing-answer and missing-explanation cases");
console.log("PASS: MCQ option count, answer-mode cardinality, option-ID uniqueness, and answer references");
console.log("PASS: non-MCQ answer format retained");
console.log("PASS: invalid content model, schema version, study duration, missing fields, and PYQ provenance cases");
