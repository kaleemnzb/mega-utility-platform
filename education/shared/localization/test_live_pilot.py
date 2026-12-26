"""Regression checks for the website-only Day 1 trial."""
import json
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

from preview import HERE, EDUCATION, load_preview, visible
from render_live_pilot import render_live
from gyangem_education.day_v2 import render_day
from render_dashboard import render_dashboard


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
    def elements(self, tag, **terms):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in terms.items())]


class LivePilotTests(unittest.TestCase):
    def samples(self):
        for path in sorted((HERE / "samples").glob("*.json")):
            m = json.loads(path.read_bytes())
            p = EDUCATION / m["programme"]
            yield m, p, json.loads((p / "config.json").read_bytes())

    def test_generated_routes_anchors_controls_and_seo(self):
        sitemap = {n.text for n in ET.parse(EDUCATION.parent / "sitemap.xml").findall(".//{*}loc")}
        for sample, programme, config in self.samples():
            versions, count = load_preview(sample)
            self.assertEqual(len(versions["te"]), count)
            data = json.loads((programme / "content/day-01.json").read_bytes())
            en = (programme / "day-01/index.html").read_text()
            te = (programme / "day-01/te/index.html").read_text()
            self.assertEqual(render_day(data, config), en)
            self.assertEqual(render_live(sample), te)
            base = config["baseUrl"] + "day-01/"
            self.assertIn(base, sitemap)
            self.assertNotIn(base + "te/", sitemap)
            ids = []
            for lang, html, url in (("en", en, base), ("te", te, base + "te/")):
                h = Page(html)
                self.assertEqual(h.elements("html")[0]["lang"], lang)
                self.assertEqual(h.elements("link", rel="canonical")[0]["href"], url)
                self.assertEqual(h.elements("meta", name="robots")[0]["content"],
                                 "noindex,follow" if lang == "te" else "index,follow,max-image-preview:large")
                self.assertEqual(len(h.elements("button", id="gg-back-to-top")), 1)
                self.assertIn("study-navigation.js", html)
                self.assertIn("study-language.js", html)
                links = [a for a in h.elements("a") if "data-gg-language-page" in a]
                self.assertEqual(len(links), 2)
                self.assertEqual([a["lang"] for a in links if a.get("aria-current") == "page"], [lang])
                for link in links:
                    self.assertTrue((EDUCATION.parent / link["href"].lstrip("/") / "index.html").is_file())
                ids.append({a["id"] for a in h.elements("section") if a.get("id", "").startswith("part-")})
                self.assertEqual(len(h.elements("h1")), 1)
            self.assertEqual(ids[0], ids[1])
            self.assertEqual(len(ids[0]), len(data["parts"]))
            self.assertNotIn("/ads/ads.js", te)
            self.assertIn("/ads/ads.js", en)
            self.assertIn("↑</span> పైకి", te)
            self.assertNotIn("DAY COMPLETION AUDIT", en)
            self.assertNotIn("Coverage Audit (Part", en)
            self.assertNotIn("thequint.com", te)

    def test_dashboard_and_unchanged_other_days(self):
        for sample, programme, config in self.samples():
            dashboard = (programme / "index.html").read_text()
            self.assertEqual(dashboard, render_dashboard(config, EDUCATION.parent))
            self.assertIn('id="gg-dashboard-language"', dashboard)
            self.assertIn("languageBar.hidden=selectedDay!==1", dashboard)
            for day in config["navigation"]["publishedDays"]:
                if day == 1:
                    continue
                data = json.loads((programme / f"content/day-{day:02d}.json").read_bytes())
                page = render_day(data, config)
                self.assertEqual(page, (programme / f"day-{day:02d}/index.html").read_text())
                self.assertNotIn("gg-language-toolbar", page)
                self.assertFalse((programme / f"day-{day:02d}/te/index.html").exists())

    def test_fail_closed_for_stale_or_non_telugu(self):
        for sample, programme, config in self.samples():
            source = json.loads((programme / "content/day-01.json").read_bytes())
            with self.assertRaises(ValueError):
                render_day(source, config, locale="te")
            sample["sourceBlob"] = "0" * 40
            with self.assertRaises(ValueError):
                render_live(sample)

    def test_reviewed_source_changes_are_synchronized(self):
        for sample, programme, _ in self.samples():
            data = json.loads((programme / "content/day-01.json").read_bytes())
            blocks = {b["id"]: b for part in data["parts"] for sub in part["subsections"] for b in sub["blocks"]}
            for block_id in sample["reviewedHiddenSourceBlocks"]:
                self.assertFalse(visible(blocks[block_id]))
                self.assertNotIn(block_id, sample["blocks"])
            if sample["programme"] == "telangana-history-geography":
                for n in (996, 1003, 1010, 1017, 1024):
                    refs = blocks[f"d1-b{n}"]["source"]["evidenceRefs"]
                    self.assertTrue(refs)
                    self.assertTrue(all(visible(blocks[r]) for r in refs))
            if sample["programme"] == "dyeo":
                for n, last in ((285, 286), (404, 412), (415, 422), (715, 717), (939, 945)):
                    self.assertEqual(blocks[f"d1-b{n}"]["questionGroup"]["sourceBlockRefs"][-1], f"d1-b{last}")
                self.assertIn("sole driving force", blocks["d1-b363"]["text"])
                self.assertIn("language acquired", blocks["d1-b408"]["text"])
                for n in (763, 770, 777, 784, 791, 798, 805, 812, 819, 826, 833, 840):
                    self.assertIn("Explanation:", blocks[f"d1-b{n}"]["text"])
                    self.assertIn("వివరణ:", sample["blocks"][f"d1-b{n}"])


if __name__ == "__main__":
    unittest.main()
