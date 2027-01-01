"""Guard the published sitemap, semantic headings and pinned local dependencies."""
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin, unquote
from xml.etree import ElementTree
import base64
import hashlib
import json
import unittest

ROOT = Path(__file__).resolve().parents[3]
ORIGIN = "https://www.gyangem.com/"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.in_title = False
        self.meta = {}
        self.canonicals = []
        self.h1 = 0
        self.scripts = []
        self.references = []
        self.lang = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title": self.in_title = True
        if tag == "html": self.lang = a.get("lang")
        if tag == "h1": self.h1 += 1
        if tag == "meta" and a.get("name"): self.meta[a["name"]] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical": self.canonicals.append(a.get("href"))
        if tag == "script" and a.get("src"): self.scripts.append(a)
        attr = "href" if tag in ("a", "link") else "src" if tag in ("script", "img", "source", "audio", "video", "iframe", "embed") else "data" if tag == "object" else None
        if attr and a.get(attr): self.references.append(a[attr])

    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False

    def handle_data(self, text):
        if self.in_title: self.title += text


def site_file(url):
    p = ROOT / unquote(urlsplit(url).path).lstrip("/")
    return p / "index.html" if p.is_dir() else p


class SiteAuditTests(unittest.TestCase):
    def test_published_urls_have_unique_complete_metadata(self):
        urls = [x.text for x in ElementTree.parse(ROOT / "sitemap.xml").findall(".//{*}loc")]
        self.assertEqual(len(urls), len(set(urls)))
        titles, descriptions = [], []
        for url in urls:
            with self.subTest(url=url):
                self.assertTrue(url.startswith(ORIGIN))
                file = site_file(url)
                self.assertTrue(file.is_file())
                page = Page(file.read_text(encoding="utf-8"))
                self.assertTrue(page.title.strip())
                self.assertTrue(page.meta.get("description", "").strip())
                self.assertEqual(page.canonicals, [url])
                self.assertNotIn("noindex", page.meta.get("robots", "").lower())
                self.assertTrue(page.lang)
                self.assertTrue(page.meta.get("viewport"))
                self.assertEqual(page.h1, 1)
                titles.append(page.title.strip()); descriptions.append(page.meta["description"].strip())
                for ref in page.references:
                    if ref.startswith("#"): continue
                    # Ignore external protocols/hosts; resolve only actual local links.
                    target = urljoin(url, ref)
                    q = urlsplit(target)
                    if q.scheme in ("http", "https") and q.netloc in ("gyangem.com", "www.gyangem.com"):
                        self.assertTrue(site_file(target).is_file(), (url, ref))
        self.assertFalse([x for x, count in Counter(titles).items() if count > 1])
        self.assertFalse([x for x, count in Counter(descriptions).items() if count > 1])

    def test_legacy_homepage_is_not_a_second_indexable_page(self):
        page = Page((ROOT / "index_backup.html").read_text(encoding="utf-8"))
        self.assertIn("noindex", page.meta["robots"])
        self.assertEqual(page.canonicals, [ORIGIN])
        self.assertFalse(page.scripts)

    def test_vendor_files_and_integrity_attributes(self):
        vendor = ROOT / "libs/vendor"
        manifest = json.loads((vendor / "manifest.json").read_text())
        for name, details in manifest.items():
            with self.subTest(file=name):
                raw = (vendor / name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), details["sha256"])
                self.assertEqual("sha384-" + base64.b64encode(hashlib.sha384(raw).digest()).decode(), details["integrity"])
        urls = [x.text for x in ElementTree.parse(ROOT / "sitemap.xml").findall(".//{*}loc")]
        files = {site_file(url) for url in urls if not urlsplit(url).path.startswith("/education/")}
        files.add(ROOT / "index_backup.html")
        for f in files:
            page = Page(f.read_text(encoding="utf-8"))
            for script in page.scripts:
                src = script["src"]
                self.assertFalse(src.startswith(("http://", "https://", "//")), (f.name, src))
                if src.startswith("/libs/vendor/"):
                    self.assertEqual(script.get("integrity"), manifest[Path(src).name]["integrity"])
        converter = (ROOT / "pdf-to-image-converter.html").read_text()
        self.assertIn('getDocument({ data: bytes, isEvalSupported: false })', converter)
        self.assertIn('"/libs/vendor/pdf.worker-3.11.174.min.js"', converter)
