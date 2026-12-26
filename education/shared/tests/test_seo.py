"""SEO regression checks for every published day, dashboard and syllabus."""
import json
import re
import sys
import unicodedata
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "education/shared/python"))
from gyangem_education.seo import (adjacent_day_navigation, day_metadata, json_ld,
                                    _CS_DETAILS)

EDUCATION = ROOT / "education"


def metadata(page):
    head = page.split("</head>", 1)[0]
    title, = re.findall(r"<title>([^<]*)</title>", head)
    desc, = re.findall(r'<meta name="description" content="([^"]*)">', head)
    canonical, = re.findall(r'<link rel="canonical" href="([^"]*)">', head)
    og_title, = re.findall(r'<meta property="og:title" content="([^"]*)">', head)
    og_desc, = re.findall(r'<meta property="og:description" content="([^"]*)">', head)
    og_url, = re.findall(r'<meta property="og:url" content="([^"]*)">', head)
    payload, = re.findall(r'<script type="application/ld\+json">(.*?)</script>', head, re.S)
    assert title == og_title and desc == og_desc and canonical == og_url
    assert '<meta name="robots" content="index,follow,max-image-preview:large">' in head
    result = json.loads(payload)
    assert result["@context"] == "https://schema.org"
    nodes = {n["@type"]: n for n in result["@graph"]}
    return unescape(title), unescape(desc), unescape(canonical), nodes


class SEOTests(unittest.TestCase):
    def test_all_published_pages(self):
        locations = {x.text for x in ET.parse(ROOT / "sitemap.xml").findall(".//{*}loc")}
        titles, descriptions, canonicals = set(), set(), set()
        programmes = [json.loads(f.read_bytes()) for f in EDUCATION.glob("*/config.json")]
        seen = 0
        for cfg in programmes:
            if cfg.get("publicationStatus") != "active" or cfg.get("contentModel") != "day-based":
                continue
            folder = ROOT / cfg["contentDirectory"].rstrip("/").rsplit("/", 1)[0]
            base = cfg["baseUrl"]
            days = sorted(cfg["navigation"]["publishedDays"])
            pages = [(folder / "index.html", base, None)]
            if cfg.get("syllabusPath") == "syllabus/":
                pages.append((folder / "syllabus/index.html", base + "syllabus/", None))
            for day in days:
                route = cfg["navigation"]["dayRoutePattern"].format(day=day)
                pages.append((folder / route / "index.html", base + route, day))
            for path, expected, day in pages:
                with self.subTest(path=path.relative_to(ROOT)):
                    html = path.read_text(encoding="utf-8")
                    title, desc, canonical, nodes = metadata(html)
                    self.assertTrue(title.strip() and desc.strip())
                    self.assertEqual(canonical, expected)
                    self.assertIn(canonical, locations)
                    self.assertNotIn(canonical, canonicals)
                    self.assertNotIn(title, titles)
                    self.assertNotIn(desc, descriptions)
                    canonicals.add(canonical); titles.add(title); descriptions.add(desc)
                    trail = nodes["BreadcrumbList"]["itemListElement"]
                    self.assertEqual([n["position"] for n in trail], list(range(1, len(trail)+1)))
                    self.assertEqual(trail[-1]["item"], canonical)
                    self.assertTrue(all(n["item"] in locations for n in trail))
                    if day is None:
                        self.assertEqual(nodes["CollectionPage"]["url"], canonical)
                        self.assertNotIn("Article", nodes)
                        continue
                    data = json.loads((folder / f"content/day-{day:02d}.json").read_bytes())
                    self.assertEqual(nodes["Article"]["headline"], f"Day {day:02d}: {data['title']}")
                    self.assertEqual(nodes["Article"]["mainEntityOfPage"]["@id"], canonical)
                    self.assertEqual(nodes["WebPage"]["url"], canonical)
                    self.assertEqual(nodes["WebPage"]["description"], desc)
                    self.assertEqual(nodes["Article"]["inLanguage"], cfg["language"])
                    self.assertNotIn("datePublished", nodes["Article"])
                    self.assertNotIn("PYQs", desc)
                    pos = days.index(day)
                    links = re.findall(r'<a class="gg-(?:previous|next)-day" href="([^"]+)">', html)
                    expected_links = [base + cfg["navigation"]["dayRoutePattern"].format(day=days[i])
                                      for i in (pos-1, pos+1) if 0 <= i < len(days)]
                    self.assertEqual([urljoin(canonical, href) for href in links], expected_links)
                    self.assertTrue(all(url in locations for url in expected_links))
                    self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
                    seen += 1
        self.assertGreaterEqual(seen, 175)

    def test_cs_description_topics_exist_in_visible_source(self):
        folder = EDUCATION / "computer-science"
        def norm(value):
            return re.sub(r"[^\w*+]+", " ", unicodedata.normalize("NFKC", value).casefold().replace("’", "'"))
        for p in sorted((folder / "content").glob("day-*.json")):
            data = json.loads(p.read_bytes())
            corpus = norm(json.dumps(data["parts"], ensure_ascii=False))
            for phrase in re.split(r", | and ", _CS_DETAILS[data["title"]]):
                with self.subTest(day=data["day"], phrase=phrase):
                    self.assertIn(norm(phrase), corpus)

    def test_future_and_sparse_publication(self):
        cfg = {"id": "art", "displayName": "Art & Design", "language": "en",
               "navigation": {"dayCount": 9, "publishedDays": [6, 2, 9],
                              "dayRoutePattern": "day-{day:02d}/"}}
        title, desc = day_metadata({"day": 6, "title": "Colour Theory", "tabs": {}}, cfg)
        self.assertIn("Colour Theory", title)
        self.assertIn("Art & Design", title)
        self.assertNotIn("MCQs", desc)
        nav = adjacent_day_navigation(cfg, 6)
        self.assertIn('href="../day-02/"', nav)
        self.assertIn('href="../day-09/"', nav)
        self.assertNotIn('day-05/', nav)
        self.assertNotIn("Previous day", adjacent_day_navigation(cfg, 2))
        self.assertNotIn("Next day", adjacent_day_navigation(cfg, 9))
        cfg["navigation"]["publishedDays"] = [6]
        self.assertEqual(adjacent_day_navigation(cfg, 6), "")

    def test_hindi_and_safe_json(self):
        cfg = {"id": "hindi-sahitya", "displayName": "Hindi Sahitya", "language": "hi",
               "navigation": {"dayCount": 60}}
        title, description = day_metadata({"day": 1, "title": "आदिकाल"}, cfg)
        self.assertIn("आदिकाल", title)
        self.assertIn("हिंदी साहित्य", description)
        hostile = "</script><script>alert(1)</script> & \u2028"
        markup = json_ld({"@type": "Article", "headline": hostile})
        self.assertEqual(markup.count("</script>"), 1)
        self.assertNotIn("<script>alert", markup)
        self.assertEqual(json.loads(markup.split(">", 1)[1].rsplit("<", 1)[0])["@graph"][0]["headline"], hostile)


if __name__ == "__main__":
    unittest.main()
