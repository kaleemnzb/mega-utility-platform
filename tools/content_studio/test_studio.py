import base64
import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import Mock, patch

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml

from extract import extract, inventory, read_schedule
from workspace import ROOT, Session, blocks


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "documents"
        self.source.mkdir()
        self.day = self.source / "Day 01.docx"
        self.schedule = self.source / "TG syllabus.docx"
        self.config = json.loads((ROOT / "education/computer-science/config.json").read_text())
        self.config.update(id="future", displayName="Future", baseUrl="https://www.gyangem.com/education/future/",
                           contentDirectory="education/future/content/")
        doc = Document()
        doc.add_paragraph("Part 1: Foundations")
        doc.add_heading("PART 1 — Comprehensive textbook learning", 1)
        doc.add_paragraph("TOPICS:")
        p = doc.add_paragraph()
        p.add_run("हिंदी").bold = True
        p.add_run("\nతెలుగు").font.highlight_color = WD_COLOR_INDEX.YELLOW
        t = doc.add_table(2, 2)
        t.cell(0, 0).merge(t.cell(0, 1)).text = "Merged"
        t.cell(1, 1).text = "Value"
        doc.add_paragraph("item", style="List Number")
        doc.add_paragraph("bullet", style="List Bullet")
        doc.add_heading("PART 3: Question–answer analysis", 2)
        for text in ("Q1. Example?", "A) One", "B) Two", "Answer: A", "Explanation: One",
                     "Not an official PYQ", "Continue generating from prompt.docx"):
            doc.add_paragraph(text)
        doc.save(self.day)
        schedule = Document()
        t = schedule.add_table(2, 2)
        t.cell(0, 0).text = "Day"
        t.cell(1, 0).text = "Day 1"
        t.cell(1, 1).text = "हिंदी"
        schedule.add_table(1, 1).cell(0, 0).text = "Private detail"
        schedule.save(self.schedule)

    def test_image_result_metadata_and_citation_protection(self):
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.oxml.ns import qn
        doc = Document()
        doc.add_heading("Main notes", 1)
        doc.add_paragraph("Jai Andhra Movement")
        def hyperlink(p, title, target):
            rel_id = doc.part.relate_to(target, RT.HYPERLINK, is_external=True)
            node = OxmlElement("w:hyperlink")
            node.set(qn("r:id"), rel_id)
            run = OxmlElement("w:r")
            text = OxmlElement("w:t")
            text.text = title
            run.append(text)
            node.append(run)
            p._p.append(node)
        thumbnail = "https://images.openai.com/static-rsc-4/example?purpose=inline"
        hyperlink(doc.add_paragraph(), "Unrelated cinema article | Example media", thumbnail)
        hyperlink(doc.add_paragraph(), "example.com", "https://example.com/article")
        hyperlink(doc.add_paragraph(), "Another gallery thumbnail", thumbnail)
        doc.add_heading("Meaning and background", 2)
        doc.add_paragraph("The movement was a political agitation.")
        hyperlink(doc.add_paragraph(), "Original research article | Journal", "https://journal.example.org/article")
        hyperlink(doc.add_paragraph(), "journal.example.org", "https://journal.example.org/article")
        p = doc.add_paragraph("Educational material with a linked ")
        hyperlink(p, "illustration", thumbnail)
        hyperlink(doc.add_paragraph(), "Unverified lookalike", "https://images.openai.com.example.org/static-rsc-4/example?purpose=inline")
        hyperlink(doc.add_paragraph(), "example.org", "https://example.org/article")
        doc.add_heading("Practice questions", 1)
        doc.add_paragraph("Q1. Choose the correct answer.")
        hyperlink(doc.add_paragraph(), "A. A relevant choice", thumbnail)
        doc.add_paragraph("B. Another choice")
        doc.add_paragraph("Correct answer: A")
        doc.save(self.day)
        from copy import deepcopy
        from gyangem_education.day_v2 import render_day
        data, errors, warnings = extract(self.day.read_bytes(), 1, self.config)
        self.assertFalse(errors)
        items = {b.get("text",""): b for b in blocks(data)}
        for value in ("Unrelated cinema article | Example media", "example.com", "Another gallery thumbnail"):
            self.assertIs(items[value]["studentFacing"], False)
            self.assertIn("reviewGroup", items[value])
        for value in ("Jai Andhra Movement", "Meaning and background", "The movement was a political agitation.",
                      "Original research article | Journal", "journal.example.org",
                      "Educational material with a linked illustration", "Unverified lookalike", "example.org",
                      "A. A relevant choice"):
            self.assertIsNot(items[value].get("studentFacing"), False, value)
        self.assertTrue(any("verified inline image-search result" in w for w in warnings))
        config = deepcopy(self.config)
        config["publicationStatus"] = "active"
        config["navigation"].update(dayCount=1, publishedDays=[1])
        data["source"]["contentStatus"] = "source-complete"
        preview = render_day(data, config)
        self.assertNotIn("Unrelated cinema article", preview)
        self.assertIn("Original research article", preview)
        for value in ("Unrelated cinema article | Example media", "example.com", "Another gallery thumbnail"):
            items[value]["studentFacing"] = True
        self.assertIn("Unrelated cinema article", render_day(data, config))

    def checkbox_document(self, *, prop="", extra="", guid="5512D116", reltype="control"):
        doc = Document(self.day)
        xml = (f'<ax:ocx xmlns:ax="http://schemas.microsoft.com/office/2006/activeX" '
               f'ax:classid="{{{guid}-5CC6-11CF-8D67-00AA00BDCE1D}}" '
               f'ax:persistence="persistPropertyBag">{prop}</ax:ocx>')
        part = Part(PackURI("/word/activeX/activeX1.xml"), "application/vnd.ms-office.activeX+xml",
                    xml.encode(), doc.part.package)
        rid = doc.part.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/" + reltype)
        for index in (3, 8):
            doc.paragraphs[index].runs[0]._r.append(parse_xml(
                '<w:object xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:v="urn:schemas-microsoft-com:vml"><v:shape><v:imagedata/>'
                f'{extra}</v:shape><w:control w:name="HTMLCheckbox1" r:id="{rid}"/></w:object>'))
        buf = BytesIO()
        doc.save(buf)
        return buf.getvalue()

    def test_graphical_checkboxes_private_only(self):
        expected = extract(self.day.read_bytes(), 1, self.config)[0]
        raw = self.checkbox_document()
        self.day.write_bytes(raw)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        self.assertEqual(self.day.read_bytes(), raw)
        self.assertEqual(s.drafts[1], expected)
        report = json.loads((s.folder / "report-1.json").read_text())
        self.assertFalse(report["errors"])
        self.assertEqual(report["excludedControlCount"], 2)
        first, second = report["excludedControls"]
        self.assertEqual((first["paragraph"], first["run"]), (4, 1))
        self.assertGreater(second["paragraph"], 4)
        self.assertEqual(first["classification"], "MSForms.HTMLCheckbox")
        self.assertTrue(first["reason"])
        self.assertTrue(any("checkbox" in w for w in report["warnings"]))
        self.assertNotRegex(s.preview(1).read_text(encoding="utf-8"), "HTMLCheckbox|5512D116|activeX")

    def test_unconfirmed_or_text_bearing_controls_still_block(self):
        for case in (dict(guid="5512D124"), dict(reltype="oleObject"),
                     dict(prop='<ax:ocxPr ax:name="Value" ax:value="Answer"/>'),
                     dict(extra="<v:textbox><w:t>Lesson</w:t></v:textbox>"),
                     dict(extra='<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"/>')):
            with self.subTest(case=case):
                excluded = []
                _, errors, _ = extract(self.checkbox_document(**case), 1, self.config,
                                       excluded_controls=excluded)
                self.assertFalse(excluded)
                self.assertIn("Unsupported Word element omitted or incomplete in HTML: object", errors)

    def test_text_input_remains_blocking_with_source_location(self):
        excluded = []
        _, errors, _ = extract(self.checkbox_document(guid="5512D11A"), 1, self.config,
                               excluded_controls=excluded)
        self.assertFalse(excluded)
        self.assertTrue(any("MSForms.HTMLText" in e and "paragraph" in e and "working copy" in e
                            for e in errors))
        self.assertIn("Unsupported Word element omitted or incomplete in HTML: object", errors)

    def test_split_prompt_matching_and_fill_blank_answers(self):
        doc = Document()
        doc.add_heading("Practice questions", 1)
        for text in ("1.", "Who wrote the book?", "Answer: An author.",
                     "Question 2: Match the pairs"):
            doc.add_paragraph(text)
        table = doc.add_table(2, 2)
        table.cell(0, 0).text, table.cell(0, 1).text = "List I", "List II"
        table.cell(1, 0).text, table.cell(1, 1).text = "A. Item", "1. Meaning"
        for text in ("Correct matching: A–1", "Q3.", "The missing term is ____.", "✅ Term",
                     "Q4. Explain the method.", "Model Answer:",
                     "The method is a mnemonic that summarizes the following five administrative functions:",
                     "Planning", "Question 5. Choose the best response", "Which response is appropriate?",
                     "A) First", "B) Second", "Answer: B", "Question 6. Unanswered?"):
            doc.add_paragraph(text)
        buf = BytesIO()
        doc.save(buf)
        data, errors, warnings = extract(buf.getvalue(), 1, self.config)
        self.assertFalse(errors)
        items = blocks(data)
        groups = [b["questionGroup"] for b in items if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups],
                         ["explicit", "explicit", "explicit", "explicit", "explicit", "missing"])
        self.assertEqual([g["questionType"] for g in groups], ["question"]*4 + ["mcq", "question"])
        self.assertEqual(sum("no answer identified" in w for w in warnings), 1)
        self.assertFalse(any("unmatched answer" in w or "empty answer label" in w for w in warnings))

    def test_matching_set_labels_keep_independent_keys(self):
        doc = Document()
        for n in (1, 2):
            doc.add_paragraph(f"Set {n}: Concepts")
            table = doc.add_table(2, 2)
            table.cell(0, 0).text, table.cell(0, 1).text = "Column I", "Column II"
            table.cell(1, 0).text, table.cell(1, 1).text = "A. Concept", "1. Definition"
            doc.add_paragraph("Correct matching: A–1")
        buf = BytesIO(); doc.save(buf)
        data, errors, warnings = extract(buf.getvalue(), 1, self.config)
        self.assertFalse(errors)
        groups = [b["questionGroup"] for b in blocks(data) if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups], ["explicit", "explicit"])
        self.assertFalse(any("repeated answer" in w for w in warnings))

    def test_inputs_and_schedule(self):
        archive = self.root / "docs.zip"
        with ZipFile(archive, "w") as z:
            for f in self.source.iterdir():
                z.write(f, "folder/"+f.name)
        for paths in ([archive], [self.source], [self.day, self.schedule]):
            days, schedules, other = inventory(paths)
            self.assertEqual(list(days), [1])
            self.assertEqual(len(schedules), 1)
            self.assertFalse(other)
        self.assertEqual(len(inventory([self.day, self.day])[0][1]), 2)
        doc = Document(self.schedule)
        r = doc.tables[0].add_row()
        r.cells[0].text, r.cells[1].text = "1", "Conflict"
        doc.save(self.schedule)
        titles, errors = read_schedule(self.schedule.read_bytes(), 45)
        self.assertEqual(titles, {1: "हिंदी"})
        self.assertEqual(len(errors), 45)
        self.assertIn("Conflicting", errors[0])

    def test_order_and_mapping(self):
        data, errors, flags = extract(self.day.read_bytes(), 1, self.config)
        self.assertFalse(errors)
        items = blocks(data)
        self.assertEqual(len(items), 15)
        self.assertEqual(items[1]["level"], 1)
        self.assertEqual(items[3]["text"], "हिंदी\nతెలుగు")
        self.assertNotIn("boldTerms", data["presentation"])
        self.assertEqual(items[3]["emphasis"][0], [0, 5, "strong"])
        self.assertTrue(items[3]["formatting"][1]["highlight"])
        self.assertEqual(items[4]["merges"][0]["width"], 2)
        self.assertEqual(items[4]["rows"][1][1], "Value")
        self.assertEqual([b["list"]["format"] for b in items[5:7]], ["decimal", "bullet"])
        self.assertEqual(len(items[8]["questionGroup"]["sourceBlockRefs"]), 5)
        self.assertIn(items[8]["id"], data["tabs"]["mcq-practice"]["blockRefs"])
        self.assertFalse(data["tabs"]["pyqs"]["blockRefs"])
        for word in ("outline", "workflow", "merged", "run-level formatting", "flat lists"):
            self.assertIn(word, str(flags))

    def test_unsupported_and_duplicates_block_approval(self):
        doc = Document(self.day)
        doc.add_paragraph()._p.append(OxmlElement("w:drawing"))
        doc.save(self.day)
        s = Session(self.config, 45, [self.day], self.root)
        s.process(1)
        with self.assertRaisesRegex(ValueError, "drawing"):
            s.approve(1, acknowledged=s.issues[1][1])
        s = Session(self.config, 45, [self.day, self.day], self.root)
        self.assertIn("Duplicate", str(s.errors))
        with self.assertRaises(ValueError):
            Session(self.config, 45, [self.day], ROOT)

    def test_staging(self):
        s = Session(self.config, 1, [self.source], self.root)
        s.process(1)
        self.assertEqual((s.folder/"schedule.docx").read_bytes(), self.schedule.read_bytes())
        self.assertIn("हिंदी", s.preview(1).read_text(encoding="utf-8"))
        self.assertEqual(s.drafts[1]["source"]["contentStatus"], "draft")
        self.assertEqual(self.config["publicationStatus"], "planned")
        with self.assertRaises(ValueError):
            s.stage()
        with self.assertRaises(ValueError):
            s.assign(1, 9, 13, "pyqs")
        s.approve(1, acknowledged=s.issues[1][1])
        s.assign(1, 9, 13, "practice-recall")
        with self.assertRaises(ValueError):
            s.stage()
        s.approve(1, acknowledged=s.issues[1][1])
        path = s.stage()
        self.assertFalse(list(path.rglob("*.docx")))
        base = path/"education/future"
        raw = (base/"content/day-01.json").read_bytes()
        self.assertEqual(json.loads(raw)["source"], {"contentStatus": "source-complete"})
        self.assertIn(base64.b64encode(hashlib.sha256(raw).digest()), (base/"index.html").read_bytes())
        self.assertTrue((base/"day-01/index.html").exists())
        s.drafts[1]["title"] = "changed"
        with self.assertRaisesRegex(ValueError, "changed"):
            s.stage()

        self.assertNotIn(1, s.approvals)
        self.assertNotIn(1, s.acknowledged)

    def test_warning_snapshot_and_reprocessing(self):
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        warnings = tuple(s.issues[1][1])
        for incomplete in ((), warnings[:-1]):
            with self.assertRaisesRegex(ValueError, "Acknowledge"):
                s.approve(1, acknowledged=incomplete)
        s.approve(1, acknowledged=warnings)
        record = json.loads((s.folder / "decisions.json").read_bytes())
        self.assertEqual(record["acknowledgedWarnings"]["1"], list(warnings))
        s.process(1)
        self.assertFalse(s.approvals or s.acknowledged)
        s.approve(1, acknowledged=warnings)
        (s.folder / "draft-1.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            s.stage()
        record = json.loads((s.folder / "decisions.json").read_bytes())
        self.assertFalse(record["approved"] or record["acknowledgedWarnings"])
        report = json.loads((s.folder / "report-1.json").read_bytes())
        self.assertEqual(report["sourceHash"], hashlib.sha256(self.day.read_bytes()).hexdigest())

    def test_batch_requires_each_day_before_approval(self):
        from studio import Studio
        second = self.source / "Day 2.docx"
        second.write_bytes(self.day.read_bytes())
        s = Session(self.config, 2, [self.day, second], self.root)
        for n in (1, 2):
            s.process(n)
        ui = Mock(session=s)
        ui.tree.set.return_value = "Review"
        with patch("studio.WarningReview") as review, patch("studio.messagebox.askyesno", return_value=True):
            review.side_effect = [Mock(result=True), Mock(result=None)]
            Studio.decide(ui, True)
            self.assertFalse(s.approvals)
            self.assertEqual([call.args[1] for call in review.call_args_list], [1, 2])
            review.side_effect = [Mock(result=True), Mock(result=True)]
            Studio.decide(ui, True)
            self.assertEqual(set(s.approvals), {1, 2})
            s.issues[2][0].append("Blocking error")
            with self.assertRaisesRegex(ValueError, "Blocking error"):
                s.stage()
            self.assertNotIn(2, s.approvals)

    @staticmethod
    def picture(line):
        # Tiny inline PNG fixture, never written as a standalone asset.
        return line.add_run().add_picture(BytesIO(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")))

    def test_intentional_picture_exclusion(self):
        doc = Document()
        line = doc.add_paragraph("Before ")
        self.picture(line)
        line.add_run("after")
        doc.add_paragraph("Map 1 — నది", style="Caption")
        doc.save(self.day)
        original = self.day.read_bytes()
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        report = json.loads((s.folder / "report-1.json").read_bytes())
        self.assertEqual(report["excludedImages"], [dict(paragraph=1, run=2, occurrence=1,
                                                          container="drawing", possiblyEssential=True)])
        self.assertFalse(report["errors"])
        self.assertIn("essential information", str(report["warnings"]))
        with self.assertRaisesRegex(ValueError, "Acknowledge"):
            s.approve(1)
        s.approve(1, acknowledged=report["warnings"])
        staged = s.stage()
        page = (staged / "education/future/day-01/index.html").read_text(encoding="utf-8")
        self.assertIn("Before after", page)
        self.assertIn("Map 1 — నది", page)
        self.assertNotIn("<img", page)
        self.assertFalse(list(staged.rglob("*.png")))
        self.assertNotIn("excludedImages", (staged / "education/future/content/day-01.json").read_text(encoding="utf-8"))
        self.assertEqual(original, self.day.read_bytes())

    def test_ordinary_pictures_have_distinct_private_positions(self):
        doc = Document()
        line = doc.add_paragraph("Read the text.")
        self.picture(line)
        self.picture(line)
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        report = json.loads((s.folder / "report-1.json").read_bytes())
        self.assertEqual([(x["paragraph"], x["run"], x["occurrence"], x["possiblyEssential"])
                          for x in report["excludedImages"]], [(1, 2, 1, False), (1, 3, 2, False)])
        self.assertFalse(report["errors"])
        s.approve(1, acknowledged=report["warnings"])

    def test_picture_preview_cannot_hide_embedded_text_or_equation(self):
        for tag in ("w:txbxContent", "m:oMath", "a:txBody"):
            with self.subTest(tag=tag):
                doc = Document()
                line = doc.add_paragraph("Surrounding text")
                self.picture(line)
                drawing = line._p.xpath(".//w:drawing")[0]
                obj = OxmlElement(tag)
                obj.append(OxmlElement("a:bodyPr" if tag == "a:txBody" else "w:p"))
                if tag != "a:txBody":
                    text = OxmlElement("w:t")
                    text.text = "Essential text"
                    obj[0].append(text)
                drawing.append(obj)
                doc.save(self.day)
                s = Session(self.config, 1, [self.day], self.root)
                s.process(1)
                report = json.loads((s.folder / "report-1.json").read_bytes())
                self.assertFalse(report["excludedImages"])
                with self.assertRaisesRegex(ValueError, "Unsupported Word element"):
                    s.approve(1, acknowledged=report["warnings"])

    def test_metadata_and_section_boundaries(self):
        doc = Document()
        for line in ("DAY: 1 OF 45", "SUBJECT: Computing", "TOPICS:", "Sorting",
                     "Part 1 – Comprehensive textbook learning", "1. A heading", "1.1 Why sort?",
                     "A. Examples", "Part 2: Advanced understanding, memory links and examination mastery",
                     "1. Advanced conceptual understanding", "2. Memory links and mnemonics",
                     "Remember the sequence.", "Part 3 – Question–answer analysis", "A. Basics",
                     "1. What is sorting?", "Ordering items.", "2. Describe an example.", "Sorting by date.",
                     "Question 3: Compare.", "Model answer: Compare keys.", "Question 4. Explain.",
                     "Answer: Examine the ordering.", "Q5. Give an example.", "Answer: A list.",
                     "Part 4: High-yield MCQs and comprehensive master revision list",
                     "MCQ 1. Select one.", "A. First", "B. Second", "Correct answer: A",
                     "Explanation: First comes first.", "A – Correct: First.", "B – Incorrect: Second.",
                     "B. Master revision list", "1. Review the keys.", "2. Ordering matters.",
                     "Not a verified PYQ.", "Mock Test", "1. Choose?", "A. Yes", "B. No"):
            doc.add_paragraph(line)
        doc.save(self.day)
        data, errors, warnings = extract(self.day.read_bytes(), 1, self.config, "Sorting")
        self.assertFalse(errors)
        self.assertFalse(any("TOPICS" in w for w in warnings))
        self.assertEqual(sum("no answer" in w for w in warnings), 1)
        items = blocks(data)
        groups = [b["questionGroup"]["sourceBlockRefs"] for b in items if "questionGroup" in b]
        self.assertEqual(list(map(len, groups)), [2, 2, 2, 2, 2, 7, 3])
        self.assertTrue(all(b["type"] == "heading" for b in items[5:8]))
        self.assertIn("practice-recall", items[11]["tabs"])
        self.assertEqual(items[33]["tabs"], ["revision-points"])
        self.assertEqual(items[-1]["tabs"], ["mock-test"])
        self.assertFalse(data["tabs"]["pyqs"]["blockRefs"])
        _, errors, warnings = extract(self.day.read_bytes(), 2, self.config, "Different title")
        self.assertTrue(any("DAY header" in e for e in errors))
        self.assertTrue(any("TOPICS" in w for w in warnings))

    def test_tab_rows_and_reviewable_exclusion(self):
        doc = Document()
        doc.add_paragraph("Lesson")
        doc.add_paragraph("Key\tValue")
        doc.add_paragraph("A\t తెలుగు ")
        doc.add_table(1, 1).cell(0, 0).text = "Original"
        doc.add_paragraph("One\tTwo")
        doc.add_paragraph("A\tB\tC")
        doc.add_paragraph("Bot Verification")
        doc.add_paragraph("example.org")
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        items = blocks(s.drafts[1])
        self.assertEqual(items[1]["rows"], [["Key", "Value"], ["A", " తెలుగు "]])
        self.assertEqual(items[1]["source"]["rowParagraphs"], [2, 3])
        self.assertEqual(items[2]["rows"], [["Original"]])
        self.assertEqual(items[3]["text"], "One\tTwo")
        self.assertIn("ambiguous tab", str(s.issues[1]))
        self.assertFalse(items[-2]["studentFacing"])
        s.approve(1, acknowledged=s.issues[1][1])
        raw = (s.stage() / "education/future/content/day-01.json").read_text(encoding="utf-8")
        self.assertNotIn("Bot Verification", raw)
        self.assertIn("example.org", raw)
        s.toggle_visibility(1, items[-2]["sequence"])
        self.assertFalse(s.approvals)
        self.assertIn("Bot Verification", s.preview(1).read_text(encoding="utf-8"))

    def test_reading_html_is_local_and_structured(self):
        doc = Document()
        doc.add_paragraph("TOPICS: Vectors")
        doc.add_heading("Part 1: Textbook", 1)
        doc.add_heading("1. Terms", 1)
        doc.add_heading("1.1 Usage", 2)
        p = doc.add_paragraph()
        p.add_run("One whole ").bold = True
        p.add_run("sentence.").bold = True
        p = doc.add_paragraph("Use ")
        p.add_run("vector").bold = True
        p.add_run(" and compare vector with scalar.")
        doc.add_paragraph("Steps:")
        for text in ("1. Start", "2. Stop", "• First", "• Second", "Independent prose.",
                     "MCQ 1. Choose.", "A. First", "B. Second", "Correct answer: A", "Explanation: First."):
            doc.add_paragraph().add_run(text).bold = True
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        page = s.preview(1).read_text(encoding="utf-8")
        self.assertEqual(page.count("Part 1: Textbook"), 2)  # contents link and part title
        self.assertIn('<h3 class="study-heading">1. Terms', page)
        self.assertIn('<h4 class="study-subheading">1.1 Usage', page)
        self.assertIn("Use <strong>vector</strong> and compare vector with scalar.", page)
        self.assertIn(">One whole sentence.</p>", page)
        self.assertIn('<ol type="1" class="source-list literal"><li>1. Start</li><li>2. Stop</li>', page)
        self.assertIn('<ul class="source-list literal"><li>• First</li>', page)
        self.assertIn('>Independent prose.</p>', page)
        for role, text in (("prompt", "MCQ 1."), ("option", "A. First"),
                           ("answer", "Correct answer: A"), ("explanation", "Explanation: First.")):
            self.assertIn(f'study-{role}">{text}', page)
        self.assertTrue(any("formatting" in b for b in blocks(s.drafts[1])))
        self.assertFalse(any("formatting" in b for b in blocks(s.copy_for_render(1)[0])))

    def test_multiline_choices_and_option_verdicts(self):
        doc = Document()
        choices = "A. One\nB. Two\nC. Three\nD. Four"
        lines = ["High-yield MCQs", "MCQ 1. Choose.", choices, "Correct answer: B",
                 "MCQ 2.", "Which is even?", "A. One", "B. Two", "C. Three", "D. Five",
                 "A. Incorrect: odd.", "B. Correct: even.", "C. Incorrect: odd.", "D. Incorrect: odd.",
                 "Practice question 3 – Group 2 level", "Explain parity.", "Model answer: Example."]
        for text in lines:
            doc.add_paragraph(text)
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        self.assertEqual(s.issues[1], ([], []))
        items = blocks(s.drafts[1])
        self.assertEqual([b["text"] for b in items], lines)
        self.assertEqual(items[2]["source"]["paragraph"], 3)
        groups = [b["questionGroup"] for b in items if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups], ["explicit", "explicit-verdict", "explicit"])
        self.assertEqual([len(g["sourceBlockRefs"]) for g in groups], [3, 10, 3])
        self.assertEqual([b["readingRole"] for b in items[10:14]], ["explanation"] * 4)
        page = s.preview(1).read_text(encoding="utf-8")
        for role, text in (("option", choices), ("answer", lines[3]), ("explanation", lines[11]),
                           ("prompt", lines[15])):
            self.assertIn(f'study-{role}">{text}', page)

    def test_uncertain_answers_and_numbered_boundaries(self):
        doc = Document()
        doc.add_heading("Analytical questions", 1)
        doc.add_heading("1. Background", 2)
        for text in ("1. Alpha.", "2. Beta.", "Question 2", "Give one reason.",
                     "Explanation: The evidence suggests one.", "Question 3:", "Explain.",
                     "4. Compare.", "Model answer: Different.", "5. Choose?", "A. One\nA. Again",
                     "Answer: B", "Answer: B", "A. Correct: first.", "Master revision list",
                     "1. Review.", "2. More.", "Self-assessment", "1. Choose?", "A. One", "B. Two"):
            doc.add_paragraph(text)
        doc.save(self.day)
        data, errors, warnings = extract(self.day.read_bytes(), 1, self.config)
        self.assertFalse(errors)
        prompts = [b for b in blocks(data) if "questionGroup" in b]
        self.assertEqual([b["questionGroup"]["answerStatus"] for b in prompts],
                         ["explanation-only", "missing", "explicit", "conflicting", "self-assessment"])
        self.assertEqual([b["text"] for b in prompts],
                         ["Question 2", "Question 3:", "4. Compare.", "5. Choose?", "1. Choose?"])
        for issue in ("repeated option", "repeated answer", "answer outside options", "incomplete MCQ",
                      "no answer identified", "inconsistent", "without explicit answer", "confirm intentional"):
            self.assertTrue(any(issue in w for w in warnings), issue)

    def test_frameworks_and_standalone_answers_require_source_content(self):
        doc = Document()
        doc.add_heading("Analytical questions", 1)
        for line in ("Q1. Discuss.", "#Model answer framework", "Compare causes and effects.",
                     "Q2. Explain.", "#Expected dimensions:", "Social and economic factors.",
                     "Q3. Who?", "#Answer:", "#B.V. Example", "Q4. Name the author.", "B.V. Example",
                     "Q5. What changes?", "#The interval doubles.", "Q6. Why?", "#Model answer",
                     "Q7. Discuss.", "#Answer framework:", "Explanation: Consider the context.",
                     "Q8. Describe.", "Answer:", "Master revision list", "1. Review the material."):
            if line.startswith("#"):
                doc.add_heading(line[1:], 2)
            else:
                doc.add_paragraph(line)
        doc.save(self.day)
        data, errors, warnings = extract(self.day.read_bytes(), 1, self.config)
        self.assertFalse(errors)
        items = blocks(data)
        self.assertEqual([b["text"] for b in items], [p.text for p in doc.paragraphs])
        groups = [b["questionGroup"] for b in items if "questionGroup" in b]
        self.assertEqual([g["answerStatus"] for g in groups],
                         ["framework", "framework", "explicit", "unlabelled-response",
                          "unlabelled-response", "missing", "explanation-only", "missing"])
        self.assertTrue(all(g["questionType"] == "question" for g in groups))
        self.assertEqual(sum("empty answer label" in w for w in warnings), 3)
        self.assertEqual(sum("no answer identified" in w for w in warnings), 2)
        self.assertEqual(items[9]["readingRole"], "answer")

    def test_verdict_headings_and_reversible_quiz_controls(self):
        doc = Document()
        for text in ("High-yield MCQs", "MCQ 1. Choose.", "A. B.V. Example", "B. Another person"):
            doc.add_paragraph(text)
        doc.add_heading("A. Incorrect (reason)", 2)
        doc.add_heading("B. Correct because of context.", 2)
        for text in ("MCQ 2. Choose.", "A. Correct spelling", "B. Incorrect spelling",
                     "Correct answer", "B", "Submit all answers", "Reset practice test",
                     "Reveal all answers", "Submit all answers before the deadline."):
            doc.add_paragraph(text)
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        items = blocks(s.drafts[1])
        self.assertEqual([b["questionGroup"]["answerStatus"] for b in items if "questionGroup" in b],
                         ["explicit-verdict", "explicit"])
        self.assertEqual([b["readingRole"] for b in items[2:6]], ["option", "option", "explanation", "explanation"])
        self.assertFalse(any("option" in w or "answer" in w for w in s.issues[1][1]))
        self.assertEqual([b["reviewGroup"] for b in items[11:14]], ["12-14"] * 3)
        page = s.preview(1).read_text(encoding="utf-8")
        self.assertIn("Submit all answers before the deadline.", page)
        self.assertNotIn("Reset practice test", page)
        self.assertIn('study-explanation">A. Incorrect (reason)', page)
        s.toggle_visibility(1, 12, 14)
        self.assertIn("Reset practice test", s.preview(1).read_text(encoding="utf-8"))

    def test_day16_initials_keep_third_and_fourth_choices_with_answer(self):
        doc = Document()
        doc.add_heading("Analytical questions", 1)
        for _ in range(414):
            doc.add_paragraph()
        lines = ["Question 1", "Choose the third name.", "A. H. N. Kunzru", "B. K. M. Panikkar",
                 "C. Syed Fazl Ali", "D. R. K. Example", "Correct answer: C", "Explanation: Third entry."]
        for line in lines:
            doc.add_paragraph(line)
        doc.save(self.day)
        data, errors, warnings = extract(self.day.read_bytes(), 16, self.config)
        self.assertFalse(errors)
        items = blocks(data)[-8:]
        group = items[0]["questionGroup"]
        self.assertEqual(group["sourceBlockRefs"], [f"d16-b{i}" for i in range(416, 424)])
        self.assertEqual(group["answerStatus"], "explicit")
        self.assertEqual([b["text"] for b in items], lines)
        self.assertEqual([b["readingRole"] for b in items],
                         ["prompt", "prompt", "option", "option", "option", "option", "answer", "explanation"])
        self.assertFalse(any("answer" in w or "option" in w for w in warnings))

    def test_initials_in_choices_and_standalone_names(self):
        choices = ["A. M. A. Vellodi", "B. J. N. Chaudhuri", "C. Another name", "D. K. V. Ranga Reddy"]
        for prompt, rows in (("MCQ 1. Choose.", choices), ("Question 1. Choose.", ["\n".join(choices)]),
                             ("Q1. Choose.", [*choices[:2], "C. N. V. Example", choices[3]])):
            with self.subTest(prompt=prompt):
                doc = Document()
                lines = ["Analytical questions", "Q1. Who?", "B.V. Subba Reddy",
                         "Q2. Who?", "B. V. Subba Reddy", "High-yield MCQs", prompt, *rows,
                         "Correct answer: D", "A. Incorrect", "B. Incorrect", "C. Incorrect", "D. Correct",
                         "MCQ 2. Choose.", *rows]
                for line in lines:
                    doc.add_paragraph(line)
                doc.save(self.day)
                data, errors, warnings = extract(self.day.read_bytes(), 1, self.config)
                self.assertFalse(errors)
                items = blocks(data)
                self.assertEqual([b["text"] for b in items], lines)
                groups = [b["questionGroup"] for b in items if "questionGroup" in b]
                self.assertEqual([g["answerStatus"] for g in groups],
                                 ["unlabelled-response", "unlabelled-response", "explicit", "missing"])
                self.assertEqual([b["text"] for b in items if b.get("readingRole") == "option"], rows * 2)
                self.assertEqual(len(warnings), 1, warnings)
                self.assertIn("no answer identified", warnings[0])

    def test_numbered_and_joined_quiz_controls_require_whole_block(self):
        doc = Document()
        lines = ["Practice material.", "Submit all 20 answers",
                 "Submit all 20 answersReset practice testReveal all answers",
                 "Reveal all 20 answers | Reset practice test",
                 "Submit all 20 answers before leaving.", "Reset practice test results are compared.",
                 "Study the instruction: Reveal all answers"]
        for line in lines:
            doc.add_paragraph(line)
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        items = blocks(s.drafts[1])
        self.assertEqual([b["text"] for b in items if not b.get("studentFacing", True)], lines[1:4])
        s.toggle_visibility(1, 2, 4)
        self.assertTrue(all(b.get("studentFacing", True) for b in items))

    def test_schedule_and_conservative_lists(self):
        doc = Document()
        for line in ("TOPICS: Data & File–Systems", "Examples:", "Alpha", "Beta", "Gamma",
                     "Open image in new tab", "example.org", "Not a verified PYQ."):
            doc.add_paragraph(line)
        doc.save(self.day)
        data, _, flags = extract(self.day.read_bytes(), 1, self.config, "Data and File Systems.")
        self.assertFalse(any("TOPICS" in warning for warning in flags))
        self.assertEqual(sum(b["type"] == "listItem" for b in blocks(data)), 3)
        self.assertFalse(blocks(data)[5]["studentFacing"])
        self.assertTrue(blocks(data)[6]["studentFacing"])
        self.assertTrue(blocks(data)[7].get("studentFacing", True))
        self.config["extensions"] = {"reading": {"inferShortLists": False}}
        data, _, flags = extract(self.day.read_bytes(), 1, self.config, "Data and Network Systems")
        self.assertTrue(any("TOPICS" in warning for warning in flags))
        self.assertFalse(any(b["type"] == "listItem" for b in blocks(data)))

    def test_context_groups_and_reversible_bulk_review(self):
        doc = Document()
        for line in ("Introductory notes.", "Bot Verification", "New museum opens today",
                     "Stock photos | Download", "8", "TravelSite", "TravelSite",
                     "Museum (@museum) on X", "4", "மொழி அறிவு முக்கியம்.",
                     "Source: Journal of History", "archive.edu+2", "x = 1999",
                     "PYQs not independently verified", "Q1. Count?", "Answer: 7"):
            doc.add_paragraph(line)
        doc.save(self.day)
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        items = blocks(s.drafts[1])
        report = json.loads((s.folder / "report-1.json").read_bytes())
        self.assertEqual({b["group"] for b in report["cleaning"]["recommendedHide"]}, {"2-9"})
        self.assertEqual(report["cleaning"]["uncertain"][0]["id"], items[11]["id"])
        self.assertTrue(all(b.get("studentFacing", True) for b in items[9:]))
        self.assertNotIn("TravelSite", s.preview(1).read_text(encoding="utf-8"))
        s.approve(1, acknowledged=s.issues[1][1])
        s.toggle_visibility(1, 2, 9)
        self.assertFalse(s.approvals or s.acknowledged)
        self.assertIn("TravelSite", s.preview(1).read_text(encoding="utf-8"))
        s.toggle_visibility(1, 2, 9)
        self.assertFalse(any(b["studentFacing"] for b in items[1:9]))
        s.approve(1, acknowledged=s.issues[1][1])
        items[1]["reviewReason"] = "changed"
        with self.assertRaisesRegex(ValueError, "changed"):
            s.stage()
        self.assertFalse(s.approvals)

    def test_parallel_lists_and_configured_emphasis(self):
        doc = Document()
        for line in ("A shipment contained:", "Paper.", "Ink.", "Wooden frames.",
                     "Transport occurred by rail.", "लाभ", "समय।", "धन।", "श्रम।",
                     "Éléments", "Un", "Deux", "Trois", "A record from 1987 survives.",
                     "Orbit: a path around another object.", "A new vector and another vector.",
                     "The formula is x = 1987.", "Q1. Choose?", "A. One", "B. Two", "Answer: A"):
            doc.add_paragraph(line)
        doc.save(self.day)
        self.config["extensions"] = {"reading": dict(listIntroductions=["Éléments"],
            emphasizeDates=True, emphasizeDefinitions=True, keyTerms=["vector"])}
        s = Session(self.config, 1, [self.day], self.root)
        s.process(1)
        page = s.preview(1).read_text(encoding="utf-8")
        self.assertEqual(page.count('<ul class="source-list">'), 3)
        self.assertIn("<li>Wooden frames.</li></ul>", page)
        self.assertIn('class="source-paragraph">Transport occurred by rail.', page)
        self.assertIn("<strong>1987</strong>", page)
        self.assertIn("<strong>Orbit</strong>:", page)
        self.assertIn("<strong>vector</strong> and another vector.", page)
        self.assertIn("x = 1987.", page)
        self.assertIn('study-option">A. One', page)
