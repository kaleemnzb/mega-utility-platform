/* Scoped TG School subject controls. Approved study markup is never rewritten. */
(function () {
    "use strict";
    if (!document.querySelector(".school-page")) return;
    // Independent, vertical selection panels. The shared chapter sidebar is untouched.
    // An unselected level is the only route onward, so it never auto-collapses.
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    document.querySelectorAll("[data-school-selection]").forEach(group => {
        const toggle = group.querySelector(".school-selection-toggle");
        const panel = document.getElementById(toggle.getAttribute("aria-controls"));
        if (!panel) return;
        let expanded = true, motionTimer = null, autoTimer = null;
        toggle.hidden = false;
        function finish() {
            if (motionTimer !== null) window.clearTimeout(motionTimer);
            motionTimer = null;
            panel.hidden = !expanded;
        }
        function collapse(next) {
            if (next === expanded) return;
            if (motionTimer !== null) window.clearTimeout(motionTimer);
            if (!next && panel.contains(document.activeElement)) toggle.focus({preventScroll:true});
            // On reopening, restore the zero-height grid before transitioning back.
            if (next && panel.hidden) {
                panel.hidden = false;
                void panel.offsetHeight;
            }
            expanded = next;
            toggle.setAttribute("aria-expanded", String(expanded));
            toggle.textContent = expanded ? toggle.dataset.hideLabel : toggle.dataset.showLabel;
            panel.inert = !expanded;
            panel.classList.toggle("school-selection-collapsed", !expanded);
            if (reducedMotion.matches) finish();
            else motionTimer = window.setTimeout(finish, 1000);
        }
        function cancelAuto() {
            if (autoTimer !== null) window.clearTimeout(autoTimer);
            autoTimer = null;
        }
        if (group.dataset.autoCollapse === "true") {
            autoTimer = window.setTimeout(() => {
                autoTimer = null;
                if (expanded && !panel.contains(document.activeElement) && document.activeElement !== toggle) collapse(false);
            }, 5000);
        }
        ["pointerdown", "touchstart", "focusin", "wheel", "click"].forEach(event =>
            panel.addEventListener(event, cancelAuto, {passive:true}));
        toggle.addEventListener("focusin", cancelAuto);
        toggle.addEventListener("click", () => { cancelAuto(); collapse(!expanded); });
        reducedMotion.addEventListener("change", () => {
            if (reducedMotion.matches && motionTimer !== null) finish();
        });
    });
    const tabs = Array.from(document.querySelectorAll("[data-school-section]"));
    const editions = Array.from(document.querySelectorAll("[data-school-variant]"));
    function configure(controls, attribute, target, first, updateUrl) {
        if (!controls.length) return;
        const values = new Set(controls.map(a => a.dataset[attribute]));
        function select(value) {
            if (!values.has(value)) value = first;
            controls.forEach(a => {
                const key = a.dataset[attribute], panel = document.getElementById(target(key));
                if (!panel) return;
                panel.hidden = key !== value;
                if (key === value) a.setAttribute("aria-current", "page");
                else a.removeAttribute("aria-current");
            });
            return value;
        }
        const fromHash = () => {
            const hash = location.hash.slice(1);
            const key = controls.find(a => target(a.dataset[attribute]) === hash)?.dataset[attribute];
            return select(key || first);
        };
        controls.forEach(a => a.addEventListener("click", e => {
            if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.button !== 0) return;
            e.preventDefault();
            const value = select(a.dataset[attribute]);
            if (updateUrl) {
                const next = "#" + target(value);
                if (location.hash !== next) history.pushState(null, "", next);
                // Keep the shared study buttons accessible. The browser anchor
                // still works without JS, and all approved text remains in HTML.
            }
        }));
        window.addEventListener("popstate", fromHash);
        window.addEventListener("hashchange", fromHash);
        fromHash();
    }
    configure(tabs, "schoolSection", v => v, tabs[0]?.dataset.schoolSection, true);
    configure(editions, "schoolVariant", v => "edition-" + v, editions[0]?.dataset.schoolVariant, true);
})();
