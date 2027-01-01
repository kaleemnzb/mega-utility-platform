"""Dashboard fixtures are generated only in temporary directories."""

import json
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit
from pathlib import Path

EDUCATION = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EDUCATION / "shared/python"))
from render_dashboard import render_dashboard, REFERENCE


def programme(folder):
    return json.loads((EDUCATION / folder / "config.json").read_text(encoding="utf-8"))


def future(root):
    config = programme("computer-science")
    config.update(id="art", displayName="कला & కళ", description="अभ्यास", language="hi",
                  baseUrl="https://www.gyangem.com/education/art/",
                  contentDirectory="education/art-source/content/", publicationStatus="active")
    config.pop("syllabusPath", None)
    nav = config["navigation"]
    nav.update(dayCount=5, publishedDays=[4, 2])
    nav["studyTabs"][0] = dict(id="study", label="पाठ")
    folder = root / config["contentDirectory"]
    folder.mkdir(parents=True)
    for day in nav["publishedDays"]:
        data = dict(schemaVersion="2.0", day=day, programmeId="art", title=f"कला {day}",
                    source=dict(contentStatus="source-complete"),
                    parts=[dict(id="p", number=1, title="पाठ", subsections=[
                        dict(id="s", blocks=[dict(id="b", type="paragraph", text="తెలుగు")])])],
                    tabs={tab["id"]: dict(blockRefs=["b"]) for tab in nav["studyTabs"]})
        (folder / f"day-{day:02d}.json").write_text(json.dumps(data), encoding="utf-8")
    return config


class DayLinks(HTMLParser):
    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.links = {}
        self.disabled = {}
        self.canonicals = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        if "day-button" not in attrs.get("class", "").split():
            return
        day = int(attrs["data-day"])
        if tag == "a":
            if day in self.links:
                raise AssertionError("Duplicate day link")
            self.links[day] = attrs
        elif tag == "button" and "disabled" in attrs:
            self.disabled[day] = attrs
        else:
            raise AssertionError("Unexpected published or unpublished day element")


def check_links(test, page, config):
    parsed = DayLinks(page)
    nav = config["navigation"]
    published = set(nav["publishedDays"])
    test.assertEqual(set(parsed.links), published)
    test.assertEqual(set(parsed.disabled), set(range(1, nav["dayCount"] + 1)) - published)
    base = config["baseUrl"].rstrip("/") + "/"
    test.assertEqual(parsed.canonicals, [base])
    directory = urlsplit(base).path
    for day, link in parsed.links.items():
        test.assertEqual(link["href"], directory + nav["dayRoutePattern"].format(day=day))
        test.assertNotIn("?", link["href"])
        test.assertEqual(link.get("aria-current"), "page" if day == min(published) else None)
    test.assertIn("function createStudyNavigation(", page)
    test.assertIn('window.addEventListener("popstate"', page)
    return parsed


class DashboardTests(unittest.TestCase):
    def test_reference_sections_and_styles(self):
        config = programme("dyeo")
        page = render_dashboard(config, EDUCATION.parent)
        reference = REFERENCE.read_text(encoding="utf-8")
        self.assertIn(reference.split("<style>")[1].split("</style>")[0], page)
        self.assertEqual(len(config["navigation"]["studyTabs"]), 7)
        for tab in config["navigation"]["studyTabs"]:
            self.assertIn(json.dumps(tab), page)
        self.assertIn("/education/dyeo/content/day-01.json", page)
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 71)))
        self.assertEqual(page.encode(), (EDUCATION / "dyeo/index.html").read_bytes())
        self.assertIn("day-70.json", page)
        check_links(self, page, config)
        for marker in ('id="gg-content-protection-js"', 'id="gg-sidebar-toggle"', 'id="gg-back-to-top"', 'href="syllabus/"'):
            self.assertEqual(page.count(marker), 1)
        disabled = render_dashboard({**config, "enhancedNavigation": False, "contentProtection": False}, EDUCATION.parent)
        self.assertNotIn('id="gg-content-protection-js"', disabled)
        self.assertNotIn("gg-sidebar-toggle", disabled)
        self.assertNotIn("study-navigation.js", disabled)
        self.assertIn("study-assertion-rules.js", disabled)
        self.assertIn("GyanGemAssertionRules.highlightAssertionRules(readingBody)", disabled)
        self.assertIn("study-navigation.css", disabled)
        self.assertIn("applySourceListMetadata(list,block)", disabled)

    def test_syllabus_link_contrast_and_scope(self):
        # Keep light-surface and dark-header links distinct. Check the actual
        # shared style values, including hover, instead of only class names.
        reference = REFERENCE.read_text(encoding="utf-8")
        style = reference.split("<style>")[1].split("</style>")[0]

        def rule(selector):
            return dict(item.split(":", 1) for item in
                        re.search(re.escape(selector) + r"\{([^}]+)\}", style).group(1).split(";")
                        if item)

        def luminance(color):
            color = color.lstrip("#")
            if len(color) == 3:
                color = "".join(c * 2 for c in color)
            channels = [int(color[i:i+2], 16) / 255 for i in (0, 2, 4)]
            linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
                      for c in channels]
            return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))

        def contrast(foreground, background):
            low, high = sorted((luminance(foreground), luminance(background)))
            return (high + .05) / (low + .05)

        normal = rule(".syllabus-link")
        hover = {**normal, **rule(".syllabus-link:hover")}
        for state in (normal, hover):
            self.assertGreaterEqual(contrast(state["color"], state["background"]), 4.5)
        self.assertEqual(normal["min-height"], "44px")
        self.assertIn("outline", rule(".syllabus-link:focus-visible"))
        self.assertEqual(rule(".current-day .day-page-link")["color"], "#fff")
        for background in ("#f0f5eb", "#e9f1e3"):
            self.assertGreaterEqual(contrast(rule(".reading-kicker")["color"], background), 4.5)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = future(root)
            no_syllabus = render_dashboard(config, root)
            self.assertNotIn('class="syllabus-link" href=', no_syllabus)
            config["syllabusPath"] = "syllabus/"
            page = render_dashboard(config, root)
            self.assertIn('<a class="syllabus-link" href="syllabus/">View the 5-day syllabus</a>', page)
            self.assertNotIn('class="day-page-link" href="syllabus/"', page)
            self.assertIn('class="day-page-link" id="dayPageLink"', page)

    def test_telangana_publication(self):
        folder = "telangana-history-geography"
        config = programme(folder)
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 46)))
        self.assertEqual(len(config["navigation"]["studyTabs"]), 7)
        self.assertIs(config["contentProtection"], True)
        page = render_dashboard(config, EDUCATION.parent)
        self.assertEqual(page.encode(), (EDUCATION / folder / "index.html").read_bytes())
        check_links(self, page, config)
        for marker in ('id="gg-content-protection-css"', 'id="gg-content-protection-js"'):
            self.assertEqual(page.count(marker), 1)
        self.assertNotIn('id="gg-content-protection-js"',
                         render_dashboard({**config, "contentProtection": False}, EDUCATION.parent))
        for value in ('id="gg-sidebar-toggle"', 'id="gg-days-panel"', 'id="gg-back-to-top"',
                      'study-navigation.js', 'Historical and Geographical Foundations',
                      'Full-Length Mock Test and Analysis'):
            self.assertIn(value, page)
        original = render_dashboard({**config, "enhancedNavigation": False}, EDUCATION.parent)
        self.assertNotIn('id="gg-sidebar-toggle"', original)
        self.assertNotIn('id="gg-back-to-top"', original)
        self.assertNotIn("study-navigation.js", original)
        self.assertIn("study-assertion-rules.js", original)

    def test_hindi_sahitya_publication(self):
        config = programme("hindi-sahitya")
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 61)))
        self.assertEqual([t["id"] for t in config["navigation"]["studyTabs"]],
                         ["master-notes", "analytical-questions", "mcq-practice", "revision-points"])
        page = render_dashboard(config, EDUCATION.parent)
        self.assertEqual(page.encode(), (EDUCATION / "hindi-sahitya/index.html").read_bytes())
        check_links(self, page, config)
        self.assertIn('lang="hi"', page)
        self.assertIn('href="syllabus/"', page)
        self.assertIn('id="gg-sidebar-toggle"', page)
        self.assertIn('id="gg-back-to-top"', page)
        self.assertIn('मास्टर नोट्स', page)

    def test_computer_science_publication(self):
        config = programme("computer-science")
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 61)))
        page = render_dashboard(config, EDUCATION.parent)
        self.assertEqual(page.encode(), (EDUCATION / "computer-science/index.html").read_bytes())
        check_links(self, page, config)
        self.assertIn("function studyMath(", page)
        self.assertIn("function studyIllustration(", page)

    def test_future_subject_and_publication_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = future(root)
            page = render_dashboard(config, root)
            for value in ('lang="hi"', 'data-programme="art"', "कला &amp; కళ", "अभ्यास",
                          "5-Day", "पाठ", config["baseUrl"], '"firstDay": 2',
                          "/education/art-source/content/day-04.json", "sha256-"):
                self.assertIn(value, page)
            self.assertNotIn("day-01/", page)
            # New programmes inherit controls without a special config setting.
            self.assertIn('id="gg-sidebar-toggle"', page)
            self.assertIn('id="gg-back-to-top"', page)
            self.assertIn('"title": "कला 4"', page)
            parsed = check_links(self, page, config)
            self.assertEqual(set(parsed.disabled), {1, 3, 5})
            self.assertIn("कला 4", parsed.links[4]["aria-label"])
            # Titles must be treated only as text, even if a source contains HTML.
            path = root / config["contentDirectory"] / "day-04.json"
            data = json.loads(path.read_text())
            data["title"] = "</script><script>alert(1)</script>"
            path.write_text(json.dumps(data))
            safe = render_dashboard(config, root)
            self.assertNotIn(data["title"], safe)
            self.assertIn(r"\u003c/script>", safe)
            self.assertIn("&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;", safe)
            self.assertEqual(DayLinks(safe).links[4]["aria-label"], "Day 04 — " + data["title"])
            path = root / config["contentDirectory"] / "day-02.json"
            original = json.loads(path.read_text())
            for changes in (dict(day=4), dict(programmeId="other"), dict(parts=[]),
                            dict(source=dict(contentStatus="draft"))):
                path.write_text(json.dumps({**original, **changes}))
                with self.assertRaises(ValueError):
                    render_dashboard(config, root)
