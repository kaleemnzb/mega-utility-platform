/* Scoped TG School subject controls. Approved study markup is never rewritten. */
(function () {
    "use strict";
    if (!document.querySelector(".school-page")) return;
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
