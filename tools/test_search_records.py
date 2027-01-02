import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from build_search_records import Extract, build, fields, section_type
from site_seo import ORIGIN, NAMESPACE


class SearchRecords(unittest.TestCase):
    def test_visible_sections_and_navigation_exclusion(self):
        p = Extract()
        p.feed("""<html lang="hi"><head><title>Example</title></head>
        <body><header>Header</header><main><nav>Navigation only</nav><h1>Title</h1>
        <section class="source-part" id="part-1"><h2>Notes</h2><p>आदिकाल <b>ज्ञान</b></p>
        <script>never index</script><table><tr><td>Data</td><td>Cell</td></tr></table></section>
        <section class="study-section" id="mcq_practice" hidden><h2>Questions</h2><p>Question text</p></section>
        </main><footer>Footer</footer></body></html>""")
        self.assertEqual(p.lang, "hi")
        self.assertEqual(len(p.sections), 2)
        text = "".join(p.sections[0]["text"])
        self.assertIn("आदिकाल ज्ञान", text)
        self.assertNotIn("never index", text)
        self.assertNotIn("Navigation", "".join(p.main))
        self.assertIn("Question text", "".join(p.sections[1]["text"]))
        self.assertEqual(section_type("PART 2 – PREVIOUS-YEAR QUESTIONS (PYQs) AND QUESTION-ANSWER PRACTICE"), "Question practice")
        self.assertEqual(section_type("పాఠం పరీక్ష", "lesson_test"), "Tests")

    def test_sitemap_drives_index_and_rejects_invalid_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            url = ORIGIN + "/education/computer-science/day-30/"
            folder = root / "education/computer-science/day-30"
            folder.mkdir(parents=True)
            path = folder / "index.html"
            page = f'<html lang="en"><head><title>Boolean Algebra | GyanGem</title><link rel="canonical" href="{url}"><meta name="description" content="Logic gates"></head><body><main><h1>Boolean Algebra</h1><section id="part-2" class="source-part"><h2>Master Notes</h2><p>De Morgan laws</p></section></main></body></html>'
            path.write_text(page, encoding="utf-8")
            (root / "draft.html").write_text("<p>Do not index this content</p>")
            (root / "sitemap.xml").write_text(f'<urlset xmlns="{NAMESPACE}"><url><loc>{url}</loc></url></urlset>')
            data = build(root)
            self.assertEqual([r["url"] for r in data["records"]], [urlsplit(url).path, urlsplit(url).path + "#part-2"])
            self.assertIn("De Morgan laws", data["records"][1]["content"])
            self.assertEqual(data["records"][1]["filters"]["Type"], ["Notes"])
            self.assertNotIn("Do not index", json.dumps(data))
            path.write_text(page.replace("<head>", '<head><meta name="robots" content="noindex">'))
            with self.assertRaisesRegex(ValueError, "Non-public"):
                build(root)

    def test_edition_medium_and_subject(self):
        self.assertEqual(fields("/education/student-corner/class-7/mathematics/lesson-01/te/", "te"),
                         ("School", "Telangana School Subjects", "7", "Mathematics", "Telugu"))
        self.assertEqual(fields("/education/student-corner/class-7/mathematics/lesson-01/", "en")[-1], "")


if __name__ == "__main__":
    unittest.main()
