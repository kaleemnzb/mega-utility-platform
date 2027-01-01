"""Parity, publication, rendering and CLI tests for the DyEO v2 adapter."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHARED_PYTHON = ROOT / "education" / "shared" / "python"
sys.path.insert(0, str(SHARED_PYTHON))

from gyangem_education.day_v2 import render_day as render_configured_day
from gyangem_education.dyeo_v2 import render_day, validate_day_publication
from gyangem_education.html_rendering import (
    numbering_type,
    render_block,
    render_source_blocks,
    render_text,
)

SOURCE = ROOT / "education" / "dyeo" / "content" / "day-01.json"
REFERENCE = ROOT / "education" / "dyeo" / "day-01" / "index.html"
ROOT_URL = "https://www.gyangem.com"


def day_one():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def first_byte_difference(expected, actual):
    limit = min(len(expected), len(actual))
    for index in range(limit):
        if expected[index] != actual[index]:
            return index
    return limit if len(expected) != len(actual) else None


def copy_cli_fixture(destination):
    education = destination / "education"
    shutil.copytree(ROOT / "education" / "shared" / "python", education / "shared" / "python")
    script = education / "dyeo" / "scripts" / "render_day_page.py"
    script.parent.mkdir(parents=True)
    shutil.copy2(ROOT / "education" / "dyeo" / "scripts" / "render_day_page.py", script)
    content = education / "dyeo" / "content"
    content.mkdir(parents=True)
    shutil.copy2(SOURCE.parents[1] / "config.json", education / "dyeo")
    shutil.copy2(SOURCE, content / "day-01.json")
    return script


class DayOneParityTests(unittest.TestCase):
    def test_rendered_day_one_is_byte_for_byte_identical(self):
        expected = REFERENCE.read_bytes()
        actual = render_day(day_one(), ROOT_URL).encode("utf-8")
        if actual != expected:
            position = first_byte_difference(expected, actual)
            start = max(0, position - 80)
            end = position + 160
            self.fail(
                "Day 1 HTML parity failed: "
                f"reference={len(expected)} bytes, generated={len(actual)} bytes, "
                f"first difference={position}; "
                f"reference context={expected[start:end]!r}; "
                f"generated context={actual[start:end]!r}"
            )

    def test_source_complete_day_one_passes_publication_gate(self):
        data = day_one()
        self.assertIsNone(validate_day_publication(data))
        self.assertIn("<h1>Day 01:", render_day(data, ROOT_URL))


class ConfiguredDayTests(unittest.TestCase):
    def test_dyeo_approved_days(self):
        root = ROOT / "education/dyeo"
        config = json.loads((root / "config.json").read_bytes())
        self.assertEqual(config["navigation"]["publishedDays"], list(range(1, 71)))
        self.assertIs(config["contentProtection"], True)
        self.assertIs(config["enhancedNavigation"], True)
        reviewed = 0
        for day in config["navigation"]["publishedDays"]:
            with self.subTest(day=day):
                data = json.loads((root / f"content/day-{day:02d}.json").read_bytes())
                page = render_configured_day(data, config)
                self.assertEqual(page.encode(), (root / f"day-{day:02d}/index.html").read_bytes())
                for marker in ('id="gg-content-protection-js"', 'id="gg-back-to-top"'):
                    self.assertEqual(page.count(marker), 1)
                by_id = {b["id"]: b for part in data["parts"] for sub in part["subsections"] for b in sub["blocks"]}
                for block in by_id.values():
                    group = block.get("questionGroup", {})
                    if group.get("answerStatus") != "reviewed":
                        continue
                    reviewed += 1
                    for r in group["sourceBlockRefs"][-2:]:
                        self.assertTrue(by_id[r]["source"]["evidenceRefs"])
                        self.assertTrue(set(by_id[r]["source"]["evidenceRefs"]) <= by_id.keys())
        self.assertEqual(reviewed, 10)

    def test_telangana_approved_days(self):
        root = ROOT / "education/telangana-history-geography"
        config = json.loads((root / "config.json").read_bytes())
        self.assertEqual(config["displayName"], "Telangana History, Geography and Movement")
        self.assertIs(config["contentProtection"], True)
        reviewed = 0
        for day in config["navigation"]["publishedDays"]:
            with self.subTest(day=day):
                data = json.loads((root / f"content/day-{day:02d}.json").read_bytes())
                self.assertEqual(data["day"], day)
                page = render_configured_day(data, config)
                self.assertEqual(page.encode(), (root / f"day-{day:02d}/index.html").read_bytes())
                for marker in ('id="gg-content-protection-css"', 'id="gg-content-protection-js"'):
                    self.assertEqual(page.count(marker), 1)
                self.assertNotIn('id="gg-content-protection-js"',
                                 render_configured_day(data, {**config, "contentProtection": False}))
                self.assertEqual(page.count('id="gg-back-to-top"'), 1)
                self.assertEqual(page.count('study-navigation.js'), 1)
                self.assertNotIn('id="gg-back-to-top"',
                                 render_configured_day(data, {**config, "enhancedNavigation": False}))
                by_id = {b["id"]: b for part in data["parts"] for sub in part["subsections"]
                         for b in sub["blocks"]}
                for block in by_id.values():
                    group = block.get("questionGroup", {})
                    if group.get("answerStatus") != "reviewed" or group["questionType"] != "mcq":
                        continue
                    reviewed += 1
                    answer, explanation = [by_id[r] for r in group["sourceBlockRefs"][-2:]]
                    self.assertEqual([answer["readingRole"], explanation["readingRole"]], ["answer", "explanation"])
                    for item in (answer, explanation):
                        self.assertTrue(item["text"].strip())
                        self.assertTrue(item["source"]["evidenceRefs"])
                        self.assertTrue(set(item["source"]["evidenceRefs"]) <= by_id.keys())
        self.assertGreaterEqual(reviewed, 505)  # Preserve the published reviewed-answer baseline; new reviewed MCQs may be added.

    def test_same_day_across_programmes(self):
        data = dict(schemaVersion="2.0", day=2, title="Study & Recall",
                    source=dict(contentStatus="source-complete"),
                    parts=[dict(number=1, title="Master Notes", subsections=[
                        dict(id="notes", blocks=[dict(id="h", type="heading", text="विषय"),
                                                 dict(id="p", type="paragraph", text="తెలుగు")])])])
        for folder in ("telangana-history-geography", "hindi-sahitya", "computer-science", "future"):
            with self.subTest(folder=folder):
                template = "computer-science" if folder == "future" else folder
                config = json.loads((ROOT / "education" / template / "config.json").read_text(encoding="utf-8"))
                if folder == "future":
                    config.update(id="future", displayName="Art & Design", language="fr",
                                  baseUrl=ROOT_URL + "/education/art/", contentDirectory="education/art/content/")
                config["publicationStatus"] = "planned"
                with self.assertRaisesRegex(ValueError, "active"):
                    render_configured_day(data, config)
                config["publicationStatus"] = "active"
                config["navigation"].update(dayCount=9, publishedDays=[2])
                # Synthetic fixture has no approved Telugu translations. Production locale guards remain strict.
                config.get("extensions", {}).pop("academicTelugu", None)
                page = render_configured_day(data, config)
                for value in (config["baseUrl"] + "day-02/", f'lang="{config["language"]}"',
                              "9-Day " + config["displayName"].replace("&", "&amp;"),
                              "Master Notes", "विषय", "తెలుగు"):
                    self.assertIn(value, page)
                self.assertNotIn("DyEO", page)
                self.assertIn('id="gg-back-to-top"', page)
                for change in (dict(day=1), dict(day=10), dict(programmeId="other"), dict(schemaVersion="1.0")):
                    with self.assertRaises(ValueError):
                        render_configured_day({**data, **change}, config)


class PublicationGateTests(unittest.TestCase):
    def test_source_incomplete_day_is_rejected(self):
        data = day_one()
        data["source"]["contentStatus"] = "draft"
        with self.assertRaisesRegex(ValueError, "source content is marked source-complete"):
            render_day(data, ROOT_URL)

    def test_empty_placeholder_day_is_rejected(self):
        data = day_one()
        data["parts"] = []
        with self.assertRaisesRegex(ValueError, "empty or placeholder day"):
            render_day(data, ROOT_URL)

    def test_day_with_sections_but_no_blocks_is_rejected(self):
        data = day_one()
        for part in data["parts"]:
            for subsection in part.get("subsections", []):
                subsection["blocks"] = []
        with self.assertRaisesRegex(ValueError, "empty or placeholder day"):
            render_day(data, ROOT_URL)


class RenderingBehaviorTests(unittest.TestCase):
    def test_html_is_escaped_and_emphasis_is_selective(self):
        self.assertEqual(render_text("<img src=x>&", {}), "&lt;img src=x&gt;&amp;")
        rendered = render_text(
            "Piaget describes maturation.",
            {"highlightTerms": ["maturation"], "boldTerms": ["Piaget"]},
        )
        self.assertEqual(
            rendered,
            '<strong class="key-term">Piaget</strong> describes '
            '<mark class="concept-highlight">maturation</mark>.',
        )

    def test_highlight_precedence_is_preserved_for_duplicate_terms(self):
        rendered = render_text(
            "Piaget",
            {"highlightTerms": ["Piaget"], "boldTerms": ["Piaget"]},
        )
        self.assertEqual(rendered, '<mark class="concept-highlight">Piaget</mark>')

    def test_numbering_formats_and_consecutive_lists_are_preserved(self):
        self.assertEqual(numbering_type("decimal"), "1")
        self.assertEqual(numbering_type("upperRoman"), "I")
        self.assertEqual(numbering_type("lowerRoman"), "i")
        self.assertEqual(numbering_type("upperLetter"), "A")
        self.assertEqual(numbering_type("lowerLetter"), "a")
        blocks = [
            {
                "id": "item-one", "type": "listItem", "text": "First",
                "list": {"listId": "roman", "format": "upperRoman", "ordinal": 4},
            },
            {
                "id": "item-two", "type": "listItem", "text": "Second",
                "list": {"listId": "roman", "format": "upperRoman", "ordinal": 5},
            },
            {
                "id": "item-three", "type": "listItem", "text": "Third",
                "list": {"listId": "decimal", "format": "decimal", "ordinal": 1},
            },
        ]
        rendered = render_source_blocks(blocks, {})
        self.assertIn('<ol start="4" type="I" class="source-list"><li>First</li><li>Second</li></ol>', rendered)
        self.assertIn('<ol type="1" class="source-list"><li>Third</li></ol>', rendered)
        self.assertEqual(rendered.count("<ol"), 2)

    def test_table_preserves_rows_cells_and_safe_text(self):
        table = {
            "id": "table", "type": "table",
            "rows": [["A & B", "Second column"], ["Row 1", "Cell 1"], ["Row 2", "Cell 2"]],
        }
        rendered = render_block(table, {}, set(), {})
        self.assertLess(rendered.index("A &amp; B"), rendered.index("Second column"))
        self.assertLess(rendered.index("Row 1"), rendered.index("Row 2"))
        self.assertLess(rendered.index("Cell 1"), rendered.index("Cell 2"))

    def test_question_group_references_keep_their_order_and_render_once(self):
        blocks = [
            {
                "id": "question", "type": "paragraph",
                "questionGroup": {"questionType": "mcq", "sourceBlockRefs": ["option-b", "option-a"]},
            },
            {"id": "option-a", "type": "paragraph", "text": "Option A"},
            {"id": "option-b", "type": "paragraph", "text": "Option B"},
        ]
        rendered = render_source_blocks(blocks, {})
        self.assertLess(rendered.index("Option B"), rendered.index("Option A"))
        self.assertEqual(rendered.count("Option A"), 1)
        self.assertIn('<article class="question" data-question-type="mcq">', rendered)

    def test_non_student_facing_and_source_spacing_blocks_are_excluded(self):
        blocks = [
            {"id": "hidden", "type": "paragraph", "text": "Internal only", "studentFacing": False},
            {"id": "spacing", "type": "sourceSpacing", "text": "  "},
            {"id": "shown", "type": "paragraph", "text": "line one\n  line two"},
        ]
        rendered = render_source_blocks(blocks, {})
        self.assertNotIn("Internal only", rendered)
        self.assertNotIn("sourceSpacing", rendered)
        self.assertIn("line one\n  line two", rendered)

    def test_unknown_block_type_is_ignored_without_interpreting_html(self):
        blocks = [
            {"id": "unknown", "type": "rawHtml", "text": "<script>alert(1)</script>"},
        ]
        self.assertEqual(render_source_blocks(blocks, {}), "")


class CliCompatibilityTests(unittest.TestCase):
    def test_default_input_and_output_paths_work_in_temporary_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            script = copy_cli_fixture(Path(directory))
            result = subprocess.run(
                [sys.executable, str(script)],
                cwd=directory,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Generated ", result.stdout)
            generated = Path(directory) / "education" / "dyeo" / "day-01" / "index.html"
            self.assertEqual(generated.read_bytes(), REFERENCE.read_bytes())

    def test_explicit_data_root_url_and_output_arguments_work(self):
        with tempfile.TemporaryDirectory() as directory:
            script = copy_cli_fixture(Path(directory))
            alternate_data = Path(directory) / "alternate" / "lesson.json"
            alternate_data.parent.mkdir()
            data = day_one()
            data["title"] = "CLI Verification"
            alternate_data.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            output = Path(directory) / "custom-output" / "result.html"
            result = subprocess.run(
                [
                    sys.executable, str(script),
                    "--data", str(alternate_data),
                    "--root-url", "https://example.test/base/",
                    "--out", str(output),
                ],
                cwd=directory,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"Generated {output}", result.stdout)
            html = output.read_text(encoding="utf-8")
            self.assertIn('href="https://example.test/base/education/dyeo/day-01/"', html)
            self.assertIn("<h1>Day 01: CLI Verification</h1>", html)

    def test_incomplete_data_keeps_nonzero_cli_error_and_does_not_write_output(self):
        with tempfile.TemporaryDirectory() as directory:
            script = copy_cli_fixture(Path(directory))
            invalid_data = Path(directory) / "alternate" / "incomplete.json"
            invalid_data.parent.mkdir(exist_ok=True)
            data = day_one()
            data["source"]["contentStatus"] = "draft"
            invalid_data.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            output = Path(directory) / "must-not-exist.html"
            result = subprocess.run(
                [
                    sys.executable, str(script), "--data", str(invalid_data), "--out", str(output),
                ],
                cwd=directory,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("source content is marked source-complete", result.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
