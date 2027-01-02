import test from "node:test";
import assert from "node:assert/strict";
import { aliasFor, normalize, suggestions, safeUrl } from "../assets/search-core.mjs";

test("Native queries, curated aliases and typo suggestions", () => {
  assert.equal(normalize("  आदिकाल  "), "आदिकाल");
  assert.equal(normalize(" పూర్ణ సంఖ్యలు "), "పూర్ణ సంఖ్యలు");
  assert.equal(aliasFor(" AADIKAAL "), "आदिकाल");
  assert.equal(aliasFor("arbitrary topic"), "");
  const titles = [
    { title: "PDF Merger" }, { title: "PDF Splitter" }, { title: "Boolean Algebra" },
    { title: "आदिकालीन हिंदी साहित्य" }, { title: "పూర్ణ సంఖ్యలు" }
  ];
  assert.equal(suggestions("pdf megrer", titles)[0].title, "PDF Merger");
  assert.equal(suggestions("aadikaal", titles)[0].title, "आदिकालीन हिंदी साहित्य");
  assert.equal(suggestions("పూర్ణ", titles)[0].title, "పూర్ణ సంఖ్యలు");
});

test("Result links must point to published, same-origin pages", () => {
  const allowed = new Set(["/lesson/"]);
  const origin = "https://www.gyangem.com";
  assert.equal(safeUrl("/lesson/#notes", allowed, origin), "/lesson/#notes");
  for (const url of ["javascript:alert(1)", "//evil.test/lesson/", "/unknown/", "/lesson/?redirect=bad", "/\\evil.test/lesson/"]) {
    assert.equal(safeUrl(url, allowed, origin), null, url);
  }
});
