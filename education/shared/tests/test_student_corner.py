"""Dependency-free regression of the bounded Class 7 school pilot routes."""
import re
import json
import unittest
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3]
BASE = "/education/student-corner/"
SEC = ("master_notes", "mcq_practice", "fill_in_the_blanks", "important_revision_points", "lesson_test", "lesson_completion_and_learning_review")
EXPECTED = {(1,"en"):(134,39,25,16,12,5), (1,"te"):(134,48,35,19,12,5),
            (2,"en"):(147,72,56,28,18,5), (2,"te"):(123,51,44,32,20,5)}
MATH = {(1,"en"):373,(1,"te"):282,(2,"en"):676,(2,"te"):733}
def read(route):
    return (ROOT / route.lstrip("/") / "index.html").read_text(encoding="utf-8")
def page_route(path):
    return "/" + path.parent.relative_to(ROOT).as_posix() + "/"

class StudentCornerTests(unittest.TestCase):
    def test_hierarchy_and_canonical_routes(self):
        home = (ROOT/"index.html").read_text()
        self.assertEqual(home.count('href="'+BASE+'"'),1)
        self.assertEqual(len(re.findall(r'class="study-card programme-card', home)),5)
        pages={page_route(p): p.read_text(encoding="utf-8") for p in (ROOT/BASE.lstrip("/")).rglob("index.html")}
        self.assertEqual(len(pages),9)
        urls={x.text for x in ElementTree.parse(ROOT/"sitemap.xml").findall(".//{*}loc")}
        for route, page in pages.items():
            with self.subTest(route=route):
                self.assertIn("https://www.gyangem.com"+route,urls)
                self.assertEqual(page.count('rel="canonical" href="https://www.gyangem.com'+route+'"'),1)
                self.assertIn('content="index,follow,max-image-preview:large"',page)
                graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page).group(1))["@graph"]
                self.assertEqual(graph[0]["url"],"https://www.gyangem.com"+route)
                trail=next(x for x in graph if x["@type"]=="BreadcrumbList")
                self.assertEqual(trail["itemListElement"][-1]["item"],graph[0]["url"])
                self.assertEqual([x["position"] for x in trail["itemListElement"]],list(range(1,len(trail["itemListElement"])+1)))

                self.assertEqual(page.count('href="/assets/site-brand.css"'),1)
                self.assertIn('href="/assets/site-protection.css"',page)
                self.assertIn('src="/assets/site-protection.js"',page)
                self.assertNotRegex(page,r'TG-C07|NOTE-\d{4}|ORIGINAL CHAT|SOURCE REQUIRED|preview-warning|PRIVATE STATIC')
                for href in re.findall(r'<a\s+[^>]*href="([^"]+)"',page):
                    if href.startswith("#"):
                        self.assertIn('id="'+href[1:]+'"',page)
                    elif href == "/":
                        self.assertTrue((ROOT/"index.html").exists())
                    else:
                        self.assertIn(href,pages)
        mat = BASE+"class-7/mathematics/"
        self.assertIn('href="'+BASE+'class-7/"',pages[BASE])
        self.assertIn('href="'+mat+'"',pages[BASE+"class-7/"])
        for n in (1,2):
            chapter = mat+f"lesson-{n:02d}/"
            self.assertIn('href="'+chapter+'"',pages[mat])
            for lang in ("en","te"):
                self.assertIn('href="'+chapter+lang+'/"',pages[chapter])
    def test_official_telugu_titles(self):
        # Verified against the 2026–27 native Telangana source and reviewed canonical metadata.
        titles = {1: "పూర్ణ సంఖ్యలు", 2: "భిన్నాలు, దశాంశాలు మరియు అకరణీయ సంఖ్యలు"}
        maths = BASE + "class-7/mathematics/"
        directory = read(maths)
        directory_meta = re.search(r'<meta name="description" content="([^"]+)">',directory).group(1)
        for n, title in titles.items():
            with self.subTest(chapter=n):
                chooser = read(maths + f"lesson-{n:02d}/")
                native = read(maths + f"lesson-{n:02d}/te/")
                self.assertRegex(directory, rf'href="{maths}lesson-{n:02d}/"[^>]*><strong>[^<]+</strong><span>{re.escape(title)}</span>')
                self.assertIn(title,directory_meta)
                self.assertIn(f'<p lang="te">{title}</p>',chooser)
                self.assertIn(title,re.search(r'<meta name="description" content="([^"]+)">',chooser).group(1))
                self.assertIn(f'<h1>పాఠం {n}: {title}</h1>',native)
                head=native.split('</head>',1)[0]
                self.assertIn(title,re.search(r'<title>([^<]+)</title>',head).group(1))
                self.assertIn(title,re.search(r'<meta name="description" content="([^"]+)">',head).group(1))
                self.assertIn(title,re.search(r'<meta property="og:title" content="([^"]+)">',head).group(1))
                self.assertIn(title,re.search(r'<meta property="og:description" content="([^"]+)">',head).group(1))
                graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',head).group(1))["@graph"]
                self.assertIn(title,graph[0]["name"])
                self.assertIn(title,graph[0]["description"])
                self.assertIn(title,next(x for x in graph if x["@type"]=="Article")["headline"])
                if n==1:
                    self.assertNotIn("పూర్ణాంకాలు",head)
    def test_exact_scope_counts_and_student_controls(self):
        for (n,lang), expected in EXPECTED.items():
            with self.subTest(chapter=n, lang=lang):
                base=BASE+f"class-7/mathematics/lesson-{n:02d}/"
                page=read(base+lang+"/")
                self.assertEqual(tuple(re.findall(r'<section id="([^"]+)"',page)),SEC)
                self.assertIn(f'<html lang="{lang}">',page)
                self.assertIn(f'hreflang="en-IN" href="https://www.gyangem.com{base}en/"',page)
                self.assertIn(f'hreflang="te-IN" href="https://www.gyangem.com{base}te/"',page)
                self.assertIn(f'hreflang="x-default" href="https://www.gyangem.com{base}"',page)
                self.assertIn(f'href="{base+lang}/" lang="{lang}" hreflang="{lang}-IN" aria-current="page"',page)
                self.assertEqual(page.count('data-question-type="mcq"'),expected[1])
                self.assertEqual(page.count('data-question-type="fill-in-the-blank"'),expected[2])
                self.assertEqual(len(re.findall(r'<math\b',page)),MATH[(n,lang)])
                self.assertEqual(page.count('class="visual-model"'),13 if (n,lang)==(1,"en") else 0)
                self.assertEqual(page.count('<details class="test-answer-key">'),1)
                self.assertNotIn('<details class="test-answer-key" open',page)
                self.assertNotRegex(page,r'<(?:iframe|img|object|embed|input)\b')
                self.assertEqual(page.count('class="source-paragraph study-explanation"'),4*expected[1])
                for key in SEC:
                    self.assertIn('href="#'+key+'"',page)
        css=(ROOT/BASE.lstrip("/")/"student-corner.css").read_text()
        for marker in ('@media(max-width:580px)','overflow-x:auto','max-width:100%','flex-wrap:wrap','Noto Sans Telugu','min-width:0'):
            self.assertIn(marker,css)
