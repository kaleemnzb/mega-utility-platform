"""Conservative recognition and recovery of copied self-assessment quizzes."""
import json
import tempfile
import unittest
from pathlib import Path

from docx import Document
from extract import extract, read_schedule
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

    def test_topic_name_schedule_header_preserves_short_titles(self):
        from io import BytesIO
        doc = Document()
        for day, title in ((1, "Computer Fundamentals"), (2, "Data Representation")):
            table = doc.add_table(rows=2, cols=3)
            for cell, value in zip(table.rows[0].cells, ("Day", "Topic name", "Detailed coverage of the topic")):
                cell.text = value
            for cell, value in zip(table.rows[1].cells, (str(day), title, "Detailed syllabus coverage")):
                cell.text = value
        raw = BytesIO()
        doc.save(raw)
        titles, errors = read_schedule(raw.getvalue(), 2)
        self.assertEqual(titles, {1: "Computer Fundamentals", 2: "Data Representation"})
        self.assertFalse(errors)

    def test_explicit_feedback_letter_joined_to_explanation(self):
        from io import BytesIO
        from gyangem_education.day_v2 import render_day
        config = json.loads((ROOT / "education/computer-science/config.json").read_text())
        config["navigation"].update(dayCount=1, publishedDays=[1])
        config["publicationStatus"] = "active"
        doc = Document()
        doc.add_paragraph("Day 1 – Computer Fundamentals")
        doc.add_paragraph("Self-assessment")
        for line in ("1. Who designed the Analytical Engine?", "A. Ada Lovelace", "B. Charles Babbage",
                     "C. Alan Turing", "D. Blaise Pascal"):
            doc.add_paragraph(line)
        feedback = doc.add_paragraph()
        feedback.add_run("Correct – Answer: B").bold = True
        feedback.add_run("Charles Babbage designed the Analytical Engine.")
        for line in ("2. Which answer?", "A. One", "B. Two", "C. Three", "D. Four",
                     "Correct – Answer: Because the text is ambiguous"):
            doc.add_paragraph(line)
        raw = BytesIO()
        doc.save(raw)
        data, errors, warnings = extract(raw.getvalue(), 1, config)
        self.assertFalse(errors)
        items = blocks(data)
        groups = [b["questionGroup"] for b in items if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups], ["explicit", "self-assessment"])
        answer = next(b for b in items if b.get("answerLabel") == "B")
        self.assertEqual(answer["text"], "Correct – Answer: BCharles Babbage designed the Analytical Engine.")
        self.assertEqual(answer["readingRole"], "answer")
        data["source"]["contentStatus"] = "source-complete"
        page = render_day(data, config)
        self.assertIn("Correct answer: B. Charles Babbage designed the Analytical Engine.", page)

    def test_explicit_inline_verdicts_and_incorrect_attempt_key(self):
        from io import BytesIO
        config = json.loads((ROOT / "education/computer-science/config.json").read_text())
        doc = Document()
        for line in ("MCQ Practice", "Q1. Which device performs arithmetic?",
                     "A. ALU – Correct: Arithmetic operations.", "B. CU – Incorrect: Controls execution.",
                     "C. RAM – Incorrect: Stores data.", "D. Disk – Incorrect: Secondary storage.",
                     "Q2. Which is a volatile memory?", "A. ROM", "B. RAM", "C. Disk", "D. Flash",
                     "Incorrect – Answer: B", "RAM is volatile.",
                     "Q3. Choose the term.", "A. Correctness without a verdict", "B. Incorrect claim",
                     "C. Option three", "D. Option four"):
            doc.add_paragraph(line)
        raw = BytesIO(); doc.save(raw)
        data, errors, warnings = extract(raw.getvalue(), 1, config)
        self.assertFalse(errors)
        items = blocks(data)
        groups = [b["questionGroup"] for b in items if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups], ["explicit-verdict", "explicit", "missing"])
        self.assertEqual(next(b for b in items if b.get("text")=="Incorrect – Answer: B")["answerLabel"],"B")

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
