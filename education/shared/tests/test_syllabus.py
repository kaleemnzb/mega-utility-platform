"""Day-wise syllabus parity and content checks."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "education/shared/python"))
from render_syllabus import render_syllabus


class SyllabusTests(unittest.TestCase):
    def test_dyeo_syllabus(self):
        path = ROOT / "education/dyeo"
        cfg = json.loads((path / "config.json").read_bytes())
        rows = json.loads((path / "syllabus/content.json").read_bytes())
        self.assertEqual([r["day"] for r in rows], list(range(1, 71)))
        for r in rows:
            self.assertTrue(r["coverage"].strip())
            lesson = json.loads((path / f'content/day-{r["day"]:02d}.json').read_bytes())
            self.assertEqual(r["title"], lesson["title"])
        page = render_syllabus(cfg, rows)
        self.assertEqual(page.encode(), (path / "syllabus/index.html").read_bytes())
        self.assertEqual(page.count('href="../day-'), 70)
        with self.assertRaises(ValueError):
            render_syllabus(cfg, rows[:-1])
