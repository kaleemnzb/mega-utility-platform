import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { createHash } from "node:crypto";
import { runInNewContext } from "node:vm";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const programme = resolve(root, "education/telangana-history-geography");
const config = JSON.parse(await readFile(resolve(programme, "config.json"), "utf8"));
const dashboard = await readFile(resolve(programme, "index.html"), "utf8");
const settingsMatch = dashboard.match(/const \{sections,published,dayCount,programmeName,firstDay\}=(.+);\n const daysList=/);
assert.ok(settingsMatch, "published settings are available");
const settings = JSON.parse(settingsMatch[1]);
assert.equal(settings.dayCount, 45);
assert.equal(settings.sections.length, 7);

for (const day of config.navigation.publishedDays) {
    const number = String(day).padStart(2, "0");
    const bytes = await readFile(resolve(programme, `content/day-${number}.json`));
    const data = JSON.parse(bytes);
    assert.equal(settings.published[day].title, data.title.trim());
    assert.equal(settings.published[day].integrity, "sha256-" + createHash("sha256").update(bytes).digest("base64"));
    const html = await readFile(resolve(programme, `day-${number}/index.html`), "utf8");
    assert.equal((html.match(/id="gg-back-to-top"/g) || []).length, 1);
    assert.equal((html.match(/study-navigation\.js/g) || []).length, 1);
    assert.equal((html.match(/id="gg-content-protection-js"/g) || []).length, 1);
}
assert.equal(Object.keys(settings.published).length, 45);
assert.match(dashboard, /id="gg-sidebar-toggle"[^>]+aria-controls="gg-days-panel"[^>]+aria-expanded="true"/);
assert.match(dashboard, /id="gg-days-panel"/);
assert.match(dashboard, /button\.disabled=!published\[day\];/);
assert.match(dashboard, /id="gg-back-to-top"/);
assert.match(dashboard, /id="gg-content-protection-js"/);
const label = dashboard.match(/const dayLabel="Day "\+String\(day\)\.padStart\(2,"0"\);[\s\S]+?button\.setAttribute\("aria-label",title\?dayLabel\+" — "\+title:dayLabel\);/);
assert.ok(label);
function node() {
    return {
        children: [], attrs: {},
        appendChild(child) { this.children.push(child); },
        setAttribute(name, value) { this.attrs[name] = value; },
    };
}
for (const day of [1, 19, 45, 46]) {
    const button = node();
    runInNewContext(label[0], { day, published: settings.published, button, document: { createElement: node } });
    const dayLabel = "Day " + String(day).padStart(2, "0");
    const title = settings.published[day]?.title;
    assert.deepEqual(button.children.map(child => child.textContent), title ? [dayLabel, title] : [dayLabel]);
    assert.equal(button.attrs["aria-label"], title ? dayLabel + " — " + title : dayLabel);
}

// Run the exact shared DOM-event implementation against a minimal DOM contract.
// This verifies toggle, focus, label and scroll logic, not browser layout.
const handlers = new Map();
const windowHandlers = new Map();
const classState = new Set();
const toggle = { hidden: true, attrs: {}, setAttribute(k,v) { this.attrs[k] = v; }, addEventListener(k,v) { handlers.set("toggle:" + k, v); } };
const panel = { hidden: false, closest() { return { classList: { toggle: (key, on) => on ? classState.add(key) : classState.delete(key) } }; } };
const top = { hidden: true, addEventListener(k,v) { handlers.set("top:" + k,v); } };
let focused = false;
const heading = { setAttribute(k,v) { assert.equal(k, "tabindex"); assert.equal(v, "-1"); }, focus(o) { assert.equal(o.preventScroll, true); focused = true; } };
const doc = {
    getElementById: id => ({ "gg-sidebar-toggle": toggle, "gg-days-panel": panel, "gg-back-to-top": top })[id] || null,
    querySelector: () => heading
};
let reduced = false;
let lastScroll = null;
const win = {
    scrollY: 0,
    addEventListener(type, handler) { windowHandlers.set(type, handler); },
    matchMedia() { return { matches: reduced }; },
    scrollTo(payload) { lastScroll = { top: payload.top, behavior: payload.behavior }; }
};
const script = await readFile(resolve(root, "education/shared/assets/study-navigation.js"), "utf8");
runInNewContext(script, { document: doc, window: win });
assert.equal(toggle.hidden, false);
assert.equal(toggle.attrs["aria-expanded"], "true");
assert.equal(toggle.textContent, "Hide study days");
handlers.get("toggle:click")();
assert.equal(panel.hidden, true);
assert.equal(toggle.attrs["aria-expanded"], "false");
assert.equal(toggle.textContent, "Show study days");
assert.equal(classState.has("gg-sidebar-hidden"), true);
handlers.get("toggle:click")();
assert.equal(panel.hidden, false);
assert.equal(toggle.attrs["aria-expanded"], "true");
assert.equal(classState.has("gg-sidebar-hidden"), false);
assert.equal(top.hidden, true);
win.scrollY = 600;
windowHandlers.get("scroll")();
assert.equal(top.hidden, false);
handlers.get("top:click")();
assert.deepEqual(lastScroll, { top: 0, behavior: "smooth" });
assert.equal(focused, true);
reduced = true;
handlers.get("top:click")();
assert.deepEqual(lastScroll, { top: 0, behavior: "auto" });
win.scrollY = 0;
windowHandlers.get("scroll")();
assert.equal(top.hidden, true);

// Shared script is also safe on a standalone page without a sidebar.
runInNewContext(script, { document: { getElementById: id => id === "gg-back-to-top" ? top : null, querySelector: () => heading }, window: win });
const dyeoRoot = resolve(root, "education/dyeo");
const dyeoConfig = JSON.parse(await readFile(resolve(dyeoRoot, "config.json"), "utf8"));
const dyeoDashboard = await readFile(resolve(dyeoRoot, "index.html"), "utf8");
const dyeoSettings = JSON.parse(dyeoDashboard.match(/const \{sections,published,dayCount,programmeName,firstDay\}=(.+);\n const daysList=/)[1]);
assert.equal(dyeoSettings.dayCount, 70);
assert.equal(Object.keys(dyeoSettings.published).length, 70);
assert.match(dyeoDashboard, /id="gg-sidebar-toggle"/);
assert.match(dyeoDashboard, /href="syllabus\/"/);
for (const day of dyeoConfig.navigation.publishedDays) {
    const n = String(day).padStart(2, "0");
    const bytes = await readFile(resolve(dyeoRoot, `content/day-${n}.json`));
    assert.equal(dyeoSettings.published[day].title, JSON.parse(bytes).title.trim());
    assert.equal(dyeoSettings.published[day].integrity, "sha256-" + createHash("sha256").update(bytes).digest("base64"));
    const html = await readFile(resolve(dyeoRoot, `day-${n}/index.html`), "utf8");
    assert.equal((html.match(/study-navigation\.js/g) || []).length, 1);
    assert.equal((html.match(/id="gg-back-to-top"/g) || []).length, 1);
}
console.log("PASS: 115 day titles and integrity hashes, shared sidebar and Top controls.");
