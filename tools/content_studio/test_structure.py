"""Synthetic regressions for the general structure and cleaning safeguards."""
import json
import unittest
from io import BytesIO
from pathlib import Path
from docx import Document
from docx.oxml import parse_xml
from extract import extract, read_schedule
from structure import workflow_flags

ROOT = Path(__file__).resolve().parents[2]

def raw(doc):
    out = BytesIO();doc.save(out);return out.getvalue()

def flatten(data):
    return [b for p in data['parts'] for s in p['subsections'] for b in s['blocks']]

class StructureTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads((ROOT/'education/dyeo/config.json').read_text())

    def test_all_schedule_tables_titles_and_detail_table(self):
        d=Document()
        for n in (1,2):
            t=d.add_table(rows=2,cols=3)
            for c,v in zip(t.rows[0].cells,['Day','Topic','Major Coverage']): c.text=v
            for c,v in zip(t.rows[1].cells,[str(n),'Title '+str(n),'Detail '+str(n)]):c.text=v
        t=d.add_table(rows=2,cols=2)
        t.cell(0,0).text='Reference';t.cell(1,0).text='2';t.cell(1,1).text='not a day'
        self.assertEqual(read_schedule(raw(d),2),({1:'Title 1',2:'Title 2'},[]))
        t=d.add_table(rows=2,cols=2);t.cell(0,0).text='Day';t.cell(0,1).text='Topic';t.cell(1,0).text='2';t.cell(1,1).text='Wrong'
        self.assertIn('Conflicting',read_schedule(raw(d),2)[1][0])

    def test_contextual_cleaning_preserves_original_and_educational_go(self):
        d=Document()
        for t in ['Day 1: Topic','PART 1: FOUNDATION NOTES','Go','Go is a name for a strategy.',
                  "Part 1 complete. Type 'Proceed to Part 2' to continue.",'Go',
                  'DAY 1 — PART 2: DETAILED EXPLANATION','This educational paragraph discusses the content from Prompt2.txt, and defines learning as a process.',
                  'Worked for 11s','Part 3 of 5: Exam Intelligence Section','Examination concepts are important.']:
            d.add_paragraph(t)
        src=raw(d);audit={};data,e,w=extract(src,1,self.config,structure_audit=audit)
        self.assertFalse(e)
        bs=flatten(data)
        self.assertEqual([b.get('text') for b in bs if 'text' in b],[p.text for p in d.paragraphs])
        self.assertTrue(bs[2].get('studentFacing',True));self.assertFalse(bs[4]['studentFacing']);self.assertFalse(bs[5]['studentFacing'])
        self.assertTrue(bs[7]['studentFacing']);self.assertFalse(bs[8]['studentFacing'])
        self.assertNotIn('complete', ' '.join(p['title'] for p in data['parts']).lower())
        self.assertTrue(any('Part 4' in flag for flag in w));self.assertIn(3,[p['part'] for p in audit['parts']])

    def test_parts_variants_mock_and_duplicate(self):
        d=Document();d.add_paragraph('Day 1: Topic')
        content='Actual educational content with enough words to distinguish this study section from a heading only or a brief outline of the intended subject.'
        for t in ['Part 1: Foundation Notes','Day 1 — Part 2: Detailed Explanation','Day 1 — Part 2: Detailed Explanation',
                  'Part 3 of 5: Exam Intelligence Section','Day 1 — Part 4','Part 5 of 5: DyEO Master Test']:
            d.add_heading(t,1)
            if t=='Day 1 — Part 4':d.add_heading('Practice Set',2)
            d.add_paragraph(content)
        d.add_paragraph('Q1. Which is correct?');d.add_paragraph('A) Yes');d.add_paragraph('B) No');d.add_paragraph('Answer: A')
        audit={};data,errors,w=extract(raw(d),1,self.config,structure_audit=audit)
        self.assertFalse(errors);self.assertEqual(set(p['part'] for p in audit['parts']),{1,2,3,4,5})
        self.assertTrue(any('multiple substantive' in x for x in w));self.assertTrue(data['tabs']['mock-test']['blockRefs'])
        self.assertTrue(next(b for b in flatten(data) if b.get('text')=='Q1. Which is correct?')['questionGroup'])

    def test_title_correction_and_bare_part_heading_retained(self):
        d = Document()
        for t in ['Day 1 — Incorrect title', 'According to your frozen schedule, wrong title.',
                  'The correct Day 1 topic is Educational Planning, with scope.',
                  'PART 1: FOUNDATION NOTES', 'Original educational text.',
                  'Part 1 complete.', 'Part 2', 'Detailed Explanation', 'More educational text.']:
            d.add_paragraph(t)
        audit = {}; data, errors, warnings = extract(raw(d), 1, self.config, 'Educational Planning', structure_audit=audit)
        items = flatten(data)
        self.assertFalse(errors)
        self.assertEqual(data['title'], 'Educational Planning')
        self.assertFalse(items[0]['studentFacing'])
        self.assertTrue(items[1]['studentFacing'])
        self.assertTrue(items[6].get('studentFacing', True))
        self.assertEqual([p['part'] for p in audit['parts']], [1,2])

    def test_other_day_only_flagged_not_hidden(self):
        d=Document()
        for t in ['Day 1: Topic','Part 1: Foundation Notes','Day 2 covers another related concept in this discussion.',
                  'Day 2 — Different Topic','Part 1: Foundation Notes','Other day educational text',
                  'Day 1 — Part 5: DyEO Master Test','Same day educational text']:
            d.add_paragraph(t)
        audit={};data,e,w=extract(raw(d),1,self.config,structure_audit=audit)
        self.assertTrue(audit['otherDayBlocks']);bs=flatten(data)
        self.assertNotIn('reviewReason',bs[2]);self.assertTrue(bs[5]['studentFacing']);self.assertIn('Day 2',bs[5]['reviewReason'])
        self.assertNotIn('reviewReason',bs[-1])

    def test_only_known_decorative_rule_and_nontext_bookmark(self):
        d=Document();p=d.add_paragraph('Educational text');r=p.add_run()
        r._r.append(parse_xml('<w:pict xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"><v:rect o:hr="t" style="width:0;height:1.5pt"/></w:pict>'))
        b=parse_xml('<w:bookmarkEnd xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:id="1"/>');d.element.body.insert(1,b)
        excluded=[];data,e,w=extract(raw(d),1,self.config,excluded_images=excluded)
        self.assertFalse(e);self.assertEqual(excluded[0]['container'],'horizontal-rule');self.assertEqual(flatten(data)[0]['text'],'Educational text')
        r._r.append(parse_xml('<w:pict xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"><v:rect o:hr="t"><v:textbox/></v:rect></w:pict>'))
        self.assertIn('Unsupported Word element omitted or incomplete in HTML: pict',extract(raw(d),1,self.config)[1])

    def test_other_day_review_requires_explicit_action_and_preserves_draft(self):
        import tempfile
        from workspace import Session
        d=Document()
        for t in ('Day 1: Topic','Part 1: Foundation Notes','Educational content for Day 1.',
                  'Day 2 — Another Topic','Part 1: Foundation Notes','Keep this educational text in the original.',
                  'Day 1 — Part 5: DyEO Master Test','Question on current day content.'):
            d.add_paragraph(t)
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);f=base/'Day 1.docx';f.write_bytes(raw(d));before=f.read_bytes()
            s=Session(self.config,70,[f],base);s.process(1)
            self.assertTrue(s.other_day_blocks(1))
            with self.assertRaisesRegex(ValueError,'other-day section'):s.approve(1,acknowledged=s.issues[1][1])
            with self.assertRaises(ValueError):s.set_other_day_visibility(1,visible=False,confirmed=False)
            s.set_other_day_visibility(1,visible=False,confirmed=True)
            self.assertNotIn('Keep this educational text',s.preview(1).read_text())
            self.assertTrue(any('Keep this educational text' in b.get('text','') for b in flatten(s.drafts[1])))
            s.approve(1,acknowledged=s.issues[1][1]);self.assertIn(1,s.approvals)
            s.set_other_day_visibility(1,visible=True,confirmed=True);self.assertNotIn(1,s.approvals)
            self.assertEqual(f.read_bytes(),before)
