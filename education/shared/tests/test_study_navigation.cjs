/* Run with: node education/shared/tests/test_study_navigation.cjs */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../assets/study-navigation.js"), "utf8");
const css = fs.readFileSync(path.join(__dirname, "../assets/study-navigation.css"), "utf8");

function fixture(desktop = true, hasSidebar = true) {
    const handlers = {};
    const classes = new Set();
    const toggle = {
        hidden: true, textContent: "", attrs: {},
        setAttribute(k, v) { this.attrs[k] = v; },
        addEventListener(type, fn) { handlers["toggle:" + type] = fn; }
    };
    const panel = {
        hidden: false, contains: node => node === panel,
        closest: () => ({ classList: { toggle(name, active) {
            if (active) classes.add(name); else classes.delete(name);
        } } }),
        addEventListener(type, fn) { handlers["panel:" + type] = fn; }
    };
    const media = { matches: desktop };
    let time = 0, id = 0;
    const timers = new Map();
    const document = { activeElement: null, getElementById(name) {
        if (!hasSidebar) return null;
        return name === "gg-sidebar-toggle" ? toggle : name === "gg-days-panel" ? panel : null;
    } };
    const window = {
        matchMedia(query) {
            assert.equal(query, "(min-width: 781px) and (hover: hover) and (pointer: fine)");
            return media;
        },
        setTimeout(fn, delay) { timers.set(++id, {fn, at:time+delay}); return id; },
        clearTimeout(n) { timers.delete(n); }
    };
    vm.runInNewContext(source, { document, window, GyanGemAssertionRules: true });
    return { toggle, panel, media, document, classes, timers,
        fire(type) { handlers[type](); },
        advance(ms) {
            time += ms;
            for (const [n, {fn, at}] of [...timers]) if (at <= time) {
                timers.delete(n); fn();
            }
        }
    };
}
function shown(f) {
    assert.equal(f.panel.hidden, false);
    assert.equal(f.toggle.attrs["aria-expanded"], "true");
    assert.equal(f.toggle.textContent, "Hide study days");
    assert.equal(f.classes.has("gg-sidebar-hidden"), false);
}
function hidden(f) {
    assert.equal(f.panel.hidden, true);
    assert.equal(f.toggle.attrs["aria-expanded"], "false");
    assert.equal(f.toggle.textContent, "Show study days");
    assert.equal(f.classes.has("gg-sidebar-hidden"), true);
}
const d = fixture();
shown(d);
d.advance(4999); shown(d);
d.advance(1); hidden(d);
d.fire("toggle:click"); shown(d);
d.advance(10000); shown(d);

const manual = fixture();
manual.fire("toggle:click"); hidden(manual);
manual.fire("toggle:click"); shown(manual);
manual.advance(5000); shown(manual);

for (const event of ["pointerdown", "touchstart", "click", "focusin", "wheel"]) {
    const working = fixture();
    working.fire("panel:" + event);
    working.advance(5000); shown(working);
}
const focused = fixture();
focused.document.activeElement = focused.panel;
focused.advance(5000); shown(focused);

const mobile = fixture(false);
assert.equal(mobile.timers.size, 1);
mobile.advance(4999); shown(mobile);
mobile.advance(1); hidden(mobile);
mobile.fire("toggle:click"); shown(mobile);
mobile.advance(10000); shown(mobile);

const resized = fixture();
resized.media.matches = false;
resized.advance(5000); hidden(resized);

assert.equal(fixture(true, false).timers.size, 0);
assert.match(css, /#gg-sidebar-toggle\[aria-expanded="false"\]\s*\{[^}]*background: #ffdf57;[^}]*color: #111;/);
console.log("PASS: all-device 5-second collapse, manual reopening, interaction safety, mobile, resize and highlighted collapsed toggle.");
