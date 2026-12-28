import argparse
import copy
import json
import tempfile
import unittest
from pathlib import Path

from bulk_translate import apply_response, make_request, read_day, run, MODEL
from preview import load_preview
from translation_batches import next_batch


class BulkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.education = self.root / "repo/education"
        self.work = self.root / "drafts"
        folder = self.education / "dyeo"
        (folder / "content").mkdir(parents=True)
        (folder / "config.json").write_text('{"id":"dyeo"}', encoding="utf-8")
        source = {
            "schemaVersion": "2.0", "programmeId": "dyeo", "day": 3, "title": "Intelligence",
            "source": {"contentStatus": "source-complete"}, "parts": [
                {"id": "part-1", "title": "Foundation", "subsections": [{"blocks": [
                    {"id": "b1", "type": "paragraph", "text": "What is 2 + 3?",
                     "questionGroup": {"sourceBlockRefs": ["b1", "b2", "b3"]}},
                    {"id": "b2", "type": "paragraph", "text": "A. Five"},
                    {"id": "b3", "type": "paragraph", "text": "Correct answer: A"},
                    {"id": "b4", "type": "table", "rows": [["Year", "Value"], ["2026", "10"]]},
                    {"id": "hidden", "type": "paragraph", "text": "private note", "studentFacing": False}
                ]}]},
                {"id": "part-2", "title": "Revision", "subsections": [{"blocks": [
                    {"id": "b5", "type": "paragraph", "text": "Review all lessons"}
                ]}]}
            ]}
        (folder / "content/day-03.json").write_text(json.dumps(source), encoding="utf-8")
        self.answers = {
            "@title": ["ప్రజ్ఞ"], "@part-1": ["మౌలికాంశాలు"],
            "b1": ["2 + 3 ఎంత?"], "b2": ["A. ఐదు"], "b3": ["సరైన సమాధానం: A"],
            "b4": ["సంవత్సరం", "విలువ", "2026", "10"],
            "@part-2": ["పునశ్చరణ"], "b5": ["అన్ని పాఠాలను పునశ్చరణ చేయండి"]
        }

    def fake(self, key, model, items, max_output):
        return {"items": [{"id": i["id"], "values": self.answers[i["id"]]} for i in items]}, {}

    def args(self, **kw):
        return argparse.Namespace(**dict({"programme": "dyeo", "start_day": 3, "end_day": 3,
            "work_dir": self.work, "max_chars": 50, "max_output_tokens": 4096,
            "max_requests": 1, "model": MODEL, "run": True, "delay": 0}, **kw))

    def test_resume_draft_and_never_publish(self):
        args = self.args()
        calls, failures = run(args, "test", self.fake, self.education)
        self.assertEqual((calls, failures), (1, []))
        draft = self.work / "dyeo-day-03.json"
        first = json.loads(draft.read_text(encoding="utf-8"))
        self.assertEqual(set(first["blocks"]), {"b1", "b2", "b3"})
        run(args, "test", self.fake, self.education)
        run(args, "test", self.fake, self.education)
        final = json.loads(draft.read_text(encoding="utf-8"))
        self.assertEqual(final["publicationStatus"], "draft")
        self.assertEqual(final["coverageStatus"], "all-study-blocks-translated-for-review")
        self.assertEqual(len(load_preview(final, self.education)[0]["te"]), 5)
        self.assertEqual(final["studyParts"][1]["start"], "b5")
        self.assertFalse((self.education/"dyeo/day-03/te/index.html").exists())
        self.assertEqual(first["blocks"], {k: final["blocks"][k] for k in first["blocks"]})

    def test_invalid_responses_rejected_before_write(self):
        source, m, path = read_day("dyeo", 3, self.work, self.education)
        packet = next_batch("dyeo", 3, 8000, self.education, m)
        items = make_request(source, m, packet)
        valid, _ = self.fake("", MODEL, items, 4096)
        for mode in ("missing", "duplicate", "number", "answer", "cell"):
            response = copy.deepcopy(valid)
            if mode == "missing":
                response["items"].pop()
            elif mode == "duplicate":
                response["items"].append(response["items"][0])
            else:
                item = next(i for i in response["items"] if i["id"] ==
                            {"number": "b1", "answer": "b3", "cell": "b4"}[mode])
                item["values"] = {"number": ["2 + 4 ఎంత?"], "answer": ["సరైన సమాధానం: B"],
                                  "cell": ["విలువ"]}[mode]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                apply_response(source, m, packet, items, response, self.education)
        self.assertFalse(path.exists())
        self.assertNotIn("hidden", {i["id"] for i in items})

    def test_dry_run_no_api_no_writes_and_private_directory(self):
        def forbidden(*args):
            self.fail("dry run called API")
        self.assertEqual(run(self.args(run=False), None, forbidden, self.education), (0, []))
        self.assertFalse(self.work.exists())
        with self.assertRaises(ValueError):
            run(self.args(run=False, work_dir=self.education.parent), None, forbidden, self.education)

    def test_invalid_batch_does_not_replace_checkpoint(self):
        run(self.args(), "test", self.fake, self.education)
        path = self.work / "dyeo-day-03.json"
        old = path.read_bytes()
        calls, failures = run(self.args(), "test", lambda *a: (None, {}), self.education)
        self.assertEqual(calls, 1)
        self.assertTrue(failures)
        self.assertEqual(path.read_bytes(), old)

    def test_real_day_two_seeds(self):
        for programme, expected in (("dyeo", 158), ("telangana-history-geography", 15)):
            source, m, _ = read_day(programme, 2, self.work)
            packet = next_batch(programme, 2, max_chars=2000, manifest=m)
            self.assertEqual(packet["translated"], expected)
            items = make_request(source, m, packet)
            self.assertFalse(set(m["blocks"]) & {i["id"] for i in items})
            self.assertNotIn("@title", {i["id"] for i in items})

    def test_dyeo_day_two_pilot_preflight(self):
        source, m, _ = read_day("dyeo", 2, self.work)
        self.assertTrue({"d2-b196", "d2-b449", "d2-b903"} <= set(m["excludedSourceBlocks"]))
        # The later checklist is actually referenced by an indivisible source
        # question group. Never truncate that group or silently delete its members.
        self.assertNotIn("d2-b442", m["excludedSourceBlocks"])
        self.assertNotIn("d2-b443", m["excludedSourceBlocks"])
        packet = next_batch("dyeo", 2, max_chars=2000, manifest=m)
        items = make_request(source, m, packet)
        self.assertGreater(len(items), 1)
        self.assertEqual(packet["blocks"][0]["id"], "d2-b198")
        packet = next_batch("dyeo", 2, max_chars=8000, manifest=m)
        with self.assertRaisesRegex(ValueError, "source block d2-b442"):
            make_request(source, m, packet)
        args = self.args(start_day=2, end_day=2, max_chars=8000)
        self.assertEqual(run(args, "unused", lambda *a: self.fail("preflight called API")), (0, ["dyeo day 2"]))
        self.assertFalse(self.work.exists())
