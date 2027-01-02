const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const http = require("node:http");
const root = path.resolve(process.argv[2] || "_site");
const indexRoot = path.resolve(process.env.SEARCH_INDEX_ROOT || path.join(root, "pagefind"));
const mime = { ".html":"text/html; charset=utf-8", ".js":"text/javascript", ".mjs":"text/javascript",
  ".css":"text/css", ".json":"application/json", ".wasm":"application/wasm", ".svg":"image/svg+xml", ".png":"image/png" };
const server = http.createServer((req,res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url, "http://localhost").pathname);
    const base = pathname.startsWith("/pagefind/") ? indexRoot : root;
    let file = path.resolve(base, "." + (base === indexRoot ? pathname.slice("/pagefind".length) : pathname));
    if (!file.startsWith(base + path.sep) && file !== base) return res.writeHead(403).end();
    if (fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    res.setHeader("Content-Type", mime[path.extname(file)] || "application/octet-stream");
    fs.createReadStream(file).on("error", () => res.destroy()).pipe(res);
  } catch { res.writeHead(404).end(); }
});
(async () => {
  let browser;
  try {
    await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
    const base = "http://127.0.0.1:" + server.address().port;
    const opts = { headless: true };
    if (process.env.CHROMIUM_PATH) opts.executablePath = process.env.CHROMIUM_PATH;
    if (process.env.CHROMIUM_PATH) opts.args = ["--no-sandbox", "--disable-dev-shm-usage"];
    browser = await chromium.launch(opts);
    const context = await browser.newContext({ viewport:{ width:390, height:844 }, isMobile:true, hasTouch:true });
    const searchExternal = [], errors = [];
    await context.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin !== base && !["data:", "blob:"].includes(url.protocol)) {
        if (route.request().frame().url().includes("/search.html")) searchExternal.push(url.href);
        return route.abort();
      }
      return route.continue();
    });
    const page = await context.newPage();
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", m => { if (m.type() === "error" && page.url().includes("/search.html")) console.error("Search console:", m.text()); });
    async function waitResults() {
      try {
        await page.waitForFunction(() => /matching results? · Showing \d+/.test(document.getElementById("status").textContent), null, {timeout: 25000});
      } catch (e) { console.error("Search status:", await page.locator("#status").textContent(), "URL:", page.url()); throw e; }
      assert(await page.locator("#results li").count() > 0);
    }
    async function search(params) {
      await page.goto(base + "/search.html?" + new URLSearchParams(params));
      await waitResults();
      console.log("Search verified:", params.q || "(filters)", await page.locator("#status").textContent());
      return await page.locator("#results h2 a").evaluateAll(a => a.map(x => x.getAttribute("href")));
    }
    await page.goto(base + "/");
    await page.locator("#toolSearchInput").fill("PDF merger");
    await page.locator("#toolSearchInput").press("Enter");
    await page.waitForURL("**/search.html?*");
    await waitResults();
    console.log("Homepage search verified");
    assert((await page.locator("#results h2 a").evaluateAll(a=>a.map(x=>x.getAttribute("href")))).includes("/pdf-merger.html"));
    assert(await page.locator("#results mark").count() > 0, "Matched terms not highlighted");
    await page.locator("#query").fill("pdf megrer");
    await page.locator('#suggestions a[href="/pdf-merger.html"]').waitFor({state:"visible"});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2), "Mobile search overflow");

    const within = "/education/computer-science/day-30/";
    let links = await search({q:"De Morgan", within, type:"Notes", programme:"Computer Science"});
    assert(links.includes(within + "#part-2"), JSON.stringify(links));
    await page.locator('#results a[href="' + within + '#part-2"]').click();
    await page.locator("#part-2").waitFor({state:"visible"});
    await page.getByRole("link",{name:"Search this lesson"}).click();
    await page.locator("#scope-title").waitFor({state:"visible"});
    assert((await page.locator("#scope-title").textContent()).includes("Boolean Algebra"));
    links = await search({q:"आदिकालीन", medium:"Hindi"});
    assert(links.some(x=>x.includes("/education/hindi-sahitya/")), "Hindi search did not find Hindi content");
    links = await search({q:"aadikaal", medium:"Hindi"});
    assert(links.some(x=>x.includes("/education/hindi-sahitya/")), "Curated Hindi alias failed");
    links = await search({q:"పూర్ణ సంఖ్యలు", category:"School", class:"7", medium:"Telugu", type:"MCQ practice"});
    const target = links.find(x=>x.includes("/lesson-01/te/#mcq_practice"));
    assert(target, "Telugu MCQ section not found: " + JSON.stringify(links));
    await page.locator('#results a[href="' + target + '"]').click();
    assert(await page.locator("#mcq_practice").isVisible(), "School deep link did not reveal category");

    // Filter-only browsing and a desktop layout check.
    await page.setViewportSize({width:1366,height:900});
    links = await search({ category:"Brain Gym" });
    assert(links.some(x => x === "/brain-gym.html" || x === "/sudoku-master.html"), "Game filter-only results missing");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2), "Desktop search overflow");

    await page.goto(base + "/search.html?q=" + encodeURIComponent("<img src=x onerror=alert(1)>"));
    await page.waitForFunction(() => /No matching|matching results? · Showing/.test(document.getElementById("status").textContent));
    assert.equal(await page.locator("#results img").count(),0);
    assert.deepEqual(searchExternal, [], "Search contacted an external origin");
    assert.deepEqual(errors, [], "Uncaught browser errors");
    await context.close();
    console.log("PASS: homepage search, highlights, typo suggestions, mobile layout, scoped deep links, Hindi aliases, Telugu school class/medium/category, safe rendering and same-origin requests.");
  } finally {
    await browser?.close();
    server.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
