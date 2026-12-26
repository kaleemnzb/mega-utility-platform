/* Full-day locale links keep the corresponding study section. The native
   shared study-navigation.js continues to own the floating Top button. */
(function () {
    "use strict";
    const toolbar = document.querySelector("main > .gg-language-toolbar");
    if (!toolbar) return;
    const sections = Array.from(document.querySelectorAll("section.source-part[id]"));
    const links = toolbar.querySelectorAll("a[data-gg-language-page]");
    function update() {
        const threshold = toolbar.getBoundingClientRect().bottom + 16;
        let id = "";
        for (const part of sections) {
            const margin = parseFloat(window.getComputedStyle(part).scrollMarginTop) || 0;
            if (part.getBoundingClientRect().top <= Math.max(threshold, margin + 4)) id = part.id;
            else break;
        }
        for (const link of links) {
            link.href = link.dataset.ggLanguagePage + (id ? "#" + encodeURIComponent(id) : "");
        }
    }
    for (const event of ["scroll", "resize", "pageshow"]) window.addEventListener(event, update, {passive:true});
    for (const link of links) link.addEventListener("click", update);
    update();
})();
