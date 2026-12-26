/* Offline review controls. Match the live study-navigation.js Top control
 * without loading production URL-based assets into an offline preview.
 * The language links remain ordinary usable links if JS is disabled.
 */
(function () {
    "use strict";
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

    const toolbar = document.querySelector(".toolbar");
    const sections = Array.from(document.querySelectorAll("section.study-part[id]"));
    // Preserve the current study-part anchor when changing language. Do not
    // preserve pixel scroll positions: English and Telugu line heights differ.
    function updateLanguageLinks() {
        const threshold = (toolbar ? toolbar.getBoundingClientRect().bottom : 0) + 16;
        let sectionId = "";
        for (const section of sections) {
            const margin = parseFloat(window.getComputedStyle(section).scrollMarginTop) || 0;
            if (section.getBoundingClientRect().top <= Math.max(threshold, margin + 4)) sectionId = section.id;
            else break;
        }
        for (const link of document.querySelectorAll(".languages a[data-language-page]")) {
            const base = link.getAttribute("data-language-page");
            link.setAttribute("href", base + (sectionId ? "#" + encodeURIComponent(sectionId) : ""));
        }
    }
    window.addEventListener("scroll", updateLanguageLinks, { passive: true });
    window.addEventListener("pageshow", updateLanguageLinks);
    window.addEventListener("resize", updateLanguageLinks);
    updateLanguageLinks();
    for (const link of document.querySelectorAll(".languages a[data-language-page]")) {
        link.addEventListener("click", updateLanguageLinks);
    }
})();
