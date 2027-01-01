"""Regression checks for the cross-programme academic presentation audit."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "education/shared/python"))
from gyangem_education.html_rendering import MATH_DELIMITER, validated_mathml

PROGRAMMES = ("dyeo", "telangana-history-geography", "hindi-sahitya", "computer-science")

def day(programme, n):
    return json.loads((ROOT / f"education/{programme}/content/day-{n:02}.json").read_bytes())

def blocks(data):
    return {b["id"]: b for p in data["parts"] for s in p["subsections"] for b in s["blocks"]}

class AcademicQuality(unittest.TestCase):
    def test_all_delimited_study_math_has_valid_native_markup(self):
        non_cs_count = 0
        for programme in PROGRAMMES:
            folder = ROOT / "education" / programme
            for p in (folder / "content").glob("day-*.json"):
                data = json.loads(p.read_bytes())
                formulas = data.get("presentation", {}).get("mathML", {})
                for b in blocks(data).values():
                    if b.get("studentFacing") is False or b.get("readingRole") == "repeat":
                        continue
                    for text in [b.get("text", "")] + [str(c) for row in b.get("rows", []) for c in row]:
                        for source in MATH_DELIMITER.findall(text):
                            self.assertTrue(validated_mathml(formulas.get(source)), (p, b["id"], source))
                            if programme != "computer-science":
                                non_cs_count += 1
                if formulas:
                    page = (folder / p.stem / "index.html").read_text()
                    self.assertIn("<math ", page)
                    visible = re.sub(r"<math[\s\S]*?</math>", "", page)
                    self.assertIsNone(MATH_DELIMITER.search(visible), p)
        self.assertGreaterEqual(non_cs_count, 352)

    def test_dyeo_mcq_answer_statuses_and_reference_integrity(self):
        for n in range(1, 71):
            by_id = blocks(day("dyeo", n))
            for b in by_id.values():
                g = b.get("questionGroup")
                if not g:
                    continue
                self.assertTrue(set(g["sourceBlockRefs"]) <= by_id.keys())
                if g["questionType"] == "mcq":
                    self.assertNotIn(g["answerStatus"], ("missing", "explanation-only", "conflicting"), b["id"])

    def test_day_54_answer_key_is_preserved_and_used(self):
        by_id = blocks(day("dyeo", 54))
        table = by_id["d54-b1044"]["rows"]
        for row in table[1:]:
            n, answer, explanation = row
            qid = f"d54-b{1003 + 2 * (int(n) - 1)}"
            item = by_id[qid + "-key-answer"]
            self.assertEqual(item["answerLabel"], answer)
            self.assertEqual(item["text"], f"Answer: {answer} — {explanation}")
            self.assertEqual(item["source"]["evidenceRefs"], ["d54-b1044"])
            self.assertIn(item["id"], by_id[qid]["questionGroup"]["sourceBlockRefs"])

    def test_hindi_only_duplicate_quiz_hidden(self):
        by_id = blocks(day("hindi-sahitya", 1))
        for old, revised in ((442,482),(447,491),(452,501),(457,510),(462,521)):
            self.assertEqual(by_id[f"d1-b{old}"]["text"], by_id[f"d1-b{revised}"]["text"])
            self.assertIs(by_id[f"d1-b{old}"]["studentFacing"], False)
            self.assertEqual(by_id[f"d1-b{revised}"]["questionGroup"]["answerStatus"], "explicit")
        for n in range(469, 476):
            self.assertIsNot(by_id[f"d1-b{n}"].get("studentFacing"), False)

if __name__ == "__main__":
    unittest.main()
