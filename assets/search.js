import { aliasFor, normalize, suggestions, safeUrl } from "./search-core.mjs";

const $ = id => document.getElementById(id);
const form = $("search-form"), query = $("query"), status = $("status"), results = $("results");
const more = $("more"), suggestionBox = $("suggestion-box"), suggestionList = $("suggestions");
const controls = [...form.querySelectorAll("select[data-filter]")];
const params = new URLSearchParams(location.search);
query.value = (params.get("q") || "").slice(0, 160);
let catalog, allowed, within = "", pagefindPromise, sequence = 0, activeResults = [], shown = 0;
const PAGE_SIZE = 12;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function pathFor(value) {
  return safeUrl(value, allowed, location.origin);
}
function filters() {
  const selected = {};
  for (const c of controls) if (c.value) selected[c.dataset.filter] = c.value;
  if (within) selected.Page = within;
  return selected;
}
function updateURL() {
  const next = new URLSearchParams();
  if (query.value.trim()) next.set("q", query.value.trim());
  for (const c of controls) if (c.value) next.set(c.name, c.value);
  if (within) next.set("within", within);
  history.replaceState(null, "", location.pathname + (next.size ? "?" + next.toString() : ""));
}
function scopeLabel() {
  const title = catalog.titles.find(t => t.url === within);
  $("scope").hidden = !title;
  $("scope-title").textContent = title ? "Within: " + title.title : "";
}
function getModule() {
  if (!pagefindPromise) pagefindPromise = import("/pagefind/pagefind.js").then(async module => {
    await module.init();
    return module;
  }).catch(error => { pagefindPromise = undefined; throw error; });
  return pagefindPromise;
}
function eligibleTitles() {
  return catalog.titles.filter(t =>
    (!within || t.url === within) && controls.every(c => !c.value ||
      c.dataset.filter === "Type" || ({
        Category:t.category, Programme:t.programme, Subject:t.subject, Class:t.school_class, Medium:t.medium
      })[c.dataset.filter] === c.value));
}
function showSuggestions() {
  if (!catalog || document.activeElement !== query) return;
  suggestionList.replaceChildren();
  for (const item of suggestions(query.value, eligibleTitles())) {
    const path = pathFor(item.url);
    if (!path) continue;
    const link = element("a", item.title);
    link.href = path;
    link.append(element("small", [item.category, item.medium].filter(Boolean).join(" · ")));
    const li = element("li"); li.append(link); suggestionList.append(li);
  }
  suggestionBox.hidden = !suggestionList.children.length;
}
function hideSuggestions() { suggestionBox.hidden = true; }
function decodeEntities(text) {
  // Pagefind excerpts may contain escaped HTML entities. Decode only the
  // small harmless set here and render all content through text nodes.
  return text.replace(/&(?:amp|lt|gt|quot|apos|#39|#x27);/g, m => ({
    "&amp;":"&","&lt;":"<","&gt;":">","&quot;":'"',"&apos;":"'","&#39;":"'","&#x27;":"'"
  })[m] || m);
}
function excerptNode(excerpt) {
  const p = element("p");
  let marked = false;
  for (const part of String(excerpt || "").split(/(<mark>|<\/mark>)/gi)) {
    if (part.toLowerCase() === "<mark>") marked = true;
    else if (part.toLowerCase() === "</mark>") marked = false;
    else if (part) p.append(marked ? element("mark", decodeEntities(part)) : document.createTextNode(decodeEntities(part)));
  }
  return p;
}
function renderResult(data) {
  const href = pathFor(data.url);
  if (!href || !data.meta?.title) return null;
  const m = data.meta;
  const row = element("li");
  row.append(element("div", [m.category, m.programme, m.school_class ? "Class " + m.school_class : "", m.medium, m.kind]
    .filter(Boolean).join(" · "), "result-meta"));
  const title = element("h2");
  const a = element("a", m.title); a.href = href;
  title.append(a); row.append(title);
  if (m.section) row.append(element("div", m.section, "result-section"));
  row.append(excerptNode(data.excerpt));
  return row;
}
async function renderMore(current) {
  more.disabled = true;
  try {
    const slice = activeResults.slice(shown, shown + PAGE_SIZE);
    const data = await Promise.all(slice.map(r => r.data()));
    if (current !== sequence) return;
    for (const item of data) {
      const row = renderResult(item);
      if (row) results.append(row);
    }
    shown += slice.length;
    more.hidden = shown >= activeResults.length;
    status.textContent = activeResults.length + " matching " + (activeResults.length === 1 ? "result" : "results") +
      " · Showing " + results.children.length;
  } finally {
    if (current === sequence) more.disabled = false;
  }
}
function alternativeLabel(text, alternatives = []) {
  const target = $("correction");
  target.replaceChildren(element("p", text));
  for (const suggestion of alternatives) {
    const a = element("a", suggestion.title);
    a.href = pathFor(suggestion.url);
    if (a.getAttribute("href")) {
      target.append(a, element("span", " · "));
    }
  }
  if (target.lastChild?.tagName === "SPAN") target.lastChild.remove();
  target.hidden = false;
}
async function runSearch() {
  if (!catalog) return;
  const current = ++sequence;
  const q = query.value.trim().normalize("NFC").slice(0, 160);
  const selected = filters();
  results.replaceChildren(); activeResults = []; shown = 0; more.hidden = true; more.disabled = false;
  $("correction").hidden = true;
  hideSuggestions();
  updateURL();
  if (!q && !Object.keys(selected).some(k => k !== "Page")) {
    status.textContent = within ? "Enter a term to search within this lesson." : "Enter a search term or choose a filter.";
    return;
  }
  status.textContent = "Searching…";
  try {
    const engine = await getModule();
    let response = await engine.search(q || null, { filters: selected });
    if (current !== sequence) return;
    const alias = aliasFor(q);
    if (!response.results.length && alias && normalize(alias) !== normalize(q)) {
      response = await engine.search(alias, { filters: selected });
      if (current !== sequence) return;
      if (response.results.length) alternativeLabel("Showing results for “" + alias + "”.");
    }
    activeResults = response.results;
    if (activeResults.length) {
      await renderMore(current);
    } else {
      status.textContent = "No matching results. Try another term or remove a filter.";
      const alternatives = suggestions(q, eligibleTitles());
      if (alternatives.length) alternativeLabel("Did you mean one of these pages?", alternatives);
    }
  } catch (error) {
    if (current !== sequence) return;
    status.textContent = "Search could not load. Please retry, or browse using the navigation above.";
    more.hidden = true;
    console.error("GyanGem search failed", error);
  }
}
form.addEventListener("submit", e => { e.preventDefault(); runSearch(); });
query.addEventListener("input", showSuggestions);
query.addEventListener("focus", showSuggestions);
query.addEventListener("keydown", e => {
  if (e.key === "Escape") hideSuggestions();
  if (e.key === "ArrowDown" && !suggestionBox.hidden) {
    e.preventDefault(); suggestionList.querySelector("a")?.focus();
  }
});
suggestionBox.addEventListener("keydown", e => {
  if (e.key === "Escape") { hideSuggestions(); query.focus(); }
});
document.addEventListener("focusin", e => {
  if (e.target !== query && !suggestionBox.contains(e.target)) hideSuggestions();
});
document.addEventListener("pointerdown", e => {
  if (e.target !== query && !suggestionBox.contains(e.target)) hideSuggestions();
});
for (const c of controls) c.addEventListener("change", runSearch);
$("clear").addEventListener("click", () => {
  for (const c of controls) c.value = "";
  runSearch();
});
$("clear-scope").addEventListener("click", () => { within = ""; scopeLabel(); runSearch(); });
more.addEventListener("click", async () => {
  try { await renderMore(sequence); }
  catch { status.textContent = "Unable to load more results. Try again."; }
});

async function start() {
  try {
    const response = await fetch("/pagefind/gg-catalog.json");
    if (!response.ok) throw new Error("Catalogue unavailable");
    catalog = await response.json();
    allowed = new Set(catalog.titles.map(t => t.url));
    for (const c of controls) {
      for (const value of catalog.filters[c.dataset.filter] || []) {
        const option = element("option", c.dataset.filter === "Class" ? "Class " + value : value);
        option.value = value; c.append(option);
      }
      c.value = params.get(c.name) || "";
      if (c.selectedIndex === -1) c.value = "";
    }
    if (allowed.has(params.get("within"))) within = params.get("within");
    scopeLabel();
    runSearch();
  } catch (error) {
    status.textContent = "Search could not load. Please refresh, or browse using the navigation above.";
    console.error("GyanGem search catalogue failed", error);
  }
}
start();
