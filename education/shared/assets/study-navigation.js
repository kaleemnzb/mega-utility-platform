/* Shared controls for generated educational pages. The script is loaded with defer. */
(function () {
    "use strict";

    if (typeof document === "undefined") return;
    const toggle = document.getElementById("gg-sidebar-toggle");
    const panel = document.getElementById("gg-days-panel");
    const dashboard = panel && panel.closest(".dashboard");
    if (toggle && panel && dashboard) {
        toggle.hidden = false;
        function setSidebar(expanded) {
            panel.hidden = !expanded;
            dashboard.classList.toggle("gg-sidebar-hidden", !expanded);
            toggle.setAttribute("aria-expanded", String(expanded));
            toggle.textContent = expanded ? "Hide study days" : "Show study days";
        }
        setSidebar(true);

        // Auto-collapse only the two-column desktop reading layout. Never
        // close an actively used day list or a list the reader reopened.
        const desktop = window.matchMedia("(min-width: 781px) and (hover: hover) and (pointer: fine)");
        let autoCollapseTimer = null;
        function cancelAutoCollapse() {
            if (autoCollapseTimer !== null) {
                window.clearTimeout(autoCollapseTimer);
                autoCollapseTimer = null;
            }
        }
        if (desktop.matches) {
            autoCollapseTimer = window.setTimeout(() => {
                autoCollapseTimer = null;
                if (desktop.matches && !panel.hidden && !panel.contains(document.activeElement)) {
                    setSidebar(false);
                }
            }, 5000);
        }
        panel.addEventListener("pointerdown", cancelAutoCollapse);
        panel.addEventListener("focusin", cancelAutoCollapse);
        panel.addEventListener("wheel", cancelAutoCollapse, { passive: true });
        toggle.addEventListener("click", () => {
            cancelAutoCollapse();
            setSidebar(panel.hidden);
        });
    }

    const topButton = document.getElementById("gg-back-to-top");
    if (topButton) {
        const updateTop = () => { topButton.hidden = window.scrollY < 500; };
        window.addEventListener("scroll", updateTop, { passive: true });
        window.addEventListener("pageshow", updateTop);
        updateTop();
        topButton.addEventListener("click", () => {
            const heading = document.querySelector("main h1");
            if (heading) {
                heading.setAttribute("tabindex", "-1");
                heading.focus({ preventScroll: true });
            }
            const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
            window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
        });
    }
})();

/* Existing full study pages already load this shared navigation asset.
   Load the independent reading aid there without regenerating those pages. */
if (typeof document !== "undefined" && !globalThis.GyanGemAssertionRules) {
    const readingAid = document.createElement("script");
    readingAid.src = "/education/shared/assets/study-assertion-rules.js";
    readingAid.defer = true;
    document.head.appendChild(readingAid);
}

