import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { runInNewContext } from "node:vm";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const programme = resolve(root, "education/telangana-history-geography");
const config = JSON.parse(await readFile(resolve(programme, "config.json"), "utf8"));
assert.equal(config.contentProtection, true);
const paths = ["index.html", ...config.navigation.publishedDays.map(day =>
  `day-${String(day).padStart(2, "0")}/index.html`)].map(path => resolve(programme, path));
assert.equal(paths.length, 46);
const dyeo = resolve(root, "education/dyeo");
const dyeoConfig = JSON.parse(await readFile(resolve(dyeo, "config.json"), "utf8"));
assert.equal(dyeoConfig.contentProtection, true);
paths.push(...["index.html", "syllabus/index.html", ...dyeoConfig.navigation.publishedDays.map(day =>
  `day-${String(day).padStart(2, "0")}/index.html`)].map(path => resolve(dyeo, path)));
assert.equal(paths.length, 118);

class Element {
  constructor({ editable = false, control = false } = {}) {
    this.isContentEditable = editable;
    this.control = control;
  }
  closest(selector) {
    assert.equal(selector, "input, textarea, select");
    return this.control ? this : null;
  }
}

for (const path of paths) {
  const html = await readFile(resolve(programme, path), "utf8");
  const css = [...html.matchAll(/<style id="gg-content-protection-css">([\s\S]*?)<\/style>/g)];
  const js = [...html.matchAll(/<script id="gg-content-protection-js">([\s\S]*?)<\/script>/g)];
  assert.equal(css.length, 1, path);
  assert.match(css[0][1], /user-select: none/);
  assert.match(css[0][1], /-webkit-touch-callout: none/);
  assert.match(css[0][1], /user-select: text/);
  assert.equal(js.length, 1, path);
  const handlers = new Map();
  const document = {
    addEventListener(type, handler, options) {
      assert.equal(options.capture, true);
      assert.ok(!handlers.has(type));
      handlers.set(type, handler);
    }
  };
  // Execute the exact emitted script against a minimal event-target contract.
  // This intentionally does not claim real browser clipboard/selection testing.
  runInNewContext(js[0][1], { document, Element });
  assert.deepEqual([...handlers.keys()], ["contextmenu", "selectstart", "copy"]);
  for (const handler of handlers.values()) {
    for (const [target, expected] of [
      [new Element(), true],
      [new Element({ control: true }), false],
      [new Element({ editable: true }), false],
      [document, true],
    ]) {
      let cancelled = false;
      handler({ target, preventDefault() { cancelled = true; } });
      assert.equal(cancelled, expected, path);
    }
  }
}
console.log(`PASS: protection emitted once and handlers validated on all ${paths.length} DyEO and Telangana study pages.`);
