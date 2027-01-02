/* Shared controls for generated educational pages. The script is loaded with defer. */
(function () {
    "use strict";

    if (typeof document === "undefined") return;
    // Keep the study navigation unchanged; a small separate link group
    // provides global search and the current lesson's exact search scope.
    const canonical = document.querySelector?.('link[rel="canonical"]');
    const main = document.querySelector?.("main");
    if (canonical && main) {
        const path = new URL(canonical.href).pathname;
        if (path.startsWith("/education/") && !main.querySelector("[data-gg-study-search]")) {
            const group = document.createElement("nav");
            group.setAttribute("data-gg-study-search", "");
            group.setAttribute("aria-label", "Study search");
            group.style.cssText = "display:flex;flex-wrap:wrap;gap:8px 18px;margin:0 0 12px;font-size:16px;";
            const global = document.createElement("a");
            global.href = "/search.html";
            global.textContent = "Search GyanGem";
            group.append(global);
            if (/\/(?:day|lesson)-\d+\//.test(path)) {
                const within = document.createElement("a");
                within.href = "/search.html?" + new URLSearchParams({ within: path });
                within.textContent = "Search this lesson";
                group.append(within);
            }
            main.prepend(group);
        }
    }

    const toggle = document.getElementById("gg-sidebar-toggle");
    const panel = document.getElementById("gg-days-panel");
    const dashboard = panel && panel.closest(".dashboard");
    if (toggle && panel && dashboard) {
        toggle.hidden = false;
        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
        const motionDuration = 1000;
        let expanded = true;
        let motionTimer = null;

        function finishMotion() {
            if (motionTimer !== null) {
                window.clearTimeout(motionTimer);
                motionTimer = null;
            }
            panel.hidden = !expanded;
            dashboard.classList.toggle("gg-sidebar-hidden", !expanded);
            dashboard.classList.remove("gg-sidebar-motion", "gg-sidebar-closing", "gg-sidebar-transition");
            panel.style.removeProperty("--gg-days-height");
        }

        function setSidebar(nextExpanded, animate = true) {
            if (nextExpanded === expanded && animate) return;
            expanded = nextExpanded;
            toggle.setAttribute("aria-expanded", String(expanded));
            toggle.textContent = expanded ? (toggle.dataset?.hideLabel || "Hide study days") : (toggle.dataset?.showLabel || "Show study days");
            // During the closing motion the panel is still visible but cannot receive focus.
            panel.inert = !expanded;

            if (!animate || reducedMotion.matches) {
                finishMotion();
                return;
            }

            // Set up a fresh transition from the currently settled layout.
            // If interrupted, retain the current CSS transition and reverse it.
            if (motionTimer === null) {
                panel.hidden = false;
                dashboard.classList.remove("gg-sidebar-hidden");
                panel.style.setProperty("--gg-days-height", panel.getBoundingClientRect().height + "px");
                dashboard.classList.add("gg-sidebar-motion");
                dashboard.classList.toggle("gg-sidebar-closing", expanded);
                // Commit the starting geometry before enabling the one-second transition.
                void dashboard.offsetWidth;
                dashboard.classList.add("gg-sidebar-transition");
            } else {
                window.clearTimeout(motionTimer);
            }

            dashboard.classList.toggle("gg-sidebar-closing", !expanded);
            motionTimer = window.setTimeout(finishMotion, motionDuration);
        }
        setSidebar(true, false);
        reducedMotion.addEventListener("change", () => {
            if (reducedMotion.matches && motionTimer !== null) finishMotion();
        });

        // Start once on every dashboard, regardless of viewport or input device.
        // Cancel when the reader interacts with the day list or toggle.
        let autoCollapseTimer = null;
        function cancelAutoCollapse() {
            if (autoCollapseTimer !== null) {
                window.clearTimeout(autoCollapseTimer);
                autoCollapseTimer = null;
            }
        }
        autoCollapseTimer = window.setTimeout(() => {
            autoCollapseTimer = null;
            if (expanded && !panel.contains(document.activeElement)) {
                setSidebar(false);
            }
        }, 5000);
        panel.addEventListener("pointerdown", cancelAutoCollapse);
        panel.addEventListener("touchstart", cancelAutoCollapse, { passive: true });
        panel.addEventListener("click", cancelAutoCollapse);
        panel.addEventListener("focusin", cancelAutoCollapse);
        panel.addEventListener("wheel", cancelAutoCollapse, { passive: true });
        toggle.addEventListener("click", () => {
            cancelAutoCollapse();
            setSidebar(!expanded);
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

