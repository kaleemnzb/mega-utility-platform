#!/usr/bin/env python3
"""Create search records only from the validated sitemap and published HTML.

Run after the Pages build. The full records are temporary build data; only
Pagefind's bundled index and small title catalogue are published.
"""
import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET

from site_seo import ORIGIN, NAMESPACE, path_for_internal

PROGRAMMES = {
    "dyeo": "DyEO", "telangana-history-geography": "Telangana History & Geography",
    "computer-science": "Computer Science", "hindi-sahitya": "Hindi Sahitya",
    "student-corner": "Telangana School Subjects",
}
LANGUAGES = {"en": "English", "hi": "Hindi", "te": "Telugu", "ur": "Urdu"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
SKIP = set("head script style nav header footer aside button input select textarea svg noscript template".split())
SKIP_CLASSES = {"breadcrumbs", "crumb", "dashboard-back-link", "gg-ad-slot", "gg-language-toolbar",
                "gg-days-panel", "school-selection", "school-chapter-panel", "gg-sidebar-toggle"}
BREAK = set("main article div section h1 h2 h3 h4 h5 h6 p li td th tr br blockquote dt dd".split())


def clean(value):
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", value).strip())


class Extract(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.lang = "en"
        self.title = []
        self.description = ""
        self.canonical = ""
        self.noindex = False
        self.redirect = False
        self.heading = []
        self.sections = []
        self.main = []
        self.ids = Counter()
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        if tag == "html":
            self.lang = (a.get("lang") or "en").lower().split("-")[0]
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            name = (a.get("name") or "").lower()
            if name == "description":
                self.description = a.get("content") or ""
            if name in {"robots", "googlebot"} and re.search(r"\b(noindex|none)\b", a.get("content") or "", re.I):
                self.noindex = True
            if (a.get("http-equiv") or "").lower() == "refresh":
                self.redirect = True
        if tag == "link" and "canonical" in (a.get("rel") or "").split():
            self.canonical = a.get("href") or ""
        ident = a.get("id")
        if ident:
            self.ids[ident] += 1
        parent = self.stack[-1] if self.stack else (None, False, False, None, False, False)
        _, skipped, main, region, h1, h2 = parent
        main = main or tag == "main"
        skipped = skipped or tag in SKIP or bool(classes & SKIP_CLASSES) or a.get("aria-hidden") == "true"
        # Generated study panels may be hidden until selected by their navigation
        # script. These are published, reachable through the existing hash router.
        if main and not skipped and tag == "section" and ident and classes & {"source-part", "study-section"}:
            region = {"id": ident, "heading": [], "text": []}
            self.sections.append(region)
        h1 = h1 or tag == "h1"
        h2 = (h2 or tag == "h2") and region is not None
        if main and not skipped and tag in BREAK:
            if region is not None:
                region["text"].append(" ")
            elif not self.sections:
                self.main.append(" ")
        if tag not in VOID:
            self.stack.append((tag, skipped, main, region, h1, h2))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if self.stack:
            _, skipped, main, region, _, _ = self.stack[-1]
            if tag == "h2" and region is not None and region["heading"]:
                region["heading_done"] = True
            if main and not skipped and tag in BREAK:
                if region is not None:
                    region["text"].append(" ")
                elif not self.sections:
                    self.main.append(" ")
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if not self.stack:
            return
        _, skipped, main, region, h1, h2 = self.stack[-1]
        if skipped or not main:
            return
        if h1:
            self.heading.append(data)
        if region is not None:
            region["text"].append(data)
            if h2 and not region.get("heading_done"):
                region["heading"].append(data)
        elif not self.sections:
            self.main.append(data)


def section_type(heading, ident=""):
    school_types = {"master_notes": "Notes", "mcq_practice": "MCQ practice",
                    "fill_in_the_blanks": "Fill in the blanks",
                    "important_revision_points": "Revision", "lesson_test": "Tests",
                    "lesson_completion_and_learning_review": "Revision"}
    if ident in school_types:
        return school_types[ident]
    s = heading.casefold()
    # Mixed previous-year and model question sections are not labelled verified PYQs.
    if re.search(r"\bmcqs?\b|multiple.choice|बहुविकल्पीय|బహుళైచ్ఛిక|బహుళ ఎంపిక", s):
        return "MCQ practice"
    if re.search(r"fill.in.the.blanks|रिक्त स्थान|ఖాళీలు", s):
        return "Fill in the blanks"
    if re.search(r"true.false|सत्य.*असत्य", s):
        return "True / false"
    if re.search(r"previous.year|\bpyqs?\b|प्रश्नोत्तर|question.answer|practice question|अभ्यास प्रश्न|అభ్యాస ప్రశ్న", s):
        return "Question practice"
    if re.search(r"revision|high.yield|पुनरावृत्ति|पुनरावलोकन|పునశ్చరణ", s):
        return "Revision"
    if re.search(r"lesson test|mock test|परीक्षा अभ्यास", s):
        return "Tests"
    if re.search(r"notes|theory|मास्टर नोट्स|सिद्धांत|మౌలికాంశాలు|సిద్ధాంతాలు", s):
        return "Notes"
    if re.search(r"formula|definition|परिभाषा|సూత్ర", s):
        return "Definitions / formulae"
    return "Study content"


class GameCatalogue(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = {"/brain-gym.html"}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "game-card" in (a.get("class") or "").split():
            href = a.get("href") or ""
            # Game directory uses same-origin canonical root routes.
            if re.fullmatch(r"/?[a-z0-9-]+\.html", href):
                self.paths.add("/" + href.lstrip("/"))


def fields(path, lang, games=frozenset()):
    parts = path.strip("/").split("/")
    slug = parts[1] if len(parts) > 1 and parts[0] == "education" else ""
    if slug:
        programme = PROGRAMMES.get(slug, slug.replace("-", " ").title())
        category = "School" if slug == "student-corner" else "Academic"
        school_class = next((p.split("-")[1] for p in parts if re.fullmatch(r"class-\d+", p)), "")
        subject = parts[3].replace("-", " ").title() if school_class and len(parts) > 3 else programme
        # A school medium is only assigned to an actual language edition,
        # not a language selection page.
        medium = LANGUAGES.get(lang, lang) if category != "School" or parts[-1] in LANGUAGES else ""
        return category, programme, school_class, subject, medium
    category = "Brain Gym" if path in games else "Utility" if path != "/" else "Website"
    return category, "", "", "", ""


def make_record(path, page, title, text, kind, anchor="", section="", games=frozenset()):
    category, programme, school_class, subject, medium = fields(path, page.lang, games)
    filters = {"Category": [category], "Type": [kind], "Page": [path]}
    meta = {"title": title, "page": path, "section": section, "category": category,
            "programme": programme, "subject": subject, "school_class": school_class,
            "medium": medium, "kind": kind}
    for key, value in (("Programme", programme), ("Subject", subject), ("Class", school_class), ("Medium", medium)):
        if value:
            filters[key] = [value]
    # One common index permits cross-language searches even on an English UI;
    # actual languages remain independently filterable using verified metadata.
    # Include the parent lesson title so a topic + category query can locate
    # its notes/MCQs even if the section uses an inflected form of the title.
    # Do not duplicate the page summary inside every sectional result.
    topics = list(dict.fromkeys(v for v in (programme, subject) if v))
    searchable = clean(" ".join(([title, section, *topics, text] if anchor else
                                 [title, *topics, page.description, text])))
    return {"url": path + ("#" + quote(anchor, safe="-._~") if anchor else ""),
            "language": "en", "meta": meta, "filters": filters, "content": searchable}


def build(root):
    sitemap = ET.parse(root / "sitemap.xml")
    records, titles = [], []
    games = GameCatalogue()
    if (root / "brain-gym.html").is_file():
        games.feed((root / "brain-gym.html").read_text(encoding="utf-8"))
        games.close()
    seen = set()
    for node in sitemap.findall(f"{{{NAMESPACE}}}url/{{{NAMESPACE}}}loc"):
        url = node.text or ""
        u = urlsplit(url)
        if f"{u.scheme}://{u.netloc}" != ORIGIN or u.fragment or u.query:
            raise ValueError(f"Unexpected sitemap URL: {url}")
        file = path_for_internal(root, url)
        if not file or u.path in seen:
            raise ValueError(f"Missing/duplicate sitemap page: {url}")
        seen.add(u.path)
        p = Extract()
        p.feed((root / file).read_text(encoding="utf-8"))
        p.close()
        if p.noindex or p.redirect or p.canonical != url:
            raise ValueError(f"Non-public or non-canonical search target: {url}")
        title = clean("".join(p.title)).removesuffix(" | GyanGem").strip()
        if not title:
            raise ValueError(f"Missing search title: {url}")
        category = fields(u.path, p.lang, games.paths)[0]
        header = clean("".join(p.heading))
        kind = "Overview" if category in {"School", "Academic", "Website"} else category
        overview = make_record(u.path, p, title, header if p.sections or category in {"Utility", "Brain Gym"} else clean("".join(p.main)), kind, games=games.paths)
        records.append(overview)
        titles.append({"url": u.path, **overview["meta"]})
        for sec in p.sections:
            if p.ids[sec["id"]] != 1:
                raise ValueError(f"Ambiguous search anchor: {url}#{sec['id']}")
            heading = clean("".join(sec["heading"]))
            body = clean("".join(sec["text"]))
            if not body or body == heading:
                continue
            records.append(make_record(u.path, p, title, body, section_type(heading, sec["id"]), sec["id"], heading, games.paths))
    if len({r["url"] for r in records}) != len(records):
        raise ValueError("Duplicate result URLs")
    if not records:
        raise ValueError("Empty search index")
    return {"records": records, "titles": titles}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    data = build(args.root)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    counts = Counter(r["meta"]["category"] for r in data["records"])
    print(f"Search records: {len(data['records'])}, canonical pages: {len(data['titles'])}; {dict(counts)}")


if __name__ == "__main__":
    main()
