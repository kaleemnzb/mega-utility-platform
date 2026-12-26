const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const script = fs.readFileSync(path.join(__dirname, "preview-navigation.js"), "utf8");
function setup({ reducedMotion = false, margin = "128px" } = {}) {
    const windowListeners = {};
    const buttonListeners = {};
    const heading = {
        setAttribute(k, v) { this[k] = v; },
        focus(options) { this.preventScroll = options.preventScroll; }
    };
    const button = { hidden: true, addEventListener(k, fn) { buttonListeners[k] = fn; } };
    const links = ["en.html", "te.html"].map(base => ({
        href: base, getAttribute() { return base; },
        setAttribute(k, v) { this[k] = v; },
        addEventListener(k, fn) { this[k] = fn; }
    }));
    const sections = [300, 1000, 2000].map((offset, i) => ({
        id: "part-" + (i + 1), offset,
        getBoundingClientRect() { return { top: this.offset - window.scrollY }; }
    }));
    const window = {
        scrollY: 0, scrollTo(options) { this.scrolled = options; },
        addEventListener(k, fn) { (windowListeners[k] ||= []).push(fn); },
        matchMedia() { return { matches: reducedMotion }; },
        getComputedStyle() { return { scrollMarginTop: margin }; }
    };
    const document = {
        getElementById(id) { return id === "gg-back-to-top" ? button : null; },
        querySelector(q) { return q === "main h1" ? heading : { getBoundingClientRect() { return { bottom: 75 }; } }; },
        querySelectorAll(q) { return q.startsWith("section") ? sections : links; }
    };
    vm.runInNewContext(script, { window, document });
    const fire = event => (windowListeners[event] || []).forEach(fn => fn());
    const scroll = y => { window.scrollY = y; fire("scroll"); };
    return { window, heading, button, buttonListeners, links, scroll, fire };
}

test("Top matches the live threshold, scrolling and focus behavior", () => {
    const state = setup();
    assert.equal(state.button.hidden, true);
    state.scroll(499);
    assert.equal(state.button.hidden, true);
    state.scroll(500);
    assert.equal(state.button.hidden, false);
    state.buttonListeners.click();
    assert.equal(state.window.scrolled.top, 0);
    assert.equal(state.window.scrolled.behavior, "smooth");
    assert.equal(state.heading.tabindex, "-1");
    assert.equal(state.heading.preventScroll, true);
    state.scroll(0);
    assert.equal(state.button.hidden, true);
    state.window.scrollY = 600;
    state.fire("pageshow");
    assert.equal(state.button.hidden, false);
});
test("Top respects reduced motion", () => {
    const state = setup({ reducedMotion: true });
    state.buttonListeners.click();
    assert.equal(state.window.scrolled.behavior, "auto");
});
test("English and Telugu links maintain the current section in either direction", () => {
    const state = setup();
    assert.deepEqual(state.links.map(a => a.href), ["en.html", "te.html"]);
    state.scroll(872); // Part 2 aligned to its CSS scroll margin (128px).
    assert.deepEqual(state.links.map(a => a.href), ["en.html#part-2", "te.html#part-2"]);
    state.window.scrollY = 1900;
    state.links[0].click(); // Refresh even before the pending scroll event.
    assert.deepEqual(state.links.map(a => a.href), ["en.html#part-3", "te.html#part-3"]);
    state.scroll(0);
    assert.deepEqual(state.links.map(a => a.href), ["en.html", "te.html"]);
});
test("Mobile anchor margin retains the intended section", () => {
    const state = setup({ margin: "160px" });
    state.window.scrollY = 840;
    state.fire("resize");
    assert.deepEqual(state.links.map(a => a.href), ["en.html#part-2", "te.html#part-2"]);
});
