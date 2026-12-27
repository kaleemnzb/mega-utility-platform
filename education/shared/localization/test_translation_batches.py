import json
import unittest
from preview import HERE, EDUCATION, load_preview
from translation_batches import next_batch
from render_live_pilot import render_live

class DraftBatchTests(unittest.TestCase):
    def test_day_two_progress_stays_in_draft_workflow(self):
        for path in sorted((HERE/"drafts").glob("*.json")):
            m=json.loads(path.read_bytes())
            result,total=load_preview(m)
            self.assertEqual(m["publicationStatus"],"draft")
            self.assertLess(len(result["te"]),total)
            with self.assertRaises(ValueError):
                render_live(m)
            self.assertFalse((EDUCATION/m["programme"]/f"day-{m['day']:02d}/te/index.html").exists())
            packet=next_batch(m["programme"],m["day"])
            self.assertEqual(packet["sourceBlob"],m["sourceBlob"])
            self.assertEqual(packet["translated"],len(result["te"]))
            self.assertGreater(packet["remaining"],0)
            self.assertGreater(packet["nextBatchBlocks"],0)
            self.assertFalse(set(m["blocks"]) & {b["id"] for b in packet["blocks"]})
            self.assertFalse(set(m["excludedSourceBlocks"]) & {b["id"] for b in packet["blocks"]})
