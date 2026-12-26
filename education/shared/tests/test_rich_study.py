"""Regression checks for content-bound native mathematics and original diagrams."""
import sys
import unittest
import json
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHARED / "python"))
from gyangem_education.html_rendering import render_text, render_block, block_text, validated_mathml, illustration_html, reading_css
from gyangem_education.day_v2 import render_day

TEX = r"\(A+0=A\)"
MATH = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>A</mi><mo>+</mo><mn>0</mn><mo>=</mo><mi>A</mi></math>'

class RichStudyTests(unittest.TestCase):
    def test_formula_inside_prose_and_split_emphasis(self):
        p = {"reading": True, "richStudyContent": True, "mathML": {TEX: MATH}}
        text = "Example: " + TEX + "."
        result = block_text({"text": text, "emphasis": [[1, 12, "strong"]]}, p)
        self.assertIn(MATH, result)
        self.assertNotIn(TEX, result)
        self.assertIn("Example", result.replace("</strong>", "").replace("<strong>", ""))
        self.assertIn("Example: " + MATH, render_text(text, p))

    def test_formula_in_table_and_legacy_fallback(self):
        b = {"type": "table", "rows": [["Formula"], [TEX]]}
        self.assertIn(MATH, render_block(b, {}, set(), {"mathML": {TEX: MATH}}))
        self.assertIn(TEX, render_block(b, {}, set(), {}))
        self.assertNotIn("study-illustration", reading_css())
        self.assertIn("study-illustration", reading_css(True))

    def test_display_formula_scrolls_in_html_wrapper_not_mathml(self):
        tex = r"\[A+0=A\]"
        math = MATH.replace("<math ", '<math display="block" ', 1)
        rendered = render_text(tex, {"mathML": {tex: math}})
        self.assertEqual(rendered, '<span class="study-math-display">' + math + '</span>')
        css = reading_css(True)
        self.assertIn("overflow-x: auto; overflow-y: hidden", css)
        self.assertIn("max-width: none; overflow: visible", css)
        self.assertNotIn("study-math-display", reading_css())
        self.assertNotIn("study-math-display", render_text(TEX, {"mathML": {TEX: MATH}}))

    def test_untrusted_markup_rejected(self):
        for s in ['<script>alert(1)</script>',
                  '<math xmlns="http://www.w3.org/1998/Math/MathML" onload="alert(1)"><mi>x</mi></math>',
                  '<math xmlns="http://www.w3.org/1998/Math/MathML"><annotation-xml><script/></annotation-xml></math>',
                  '<!DOCTYPE math><math xmlns="http://www.w3.org/1998/Math/MathML"/>']:
            self.assertIsNone(validated_mathml(s))
            self.assertIn(TEX, render_text(TEX, {"mathML": {TEX: s}}))
        self.assertEqual(illustration_html("x", {"illustrations": {"x":{"data":"https://external.example/image.svg"}}}), "")

    def test_every_computer_science_day_matches_generated_page(self):
        directory=SHARED.parent / "computer-science"
        cfg=json.loads((directory / "config.json").read_text())
        self.assertEqual(cfg["navigation"]["publishedDays"], list(range(1, 61)))
        for day in cfg["navigation"]["publishedDays"]:
            with self.subTest(day=day):
                data=json.loads((directory / "content" / f"day-{day:02d}.json").read_text())
                page=render_day(data,cfg)
                self.assertEqual(page.encode(),(directory/f"day-{day:02d}"/"index.html").read_bytes())
                self.assertTrue(all(validated_mathml(x) for x in data["presentation"].get("mathML",{}).values()))
                self.assertNotIn("images.openai.com/static-rsc",page)

if __name__=="__main__":
    unittest.main()
