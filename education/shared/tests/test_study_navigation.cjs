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

// Independent TG School class/subject panels: same elapsed timing, explicit
// no-auto-collapse until a level is selected, and isolation from study days.
const schoolSource = fs.readFileSync(path.join(__dirname, "../../student-corner/tg-school-navigation.js"),"utf8");
const schoolCss = fs.readFileSync(path.join(__dirname, "../../student-corner/student-corner.css"),"utf8");
function selectionFixture(auto, reduced=false) {
    const handlers={}, classes=new Set(), timers=new Map();
    let time=0,id=0;
    const toggle={hidden:true,textContent:"Hide classes",attrs:{"aria-expanded":"true"},
        dataset:{hideLabel:"Hide classes",showLabel:"Show classes"},
        setAttribute(k,v){this.attrs[k]=v},getAttribute(k){return k==="aria-controls"?"school-classes-panel":this.attrs[k]},
        addEventListener(k,f){handlers["toggle:"+k]=f},focus(){document.activeElement=toggle}};
    const panel={hidden:false,inert:false,offsetHeight:100,contains(n){return n===this},
        classList:{toggle(k,v){v?classes.add(k):classes.delete(k)}},
        addEventListener(k,f){handlers["panel:"+k]=f}};
    const group={dataset:{autoCollapse:String(auto)},querySelector(){return toggle}};
    const media={matches:reduced,addEventListener(n,f){handlers["media:"+n]=f}};
    const document={activeElement:null,querySelector(){return {}},querySelectorAll(q){return q==="[data-school-selection]"?[group]:[]},getElementById(){return panel}};
    const window={matchMedia(){return media},setTimeout(fn,delta){timers.set(++id,{fn,at:time+delta});return id},clearTimeout(k){timers.delete(k)}};
    vm.runInNewContext(schoolSource,{document,window});
    function advance(ms){const end=time+ms;while(true){const next=[...timers].filter(([,t])=>t.at<=end).sort((a,b)=>a[1].at-b[1].at)[0];if(!next)break;timers.delete(next[0]);time=next[1].at;next[1].fn()}time=end}
    return {toggle,panel,classes,media,document,advance,fire(k){handlers[k]()}}
}
function state(f,expanded,hidden){assert.equal(f.toggle.attrs["aria-expanded"],String(expanded));assert.equal(f.panel.hidden,hidden);assert.equal(f.panel.inert,!expanded);assert.equal(f.classes.has("school-selection-collapsed"),!expanded);assert.equal(f.toggle.textContent,expanded?"Hide classes":"Show classes")}
let sel=selectionFixture(true);sel.advance(4999);state(sel,true,false);sel.advance(1);state(sel,false,false);sel.advance(999);state(sel,false,false);sel.advance(1);state(sel,false,true);sel.fire("toggle:click");state(sel,true,false);sel.advance(1000);sel.advance(6000);state(sel,true,false);
sel=selectionFixture(false);sel.advance(12000);state(sel,true,false);sel.fire("toggle:click");sel.advance(1000);state(sel,false,true);sel.fire("toggle:click");sel.advance(1000);state(sel,true,false);
for (const event of ["pointerdown","touchstart","focusin","wheel","click"]) {sel=selectionFixture(true);sel.fire("panel:"+event);sel.advance(6000);state(sel,true,false)}
sel=selectionFixture(true);sel.fire("toggle:focusin");sel.advance(6000);state(sel,true,false);
sel=selectionFixture(true);sel.fire("toggle:click");sel.advance(250);sel.fire("toggle:click");sel.advance(250);sel.fire("toggle:click");sel.advance(1000);state(sel,false,true);
sel=selectionFixture(true);sel.document.activeElement=sel.panel;sel.fire("toggle:click");assert.equal(sel.document.activeElement,sel.toggle);sel.advance(1000);state(sel,false,true);
sel=selectionFixture(true,true);sel.advance(5000);state(sel,false,true);sel.fire("toggle:click");state(sel,true,false);
sel=selectionFixture(true);sel.advance(5250);sel.media.matches=true;sel.fire("media:change");state(sel,false,true);
assert.match(schoolCss,/school-selection-toggle\[aria-expanded="false"\][^{]*\{background:#ffdf57;color:#111/);
assert.match(schoolCss,/transition:grid-template-rows 1s ease-in-out,opacity 1s ease-in-out/);
console.log("PASS: independent selected-level timing, unselected navigation retained, manual toggles, rapid reversal, focus, reduced motion and school-specific colour.");
