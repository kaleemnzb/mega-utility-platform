/* Run with: node education/shared/tests/test_study_navigation.cjs */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../assets/study-navigation.js"), "utf8");
const css = fs.readFileSync(path.join(__dirname, "../assets/study-navigation.css"), "utf8");

function fixture(reduced = false, hasSidebar = true, labels = undefined) {
    const handlers = {};
    const classes = new Set();
    const toggle = {
        hidden: true, textContent: "", attrs: {}, dataset: labels,
        setAttribute(k, v) { this.attrs[k] = v; },
        addEventListener(type, fn) { handlers["toggle:" + type] = fn; }
    };
    const dashboard = { offsetWidth: 1160, classList: {
        toggle(name, active) {
            if (active) classes.add(name); else classes.delete(name);
        },
        add(...names) { names.forEach(name => classes.add(name)); },
        remove(...names) { names.forEach(name => classes.delete(name)); }
    } };
    const panel = {
        hidden: false, inert: false, contains: node => node === panel,
        closest: () => dashboard,
        getBoundingClientRect: () => ({ height: 400 }),
        style: { setProperty() {}, removeProperty() {} },
        addEventListener(type, fn) { handlers["panel:" + type] = fn; }
    };
    const media = { matches: reduced, addEventListener(type, fn) { handlers["media:" + type] = fn; } };
    let time = 0, id = 0;
    const timers = new Map();
    const document = { activeElement: null, getElementById(name) {
        if (!hasSidebar) return null;
        return name === "gg-sidebar-toggle" ? toggle : name === "gg-days-panel" ? panel : null;
    } };
    const window = {
        matchMedia(query) {
            assert.equal(query, "(prefers-reduced-motion: reduce)");
            return media;
        },
        setTimeout(fn, delay) { timers.set(++id, {fn, at:time+delay}); return id; },
        clearTimeout(n) { timers.delete(n); }
    };
    vm.runInNewContext(source, { document, window, GyanGemAssertionRules: true });
    return { toggle, panel, media, document, classes, timers,
        fire(type) { handlers[type](); },
        advance(ms) {
            const end = time + ms;
            while (true) {
                const next = [...timers].filter(([, timer]) => timer.at <= end).sort((a,b) => a[1].at-b[1].at)[0];
                if (!next) break;
                const [n, {fn, at}] = next;
                time = at; timers.delete(n); fn();
            }
            time = end;
        }
    };
}
function shown(f) {
    assert.equal(f.panel.hidden, false);
    assert.equal(f.toggle.attrs["aria-expanded"], "true");
    assert.equal(f.toggle.textContent, "Hide study days");
    assert.equal(f.classes.has("gg-sidebar-hidden"), false);
    assert.equal(f.panel.inert, false);
    assert.equal(f.classes.has("gg-sidebar-motion"), false);
}
function hidden(f) {
    assert.equal(f.panel.hidden, true);
    assert.equal(f.toggle.attrs["aria-expanded"], "false");
    assert.equal(f.toggle.textContent, "Show study days");
    assert.equal(f.classes.has("gg-sidebar-hidden"), true);
    assert.equal(f.panel.inert, true);
    assert.equal(f.classes.has("gg-sidebar-motion"), false);
}
function moving(f, closing) {
    assert.equal(f.panel.hidden, false);
    assert.equal(f.panel.inert, closing);
    assert.equal(f.toggle.attrs["aria-expanded"], String(!closing));
    assert.equal(f.toggle.textContent, closing ? "Show study days" : "Hide study days");
    assert.equal(f.classes.has("gg-sidebar-hidden"), false);
    assert.equal(f.classes.has("gg-sidebar-motion"), true);
    assert.equal(f.classes.has("gg-sidebar-closing"), closing);
}
const d = fixture();
shown(d);
d.advance(4999); shown(d);
d.advance(1); moving(d, true);
d.advance(999); moving(d, true);
d.advance(1); hidden(d);
d.fire("toggle:click"); moving(d, false);
d.advance(1000); shown(d);
d.advance(10000); shown(d);

const manual = fixture();
manual.fire("toggle:click"); moving(manual, true);
manual.advance(250);
manual.fire("toggle:click"); moving(manual, false);
manual.advance(250);
manual.fire("toggle:click"); moving(manual, true);
manual.advance(1000); hidden(manual);
manual.fire("toggle:click"); moving(manual, false);
manual.advance(1000); shown(manual);
manual.advance(5000); shown(manual);

for (const event of ["pointerdown", "touchstart", "click", "focusin", "wheel"]) {
    const working = fixture();
    working.fire("panel:" + event);
    working.advance(6000); shown(working);
}
const focused = fixture();
focused.document.activeElement = focused.panel;
focused.advance(6000); shown(focused);

const reduced = fixture(true);
reduced.advance(4999); shown(reduced);
reduced.advance(1); hidden(reduced);
reduced.fire("toggle:click"); shown(reduced);
reduced.advance(10000); shown(reduced);

const preferenceChanged = fixture();
preferenceChanged.advance(5250); moving(preferenceChanged, true);
preferenceChanged.media.matches = true;
preferenceChanged.fire("media:change"); hidden(preferenceChanged);
preferenceChanged.advance(10000); hidden(preferenceChanged);

// School dashboards reuse the same timer/motion, with scoped accessible labels.
const school = fixture(false, true, { hideLabel: "Hide chapters", showLabel: "Show chapters" });
assert.equal(school.toggle.textContent, "Hide chapters");
school.advance(4999); assert.equal(school.toggle.textContent, "Hide chapters");
school.advance(1); assert.equal(school.toggle.textContent, "Show chapters");
assert.equal(school.panel.hidden, false); assert.equal(school.panel.inert, true);
school.advance(1000); assert.equal(school.panel.hidden, true);
school.fire("toggle:click"); assert.equal(school.toggle.textContent, "Hide chapters");
school.advance(1000); assert.equal(school.panel.hidden, false);
assert.equal(fixture(false, false).timers.size, 0);
assert.match(css, /#gg-sidebar-toggle\[aria-expanded="false"\]\s*\{[^}]*background: #ffdf57;[^}]*color: #111;/);
assert.match(css, /transition: grid-template-columns 1s ease-in-out, gap 1s ease-in-out/);
console.log("PASS: 5-second delay, 1-second transition, rapid reversal, reopening, reduced motion, interaction safety and highlighted toggle.");
