"""Offline recovery with generated DOCX inputs only."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

from docx import Document

from enrichment import apply_batch, apply_reviews, export_batch, export_questions, load_batch, load_proposals, packet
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

    def paired_days(self):
        root = self.source.parent
        other = root / "Day 20.docx"
        other.write_bytes(self.original)
        s = Session(self.s.config, 20, [self.source, other], root)
        for day in (19, 20):
            s.process(day)
            s.approve(day, acknowledged=s.issues[day][1])
        path, errors = export_batch(s)
        self.assertFalse(errors)
        with ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), ["recovery-day-19.json", "recovery-day-20.json"])
            packets = [json.loads(archive.read(name)) for name in archive.namelist()]
        for bundle in packets:
            day = bundle["day"]
            bundle["proposals"][f"d{day}-b6"].update(answer="B", explanation="Eight bits.",
                                                   evidenceRefs=[f"d{day}-b2"])
        return s, packets

    def test_zip_validation_and_duplicate_day_isolation(self):
        s, packets = self.paired_days()
        path = s.folder / "completed.zip"
        broken = deepcopy(packets[1])
        broken["proposals"]["d20-b6"]["evidenceRefs"] = ["d19-b2"]
        with ZipFile(path, "w") as archive:
            archive.writestr("nested/one.json", json.dumps(packets[0]))
            archive.writestr("two.json", json.dumps(broken))
            archive.writestr("unreadable.json", "{")
        batches, failures = load_batch(s, [path])
        self.assertEqual(list(batches), [19])
        self.assertEqual(len(failures), 2)
        self.assertEqual(set(s.approvals), {19, 20})
        with ZipFile(path, "a") as archive:
            archive.writestr("duplicate.json", json.dumps(packets[0]))
        batches, failures = load_batch(s, [path])
        self.assertFalse(batches)
        self.assertEqual(len(failures), 3)
        (s.folder / "day-20.docx").write_bytes(b"changed")
        partial, errors = export_batch(s)
        self.assertEqual(list(errors), [20])
        with ZipFile(partial) as archive:
            self.assertEqual(archive.namelist(), ["recovery-day-19.json"])

    def test_batch_confirmation_edits_and_stale_day(self):
        s, packets = self.paired_days()
        paths = [s.folder / f"day-{b['day']}.json" for b in packets]
        for path, bundle in zip(paths, packets):
            write(path, bundle)
        batches, errors = load_batch(s, paths)
        self.assertFalse(errors)
        decisions = {n: deepcopy(proposals) for n, (_, proposals) in batches.items()}
        decisions[19]["d19-b6"]["explanation"] = "Reviewed explanation."
        with self.assertRaises(ValueError):
            apply_batch(s, batches, decisions)
        self.assertEqual(set(s.approvals), {19, 20})
        bad = deepcopy(decisions[19])
        bad["d19-b6"]["evidenceRefs"] = ["d19-b3"]
        self.assertTrue(apply_batch(s, batches, {19: bad}, confirmed=True)[1])
        self.assertTrue(apply_batch(s, batches, {19: {"d19-b15": None}}, confirmed=True)[1])
        self.assertIn(19, s.approvals)
        s.assign(20, 2, 2, "practice-recall")
        before = deepcopy(s.drafts[20])
        counts, errors = apply_batch(s, batches, decisions, confirmed=True)
        self.assertEqual(counts, {19: 1})
        self.assertEqual(len(errors), 1)
        self.assertEqual(before, s.drafts[20])
        self.assertNotIn(19, s.approvals)
        self.assertIn("Reviewed explanation.", s.preview(19).read_text(encoding="utf-8"))
        self.assertEqual(self.original, self.source.read_bytes())

    def test_bulk_table_selection_and_confirmation(self):
        import tkinter as tk
        from unittest.mock import patch
        from studio import BulkReview

        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display required")
        self.addCleanup(root.destroy)
        proposals = self.bundle["proposals"]
        proposals["d19-b6"] = self.proposal
        for ident in ("d19-b15", "d19-b16"):
            proposals[ident].update(answer="Eight bits", explanation="Definition", evidenceRefs=["d19-b2"])
        write(self.path, self.bundle)
        batches, errors = load_batch(self.s, [self.path])
        self.assertFalse(errors)
        with patch("tkinter.simpledialog.Dialog.wait_window"):
            dialog = BulkReview(root, batches)
        self.assertIn("Eight bits", dialog.detail.get("1.0", "end"))
        dialog.mark("Rejected")
        dialog.table.selection_set("1")
        dialog.mark("Deferred")
        dialog.select_all()
        self.assertEqual(list(dialog.states.values()), ["Rejected", "Deferred", "Selected"])
        with patch("studio.messagebox.showwarning"):
            self.assertFalse(dialog.validate())
        dialog.confirm.set(True)
        dialog.clear()
        self.assertFalse(dialog.confirm.get())
        dialog.table.selection_set("2")
        dialog.toggle()
        dialog.confirm.set(True)
        with patch("studio.AnswerReview") as editor:
            editor.return_value.result = dict(proposals["d19-b16"], explanation="Edited.")
            dialog.edit()
        self.assertFalse(dialog.confirm.get())
        dialog.confirm.set(True)
        self.assertTrue(dialog.validate())
        decisions, confirmed = dialog.result
        self.assertTrue(confirmed)
        self.assertIsNone(decisions[19]["d19-b6"])
        self.assertNotIn("d19-b15", decisions[19])
        self.assertEqual(decisions[19]["d19-b16"]["explanation"], "Edited.")
        dialog.cancel()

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
