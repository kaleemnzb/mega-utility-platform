"""Offline recovery with generated DOCX inputs only."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from docx import Document

from enrichment import apply_reviews, export_questions, load_proposals, packet
from workspace import ROOT, Session, blocks, write


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        config = json.loads((ROOT / "education/computer-science/config.json").read_text())
        config.update(id="future", displayName="Future", baseUrl="https://www.gyangem.com/education/future/",
                      contentDirectory="education/future/content/")
        doc = Document()
        doc.add_heading("Master Notes", 1)
        doc.add_paragraph("A byte contains eight bits. आठ • ఎనిమిది")
        doc.add_table(1, 2).cell(0, 0).text = "Eight bits"
        for line in ("Reset practice test", "High-yield MCQs", "Q1. How many bits?", "A. Four\nB. Eight",
                     "Q2. First letter?", "A. X", "B. Y", "Answer: A", "Q3. Ambiguous?", "A. Only one",
                     "Analytical questions", "Q4. Define a byte.", "Q5. Unsupported?"):
            doc.add_paragraph(line)
        self.source = root / "Day 19.docx"
        doc.save(self.source)
        self.original = self.source.read_bytes()
        self.s = Session(config, 19, [self.source], root)
        self.s.process(19)
        self.path = export_questions(self.s, 19)
        self.bundle = json.loads(self.path.read_bytes())
        self.proposal = dict(self.bundle["proposals"]["d19-b6"], answer="B", explanation="Eight bits.", evidenceRefs=["d19-b2", "d19-b3"])

    def test_review_and_render(self):
        s = self.s
        s.approve(19, acknowledged=s.issues[19][1])
        before = deepcopy(s.drafts[19])
        self.assertEqual(set(self.bundle["proposals"]), {"d19-b6", "d19-b15", "d19-b16"})
        self.assertTrue(self.bundle["questions"]["d19-b12"]["reviewOnly"])
        self.assertEqual(self.bundle["notes"]["d19-b3"], [["Eight bits", ""]])
        self.assertNotIn("d19-b4", self.bundle["notes"])
        self.assertNotIn("d19-b11", self.bundle["notes"])
        self.assertEqual(self.bundle["questions"]["d19-b6"]["options"]["B"]["block"], "d19-b7")
        self.bundle["proposals"].update({"d19-b6": self.proposal,
            "d19-b15": dict(self.bundle["proposals"]["d19-b15"], answer="Eight bits", explanation="Definition", evidenceRefs=["d19-b2"])})
        write(self.path, self.bundle)
        snapshot, pending = load_proposals(s, 19, self.path)
        self.assertEqual(before, s.drafts[19])
        self.assertIn(19, s.approvals)
        pending["d19-b6"]["explanation"] = "Eight <bits> • आठ"
        self.assertEqual(apply_reviews(s, 19, snapshot, pending), 2)
        self.assertNotIn(19, s.approvals)
        with self.assertRaises(ValueError):
            s.stage()
        page = s.preview(19).read_text(encoding="utf-8")
        self.assertIn('study-answer">B</p>', page)
        self.assertIn("Eight &lt;bits&gt; • आठ", page)
        self.assertIn('study-answer">Eight bits</p>', page)
        self.assertEqual(page.count("Eight &lt;bits&gt;"), 1)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(set(packet(s, 19)["proposals"]), {"d19-b16"})
        self.assertFalse(any("d19-b6: no answer" in w for w in s.issues[19][1]))
        self.assertTrue(any("d19-b16: no answer" in w for w in s.issues[19][1]))
        current = blocks(s.drafts[19])
        self.assertEqual([b["id"] for b in current if b["source"].get("kind") != "reviewed"],
                         [b["id"] for b in blocks(before)])
        self.assertEqual(current[7]["source"]["evidenceRefs"], ["d19-b2", "d19-b3"])
        with self.assertRaises(ValueError):
            load_proposals(s, 19, self.path)

    def test_invalid_import_and_stale_review(self):
        s = self.s
        before = deepcopy(s.drafts[19])
        for key in ("day", "sourceHash", "draftHash", "programme"):
            write(self.path, {**self.bundle, key: "wrong"})
            with self.assertRaises(ValueError):
                load_proposals(s, 19, self.path)
        for ident, edits in (("d19-b8", {}), ("d19-b12", {}), ("d19-b15", {}), ("d19-b6", {"answer": "C"}),
                             ("d19-b6", {"answer": "A or B"}), ("d19-b6", {"explanation": ""}),
                             ("d19-b6", {"evidenceRefs": []}), ("d19-b6", {"evidenceRefs": ["d19-b7"]}),
                             ("d19-b6", {"evidenceRefs": ["d20-b2"]})):
            write(self.path, dict(self.bundle, proposals={ident: {**self.proposal, **edits}}))
            with self.assertRaises(ValueError):
                load_proposals(s, 19, self.path)
        for field in ("context", "options"):
            changed = deepcopy(self.bundle)
            changed["questions"]["d19-b6"][field].clear()
            write(self.path, changed)
            with self.assertRaises(ValueError):
                load_proposals(s, 19, self.path)
        self.assertEqual(s.drafts[19], before)
        s.assign(19, 2, 2, "practice-recall")
        with self.assertRaises(ValueError):
            apply_reviews(s, 19, self.bundle, {"d19-b6": self.proposal})

    def test_rejection_and_source_integrity(self):
        s = self.s
        s.approve(19, acknowledged=s.issues[19][1])
        before = deepcopy(s.drafts[19])
        self.assertEqual(apply_reviews(s, 19, self.bundle, {"d19-b6": None}), 0)
        self.assertEqual(s.drafts[19], before)
        self.assertIn(19, s.approvals)
        with self.assertRaises(ValueError):
            apply_reviews(s, 19, self.bundle, {"d19-b6": self.proposal, "d19-b15": {}})
        self.assertEqual(s.drafts[19], before)
        (s.folder / "day-19.docx").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            export_questions(s, 19)
