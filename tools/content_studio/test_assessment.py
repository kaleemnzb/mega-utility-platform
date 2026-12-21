"""Conservative recognition and recovery of copied self-assessment quizzes."""
import json
import tempfile
import unittest
from pathlib import Path

from docx import Document
from extract import extract
from enrichment import packet
from workspace import ROOT, Session, blocks


class AssessmentTests(unittest.TestCase):
    def test_unlabelled_quiz_choices_and_explicit_feedback(self):
        config = json.loads((ROOT / "education/telangana-history-geography/config.json").read_text())
        doc = Document()
        for line in ("Master revision points", "A verified lesson fact.", "Final examination self-assessment",
                     "Quick knowledge test", "1. Which person?", "K. Jayashankar", "Gaddar", "Akula Bhumaiah",
                     "K. Manohar Reddy", "2. Which year?", "1992", "1997", "1998", "2001",
                     "Correct – 1992", "Submit answers", "Recommended source references",
                     "Submit answers before the deadline."):
            doc.add_paragraph(line)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "Day 1.docx"
            doc.save(path)
            session = Session(config, 1, [path], root)
            session.process(1)
            data = session.drafts[1]
            items = blocks(data)
            by_text = {b["text"]: b for b in items}
            groups = [b["questionGroup"] for b in items if "questionGroup" in b]
            self.assertEqual([g["questionType"] for g in groups], ["mcq", "mcq"])
            self.assertEqual([g["answerStatus"] for g in groups], ["self-assessment", "explicit"])
            self.assertEqual([by_text[x]["optionLabel"] for x in ("K. Jayashankar", "Gaddar", "Akula Bhumaiah", "K. Manohar Reddy")], list("ABCD"))
            self.assertEqual(by_text["Correct – 1992"]["answerLabel"], "A")
            self.assertFalse(by_text["Submit answers"]["studentFacing"])
            self.assertTrue(by_text["Submit answers before the deadline."].get("studentFacing", True))
            bundle = packet(session, 1)
            q = by_text["1. Which person?"]["id"]
            self.assertEqual(bundle["questions"][q]["options"]["A"]["text"], "A. K. Jayashankar")
            self.assertFalse(bundle["questions"][q]["reviewOnly"])
            page = session.preview(1).read_text()
            self.assertIn('study-option">A. K. Jayashankar', page)
            self.assertIn('study-answer">Correct answer: A. 1992', page)
            self.assertNotIn('>Submit answers<', page)

    def test_short_answer_not_inferred_from_isolated_fragments(self):
        config = json.loads((ROOT / "education/telangana-history-geography/config.json").read_text())
        doc = Document()
        for line in ("Self-assessment", "1. What are examples?", "One", "Two", "Three",
                     "Submit answers", "Master revision points", "A verified lesson fact."):
            doc.add_paragraph(line)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Day 1.docx"
            doc.save(path)
            data, _, _ = extract(path.read_bytes(), 1, config)
            self.assertFalse(any(b.get("optionLabel") for b in blocks(data)))


if __name__ == "__main__":
    unittest.main()
