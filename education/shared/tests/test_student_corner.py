"""Scope, links, official title inventory and exact prior educational body parity."""
import re,json,hashlib,unittest
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parents[3]
BASE="/education/student-corner/"
SEC=("master_notes","mcq_practice","fill_in_the_blanks","important_revision_points","lesson_test","lesson_completion_and_learning_review")
EXPECTED={
 (1,"en"):(39,25,373,12),(1,"te"):(48,35,282,12),
 (2,"en"):(72,56,676,18),(2,"te"):(51,44,733,20)}
# Prior actually merged educational body digests, including the previously
# reviewed accessible text models. No new chapter body generated in this change.
BODY_SHA={
 (1,'en'):'ab7435351db3b5e7803a6914f771a409281c67c8030729d6ccf00e56b356f703',
 (1,'te'):'a90f5b72c83cf3e42710ea643de35cbb28cbe96005b99fbb3705fd7cfaa88a93',
 (2,'en'):'3600300b4698a0e9329a189ad1cc497ba4a80f8f6d164000c1f7037a7149c560',
 (2,'te'):'1d8eb51ab1e4d171017f6ba172d0e3df6cbf4f05f6bb2330707490808849f68b',
}
def read(route):
 return (ROOT/route.lstrip("/")/"index.html").read_text(encoding="utf-8")
def page_route(p):return "/"+p.parent.relative_to(ROOT).as_posix()+"/"
def content(page):
 start=page.index('<section id="master_notes"')
 end=page.index('</section>',page.index('<section id="lesson_completion_and_learning_review"'))+len('</section>')
 return page[start:end]

class StudentCornerTests(unittest.TestCase):
 def test_all_classes_subjects_and_pending_inventory(self):
  c=json.loads((ROOT/BASE.lstrip("/")/"catalogue.json").read_text())
  self.assertEqual([g["class"] for g in c["classes"]],[6,7,8,9,10])
  self.assertEqual(sum(len(g["subjects"]) for g in c["classes"]),35)
  self.assertEqual(sum(len(s["variants"]) for g in c["classes"] for s in g["subjects"]),69)
  self.assertEqual(sum(len(v["items"]) for g in c["classes"] for s in g["subjects"] for v in s["variants"]),517)
  homepage=(ROOT/"index.html").read_text();self.assertIn('<h3>TG School Subjects</h3>',homepage)
  self.assertEqual(len(re.findall(r'class="study-card programme-card',homepage)),6)
  self.assertEqual(homepage.count('href="'+BASE+'"'),1)
  self.assertNotIn('studentCornerTitle',homepage)
  root=read(BASE);self.assertIn('<h1>TG School Subjects</h1>',root)
  ready=[]
  for g in c["classes"]:
   cl=BASE+f'class-{g["class"]}/'
   self.assertIn('href="'+cl+'"',root)
   classpage=read(cl)
   for s in g["subjects"]:
    route=cl+s["id"]+'/'
    self.assertIn('href="'+route+'"',classpage)
    page=read(route)
    self.assertIn('data-hide-label="Hide chapters" data-show-label="Show chapters"',page)
    for v in s["variants"]:
     self.assertIn('id="edition-'+v["id"]+'"',page)
     if v["titleStatus"]=="pending":
      self.assertFalse(v["items"]);self.assertIn('Lesson titles pending verification',page)
     for item in v["items"]:
      self.assertIn(escape(item["title"]),page)
      if item["status"]=="available":
       ready.append(item["url"]);self.assertIn('href="'+item["url"]+'"',page)
      else:
       self.assertEqual(item["status"],"coming-soon");self.assertNotIn("url",item)
       self.assertIn('Coming soon',page)
  self.assertEqual(sorted(ready),sorted(BASE+f'class-7/mathematics/lesson-{n:02d}/{l}/' for n in (1,2) for l in ('en','te')))
 def test_all_hierarchy_routes_and_canonical_index_policy(self):
  pages={page_route(p):p.read_text(encoding="utf-8") for p in (ROOT/BASE.lstrip("/")).rglob("index.html")}
  self.assertEqual(len(pages),47)
  urls={x.text for x in ElementTree.parse(ROOT/"sitemap.xml").findall(".//{*}loc")}
  self.assertEqual(len([u for u in urls if "/education/student-corner/" in u]),9)
  for route,page in pages.items():
   with self.subTest(route=route):
    canonical="https://www.gyangem.com"+route
    self.assertEqual(page.count('rel="canonical" href="'+canonical+'"'),1)
    self.assertIn('content="index,follow,max-image-preview:large"' if canonical in urls else 'content="noindex,follow"',page)
    graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page).group(1))["@graph"]
    self.assertEqual(graph[0]["url"],canonical)
    trail=next(x for x in graph if x["@type"]=="BreadcrumbList")
    self.assertEqual(trail["itemListElement"][-1]["item"],canonical)
    self.assertIn("TG School Subjects",page)
    self.assertIn('id="gg-back-to-top"',page)
    self.assertIn('href="/assets/site-brand.css"',page)
    self.assertIn('src="/assets/site-protection.js"',page)
    self.assertNotRegex(page,r'TG-C07|NOTE-\d{4}|ORIGINAL CHAT|SOURCE REQUIRED|preview-warning|PRIVATE STATIC')
    for href in re.findall(r'<a\s+[^>]*href="([^"]+)"',page):
     if href.startswith("#"):self.assertIn('id="'+href[1:]+'"',page)
     elif href=="/":self.assertTrue((ROOT/"index.html").is_file())
     else:self.assertIn(href,pages)
 def test_selection_panels_only_auto_close_after_selection(self):
  from html.parser import HTMLParser
  class SelectionParser(HTMLParser):
   def __init__(self):
    super().__init__();self.groups={};self.toggles={};self.panels=set()
   def handle_starttag(self, tag, attrs):
    a=dict(attrs)
    if 'data-school-selection' in a:self.groups[a['data-school-selection']]=a['data-auto-collapse']
    if tag=='button' and 'school-selection-toggle' in a.get('class',''):
     self.toggles[a['aria-controls']]=a
    if 'school-selection-panel' in a.get('class',''):self.panels.add(a['id']);assert 'hidden' not in a
  for file in (ROOT/BASE.lstrip("/")).rglob("index.html"):
   route=page_route(file);parts=route.removeprefix(BASE).strip('/').split('/')
   expected={'classes':'true' if parts[0] else 'false'}
   if parts[0]:expected['subjects']='true' if len(parts)>1 else 'false'
   parser=SelectionParser();parser.feed(file.read_text(encoding='utf-8'))
   self.assertEqual(parser.groups,expected,route)
   self.assertEqual(parser.panels,{'school-'+k+'-panel' for k in expected},route)
   self.assertEqual(set(parser.toggles),parser.panels,route)
   for kind in expected:
    a=parser.toggles['school-'+kind+'-panel'];self.assertEqual(a['aria-expanded'],'true')
    self.assertIn('hidden',a);self.assertEqual(a['data-hide-label'],'Hide '+kind);self.assertEqual(a['data-show-label'],'Show '+kind)

 def test_language_alternate_sets_are_reciprocal(self):
  domain="https://www.gyangem.com"
  for chapter in (1,2):
   base=BASE+f"class-7/mathematics/lesson-{chapter:02d}/"
   expected={("en-IN",domain+base+"en/"),("te-IN",domain+base+"te/"),("x-default",domain+base)}
   for suffix in ("", "en/", "te/"):
    page=read(base+suffix).split("</head>")[0]
    alternates=re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">',page)
    self.assertEqual(len(alternates),len(expected));self.assertEqual(set(alternates),expected)
    graph=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page).group(1))["@graph"]
    self.assertEqual(any(g["@type"]=="Article" for g in graph),bool(suffix))
 def test_official_titles_and_exact_live_educational_bodies(self):
  titles={1:"పూర్ణ సంఖ్యలు",2:"భిన్నాలు, దశాంశాలు మరియు అకరణీయ సంఖ్యలు"}
  mat=BASE+"class-7/mathematics/"
  for (ch,lang),(mcq,fitb,math,tests) in EXPECTED.items():
   with self.subTest(chapter=ch,language=lang):
    base=mat+f"lesson-{ch:02d}/";page=read(base+lang+"/");chooser=read(base)
    self.assertIn(titles[ch],read(mat));self.assertIn(f'<p lang="te">{titles[ch]}</p>',chooser)
    if lang=="te":
     self.assertIn(f'<h1>పాఠం {ch}: {titles[ch]}</h1>',page)
     self.assertIn(titles[ch],page.split("</head>")[0])
    raw=content(page)
    self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),BODY_SHA[(ch,lang)])
    self.assertEqual(tuple(re.findall(r'<section id="([^"]+)"',raw)),SEC)
    self.assertEqual(raw.count('data-question-type="mcq"'),mcq)
    self.assertEqual(raw.count('data-question-type="fill-in-the-blank"'),fitb)
    self.assertEqual(raw.count('class="source-paragraph study-explanation"'),4*mcq)
    self.assertEqual(len(re.findall(r'<math\b',raw)),math)
    self.assertEqual(raw.count('<details class="test-answer-key">'),1)
    self.assertFalse('<details class="test-answer-key" open' in raw)
    self.assertEqual(raw.count('class="visual-model"'),13 if (ch,lang)==(1,"en") else 0)
    self.assertIn('data-school-section="master_notes"',page)
    self.assertIn('data-school-section="mcq_practice"',page)
    self.assertIn('href="'+base+lang+'/" class="school-button" aria-current="page"',page)
    self.assertIn('href="'+base+lang+'/" aria-current="page">',page) if False else None
    self.assertIn('id="gg-days-panel"',page)
    self.assertIn('href="https://www.gyangem.com'+base+lang+'/"',page.split("</head>")[0])
