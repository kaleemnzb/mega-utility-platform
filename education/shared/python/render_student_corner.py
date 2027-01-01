"""Build the explicitly reviewed two-lesson school pilot from the private proof.

Only the audited student-facing section markup is imported. Canonical educational
records, revision histories and audit metadata stay in the private source bundle.
No downloads, publication, repository writes outside the chosen output directory.
"""
from argparse import ArgumentParser
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile

from gyangem_education.html_rendering import render_document_metadata, reading_css
from gyangem_education.site_brand import STYLESHEET, compact_brand_markup
from gyangem_education.seo import json_ld, breadcrumbs as seo_breadcrumbs

BASE = "/education/student-corner/"
DOMAIN = "https://www.gyangem.com"
APPROVED_PROOF_SHA = "95845475dcb31f4ce2ad50b74ff8f4a5ecdc372bcd69244ea6af4b66b4d3d45d"
LESSONS = (
    ("Integers", "పూర్ణ సంఖ్యలు"),
    ("Fractions, Decimals and Rational Numbers", "భిన్నాలు, దశాంశాలు మరియు అకరణీయ సంఖ్యలు"),
)
SECTIONS = ("master_notes", "mcq_practice", "fill_in_the_blanks",
            "important_revision_points", "lesson_test", "lesson_completion_and_learning_review")
LABELS = {
    "en": ("Master Notes", "MCQ Practice", "Fill in the Blanks", "Revision Points", "Lesson Test", "Learning Review"),
    "te": ("సమగ్ర అధ్యయన గమనికలు", "బహుళైచ్ఛిక ప్రశ్నలు", "ఖాళీల పూరణ", "ముఖ్యమైన పునశ్చరణ అంశాలు", "పాఠం పరీక్ష", "పాఠం పునశ్చరణ మరియు స్వీయ తనిఖీ"),
}
# Positions are pinned to the verified English Chapter 1 master-note order.
# Original explanatory text models, not transcriptions of unseen illustrations.
SUPPLEMENT = {
    5: ("Locating integers", "From 0, four steps left: 0 → −1 → −2 → −3 → −4. From 0, three steps right: 0 → 1 → 2 → 3."),
    9: ("Distance and opposites", "−6 and +6 are on opposite sides of zero, at the same distance of 6 units. Zero is its own opposite."),
    14: ("Negative addition on number line", "Start at −5. Three steps left: −5 → −6 → −7 → −8."),
    24: ("Subtracting across zero", "Seven steps left from 3: 3 → 2 → 1 → 0 → −1 → −2 → −3 → −4."),
    26: ("Subtracting a negative integer", "Eight steps right from −5: −5 → −4 → −3 → −2 → −1 → 0 → 1 → 2 → 3."),
    33: ("Positive multiplication on number line", "Three equal rightward jumps of 4: 0 → 4 → 8 → 12."),
    35: ("Negative equal jumps", "Four equal leftward jumps of 3: 0 → −3 → −6 → −9 → −12."),
    37: ("Negative times negative", "With the second factor fixed at −4, the successive products are −12, −8, −4, 0, 4, 8, 12. Each increases by 4."),
    52: ("Division through equal jumps", "Divide the movement from 0 to −12 into three equal jumps: 0 → −4 → −8 → −12. Each jump represents −4."),
    76: ("Distributivity over addition", "For positive lengths, a rectangle of height a and width b+c can be split into adjacent rectangles of widths b and c. Their areas are ab and ac; their total is a(b+c). The algebraic identity also holds for signed integers."),
    110: ("Successive temperature changes", "Temperature (°C): −6 → −2 → 2 → 6 → 1. First three changes are +4°C each; the last change is −5°C."),
    113: ("Vertical position and depth", "With sea level as 0 m, signed positions are −18 m → −25 m → −14 m. Final depth is 14 m below sea level."),
    125: ("Integer concept relationships", "Natural numbers are contained within whole numbers; whole numbers are contained within integers. The number line organizes order, opposites and distance."),
}


def digest(data):
    return sha256(data).hexdigest()


def checked_sections(z, chapter, lang):
    name = f"class-7/mathematics/lesson-{chapter:02d}/{lang}/index.html"
    page = z.read(name).decode("utf-8")
    start = page.index('<section id="master_notes"')
    end = page.rindex("</main>")
    sections = page[start:end]
    assert tuple(re.findall(r'<section id="([^"]+)"', sections)) == SECTIONS
    assert not re.search(r"<(?:script|iframe|object|embed|img|form)\b|\son\w+=|(?:TG-C07|NOTE-\d{4}|SOURCE REQUIRED)", sections, re.I), name
    assert not re.search(r"\b(?:src|href)\s*=\s*['\"](?:https?:|//|javascript:)", sections, re.I), name
    return sections


def add_visual_models(sections):
    start = sections.index('<section id="master_notes"')
    end = sections.index("</section>", start)
    raw = sections[start:end]
    items = list(re.finditer(r'<article class="note">[\s\S]*?</article>', raw))
    assert len(items) == 134
    for i, (title, description) in sorted(SUPPLEMENT.items(), reverse=True):
        match = items[i]
        assert "<h3>" + escape(title) + "</h3>" in match.group(), (i, title)
        # A sibling aside keeps the exact approved canonical study article untouched.
        supplement = ('<aside class="visual-model" aria-label="Illustrative text model">'
                      '<p><strong>Illustrative text model</strong></p><p>'
                      + escape(description) + '</p></aside>')
        raw = raw[:match.end()] + supplement + raw[match.end():]
    return sections[:start] + raw + sections[end:]


def link(path, label, **attrs):
    at = "".join(f' {k.replace("_", "-")}="{escape(v, quote=True)}"' for k, v in attrs.items())
    return f'<a href="{escape(path, quote=True)}"{at}>{escape(label)}</a>'


def breadcrumbs(levels, lang="en"):
    label = "Breadcrumb" if lang == "en" else "విభాగాల మార్గం"
    return '<nav class="crumb" aria-label="' + label + '">' + " › ".join(
        link(p, title) for p, title in levels) + "</nav>"


def school_schema(route, title, description, lang, is_lesson):
    canonical = DOMAIN + route
    hierarchy = [("Home", DOMAIN + "/"), ("Student Corner", DOMAIN + BASE)]
    cls = BASE + "class-7/"
    maths = cls + "mathematics/"
    if route.startswith(cls):
        hierarchy.append(("Class 7", DOMAIN + cls))
    if route.startswith(maths):
        hierarchy.append(("Mathematics", DOMAIN + maths))
    for n, names in enumerate(LESSONS, 1):
        chapter = maths + f"lesson-{n:02d}/"
        if route.startswith(chapter):
            hierarchy.append((f"Chapter {n}: {names[0]}", DOMAIN + chapter))
    if is_lesson:
        hierarchy.append(("English Medium" if lang == "en" else "తెలుగు మాధ్యమం", canonical))
    assert hierarchy[-1][1] == canonical
    trail = seo_breadcrumbs(canonical, hierarchy)
    page = {"@type": "WebPage" if is_lesson else "CollectionPage", "@id": canonical, "url": canonical,
            "name": title, "description": description, "inLanguage": lang,
            "breadcrumb": {"@id": trail["@id"]},
            "isPartOf": {"@id": DOMAIN + BASE} if is_lesson else {"@type": "WebSite", "@id": DOMAIN + "/#website", "url": DOMAIN + "/", "name": "GyanGem"}}
    if not is_lesson:
        return json_ld(page, trail)
    article = {"@type": "Article", "@id": canonical + "#article", "headline": title,
               "description": description, "inLanguage": lang, "mainEntityOfPage": {"@id": canonical},
               "publisher": {"@type": "Organization", "name": "GyanGem", "url": DOMAIN + "/"}}
    return json_ld(page, article, trail)


def shell(route, title, description, body, lang="en", alternate=()):
    """Shared indexable metadata and caption. Outputs are local candidate files."""
    is_lesson = any(path == route and code != "x-default" for code, path in alternate)
    alt = "".join(f'<link rel="alternate" hreflang="{langcode}" href="{DOMAIN+path}">\n'
                  for langcode, path in alternate)
    header = ('<header class="school-header"><a class="brand" href="/" aria-label="GyanGem.com home">'
              + compact_brand_markup() + '</a><nav aria-label="Site navigation">'
              + link("/", "Home") + link(BASE, "Student Corner") + "</nav></header>")
    return ('<!doctype html>\n<html lang="' + lang + '"><head><meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            + render_document_metadata(title + " | GyanGem", description, DOMAIN + route, og_type="article" if is_lesson else "website")
            + "\n" + school_schema(route, title, description, lang, is_lesson) + "\n" + alt + STYLESHEET
            + '<link rel="stylesheet" href="/assets/site-protection.css">\n'
            + '<script defer src="/assets/site-protection.js"></script>\n'
            + '<link rel="stylesheet" href="' + BASE + 'student-corner.css">\n'
            + '<style>' + reading_css(True) + '</style></head><body class="school-page">'
            + header + '<main id="main" class="reading-normalized">' + body
            + '</main><footer class="school-footer">' + link(BASE, "Student Corner")
            + ' · ' + link("/", "Home") + '</footer></body></html>\n')


def card(path, title, detail, lang=None):
    attr = f' lang="{lang}"' if lang else ""
    return f'<a class="school-card" href="{escape(path, quote=True)}"{attr}><strong>{escape(title)}</strong><span>{escape(detail)}</span></a>'


def grid(*cards):
    return '<div class="school-grid">' + "".join(cards) + '</div>'


def build(proof, out):
    assert digest(proof.read_bytes()) == APPROVED_PROOF_SHA, "The reviewed source package hash changed"
    out = out.resolve()
    with ZipFile(proof) as z:
        assert z.testzip() is None
        manifest = json.loads(z.read("manifest-sha256.json"))
        assert set(z.namelist()) == set(manifest) | {"manifest-sha256.json"}
        assert all(digest(z.read(k)) == v for k, v in manifest.items())
        pages = {}
        home = [("/", "Home"), (BASE, "Student Corner")]
        cls = BASE + "class-7/"
        maths = cls + "mathematics/"
        route_levels = home + [(cls, "Class 7"), (maths, "Mathematics")]
        pages[BASE] = shell(BASE, "Student Corner – Telangana school mathematics",
                            "Class 7 Mathematics study resources for Telangana in English and Telugu medium.",
                            breadcrumbs(home) + '<h1>Student Corner</h1><p>Telangana school study resources · 2026–27</p>'
                            + grid(card(cls, "Class 7", "Mathematics · English and Telugu medium")))
        pages[cls] = shell(cls, "Telangana Class 7 study resources",
                           "Class 7 Mathematics lessons and practice in English and Telugu medium.",
                           breadcrumbs(home + [(cls, "Class 7")]) + '<h1>Class 7</h1>'
                           + grid(card(maths, "Mathematics", "Two chapters · English and Telugu medium")))
        pages[maths] = shell(maths, "Class 7 Mathematics – Telangana",
                             "Choose "+ " or ".join(f"{en} ({te})" for en,te in LESSONS) + " in English or Telugu medium.",
                             breadcrumbs(route_levels) + '<h1>Class 7 Mathematics</h1>'
                             + grid(*(card(maths + f"lesson-{i:02d}/", f"Chapter {i}: {title}", te)
                                      for i, (title, te) in enumerate(LESSONS, 1))))
        for ch, names in enumerate(LESSONS, 1):
            base = maths + f"lesson-{ch:02d}/"
            en, te = names
            levels = route_levels + [(base, f"Chapter {ch}")]
            pages[base] = shell(base, f"Class 7 Mathematics Chapter {ch} – {en}",
                                f"Choose English or Telugu medium for Class 7 Mathematics Chapter {ch}: {en} ({te}).",
                                breadcrumbs(levels) + f'<h1>Chapter {ch}: {escape(en)}</h1><p lang="te">{escape(te)}</p>'
                                + grid(card(base+"en/", "English Medium", "Notes, practice and lesson test", "en"),
                                       card(base+"te/", "తెలుగు మాధ్యమం", "గమనికలు, అభ్యాసం మరియు పాఠం పరీక్ష", "te")),
                                alternate=(("en-IN",base+"en/"),("te-IN",base+"te/"),("x-default",base)))
            for lang, name in zip(("en", "te"), names):
                sect = checked_sections(z, ch, lang)
                if ch == 1 and lang == "en":
                    sect = add_visual_models(sect)
                heading = (f"Chapter {ch}: " if lang == "en" else f"పాఠం {ch}: ") + name
                route = base + lang + "/"
                choices = '<nav class="mediums" aria-label="Language medium">' + "".join(
                    link(base + other + "/", label, lang=other, hreflang=other + "-IN",
                         **({"aria_current": "page"} if lang == other else {}))
                    for other, label in [("en", "English Medium"), ("te", "తెలుగు మాధ్యమం")]) + "</nav>"
                nav = '<nav class="study-nav" aria-label="' + ("Study sections" if lang == "en" else "అభ్యాస విభాగాలు") + '">' + "".join(
                    link("#" + key, label) for key, label in zip(SECTIONS, LABELS[lang])) + "</nav>"
                desc = (f"Telangana Class 7 Mathematics Chapter {ch}, {name}: comprehensive notes, MCQs, fill in the blanks, revision and a lesson test."
                        if lang == "en" else f"తెలంగాణ 7వ తరగతి గణితం పాఠం {ch}: {name}. సమగ్ర గమనికలు, బహుళైచ్ఛిక ప్రశ్నలు, ఖాళీల పూరణ, పునశ్చరణ మరియు పరీక్ష.")
                body = breadcrumbs(levels, lang) + '<h1>' + escape(heading) + "</h1>" + choices + nav + sect
                pages[route] = shell(route, heading + (" – Class 7 Mathematics" if lang == "en" else " – 7వ తరగతి గణితం"), desc, body, lang,
                                     (("en-IN", base+"en/"), ("te-IN", base+"te/"), ("x-default", base)))
        assert len(pages) == 9
        for route, text in pages.items():
            target = out / route.removeprefix(BASE) / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return tuple(pages)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--proof", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New disposable output directory; never overwrites existing HTML")
    args = parser.parse_args()
    if args.out.exists() and list(args.out.iterdir()):
        parser.error("--out must be empty or not yet exist")
    for route in build(args.proof, args.out):
        print(route)


if __name__ == "__main__":
    main()
