import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { runInNewContext } from "node:vm";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const data = JSON.parse(await readFile(resolve(root, "education/dyeo/content/day-43.json"), "utf8"));
const byId = new Map();
for (const part of data.parts) for (const sub of part.subsections) for (const block of sub.blocks)
    byId.set(block.id, { block, part, sub });

// Small DOM contract: execute the real generated render functions, not a
// reimplementation. Browser layout itself is not tested by this fixture.
function node(tag) {
    return {
        tagName: tag.toUpperCase(), children: [], style: {}, dataset: {},
        get childNodes() { return this.children; },
        setAttribute(name, value) { this[name] = ["start", "value"].includes(name) ? Number(value) : value; },
        appendChild(child) { this.children.push(child); return child; },
        append(value) { this.children.push(value); },
        set textContent(value) { this.children = [value]; },
        get textContent() { return this.children.map(x => typeof x === "string" ? x : x.textContent).join(""); },
    };
}
const document = { createElement: node, createTextNode: s => s };
const stylesheet = await readFile(resolve(root, "education/shared/assets/study-navigation.css"), "utf8");
assert.match(stylesheet, /\.reading-normalized :is\(p, li\)\.study-option\s*\{[^}]*text-indent:\s*0;[^}]*white-space:\s*pre-wrap;/s);

for (const folder of ["dyeo", "telangana-history-geography"]) {
    const dashboard = await readFile(resolve(root, `education/${folder}/index.html`), "utf8");
    const from = dashboard.indexOf(" function addText(");
    const to = dashboard.indexOf(" function renderReading(");
    assert.ok(from >= 0 && to > from);
    const code = dashboard.slice(from, to);
    const context = { document, dayData: data };
    runInNewContext(code, context);

    // The two actual questions shown in the user's report.
    for (const id of ["d43-b619", "d43-b628"]) {
        const parent = node("div");
        const refs = byId.get(id).block.questionGroup.sourceBlockRefs;
        context.renderDayBlocks(parent, refs, byId);
        const article = parent.children.find(c => c.tagName === "ARTICLE");
        assert.ok(article);
        const lists = article.children.filter(c => c.tagName === "OL");
        assert.deepEqual(lists.map(c => c.start), [1]);
        assert.deepEqual(lists.flatMap(c => c.children.map(li => li.value)), [1, 2, 3]);
        assert.deepEqual(lists.map(c => c.type), ["1"]);
        const choice = article.children.find(c => c.className === "study-option");
        assert.equal(choice.textContent, refs.map(r => byId.get(r).block).find(b => b.readingRole === "option").text);
        assert.equal(choice.style.whiteSpace, "pre-wrap");
        assert.equal(article.children.find(c => c.className === "study-answer").textContent,
                     refs.map(r => byId.get(r).block).find(b => b.readingRole === "answer").text);
    }

    const part = { id: "part", title: "Test" }, sub = { id: "sub" };
    const synthetic = [
        { id: "s1", type: "listItem", text: "First", list: { listId: "a", ordinal: 4, format: "upperRoman" } },
        { id: "s2", type: "listItem", text: "Second", list: { listId: "a", ordinal: 7, format: "upperRoman" } },
        { id: "s3", type: "listItem", text: "Bullet", list: { listId: "b", format: "bullet" } },
        { id: "s4", type: "listItem", text: "Letter", list: { listId: "c", ordinal: 2, format: "upperLetter" } },
        { id: "s5", type: "paragraph", text: "D. Separate option", readingRole: "option" },
    ];
    const lookup = new Map(synthetic.map(block => [block.id, { block, part, sub }]));
    const parent = node("div");
    context.renderDayBlocks(parent, synthetic.map(b => b.id), lookup);
    const roman = parent.children.find(c => c.tagName === "OL");
    assert.equal(roman.start, 4);
    assert.equal(roman.type, "I");
    assert.deepEqual(roman.children.map(c => c.value), [4, 7]);
    assert.ok(parent.children.some(c => c.tagName === "UL" && c.textContent === "Bullet"));
    assert.ok(parent.children.some(c => c.tagName === "OL" && c.type === "A" && c.start === 2));
    assert.ok(parent.children.some(c => c.className === "study-option" && c.textContent === "D. Separate option"));
    console.log(`PASS: ${folder}: actual statement MCQs, grouped ordinals, marker types and option text.`);
}
