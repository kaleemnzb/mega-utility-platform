/* Generate a self-hosted Pagefind bundle. The package is pinned in CI. */
import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [recordsPath, outputPath, modulePath] = process.argv.slice(2);
if (!recordsPath || !outputPath || !modulePath) {
  throw new Error("Usage: node tools/build_search_index.mjs records.json output-directory pagefind-module");
}
// Resolve the explicitly installed package from the runner's temporary directory.
const pagefind = await import(pathToFileURL(modulePath).href);
const { records, titles } = JSON.parse(await fs.readFile(recordsPath, "utf8"));
const assertSuccess = (result, label) => {
  if (result.errors?.length) throw new Error(label + ": " + result.errors.join("; "));
  return result;
};
const { index } = assertSuccess(await pagefind.createIndex(), "Create search index");
if (!index || !records.length) throw new Error("Missing Pagefind index or records");
try {
  for (const record of records) {
    assertSuccess(await index.addCustomRecord(record), record.url);
  }
  await fs.mkdir(outputPath, { recursive: true });
  assertSuccess(await index.writeFiles({ outputPath: path.resolve(outputPath) }), "Write search index");
  const options = {};
  for (const record of records) {
    for (const [key, values] of Object.entries(record.filters)) {
      if (key === "Page") continue;
      options[key] ||= new Set();
      for (const value of values) options[key].add(value);
    }
  }
  const filters = Object.fromEntries(Object.entries(options).map(([key, values]) =>
    [key, Array.from(values).sort((a, b) => a.localeCompare(b, "en", { numeric: true }))]));
  await fs.writeFile(path.join(outputPath, "gg-catalog.json"), JSON.stringify({ titles, filters }), "utf8");
  await fs.access(path.join(outputPath, "pagefind.js"));
  console.log("Generated Pagefind index:", records.length, "records from", titles.length, "canonical pages");
} finally {
  if (index.deleteIndex) await index.deleteIndex();
}
