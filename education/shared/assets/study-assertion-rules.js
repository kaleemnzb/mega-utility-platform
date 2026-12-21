/* Study reading aid: preserve the source's own assertion–reason answer codes.
   Do not repeat the codes per question or assume a universal A/B/C/D mapping. */
(function () {
    "use strict";

    if (globalThis.GyanGemAssertionRules) return;

    const RULE_BOX = "gg-assertion-rules";
    const statement = /^\s*(?:(?:question\s*\d+|q\s*\d+|\d+)[.):–—-]?\s*)?assertion\s*(?:\(\s*A\s*\))?\s*[:–—-]/i;
    const reason = /^\s*(?:(?:question\s*\d+|q\s*\d+|\d+)[.):–—-]?\s*)?reason\s*(?:\(\s*R\s*\))?\s*[:–—-]/i;
    const answer = /^\s*(?:correct\s+)?answer\s*[:–—-]/i;
    const direction = /^(?:(?:for (?:questions?\b[^\n]{0,55}|these questions|the questions below)[, ]+)?(?:use|apply|select|choose)\s+(?:the\s+|this\s+|these\s+|one\s+)?[^?\n]{0,75}\b(?:options?|codes?)\b[^?\n]{0,55}[:.]?\s*|directions?\s*[:–—-]\s*[^?\n]{0,100}\b(?:options?|codes?)\b[^?\n]{0,40})$/i;
    const heading = /^(?:(?:section\s+[a-z0-9]+|\d+|[ivx]+|[a-z])\s*[.):–—-]\s*)?assertion\s*[-–—/]\s*reason(?:\s+(?:questions?|traps?|mcqs?|type questions?|with answers))?\s*[:.]?$/i;
    const choice = /^\s*(?:\(([A-D])\)|([A-D])\s*[.:)–—-])\s*(.+?)\s*$/i;

    function lines(node) {
        const items = ["UL", "OL"].includes(node.tagName) ? Array.from(node.children) : [node];
        return items.flatMap(item => item.textContent.trim().split(/\r?\n/).map(t => t.trim()).filter(Boolean));
    }

    // Atomic source blocks. Never descend into tables, navigation, ads,
    // or an already-highlighted box; only the educational reading containers.
    function readingUnits(root) {
        const units = [];
        function visit(parent) {
            for (const node of parent.children) {
                if (node.classList.contains(RULE_BOX)) {
                    units.push({node, text: [], barrier: true});
                } else if (/^(P|H[2-6]|UL|OL)$/.test(node.tagName)) {
                    if (node.textContent.trim()) units.push({node, text: lines(node)});
                } else if (node.classList.contains("question") ||
                           node.classList.contains("question-item") ||
                           node.classList.contains("source-part") ||
                           node.classList.contains("source-subsection")) {
                    visit(node);
                } else if (node.classList.contains("source-table-wrap") ||
                           node.classList.contains("table-scroll")) {
                    units.push({node, text: [], barrier: true, assertionTable: isAssertionTable(Array.from(node.querySelector("tr")?.children || []).map(cell => cell.textContent))});
                }
            }
        }
        visit(root);
        return units;
    }

    // Accept only an entire explicit four-choice truth/explanation legend.
    // Letter meanings deliberately come from the existing source; variants
    // such as "D. Both are false" must be retained unchanged.
    function isLegend(rows) {
        if (rows.length !== 4) return false;
        const matches = rows.map(row => choice.exec(row));
        if (matches.some(m => !m)) return false;
        if (matches.map(m => (m[1] || m[2]).toUpperCase()).join("") !== "ABCD") return false;
        const descriptions = matches.map(m => m[3]);
        return descriptions.every(t => /\b(?:true|false|correct|incorrect)\b/i.test(t)) &&
            descriptions.some(t => /\b(?:assertion|reason|A|R)\b/i.test(t)) &&
            descriptions.some(t => /\b(?:both|assertion|reason)\b/i.test(t));
    }

    function isAssertionTable(headers) {
        return headers.some(t => /^\s*assertion(?:\s*\(A\))?\s*$/i.test(t)) &&
               headers.some(t => /^\s*reason(?:\s*\(R\))?\s*$/i.test(t));
    }

    function followingAssertionQuestion(units, start) {
        let hasAssertion = false;
        for (let i = start; i < Math.min(start + 5, units.length); i++) {
            const unit = units[i];
            if (unit.barrier) return unit.assertionTable && i === start ? i : -1;
            for (const line of unit.text) {
                if (answer.test(line) || /^\s*explanation\s*:/i.test(line)) return -1;
                if (statement.test(line)) hasAssertion = true;
                if (hasAssertion && reason.test(line)) return start;
            }
        }
        return -1;
    }

    // Shared by the source-data projection and the rendered DOM. Both use
    // the same strict detection; neither guesses an answer code.
    function findAssertionRuleRuns(units) {
        const runs = [];
        for (let i = 0; i < units.length; i++) {
            const first = units[i];
            if (first.barrier) continue;
            // The introduction may be a separate paragraph or the first line
            // of a multiline source paragraph with its four codes.
            const introHere = direction.test(first.text[0] || "");
            const previousIsHeading = i > 0 && !units[i - 1].barrier &&
                heading.test(units[i - 1].text.join(" "));
            if (!introHere && !previousIsHeading) continue;
            let rows = introHere ? first.text.slice(1) : first.text.slice();
            let end = i;
            while (rows.length < 4 && end + 1 < units.length && end - i < 4) {
                const next = units[end + 1];
                if (next.barrier || !next.text.length || !choice.test(next.text[0])) break;
                rows = rows.concat(next.text);
                end++;
            }
            const following = followingAssertionQuestion(units, end + 1);
            if (!isLegend(rows) || following < 0) continue;
            runs.push({start:i,end,following,introHere,headingIndex:previousIsHeading ? i-1 : -1});
            i=end;
        }
        return runs;
    }

    function highlightAssertionRules(root) {
        const units = readingUnits(root);
        let boxes = 0;
        for (const run of findAssertionRuleRuns(units)) {
            const {start:i,end,introHere}=run;
            const nodes = units.slice(i, end + 1).map(unit => unit.node);
            const parent = nodes[0].parentElement;
            if (!parent) continue;
            // A source list or paragraph is moved only in its entirety, and
            // only when the source nodes are consecutive siblings. Nothing
            // else is hidden, copied, reordered, or removed.
            if (!nodes.every((node, index) => node.parentElement === parent &&
                (!index || nodes[index - 1].nextElementSibling === node))) continue;

            const box = document.createElement("aside");
            box.className = RULE_BOX;
            box.setAttribute("aria-label", "Assertion–Reason answer codes");
            const inQuestion = parent.classList.contains("question") || parent.classList.contains("question-item");
            if (inQuestion && !nodes[nodes.length - 1].nextElementSibling && parent.parentElement) {
                // The importer sometimes attached the shared directions to
                // the tail of the previous question. Lift the whole tail out,
                // so the directions are a separate box before the next card.
                const previous = nodes[0].previousElementSibling;
                const sectionHeading = previous && heading.test(previous.textContent.trim()) ? previous : null;
                const destination = parent.parentElement;
                const anchor = parent.nextElementSibling;
                if (sectionHeading) {
                    sectionHeading.classList.add("gg-assertion-set-heading");
                    destination.insertBefore(sectionHeading, anchor);
                }
                destination.insertBefore(box, anchor);
            } else {
                parent.insertBefore(box, nodes[0]);
            }
            if (introHere) nodes[0].classList.add("gg-assertion-rules-intro");
            for (const node of nodes) box.appendChild(node);
            if (inQuestion && !parent.children.length) parent.remove();
            boxes++;
        }
        return boxes;
    }

    const api = {highlightAssertionRules, findAssertionRuleRuns, isAssertionTable};
    if (typeof module === "object" && module.exports) module.exports = api;
    globalThis.GyanGemAssertionRules = api;
    if (typeof document === "undefined" || typeof document.getElementById !== "function") return;
    const dashboardReading = document.getElementById("readingBody");
    if (dashboardReading) {
        // Also supports existing dashboards loading the asset through the
        // shared navigation script. A rebuilt dashboard calls the aid directly.
        const update = () => highlightAssertionRules(dashboardReading);
        update();
        new MutationObserver(update).observe(dashboardReading, {childList:true});
    } else {
        for (const part of document.querySelectorAll(".source-part")) highlightAssertionRules(part);
    }
})();
