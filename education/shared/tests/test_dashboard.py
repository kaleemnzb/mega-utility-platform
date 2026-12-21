"""Dashboard fixtures are generated only in temporary directories."""

import json
import sys
import tempfile
import unittest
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

    def test_telangana_publication(self):
        folder = "telangana-history-geography"
        config = programme(folder)
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 46)))
        self.assertEqual(len(config["navigation"]["studyTabs"]), 7)
        self.assertIs(config["contentProtection"], True)
        page = render_dashboard(config, EDUCATION.parent)
        self.assertEqual(page.encode(), (EDUCATION / folder / "index.html").read_bytes())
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

    def test_planned_programmes(self):
        for folder in ("hindi-sahitya", "computer-science"):
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, "active"):
                render_dashboard(programme(folder), EDUCATION.parent)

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
            self.assertIn("button.disabled=!published[day]", page)
            # Titles must be treated only as text, even if a source contains HTML.
            path = root / config["contentDirectory"] / "day-04.json"
            data = json.loads(path.read_text())
            data["title"] = "</script><script>alert(1)</script>"
            path.write_text(json.dumps(data))
            safe = render_dashboard(config, root)
            self.assertNotIn(data["title"], safe)
            self.assertIn(r"\u003c/script>", safe)
            self.assertIn("topicLabel.textContent=title", safe)
            path = root / config["contentDirectory"] / "day-02.json"
            original = json.loads(path.read_text())
            for changes in (dict(day=4), dict(programmeId="other"), dict(parts=[]),
                            dict(source=dict(contentStatus="draft"))):
                path.write_text(json.dumps({**original, **changes}))
                with self.assertRaises(ValueError):
                    render_dashboard(config, root)
