import copy
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from preview import HERE, check_text, load_preview, render_preview


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.samples = [json.loads(p.read_text(encoding="utf-8"))
                        for p in sorted((HERE / "samples").glob("*.json"))]

    def test_structure_and_language_links(self):
        for sample in self.samples:
            with self.subTest(programme=sample["programme"]):
                versions, total = load_preview(sample)
                self.assertEqual(len(versions["te"]), total)
                for original, localized in zip(versions["en"], versions["te"]):
                    # Preserve all structural data exactly, including question
                    # group refs, roles, labels, list IDs and item order.
                    skip = {"text", "rows", "emphasis"}
                    self.assertEqual({k: v for k, v in original.items() if k not in skip},
                                     {k: v for k, v in localized.items() if k not in skip})
                for lang, blocks in versions.items():
                    html = render_preview(sample, blocks, total, lang)
                    parser = PageParser()
                    parser.feed(html)
                    self.assertIn(("html", {"lang": lang}), parser.tags)
                    self.assertIn(("meta", {"name": "robots", "content": "noindex,nofollow"}), parser.tags)
                    links = [attrs for tag, attrs in parser.tags if tag == "a" and attrs.get("hreflang")]
                    self.assertEqual({a["href"] for a in links}, {"en.html", "te.html"})
                    self.assertEqual([a["lang"] for a in links if a.get("aria-current") == "page"], [lang])
                    section_ids = {attrs.get("id") for tag, attrs in parser.tags if tag == "section"}
                    self.assertEqual({p["id"] for p in sample["studyParts"]}, section_ids)
                    self.assertIn(("article", {"class": "question", "data-question-type": "mcq"}), parser.tags)
                    self.assertEqual(len([attrs for tag, attrs in parser.tags if attrs.get("id") == "gg-back-to-top"]), 1)
                    top = next(attrs for tag, attrs in parser.tags if attrs.get("id") == "gg-back-to-top")
                    self.assertIn("hidden", top)
                    self.assertEqual(top["aria-label"], "పాఠం ప్రారంభానికి వెళ్లండి" if lang == "te" else "Go to top")
                    self.assertEqual({a["data-language-page"] for a in links}, {"en.html", "te.html"})
                    self.assertNotIn("<script src=", html)
                    self.assertIn("position:sticky", html)
                    self.assertIn("window.scrollY < 500", html)
                    self.assertNotIn("rel=\"canonical\"", html)
                    self.assertIn("<table>", html)

    def test_current_pilot_coverage_and_exclusions(self):
        expected = {"dyeo": (822, 822), "telangana-history-geography": (867, 867)}
        for sample in self.samples:
            versions, total = load_preview(sample)
            self.assertEqual((len(versions["te"]), total), expected[sample["programme"]])
            html = render_preview(sample, versions["te"], total, "te")
            self.assertNotIn("thequint.com", html)
            self.assertNotIn("f(x)=", html)
        # Scholar initials are not multiple-choice option labels.
        check_text("B.F. Skinner", "బి.ఎఫ్. స్కిన్నర్", "scholar-test")

    def test_reject_incomplete_or_stale_source(self):
        for sample in self.samples:
            for mutation in ("missing", "stale", "status", "extra"):
                with self.subTest(programme=sample["programme"], mutation=mutation):
                    changed = copy.deepcopy(sample)
                    if mutation == "missing":
                        changed["blocks"].pop(next(iter(changed["blocks"])))
                    elif mutation == "stale":
                        changed["sourceBlob"] = "0" * 40
                    elif mutation == "status":
                        changed["status"] = "complete"
                    else:
                        changed["blocks"]["does-not-exist"] = "తెలుగు"
                    with self.assertRaises(ValueError):
                        load_preview(changed)

    def test_telangana_exclusion_inventory_and_glossary(self):
        sample = copy.deepcopy(self.samples[1])
        self.assertEqual(sample["programme"], "telangana-history-geography")
        versions, total = load_preview(sample)
        source = json.loads((HERE.parents[1] / sample["programme"] / "content/day-01.json").read_text(encoding="utf-8"))
        from preview import visible
        visible_ids = {b["id"] for p in source["parts"] for sub in p["subsections"] for b in sub["blocks"] if visible(b)}
        self.assertEqual(visible_ids - {b["id"] for b in versions["te"]}, set(sample["excludedSourceBlocks"]))
        self.assertEqual(len(sample["reviewedHiddenSourceBlocks"]), 24)
        # A multilingual glossary is intentionally not translated word for word.
        sample["blocks"]["d1-b531"][1][0] = "పురావస్తు శాస్త్రం"
        with self.assertRaisesRegex(ValueError, "glossary term changed"):
            load_preview(sample)

    def test_reject_incomplete_question(self):
        sample = copy.deepcopy(self.samples[0])
        # Exclude the last explanation yet claim the shortened range is complete.
        sample["sections"] = [["d1-b1", "d1-b737"], ["d1-b740", "d1-b1002"]]
        sample["blocks"].pop("d1-b738")
        sample["excludedSourceBlocks"]["d1-b738"] = "Test-only attempt to omit explanation."
        with self.assertRaisesRegex(ValueError, "question"):
            load_preview(sample)

    def test_complete_coverage_gate_and_matching_truth_values(self):
        for original in self.samples:
            sample = copy.deepcopy(original)
            first = sample["sections"][0][0]
            sample["sections"][0][0] = "d1-b2"
            sample["blocks"].pop(first)
            with self.assertRaisesRegex(ValueError, "every untranslated"):
                load_preview(sample)
        sample = copy.deepcopy(self.samples[0])
        sample["blocks"]["d1-b383"] = "A = తప్పు"
        with self.assertRaisesRegex(ValueError, "truth value"):
            load_preview(sample)
        sample = copy.deepcopy(self.samples[0])
        sample["blocks"]["d1-b887"] = "B–2"
        with self.assertRaisesRegex(ValueError, "matching answer"):
            load_preview(sample)

    def test_reject_changed_answers_numbers_and_table_shape(self):
        tests = [
            (0, "d1-b736", "సరైన సమాధానం: B) పరిమాణాత్మక మార్పు"),
            (0, "d1-b732", "B) భావోద్వేగ మార్పు"),
            (0, "d1-b15", "ఒక బాలుని ఎత్తు 110 cm నుంచి 130 cm కు పెరగడం."),
            (0, "d1-b50", [["పెరుగుదల", "వికాసం"]]),
            (1, "d1-b749", "సరైన సమాధానం: B"),
            (1, "d1-b25", "ఆధునిక తెలంగాణ రాష్ట్రం 2 జూన్ 2015న ఏర్పడి, 29వ రాష్ట్రంగా అవతరించింది."),
            (1, "d1-b24", "Untranslated prose"),
        ]
        for index, key, value in tests:
            with self.subTest(key=key):
                sample = copy.deepcopy(self.samples[index])
                sample["blocks"][key] = value
                with self.assertRaises(ValueError):
                    load_preview(sample)


if __name__ == "__main__":
    unittest.main()
