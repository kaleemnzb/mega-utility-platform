import { readFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";
import { validateQuestionGroupInvariants } from "../validate-question-groups.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const [config, lesson] = JSON.parse(await readFileInput());

async function readFileInput() {
  let input = "";
  process.stdin.setEncoding("utf8");
  for await (const chunk of process.stdin) input += chunk;
  return input;
}

const readJson = async (path) => JSON.parse(await readFile(path, "utf8"));
const [programmeSchema, lessonSchema] = await Promise.all([
  readJson(resolve(root, "education/shared/schemas/programme-config.schema.json")),
  readJson(resolve(root, "education/shared/schemas/lesson-content.schema.json")),
]);
const ajv = new Ajv2020({ allErrors: true, strict: true });
addFormats(ajv);
const failures = [];
for (const [schema, item, label] of [[programmeSchema, config, "Programme config"], [lessonSchema, lesson, "Lesson"]]) {
  const validate = ajv.compile(schema);
  if (validate(item)) continue;
  for (const error of validate.errors) {
    // Suppress errors from unrelated block types in the schema's oneOf.
    const match = error.instancePath.match(/^\/blocks\/(\d+)/);
    const type = match && item.blocks[match[1]]?.type;
    if (type && Object.hasOwn(lessonSchema.$defs, type) &&
        error.schemaPath.startsWith("#/$defs/") &&
        !error.schemaPath.startsWith("#/$defs/" + type + "/") &&
        !error.schemaPath.startsWith("#/$defs/sourceReference/")) continue;
    failures.push(label + " " + (error.instancePath || "/") + " " + error.message);
  }
}
if (!failures.length) {
  failures.push(...validateQuestionGroupInvariants(lesson));
  // Required text must contain more than whitespace, even where minLength is one.
  function checkText(value, path) {
    if (typeof value === "string" && value.length && !value.trim()) {
      failures.push(path + " contains only whitespace.");
    } else if (value && typeof value === "object") {
      for (const [key, child] of Object.entries(value)) {
        if (key !== "extensions") checkText(child, path + "/" + key);
      }
    }
  }
  checkText(config, "Programme");
  checkText(lesson, "Lesson");
}
if (failures.length) {
  console.error(failures.join("\n"));
  process.exitCode = 1;
}
