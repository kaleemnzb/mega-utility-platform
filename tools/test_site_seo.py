import json
from pathlib import Path
import tempfile
import unittest
from site_seo import ORIGIN, inspect, sitemap_bytes, crawl_allowed, robots_rules
from render_utility_directory import catalog, generated

class SitemapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n")
    def page(self, path, hrefs=(), robots="index,follow", canonical=None):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        own = ORIGIN + "/" + (path[:-10] if path.endswith("index.html") else path)
        p.write_text(f'<html><head><title>{path}</title><meta name="description" content="A page"><meta name="robots" content="{robots}"><link rel="canonical" href="{canonical or own}"></head><body><h1>Page</h1>' + "".join(f'<a href="{h}">Link</a>' for h in hrefs) + "</body></html>")
    def test_add_remove_and_exclusions(self):
        self.page("index.html", ("/new.html", "/draft.html", "/alias.html"))
        self.page("new.html")
        self.page("draft.html", robots="noindex,follow")
        self.page("alias.html", canonical=ORIGIN+"/new.html")
        urls, report = inspect(self.root)
        self.assertEqual(set(urls), {ORIGIN+"/", ORIGIN+"/new.html"})
        self.assertFalse(report["errors"], report)
        self.assertEqual(sitemap_bytes(urls), sitemap_bytes(list(reversed(list(urls)))))
        self.page("index.html", ("/draft.html",))
        (self.root/"new.html").unlink()
        (self.root/"alias.html").unlink()
        self.assertEqual(set(inspect(self.root)[0]), {ORIGIN+"/"})
    def test_orphan_broken(self):
        self.page("index.html", ("/missing.html",))
        self.page("orphan.html")
        _, report = inspect(self.root)
        self.assertEqual(report["broken_internal_links"], 1)
        self.assertEqual(report["unreachable_urls"], 1)
    def test_publication_gate(self):
        self.page("index.html")
        self.page("education/test/day-01/index.html")
        config = self.root/"education/test/config.json"
        config.write_text(json.dumps({"contentModel":"day-based","publicationStatus":"active","navigation":{"publishedDays":[]}}))
        urls, report = inspect(self.root)
        self.assertNotIn(ORIGIN+"/education/test/day-01/", urls)
        self.assertTrue(any("Unpublished page" in e for e in report["errors"]))
    def test_robots(self):
        rules = robots_rules("User-agent: *\nDisallow: /private/\nAllow: /private/public.html$\n")
        self.assertFalse(crawl_allowed(ORIGIN+"/private/test.html",rules))
        self.assertTrue(crawl_allowed(ORIGIN+"/private/public.html",rules))
    def test_catalog(self):
        text = (Path(__file__).resolve().parents[1]/"utility-tools.html").read_text()
        groups = catalog(text)
        result = generated(text)
        self.assertEqual(generated(result),result)
        routes = [t[3] for g in groups for t in g[2]]
        self.assertEqual(len(routes),len(set(routes)))
        for route in routes:
            self.assertIn(f'href="{route}"',result.split("<!-- GG_STATIC_DIRECTORY_END -->")[0])

if __name__ == "__main__":
    unittest.main()
