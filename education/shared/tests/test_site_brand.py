"""Regression check for the brand caption on each public static webpage."""

import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "education/shared/python"))
from gyangem_education.site_brand import STYLESHEET, TAGLINE, tagline_markup


class PublicBrandTests(unittest.TestCase):
    def test_every_public_header_has_exact_caption(self):
        pages = {p for p in ROOT.glob("*.html") if p.name != "index_backup.html"}
        pages.update((ROOT / "education").rglob("*.html"))
        sitemap = ElementTree.parse(ROOT / "sitemap.xml")
        for loc in sitemap.findall(".//{*}loc"):
            url_path = urlsplit(loc.text).path
            path = ROOT / url_path.lstrip("/")
            if url_path.endswith("/"):
                path /= "index.html"
            self.assertIn(path, pages)
        self.assertGreaterEqual(len(pages), 94)
        for path in sorted(pages):
            with self.subTest(path=path.relative_to(ROOT)):
                html = path.read_text(encoding="utf-8")
                header = re.search(r"<header\b[^>]*>[\s\S]*?</header>", html).group()
                self.assertEqual(header.count(tagline_markup()), 1)
                self.assertRegex(header, r'GyanGem<span>\.com</span></span>\s*' + re.escape(tagline_markup()))
                self.assertEqual(html.split("</head>", 1)[0].count(STYLESHEET), 1)

    def test_shared_style_keeps_caption_visible(self):
        css = (ROOT / "assets/site-brand.css").read_text(encoding="utf-8")
        self.assertIn("header .brand .brand-tag", css)
        self.assertIn("header .gg-utility-brand .brand-tag", css)
        self.assertIn("display: block;", css)
        self.assertEqual(TAGLINE, "Learn with clarity. Work with smart tools.")
