"""Ordered Word import. Source positions are private review keys, never filenames."""
import re
import unicodedata
from collections import Counter, defaultdict
from io import BytesIO
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile
from urllib.parse import urlsplit, parse_qs

from lxml import etree
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from reading import normalize
from structure import (numbered_parts, other_day_flags, workflow_flags, profile)

DAY = re.compile(r"(?i)(?<![a-z])day[\s._–-]*0*(\d+)(?!\d)")
SCHEDULE = re.compile(r"(?i)syllabus|time[ -]?table|schedule")
RULES = {
    "master-notes": r"textbook|foundation|advanced (?:conceptual )?understanding|detailed explanation|exam(?:ination)? (?:mastery|intelligence)",
    "analytical-questions": r"question\s*(?:and|&)?\s*answer|analytical questions|competitive examination questions|practice questions|question answer revisions|\bq (?:and )?a\b",
    "mcq-practice": r"\bmcqs?\b|multiple choice|self assessment|\bpyq style\b",
    "revision-points": r"revision (?:list|points|notes)|master revision",
    "practice-recall": r"memory links?|mnemonics?|practice (?:and )?recall|recall exercises?|active recall|fill in (?:the )?blanks",
    "mock-test": r"\bmock test\b",
}
QUESTION = re.compile(r"(?i)^\s*(?:(?:(?:practice\s+)?question|mcq|q)\s*[.:#-]?\s*\d+\b|(?:question|q)\s*:)")
ANSWER = re.compile(
    r"(?i)^\s*(?:[✅✔☑✓]\s*)?(?:\*(?=(?:correct\s+)?answer\s*[:：]))?(?:(?P<framework>(?:(?:model|suggested|descriptive|expected)\s+)?answer\s+(?:writing\s+)?"
    r"(?:framework|outline|structure)|expected\s+(?:answer\s+)?dimensions)|"
    r"(?:(?:correct|model|suggested|expected)[\s-]+)?(?:ans(?:wer)?|उत्तर)|correct\s+matching|matching\s+answer)\s*(?:[:：.–—-]\s*|$)")
# Initials can begin a person's name even in the middle of a question group.
INITIALS = re.compile(r"^\s*[A-Z]\.(?:[A-Z]\.|[ \t]+[A-Z]\.(?![A-Z]\.))")
OPTION = re.compile(rf"(?!{INITIALS.pattern})^\s*\(?([a-h])[.):]", re.I)
# In a choice sequence the first spaced letter is the label. Keep compact names intact.
MCQ_OPTION = re.compile(r"^\s*\(?([a-h])(?:\.(?![a-z]\.)|[):])", re.I)
VERDICT = re.compile(r"(?i)^\s*(?:option\s+)?\(?([a-h])\s*[.):–—-]\s*(incorrect|correct)"
                     r"(?=\s*[:：.,(–—-]|\s+(?:because|as|since)\b|$)")
LABEL_ONLY = re.compile(r"(?i)^(?:practice\s+question|question|mcq|q)\s*\d+[.:]?(?:\s*[-–—]\s*group\s+\d+\s+level)?$")
TASK = re.compile(r"(?i)^\d+[.)]\s+(?:name|list|define|describe|explain|compare|identify|discuss|choose|select|evaluate|state|give|why|how|what|which)\b")
EXPLANATION = re.compile(r"(?i)^\s*(?:explanation|solution|व्याख्या)\b")


def inventory(paths, schedule=None):
    days, other, schedules = defaultdict(list), [], []
    def add(name, data):
        if name.startswith("~$") or not name.lower().endswith(".docx"):
            return
        match = DAY.search(name.replace("_", " "))
        if SCHEDULE.search(name):
            schedules.append((name, data))
        elif match:
            days[int(match[1])].append((name, data))
        else:
            other.append(name)

    for path in map(Path, paths):
        if path.is_dir():
            for item in sorted(path.rglob("*")):
                if item.is_file() and item.suffix.lower() == ".docx":
                    add(item.name, item.read_bytes())
        elif path.suffix.lower() == ".zip":
            with ZipFile(path) as archive:
                for item in archive.infolist():
                    if item.filename.lower().endswith(".docx") and "__MACOSX/" not in item.filename:
                        add(Path(item.filename).name, archive.read(item))
        else:
            add(path.name, path.read_bytes())
    if schedule:
        schedule = Path(schedule)
        selected = schedule.read_bytes()
        schedules = [(schedule.name, selected)]
        days = {n: [v for v in items if v[1] != selected] for n, items in days.items()}
    return {n: v for n, v in days.items() if v}, schedules, other


def read_schedule(raw, count):
    doc = Document(BytesIO(raw))
    titles, errors = {}, []
    if not doc.tables:
        return {}, ["No timetable table found"]
    for index, table in enumerate(doc.tables):
        header = [c.text.strip().casefold() for c in table.rows[0].cells] if table.rows else []
        # Additional detail tables are not schedules unless their first column
        # explicitly identifies days. Keep the legacy first-table fallback.
        if index and (not header or not re.fullmatch(r"day(?:\s*(?:no\.?|number))?", header[0])):
            continue
        title_col = next((i for i, label in enumerate(header) if label in {"topic", "topic name", "title", "day title", "study topic"}), None)
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if not cells:
                continue
            match = re.fullmatch(r"(?i)(?:day\s*[-:]?\s*)?(\d+)[.)]?", cells[0])
            if not match:
                continue
            day = int(match[1])
            title = cells[title_col] if title_col is not None and title_col < len(cells) else " | ".join(filter(None, cells[1:]))
            if day in titles:
                kind = "Duplicate" if title == titles[day] else "Conflicting"
                errors.append(f"{kind} schedule entry {day}: {titles[day]} / {title}")
            elif not 1 <= day <= count or not title:
                errors.append(f"Invalid schedule day {day}")
            else:
                titles[day] = title
    errors.extend(f"Missing schedule day {n}" for n in range(1, count+1) if n not in titles)
    return titles, errors


def numbering(doc, paragraph, counters, warnings):
    props = paragraph._p.xpath("./w:pPr/w:numPr")
    style = paragraph.style
    while not props and style is not None:
        props = style.element.xpath("./w:pPr/w:numPr")
        style = style.base_style
    if not props or not props[0].xpath("./w:numId"):
        return None
    num = props[0].numId.val
    if not num:
        return None
    level = props[0].ilvl.val if props[0].ilvl is not None else 0
    key = f"{num}-{level}"
    try:
        root = doc.part.numbering_part.element
        definition = root.xpath(f'./w:num[@w:numId="{num}"]')[0]
        abstract = definition.xpath("./w:abstractNumId/@w:val")[0]
        rule = root.xpath(f'./w:abstractNum[@w:abstractNumId="{abstract}"]/w:lvl[@w:ilvl="{level}"]')[0]
        fmt = rule.find(qn("w:numFmt")).get(qn("w:val"))
        start = int(rule.find(qn("w:start")).get(qn("w:val")))
        if level or definition.xpath("./w:lvlOverride"):
            warnings.add("HTML uses flat lists. Check nested numbering and Word start overrides")
    except (IndexError, AttributeError, KeyError):
        warnings.add("Unresolved Word numbering. HTML list markers may differ")
        fmt, start = "unknown", 1
    counters[key] += 1
    return dict(listId=key, level=level, format=fmt, ordinal=start+counters[key]-1)


HTML_CHECKBOX = "{5512D116-5CC6-11CF-8D67-00AA00BDCE1D}"
HTML_TEXT = "{5512D11A-5CC6-11CF-8D67-00AA00BDCE1D}"
AX = "{http://schemas.microsoft.com/office/2006/activeX}"
CONTROL_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/control"
VML_PREVIEW = {"{urn:schemas-microsoft-com:vml}" + name for name in
               ("shape", "shapetype", "stroke", "formulas", "f", "path", "imagedata", "fill", "shadow")}
VML_PREVIEW.add("{urn:schemas-microsoft-com:office:office}lock")


def control_class(doc, obj):
    """Resolve only the XML relationship and declared class, never binary state."""
    controls = obj.findall(qn("w:control"))
    if len(controls) != 1:
        return None
    rid = controls[0].get(qn("r:id"))
    rel = doc.part.rels.get(rid)
    if not rel or rel.is_external or rel.reltype != CONTROL_REL:
        return None
    part = rel.target_part
    if part.content_type != "application/vnd.ms-office.activeX+xml":
        return None
    try:
        root = etree.fromstring(part.blob, etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError:
        return None
    if root.getroottree().docinfo.doctype or root.tag != AX + "ocx":
        return None
    return rid, root


def checkbox_id(doc, obj):
    """Recognize only a graphical MSForms HTMLCheckbox. Never inspect persisted binary data."""
    controls = obj.findall(qn("w:control"))
    if len(controls) != 1 or obj.find("{urn:schemas-microsoft-com:vml}shape") is None:
        return None
    control = controls[0]
    if set(control.attrib) - {qn("w:name"), qn("w:shapeid"), qn("r:id")}:
        return None
    for node in obj.iter():
        if node is not obj and node is not control and node.tag not in VML_PREVIEW:
            return None
        if (node.text or "").strip() or (node.tail or "").strip():
            return None
        if any(key.split("}")[-1].lower() in {"title", "alt", "descr", "caption", "value", "text"}
               and value.strip() for key, value in node.items()):
            return None
    resolved = control_class(doc, obj)
    if not resolved:
        return None
    rid, root = resolved
    # Even a known checkbox must not hide property text, a caption or explicit answer state.
    if (root.getroottree().docinfo.doctype or root.tag != AX + "ocx" or len(root)
            or (root.text or "").strip() or root.get(AX + "classid", "").upper() != HTML_CHECKBOX
            or set(root.attrib) - {AX + "classid", AX + "persistence", qn("r:id")}):
        return None
    return rid


def is_horizontal_rule(node):
    if node.tag != qn("w:pict") or len(node) != 1 or node.attrib or (node.text or "").strip():
        return False
    rect = node[0]
    office = "{urn:schemas-microsoft-com:office:office}"
    allowed = {"id", "style", "fillcolor", "stroked", office+"hr", office+"hralign", office+"hrstd"}
    return (rect.tag == "{urn:schemas-microsoft-com:vml}rect" and not len(rect)
            and not (rect.text or "").strip() and not (rect.tail or "").strip()
            and rect.get(office+"hr") in {"t", "true", "1"} and set(rect.attrib) <= allowed)


def exclude_graphics(doc, warnings, excluded, controls, errors):
    """Remove confirmed interface controls and picture-only containers from the in-memory body, never opening media."""
    paragraphs = doc.element.body.xpath(".//w:p")
    for position, paragraph in enumerate(paragraphs, 1):
        occurrence = 0
        for run_index, run in enumerate(paragraph.xpath("./w:r|./w:hyperlink/w:r"), 1):
            for node in list(run):
                if node.tag == qn("w:object"):
                    rid = checkbox_id(doc, node)
                    if rid:
                        controls.append(dict(paragraph=position, run=run_index, relationship=rid,
                                             occurrence=len(controls) + 1, classId=HTML_CHECKBOX,
                                             classification="MSForms.HTMLCheckbox",
                                             reason="Graphical checkbox without visible XML text. Text-only policy."))
                        run.remove(node)
                    else:
                        resolved = control_class(doc, node)
                        if resolved and resolved[1].get(AX + "classid", "").upper() == HTML_TEXT:
                            errors.add(f"Word paragraph {position}, run {run_index}: MSForms.HTMLText "
                                       f"({resolved[0]}) may contain an answer. Inspect in Word; "
                                       "transcribe any value as ordinary text and remove the control "
                                       "only in a working copy. Stored binary value not inspected.")
                    continue
                if is_horizontal_rule(node):
                    run.remove(node)
                    excluded.append(dict(paragraph=position, run=run_index, container="horizontal-rule",
                                         possiblyEssential=False, reason="Verified non-text VML horizontal divider"))
                    warnings.add("Decorative Word horizontal dividers omitted; source retained")
                    continue
                kind = node.tag.split("}")[-1]
                if kind not in {"drawing", "pict", "AlternateContent"}:
                    continue
                tags = {child.tag.split("}")[-1] for child in node.iter()}
                # A chart, equation, OLE object or text box may include a preview
                # image. Keep the original blocking checks for those structures.
                if not tags.intersection({"blip", "imagedata"}) or tags.intersection({
                    "object", "OLEObject", "chart", "relIds", "txbxContent", "oMath", "t",
                    "textbox", "textpath", "txBody", "oMathPara", "instrText", "fldSimple"
                }):
                    continue
                # Inspect textual cues only. Never copy descriptions into study content.
                context = " ".join(p.text for p in paragraphs[max(0, position-2):position+1])
                labels = " ".join(child.get(key, "") for child in node.iter()
                                  for key in ("descr", "title", "alt"))
                cue = re.search(r"\b(map|diagram|graph|figure|chart|illustration|see below|shown above)\b",
                                context + " " + labels, re.I)
                occurrence += 1
                run.remove(node)
                excluded.append(dict(paragraph=position, run=run_index, occurrence=occurrence,
                                     container=kind, possiblyEssential=bool(cue)))
                priority = "Possibly essential educational image. " if cue else ""
                warnings.add(f"Paragraph {position}, image {occurrence}: intentionally excluded. "
                             f"{priority}Check the original for essential information and verify "
                             "any retained caption before approval.")

    if controls:
        warnings.add(f"{len(controls)} HTML checkbox(es) excluded. Check the original for meaningful "
                     "selections or answers before approval.")


def full_hyperlink_target(paragraph, doc):
    """Inspect relationship metadata only; never fetch a link or open media.

    Mixed prose containing a citation is not a full-paragraph result label.
    """
    links = paragraph._p.xpath("./w:hyperlink")
    if len(links) != 1 or not paragraph.text.strip():
        return ""
    linked = "".join(node.text or "" for node in links[0].iter(qn("w:t")))
    if " ".join(linked.split()) != " ".join(paragraph.text.split()):
        return ""
    rid = links[0].get(qn("r:id"))
    rel = doc.part.rels.get(rid)
    if rel is None or not rel.is_external or not rel.reltype.endswith("/hyperlink"):
        return ""
    return rel.target_ref


def blocks_from(doc, day, errors, warnings, link_targets=None):
    blocks, counts, counters = [], Counter(), Counter()
    unsupported = {"drawing", "object", "pict", "oMath", "oMathPara", "sdt", "altChunk",
                   "ins", "del", "footnoteReference", "endnoteReference", "fldSimple",
                   "instrText", "sym", "txbxContent", "AlternateContent"}
    for element in doc.element.body.iter():
        tag = element.tag.split("}")[-1]
        if tag == "instrText" and re.match(r"(?i)^\s*SEQ\s+", element.text or ""):
            warnings.add("Verify the stored caption number. Word sequence fields are not recalculated.")
            continue
        if tag in unsupported:
            errors.add("Unsupported Word element omitted or incomplete in HTML: " + tag)
    for index, item in enumerate(doc.iter_inner_content(), 1):
        b = dict(id=f"d{day}-b{index}", sequence=index, source=dict(elementIndex=index), tabs=[])
        if isinstance(item, Table):
            counts["tables"] += 1
            b["source"]["table"] = counts["tables"]
            rows, spans = [], []
            for i, row in enumerate(item.rows):
                cells = []
                for j, cell in enumerate(row._tr.tc_lst):
                    if cell.xpath("./w:tbl"):
                        errors.add(f"Nested table at {index}")
                    span, merge = cell.grid_span, cell.vMerge
                    if span > 1 or merge:
                        spans.append(dict(row=i, cell=j, width=span, vertical=merge))
                        warnings.add(f"Table {index}: HTML flattens merged cells without row or column spans")
                    cells.append("\n".join(Paragraph(p, item).text for p in cell.p_lst))
                rows.append(cells)
            b.update(type="table", rows=rows, merges=spans)
            paragraphs = [Paragraph(p, item) for p in item._tbl.xpath("./w:tr/w:tc/w:p")]
        else:
            counts["paragraphs"] += 1
            b["source"]["paragraph"] = counts["paragraphs"]
            text = item.text
            if text.strip():
                counts["nonEmptyParagraphs"] += 1
            b.update(type="paragraph" if text.strip() else "sourceSpacing", text=text)
            heading = re.search(r"(?i)heading\s*(\d+)", item.style.name)
            listing = numbering(doc, item, counters, warnings)
            if listing:
                warnings.add("HTML uses flat lists and browser markers. Compare Word numbering, indentation and restarts.")
            if heading:
                warnings.add("HTML groups source headings into two levels. Check the Word hierarchy.")
                b.update(type="heading", level=int(heading[1]))
            elif listing:
                b.update(type="listItem", list=listing)
            paragraphs = [item]
        formatting = []
        for pi, paragraph in enumerate(paragraphs):
            if isinstance(item, Table) and paragraph._p.xpath("./w:pPr/w:numPr"):
                warnings.add(f"Table {index}: Word list markers inside cells are omitted in HTML.")
            if paragraph._p.xpath(".//w:rPr/*"):
                warnings.add("HTML cannot reproduce Word run-level formatting. Check selective emphasis and colors.")
            offset = 0
            linked = paragraph._p.xpath("./w:hyperlink")
            for ri, run in enumerate(paragraph.runs):
                if run.bold or run.font.highlight_color:
                    formatting.append(dict(paragraph=pi, run=ri, text=run.text, bold=bool(run.bold),
                                           offset=None if linked else offset,
                                           highlight=str(run.font.highlight_color or "")))
                offset += len(run.text)
            xml_text = "".join(node.text or "" for node in paragraph._p.iter(qn("w:t")))
            if xml_text != paragraph.text.replace("\t", "").replace("\n", ""):
                errors.add(f"Unmatched Word text at {index}")
            if linked:
                warnings.add(f"Hyperlink at {index} retained as text")
                if link_targets is not None and not isinstance(item, Table):
                    target = full_hyperlink_target(paragraph, doc)
                    if target:
                        link_targets[index] = target
        if formatting:
            b["formatting"] = formatting
        blocks.append(b)
    # Compare every Word body paragraph with its high-level extraction. A
    # parser skipping a wrapper or custom field must not produce a clean report.
    original = doc.element.body.xpath(".//w:p")
    extracted = sum(1 if b["type"] != "table" else 0 for b in blocks)
    extracted += len(doc.element.body.xpath("./w:tbl/w:tr/w:tc/w:p"))
    counts["bodyParagraphsIncludingCells"] = len(original)
    counts["extractedParagraphsIncludingCells"] = extracted
    if len(original) != extracted:
        errors.add("Missing or nested Word paragraphs")
    expected = len(doc.element.body.xpath("./w:p|./w:tbl"))
    if len(blocks) != expected:
        errors.add(f"Missing body blocks: {expected-len(blocks)}")
    for child in doc.element.body:
        if (child.tag == qn("w:bookmarkEnd") and set(child.attrib) <= {qn("w:id")}
                and not len(child) and not (child.text or "").strip() and not (child.tail or "").strip()):
            warnings.add("Non-text Word bookmark boundary omitted; source retained")
            continue
        if child.tag not in {qn("w:p"), qn("w:tbl"), qn("w:sectPr")}:
            errors.add("Unsupported body structure: " + child.tag.split("}")[-1])
    return blocks, dict(counts, extractedBlocks=len(blocks),
                        sourceParagraphs=len(doc.element.body.xpath("./w:p")),
                        sourceTables=len(doc.element.body.xpath("./w:tbl")),
                        extractedTables=counts["tables"], extractedParagraphs=counts["paragraphs"])


def title_key(text):
    text = unicodedata.normalize("NFC", text).casefold()
    text = re.sub(r"\s+&\s+", " and ", text)
    text = re.sub(r"(?<=\w)[‐‑–—-](?=\w)|\s+[–—-]\s+", " ", text)
    return " ".join(re.sub(r"[:：,]+", " ", text.rstrip().rstrip(".")).split())


def metadata(blocks, day, scheduled, config, errors, warnings, preliminary=None):
    fields = {}
    header = re.compile(r"(?i)^(day|subject|topics?)\s*[:：–-]\s*(.*)$")
    pending = None
    for b in blocks:
        text = b.get("text", "").strip()
        if not text:
            continue
        match = header.match(text)
        if match:
            key, value = match[1].lower().rstrip("s"), match[2]
        elif pending and not re.match(r"(?i)^part\s+\d", text):
            key, value = pending, text
        elif DAY.match(text) and "day" not in fields:
            key, value = "day", text[3:].strip()
        else:
            break
        pending = None if value else key
        fields[key] = value
        b["source"]["metadata"] = key
    if "day" in fields:
        number = re.match(r"(\d+)\b(?:\s*(?:of|/)\s*(\d+))?", fields["day"], re.I)
        if not number or int(number[1]) != day:
            errors.add(f"DAY header disagrees with filename and schedule day {day}")
        elif number[2] and config["navigation"].get("dayCount") not in (None, int(number[2])):
            errors.add("DAY total disagrees with configured duration")
    topics = fields.get("topic", "")
    if not topics and "day" in fields:
        inline = re.match(r"^\d+\s*[:：–—-]\s*(.+)$", fields["day"])
        if inline:
            topics = re.sub(r"\s*\(?part\s*\d+\b.*$", "", inline[1], flags=re.I).strip()
    # Look only in the introduction, not later educational references.
    # A scheduled title remains authoritative; contrary titles stay visible for review.
    confirmed = False
    if scheduled:
        target = title_key(scheduled)
        for b in blocks[:25]:
            value = b.get("text", "").strip()
            if re.match(r"(?i)^(?:day\s*\d+\s*[–—:-]\s*)?part\s*1\b", value):
                # A combined Day/Part opening is not a topic; inspect nearby title metadata.
                if b is not blocks[0]:
                    break
            candidates = [value, *(c.strip() for row in b.get("rows", []) for c in row)]
            for candidate in candidates:
                named = re.match(r"(?i)^(?:topics?\s*[:：]\s*|day\s*\d+\s*[:：–—-]\s*)(.+)$", candidate)
                if title_key(candidate) == target or named and title_key(named[1].split(" Schedule", 1)[0]) == target:
                    confirmed = True
        if topics and title_key(topics) != target:
            warnings.add(f"Compare scheduled title {scheduled!r} with TOPICS {topics!r}")
        elif not topics and not confirmed:
            warnings.add(f"Compare scheduled title {scheduled!r} with TOPICS {topics!r}")
    elif "topic" in fields and not topics:
        warnings.add("Missing TOPICS value")
    # Do not use a user's chat instructions as a lesson title.
    flags = preliminary or {}
    return scheduled or topics or next((b["text"].strip() for i, b in enumerate(blocks)
                                        if b.get("text", "").strip() and i not in flags
                                        and "metadata" not in b["source"] and not UI.fullmatch(b["text"].strip())), f"Day {day}")


def tabular(blocks, counts, warnings):
    """Fold only contiguous rectangular text rows. Keep each row's original coordinates."""
    result = []
    def candidate(b):
        return b["type"] == "paragraph" and "\t" in b["text"] and "metadata" not in b["source"]
    for is_row, group in groupby(blocks, candidate):
        run = list(group)
        if not is_row:
            result.extend(run)
            continue
        rows = [b["text"].split("\t") for b in run]
        if (len(rows) < 2 or len({len(row) for row in rows}) != 1
                or any(not c.strip() or "\n" in c for row in rows for c in row)
                or any(QUESTION.match(b["text"]) or ANSWER.match(b["text"]) or OPTION.match(b["text"])
                       or NUMBER.match(b["text"]) or EXPLANATION.match(b["text"])
                       for b in run)):
            warnings.add(f'{run[0]["id"]}: ambiguous tab rows retained as text')
            result.extend(run)
            continue
        table = run[0]
        table["source"]["rowParagraphs"] = [b["source"]["paragraph"] for b in run]
        formatting = [dict(f, paragraph=i) for i, b in enumerate(run) for f in b.get("formatting", [])]
        table.pop("text")
        table.update(type="table", rows=rows, formatting=formatting)
        result.append(table)
    for n, b in enumerate(result, 1):
        b["sequence"] = n
    counts["tabularRows"] = sum(len(b["source"].get("rowParagraphs", [])) for b in result)
    counts["tabularTables"] = sum("rowParagraphs" in b["source"] for b in result)
    counts["extractedBlocks"] = len(result)
    return result


QUIZ_CONTROL = r"(?:(?:submit|reveal) all (?:[1-9]\d{0,3} )?answers|reset practice test)"
UI = re.compile(rf"(?i)(?:{QUIZ_CONTROL}(?:\s*(?:[|•]\s*)?{QUIZ_CONTROL})*|bot verification|skip to (?:main )?content|open in new tab|copy link|"
                r"(?:retake|retry) (?:test|quiz)|submit (?:quiz|answers)|your (?:self-assessment|quiz) score|"
                r"\d+\s*/\s*\d+\s+answered|search by image|view more images|open image in new tab|visit site|related images|copy image address|show more results|view all images|open link in new tab|back to results|next question|submit answer|try again|quiz completed)")
REMNANT = re.compile(r"(?i)^file:.*\.(?:svg|png|jpe?g)|\b(?:stock (?:photo|image)|videos? .*download|"
                      r"image results|images may be subject to copyright|stock photos?|getty images|shutterstock|wikimedia commons|on X$)|^\d+$|^[\w.-]+\.(?:com|org|io|in|net)(?:\+\d+)?$")
NUMBER = re.compile(r"^\d+[.)]\s+(?!\d+\.)")
LETTER = re.compile(r"^\(?[A-Za-z][.)]\s+")
QUESTION_TABS = {"analytical-questions", "mcq-practice", "mock-test"}


DOMAIN = re.compile(r"(?i)(?:www\.)?(?:[\w-]+\.)+[a-z]{2,}(?:\s*\+\s*\d+)?")
SOCIAL = re.compile(r"(?i)(?:\(@[\w.]+\)|@[\w.]+) on (?:X|Twitter|Instagram|Facebook|TikTok)$")
MEDIA = re.compile(r"(?i)\b(?:stock (?:images?|photos?|videos?|footage)|royalty.free|videos? .*download|"
                   r"download.*4k|timings,.*accommodation|images may be subject to copyright)\b")
WORKFLOW = re.compile(r"(?i)^(?:today.s lesson follows your (?:approved )?.{0,24}(?:timetable|schedule)|"
                      r"as an ai (?:language model|assistant)|(?:would you like me to|shall i) continue\b|"
                      r"(?:i.ll|i will) now (?:generate|prepare|continue)\b)")
PROTECTED = re.compile(r"(?i)\b(?:PYQs?|previous.year|not verified|authenticity|doi|isbn|journal|"
                       r"according to|possibly|however|disputed|et al)\b|^(?:source|reference|figure|caption)s?\s*[:\d]|[=±×÷]")


def image_search_target(target):
    """A known copied inline image-result thumbnail, not a topical citation."""
    try:
        url = urlsplit(target)
        return (url.scheme == "https" and url.hostname == "images.openai.com"
                and url.path.startswith("/static-rsc-")
                and parse_qs(url.query).get("purpose") == ["inline"])
    except ValueError:
        return False


def linked_host(target):
    try:
        url = urlsplit(target)
        if url.scheme not in {"http", "https"}:
            return ""
        return (url.hostname or "").removeprefix("www.").lower()
    except ValueError:
        return ""


def classify_remnants(items, warnings, preliminary=None, link_targets=None):
    """Classify runs, keeping weak signals visible and all text in the private draft."""
    grouped = {ref for b in items for ref in b.get("questionGroup", {}).get("sourceBlockRefs", [])}
    text = [b.get("text", "").strip() for b in items]
    flags = dict(preliminary or {})

    def eligible(i):
        return (0 <= i < len(items) and items[i]["type"] == "paragraph"
                and "metadata" not in items[i]["source"] and items[i]["id"] not in grouped
                and not PROTECTED.search(text[i]))

    def flag(i, reason, hide=False):
        if eligible(i) and i not in (preliminary or {}) and not flags.get(i, (False,))[0]:
            flags[i] = (hide, reason)

    # Full-paragraph thumbnail links are source evidence, not keyword or
    # language guesses. Keep question/evidence refs, real headings, captions
    # and bibliographic prose safe, and retain private review controls.
    link_targets = link_targets or {}
    for i, value in enumerate(text):
        target = link_targets.get(items[i]["source"].get("elementIndex"), "")
        if not image_search_target(target):
            continue
        if not eligible(i):
            warnings.add(f'{items[i]["id"]}: image-result hyperlink in protected content; review manually')
            continue
        flag(i, "verified inline image-search result title", True)
        if i + 1 < len(items):
            host = linked_host(link_targets.get(items[i + 1]["source"].get("elementIndex"), ""))
            if (host and DOMAIN.fullmatch(text[i + 1]) and "+" not in text[i + 1]
                    and text[i + 1].lower().removeprefix("www.") == host):
                flag(i + 1, "source website label adjoining verified image result", True)

    # Drop bare linked result labels only when the relationship itself proves
    # they are link labels. Do not confuse source code (e.g. Enrollment.Marks)
    # or an isolated numerical calculation with a web address/counter.
    for i, value in enumerate(text):
        target = link_targets.get(items[i]["source"].get("elementIndex"), "")
        host = linked_host(target)
        if host and (value.lower().removeprefix("www.") == host
                     or (value == target and re.fullmatch(r"https?://\S+", value))):
            flag(i, "standalone linked website label", True)
        if re.fullmatch(r"\d{1,2}", value) and i > 0:
            prior = [flags.get(j, (False, "")) for j in range(max(0, i-3), i)]
            if any(hide and reason in {"verified inline image-search result title",
                                       "source website label adjoining verified image result",
                                       "standalone linked website label"} for hide, reason in prior):
                flag(i, "result counter in verified image-link cluster", True)

    # A short site label repeated next to a social result is a useful local
    # signal elsewhere in the same document, but only inside a media cluster.
    labels = set()
    for i, value in enumerate(text):
        if i in flags:
            continue
        if items[i].get("studentFacing") is False:
            flags[i] = (True, "interface")
        elif WORKFLOW.search(value):
            flag(i, "workflow", True)
        elif SOCIAL.search(value):
            flag(i, "social result", True)
            if i >= 2 and text[i-2] == text[i-1] and re.fullmatch(r"[\w.-]{3,32}", text[i-1]):
                labels.add(text[i-1].casefold())
        elif MEDIA.search(value):
            flag(i, "media result", not value.endswith((".", "।", "?")) and
                 bool(re.search(r"(?i)download|\||timings,|copyright|shutterstock|freepik", value)))
        elif DOMAIN.fullmatch(value):
            flag(i, "domain or citation")
        elif REMNANT.search(value) or " | " in value or (i and value == text[i-1] and len(value.split()) <= 3):
            flag(i, "possible search result")
        if i and value == text[i-1] and len(value.split()) <= 3:
            flag(i-1, "repeated label")

    linked_indexes = {int(m[1]) for w in warnings if (m := re.fullmatch(r"Hyperlink at (\d+) retained as text", w))}
    for i, value in enumerate(text):
        if not eligible(i):
            continue
        if (items[i]["source"].get("elementIndex") in linked_indexes and " | " in value
                and not value.endswith((".", "?", "।"))):
            flag(i, "linked page title or search result; review source attribution")
        if value.casefold() in labels and any(j in flags for j in range(i-2, i+3) if j != i):
            flag(i, "repeated site label", True)
        if DOMAIN.fullmatch(value) and i and flags.get(i-1) == (True, "media result") and "+" not in value:
            flag(i, "media site", True)
        if i and i+1 < len(items) and UI.fullmatch(text[i-1]) and MEDIA.search(text[i+1]):
            if 3 <= len(value.split()) <= 16 and not value.endswith((".", "।", "?")):
                flag(i, "result between interface and media title", True)
        if re.search(r"(?i)\b(?:breaking news|latest news|news headlines?|news today)\b", value):
            flag(i, "possible news headline")
        if i and re.fullmatch(r"\d{1,2}", value):
            title = text[i-1]
            if " | " in title and ("!" in title or re.search(r"(?i)\b(?:breaking|news|discovered)\b", title)):
                flag(i-1, "headline with search counter", True)
            if flags.get(i-1, (False,))[0] and (MEDIA.search(title) or SOCIAL.search(title) or " | " in title):
                flag(i, "search counter", True)
            elif i >= 2 and eligible(i-1) and eligible(i-2) and not title.endswith((".", "।")):
                flag(i-1, "possible result before counter")
                if " | " in text[i-2] or " - " in text[i-2]:
                    flag(i-2, "possible related result")

    for hidden in (True, False):
        group = []
        for i in sorted(flags):
            hide, reason = flags[i]
            if hide != hidden:
                continue
            if not group or i != group[-1][-1]+1:
                group.append([])
            group[-1].append(i)
        for indexes in group:
            first, last = (items[n]["sequence"] for n in (indexes[0], indexes[-1]))
            label = str(first) if first == last else f"{first}-{last}"
            for i in indexes:
                items[i].update(studentFacing=not hidden, reviewGroup=label, reviewReason=flags[i][1])
            reasons = ", ".join(dict.fromkeys(flags[i][1] for i in indexes))
            category = "Recommended hide" if hidden else "Uncertain (keep visible)"
            warnings.add(f"{category} • blocks {label}: {reasons}")


def sections(blocks, rules, tabs, default, warnings, structural=None):
    structural = structural or {}
    headings = {}
    checklist = False
    for i, b in enumerate(blocks):
        text = b.get("text", "").strip()
        if (not text or b.get("studentFacing") is False or "metadata" in b["source"] or QUESTION.match(text) or ANSWER.match(text)
                or EXPLANATION.match(text) or VERDICT.match(text)):
            continue
        normalized = " ".join(re.sub(r"[^\w\s]+", " ", text.casefold()).split())
        if i in structural:
            p, match = structural[i]
            headings[i] = (p, [k for k in match if k in tabs])
            continue
        part = None if structural else re.match(r"part\s*(\d+|[ivx]+)\b", normalized)
        if part:
            checklist = False
        if checklist and b["type"] != "heading":
            continue
        if not part and (text.endswith(("?", ".")) or len(text) > 105 or
                         not (b["type"] == "heading" or text.isupper() or text.endswith(":")
                              or NUMBER.match(text) or LETTER.match(text) or len(text.split()) <= 8 or normalized.startswith("practice questions"))):
            continue
        matches = [key for key, pattern in rules.items()
                   if key in tabs and key != "pyqs" and re.search(pattern, normalized, re.I)]
        if re.search(r"completion checklist|verification status", normalized):
            matches = [default]
            checklist = "completion checklist" in normalized
        if "mock-test" in matches:
            matches = ["mock-test"]
        if part or matches:
            headings[i] = (part[1] if part else None, matches)
    last = {part: i for i, (part, _) in headings.items() if part}
    for i, (part, matches) in list(headings.items()):
        if part and i not in structural and last[part] != i:
            warnings.add(f'{blocks[i]["id"]}: possible introductory outline')
            del headings[i]
        elif len(matches) != 1 and set(matches) not in (
                {"master-notes", "practice-recall"}, {"mcq-practice", "revision-points"}):
            warnings.add(f'{blocks[i]["id"]}: review section assignment {matches}')
    return headings


BARE_NUMBER = re.compile(r"^\d{1,3}[.)]$")
SET_PROMPT = re.compile(r"(?i)^(?:set|matching set)\s+\d+\b(?:[:. –—-].*|$)")
CHECKED_RESPONSE = re.compile(r"^[✅✓✔]\s*\S")


def following_evidence(blocks, index, headings):
    """A short forward view, never crossing a section or another explicit prompt."""
    result = []
    for j, b in enumerate(blocks[index+1:index+8], index+1):
        if j in headings:
            break
        value = b.get("text", "").strip()
        if b["type"] == "sourceSpacing":
            continue
        if QUESTION.match(value) or BARE_NUMBER.fullmatch(value) or re.match(
                r"(?i)^(?:day\s*\d+\s*[–—:-]\s*)?part\s*\d+\b", value):
            break
        result.append(b)
        if len(result) == 4:
            break
    return result


def answer_evidence(candidates, stem):
    if not candidates:
        return False
    first = candidates[0]
    value = first.get("text", "").strip()
    if ANSWER.match(value) or MCQ_OPTION.match(value) and has_choice_sequence(candidates):
        return True
    if CHECKED_RESPONSE.match(value) and re.search(r"_{2,}", stem):
        return True
    # A matching grid followed by a labelled solution is source evidence.
    return (first["type"] == "table" and len(candidates) > 1
            and bool(ANSWER.match(candidates[1].get("text", "").strip())))


def matching_set(blocks, index):
    """A labelled Set is a prompt only with an actual matching grid and key."""
    if not SET_PROMPT.fullmatch(blocks[index].get("text", "").strip()):
        return False
    near = [b for b in blocks[index+1:index+6] if b["type"] != "sourceSpacing"]
    if near and re.fullmatch(r"(?i)match (?:list|column) i with (?:list|column) ii[.!]?",
                             near[0].get("text", "").strip()):
        near = near[1:]
    if len(near) < 2 or near[0]["type"] != "table":
        return False
    rows = near[0]["rows"]
    return (len(rows) >= 2 and len(rows[0]) == 2
            and re.fullmatch(r"(?i)(?:list|column)\s*(?:i|1|a)", rows[0][0].strip())
            and re.fullmatch(r"(?i)(?:list|column)\s*(?:ii|2|b)", rows[0][1].strip())
            and bool(ANSWER.match(near[1].get("text", "").strip())))


def has_choice_sequence(candidates):
    """Recognize initialled choices across paragraphs and Word soft breaks."""
    labels = []
    for candidate in candidates:
        value = candidate.get("text", "").strip()
        if ANSWER.match(value) or EXPLANATION.match(value) or VERDICT.match(value):
            break
        labels.extend(m[1].lower() for line in value.splitlines() if (m := MCQ_OPTION.match(line)))
        if len(labels) >= 2:
            return labels[:2] == ["a", "b"]
    return False


ASSESSMENT_CUE = re.compile(r"(?i)^(?:\d+[.)]\s*)?(?:(?:day \d+\s*[–—:-]\s*|final day \d+\s+)?(?:final (?:examination )?)?self[- ]assessment|test your understanding|(?:quick |day \d+ )?knowledge (?:test|check))$")
ASSESSMENT_FEEDBACK = re.compile(r"(?i)^(?:correct!?|incorrect!?|(?:score:\s*)?\d+\s*/\s*\d+(?:\s+(?:correct|answered))?)$")
CORRECT_CHOICE = re.compile(r"(?i)^correct\s*[–—:-]\s*(\S.*)$")
CORRECT_KEY = re.compile(r"(?i)^(?:in)?correct\s*[–—:-]\s*answer\s*[:：]\s*([A-H])")
INLINE_VERDICT = re.compile(r"(?i)^\s*\(?([A-H])[.):]\s+.+?\s+[–—-]\s*(incorrect|correct)(?=\s*[:：.,(–—-]|\s+(?:because|as|since)\b|\s*$)")


def unlabelled_assessment_options(blocks, headings, structural):
    """Infer labels only in an explicit quiz run with repeated compact choices.

    Do not guess answers from bare feedback, infer a fourth option, or treat
    ordinary explanation paragraphs as choices. Keep original text untouched.
    """
    visible = [(i, b) for i, b in enumerate(blocks)
               if b["type"] != "sourceSpacing" and b.get("studentFacing") is not False]
    def text(pos):
        return visible[pos][1].get("text", "").strip() if pos < len(visible) else ""
    def prompt(value):
        return bool(value.endswith("?") and (QUESTION.match(value) or NUMBER.match(value)))
    def choice(pos):
        i, b = visible[pos]
        value = text(pos)
        return (i not in structural and b["type"] in {"paragraph", "heading"}
                and 0 < len(value) <= 80 and len(value.split()) <= 8
                and not (prompt(value) or ANSWER.match(value) or EXPLANATION.match(value)
                         or CORRECT_CHOICE.match(value) or ASSESSMENT_FEEDBACK.fullmatch(value)
                         or UI.fullmatch(value) or ASSESSMENT_CUE.fullmatch(value)
                         or VERDICT.match(value) or re.search(r"[!?。！？।\n:;]", value)
                         or value.endswith(".") or re.match(r"(?i)^\s*\(?[A-H][.)]\s+", value)
                         and not INITIALS.match(value)))
    found = {}
    for pos in range(len(visible)):
        if not ASSESSMENT_CUE.fullmatch(text(pos)):
            continue
        # Only nearby numbered question runs, never a later chapter.
        start = next((j for j in range(pos+1, min(pos+9, len(visible)))
                      if prompt(text(j))), None)
        if start is None or any(visible[j][0] in structural for j in range(pos+1, start)):
            continue
        run = []
        j = start
        while j < len(visible) and prompt(text(j)):
            k = j+1
            while k < len(visible) and k-j <= 4 and choice(k):
                k += 1
            if k-j not in (4, 5):
                break
            end = text(k)
            if not (prompt(end) or ASSESSMENT_FEEDBACK.fullmatch(end)
                    or CORRECT_CHOICE.match(end) or UI.fullmatch(end)):
                break
            candidates = [visible[a][0] for a in range(j+1, k)]
            if len({text(a).casefold() for a in range(j+1, k)}) != len(candidates):
                break
            run.append((visible[j][0], candidates))
            if not prompt(end):
                k += 1
            j = k
        # Two adjacent prompts of the same arity provide structural evidence.
        # A solitary question without explicit labels remains review-only.
        if len(run) >= 2 and len({len(options) for _, options in run}) == 1:
            for anchor, options in run:
                found[anchor] = options
    return found


def group_question(items, tab, tabs, warnings, assessment):
    if not items:
        return
    first = items[0]
    ident = first["id"]
    first["readingRole"] = "prompt"
    options, correct, incorrect = set(), set(), set()
    explicit_mcq = first["text"].lower().lstrip().startswith("mcq")
    choice_pattern = MCQ_OPTION if explicit_mcq or has_choice_sequence(items[1:]) else OPTION
    stem_pending = bool(LABEL_ONLY.fullmatch(first["text"].strip()) or BARE_NUMBER.fullmatch(first["text"].strip()))
    stem = first["text"]
    answer = waiting = None
    framework = pending_framework = False
    keys = set()
    contextual = explained = False
    for b in items[1:]:
        text = b.get("text", "").strip()
        b["readingRole"] = "explanation"
        label = ANSWER.match(text)
        if b["type"] == "sourceSpacing":
            continue
        if waiting and (label or VERDICT.match(text) or EXPLANATION.match(text)
                        or (not options and not pending_framework and OPTION.match(text))
                        or (REMNANT.search(text) and not text.isdigit())):
            warnings.add(f"{waiting}: empty answer label")
            waiting = None
        if b.get("optionLabel") and not answer:
            b["readingRole"] = "option"
            options.add(b["optionLabel"].lower())
            continue
        # Copied assessment feedback may contain an explicit answer even
        # when the attempted response was marked Incorrect. A compact label
        # joined to a word is trusted only with a verified bold run boundary.
        key_match = CORRECT_KEY.match(text) if options else None
        if key_match:
            end = key_match.end()
            boundary = (end == len(text) or not text[end].isalnum()
                        or any(run.get("bold") and run.get("offset") == 0
                               and run.get("text", "").strip() == text[:end]
                               for run in b.get("formatting", [])))
            if boundary:
                key = key_match[1].lower()
                if key in options:
                    b["readingRole"] = "answer"
                    b["answerLabel"] = key.upper()
                    answer = b["id"]
                    keys.add(key)
                    continue
                warnings.add(f'{b["id"]}: answer outside options')
        feedback = CORRECT_CHOICE.match(text) if assessment and options else None
        if feedback:
            matches = [x for x in items[1:] if x.get("optionLabel")
                       and x.get("text", "").strip().casefold() == feedback[1].strip().casefold()]
            if len(matches) == 1:
                b["readingRole"] = "answer"
                b["answerLabel"] = matches[0]["optionLabel"]
                answer = b["id"]
                keys.add(matches[0]["optionLabel"].lower())
                continue
        if label or waiting:
            if label:
                pending_framework = bool(label["framework"])
                if answer and not (framework or pending_framework):
                    warnings.add(f'{b["id"]}: repeated answer')
                waiting = b["id"]
            value = text[label.end():] if label else text
            b["readingRole"] = "answer"
            if value or (b["type"] == "table" and any(c.strip() for row in b["rows"] for c in row)):
                if not answer or not pending_framework:
                    answer, framework = waiting, pending_framework
                waiting = None
                match = re.match(r"(?i)(?:option\s+)?\(?([a-h])\b", value)
                if match and options and not pending_framework and not INITIALS.match(value):
                    key = match[1].lower()
                    keys.add(key)
                    if key not in options:
                        warnings.add(f'{answer}: answer outside options')
        elif VERDICT.match(text):
            for line in text.splitlines():
                verdict = VERDICT.match(line)
                if verdict:
                    (correct if verdict[2].lower() == "correct" else incorrect).add(verdict[1].lower())
            explained = True
        elif choice_pattern.match(text) and not answer:
            # A Word soft break separates choices without creating another source block.
            b["readingRole"] = "option"
            for line in text.splitlines():
                choice = choice_pattern.match(line)
                if not choice or VERDICT.match(line):
                    continue
                option = choice[1].lower()
                if option in options:
                    warnings.add(f'{b["id"]}: repeated option')
                options.add(option)
                # Explicit inline verdicts are source evidence, not inferred
                # answers. Keep the option and its explanation together.
                verdict = INLINE_VERDICT.match(line)
                if verdict and verdict[1].lower() == option:
                    (correct if verdict[2].lower() == "correct" else incorrect).add(option)
                    explained = True
        elif EXPLANATION.match(text):
            explained = True
        elif stem_pending and not options and not answer:
            b["readingRole"] = "prompt"
            stem += " " + text
        elif not options and not answer and CHECKED_RESPONSE.match(text) and re.search(r"_{2,}", stem):
            b["readingRole"] = "answer"
            answer = b["id"]
        elif (not explicit_mcq and not options and not answer and not explained and not assessment
              and tab == "analytical-questions" and not REMNANT.search(text)
              and (text or b["type"] == "table")):
            if not contextual:
                b["readingRole"] = "answer"
            contextual = True
        stem_pending = False
    if waiting:
        warnings.add(f"{waiting}: empty answer label")
    mcq = explicit_mcq or bool(options or correct or incorrect)
    if mcq and len(options) < 2:
        warnings.add(f"{ident}: incomplete MCQ options")
    conflict = (len(correct | keys) > 1 or (correct | keys) & incorrect
                or (correct | incorrect) - options)
    if conflict:
        status = "conflicting"
        warnings.add(f"{ident}: review inconsistent option explanations or answer")
    elif answer:
        status = "framework" if framework else "explicit"
    elif correct:
        status = "explicit-verdict"
    elif contextual and not mcq:
        status = "unlabelled-response"
    elif explained:
        status = "explanation-only"
        warnings.add(f"{ident}: explanation without explicit answer; review without inferring a key")
    elif assessment:
        status = "self-assessment"
        warnings.add(f"{ident}: self-assessment without answer; confirm intentional omission")
    else:
        status = "missing"
        warnings.add(f"{ident}: no answer identified")
    first["questionGroup"] = dict(questionType="mcq" if mcq else "question", answerStatus=status,
                                  sourceBlockRefs=[b["id"] for b in items])
    if mcq and "mcq-practice" in tabs and tab != "mock-test":
        for b in items:
            if "mcq-practice" not in b["tabs"]:
                b["tabs"].append("mcq-practice")


def extract(raw, day, config, scheduled="", rules=None, *, excluded_images=None, excluded_controls=None, structure_audit=None):
    errors, warnings = set(), set()
    doc = Document(BytesIO(raw))
    exclude_graphics(doc, warnings, [] if excluded_images is None else excluded_images,
                     [] if excluded_controls is None else excluded_controls, errors)
    link_targets = {}
    blocks, counts = blocks_from(doc, day, errors, warnings, link_targets)
    tabs = {t["id"]: dict(title=t["label"], blockRefs=[]) for t in config["navigation"]["studyTabs"]}
    default = "master-notes" if "master-notes" in tabs else next(
        (key for key in tabs if key not in {"pyqs", "mock-test"}), None)
    if not default:
        raise ValueError("Configure a general study section for unclassified material")
    rules = RULES if rules is None else rules
    initial_flags = workflow_flags(blocks)
    title = metadata(blocks, day, scheduled, config, errors, warnings, initial_flags)
    blocks = tabular(blocks, counts, warnings)
    audit = structure_audit if structure_audit is not None else {}
    preliminary = workflow_flags(blocks)
    if scheduled:
        # A contrary opening title is safe to hide only with explicit correction
        # evidence in the same short introduction. The roadmap and mixed prose
        # are retained for review; never delete or rewrite educational blocks.
        target = title_key(scheduled)
        correction = next((i for i,b in enumerate(blocks[:20])
                           if re.match(rf"(?i)^the correct day\s*{day}\s+topic is\b", b.get("text", "").strip())
                           and target in title_key(b["text"])), None)
        if correction is not None:
            for i,b in enumerate(blocks[:correction]):
                val = b.get("text", "").strip()
                wrong = re.match(rf"(?i)^day\s*{day}\s*[–—:-]\s*(.+)$", val)
                if i == 0 and wrong and title_key(wrong[1]) != target:
                    preliminary[i] = (True, "superseded introductory title; explicitly corrected in source")
                elif not preliminary.get(i, (False,))[0] and (val or b["type"] == "table"):
                    preliminary[i] = (False, "intro preceding explicit title correction; review against schedule")
            warnings.add("Source explicitly corrects introductory topic; review the earlier roadmap against the syllabus")
    for i, (hidden, reason) in preliminary.items():
        if hidden:
            blocks[i]["studentFacing"] = False
    other_day = other_day_flags(blocks, day, warnings, audit)
    for i, flag in other_day.items():
        if not preliminary.get(i, (False,))[0]:
            preliminary[i] = flag
    structural = numbered_parts(blocks, config, day, warnings, audit, other_day)
    headings = sections(blocks, rules, tabs, default, warnings, structural)
    inferred = unlabelled_assessment_options(blocks, headings, structural)
    for anchor, choices in inferred.items():
        for choice_index, choice in enumerate(choices):
            headings.pop(choice, None)
            blocks[choice]["optionLabel"] = chr(65 + choice_index)
    parts, pending = [], []
    active = default
    assessment = False
    current_part = None
    in_other_day = False
    for i, b in enumerate(blocks):
        text = b.get("text", "").strip()
        ident = b["id"]
        if (i in other_day) != in_other_day and b["type"] != "sourceSpacing":
            group_question(pending, active, tabs, warnings, assessment)
            pending = []
            in_other_day = i in other_day
        if b.get("studentFacing") is False:
            # A workflow transition must never become a heading or join an MCQ.
            group_question(pending, active, tabs, warnings, assessment)
            pending = []
            if not parts:
                parts.append(dict(id="part-1", number="1", title=title,
                                  subsections=[dict(id="p1-main", number=None, title=None, blocks=[])]))
            parts[-1]["subsections"][0]["blocks"].append(b)
            if b["type"] != "sourceSpacing":
                b["tabs"] = [active]
            continue
        following = blocks[i+1].get("text", "").strip() if i+1 < len(blocks) else ""
        explicit = QUESTION.match(text)
        numbered = NUMBER.match(text)
        styled = b["type"] == "heading" or any(f["bold"] and f["text"].strip() == text
                                              for f in b.get("formatting", []))
        numbered_prompt = (text.endswith("?") or ANSWER.match(following) or OPTION.match(following)
                           or active == "analytical-questions" and TASK.match(text))
        near = following_evidence(blocks, i, headings) if text and (numbered or BARE_NUMBER.fullmatch(text)
                       or text.endswith("?") or re.search(r"_{2,}", text)) else []
        split = bool(BARE_NUMBER.fullmatch(text) and near and near[0].get("text", "").strip()
                     and answer_evidence(near[1:], near[0]["text"]))
        continuation = bool(pending and len(pending) == 1 and (
            LABEL_ONLY.fullmatch(pending[0]["text"].strip()) or BARE_NUMBER.fullmatch(pending[0]["text"].strip()))
            and not explicit and not split and not ANSWER.match(text))
        # A stem, statement or final interrogative inside an unanswered
        # group belongs to that group, not a second inferred question.
        answered_pending = any(ANSWER.match(x.get("text", "").strip()) for x in pending[1:])
        grounded = bool(i not in headings and not ANSWER.match(text) and not EXPLANATION.match(text)
                         and not VERDICT.match(text) and not OPTION.match(text) and not continuation
                         and (not pending or answered_pending)
                         and (TASK.match(text) or text.endswith("?") or re.search(r"_{2,}", text))
                         and answer_evidence(near, text))
        is_question = i in inferred or explicit or split or grounded or matching_set(blocks, i) or (not continuation and i not in headings and numbered and b["type"] != "heading"
                                   and active != "revision-points" and numbered_prompt
                                   and (active in QUESTION_TABS or ANSWER.match(following)
                                        or text.endswith("?") and OPTION.match(following)))
        option = pending and OPTION.match(text) and (active in {"mcq-practice", "mock-test"}
                 or pending[0]["text"].strip().lower().startswith("mcq")
                 or any(OPTION.match(line) for line in text.splitlines()[1:])
                 or OPTION.match(following) or any(OPTION.match(x.get("text", "")) for x in pending[1:]))
        # A and B may both look like personal names to the standalone option
        # matcher. Check the same sequence before splitting at a lettered heading.
        if pending and b.get("optionLabel"):
            option = True
        if pending and not option and MCQ_OPTION.match(text):
            option = has_choice_sequence(pending[1:] + blocks[i:i+2])
        if pending and (VERDICT.match(text) or assessment and CORRECT_CHOICE.match(text)):
            option = True
        if option and not re.search(r"(?i)master revision|revision points|high.yield mcqs|mock test|memory links|mnemonics", text):
            headings.pop(i, None)
        # A labelled answer can begin with a prose sentence containing a
        # section keyword (e.g. "is a mnemonic ...:"). A genuine heading
        # or numbered structural part must still close an empty answer.
        last_pending = next((x.get("text", "").strip() for x in reversed(pending)
                             if x["type"] != "sourceSpacing"), "")
        if (pending and ANSWER.fullmatch(last_pending) and not is_question and i not in structural
                and i in headings and len(text.split()) >= 9
                and re.search(r"(?i)\b(?:is|are|was|were|has|have|means|refers to|describes|includes)\b", text)):
            headings.pop(i)
        # Word styles alone cannot end a labelled answer or turn initials into an outline.
        response = pending and i not in headings and not is_question and (
            continuation or ANSWER.fullmatch(last_pending)
            or active == "analytical-questions" and len(pending) == 1 and not numbered
            and (INITIALS.match(text) or b["type"] == "heading" and text.endswith(".") and not LETTER.match(text)))
        subhead = not is_question and not option and not response and not INITIALS.match(text) and (
            LETTER.match(text) or re.match(r"^\d+(?:\.\d+)+\.?\s+", text)
            or numbered and active not in QUESTION_TABS | {"revision-points"} and
            (styled or not text.endswith(".")))
        boundary = i in headings or subhead or is_question or (
            b["type"] == "heading" and not (response or option or ANSWER.match(text) or EXPLANATION.match(text)))
        content = text or "\n".join(cell for row in b.get("rows", []) for cell in row)
        if re.search(r"(?i)prompt|\.docx|continue generating|as an ai|shall i|next part|progress update|let me know", content):
            warnings.add(f"{ident}: check workflow or conversation text")
            boundary = True
        if re.search(r"(?i)\bpyqs?\b|previous.year", content):
            warnings.add(f"{ident}: verify provenance before PYQ assignment")
            if not (is_question or ANSWER.match(text) or EXPLANATION.match(text)):
                boundary = True
        if boundary:
            group_question(pending, active, tabs, warnings, assessment)
            pending = []
        part = None
        if i in headings:
            part, matches = headings[i]
            if part:
                current_part = part
            active = matches[0] if matches else default
            if profile(config) and current_part == "5" and active == "mcq-practice" and "mock-test" in tabs:
                active = "mock-test"
            assessment = bool(re.search(r"(?i)\bself[- ]assessment\b", text) or ASSESSMENT_CUE.fullmatch(text))
            b["type"] = "heading"
        elif subhead and b["type"] == "paragraph":
            b["type"] = "heading"
            b["inferredHeading"] = True
        if not parts or part:
            n = len(parts)+1
            parts.append(dict(id=f"part-{n}", number=str(n), title=text if part else title,
                              subsections=[dict(id=f"p{n}-main", number=None, title=None, blocks=[])]))
        parts[-1]["subsections"][0]["blocks"].append(b)
        if b["type"] == "sourceSpacing":
            continue
        b["tabs"] = [active]
        if "metadata" not in b["source"] and (UI.fullmatch(text) or assessment and ASSESSMENT_FEEDBACK.fullmatch(text)):
            b["studentFacing"] = False
            continue
        if is_question:
            if i in inferred:
                assessment = True
            pending = [b]
        elif pending:
            pending.append(b)
        elif ANSWER.match(text) or EXPLANATION.match(text) or VERDICT.match(text):
            warnings.add(f"{ident}: unmatched answer or explanation")
    group_question(pending, active, tabs, warnings, assessment)
    for b in blocks:
        for tab in b["tabs"]:
            tabs[tab]["blockRefs"].append(b["id"])
    classify_remnants(blocks, warnings, preliminary, link_targets)
    counts["excludedInterfaceBlocks"] = sum(b.get("studentFacing") is False for b in blocks)
    if not any(b.get("studentFacing", True) and "metadata" not in b["source"] and
               (b["type"] in ("paragraph", "listItem") and b["text"].strip() or
                any(c.strip() for row in b.get("rows", []) for c in row)) for b in blocks):
        errors.add("No substantive body content")
    counts["questionGroups"] = sum("questionGroup" in b for b in blocks)
    counts["mappedBlocks"] = sum(bool(b["tabs"]) for b in blocks)
    counts["spacingBlocks"] = sum(b["type"] == "sourceSpacing" for b in blocks)
    if not headings:
        warnings.add("No recognized section boundaries. Review default mapping.")

    data = dict(schemaVersion="2.0", programmeId=config["id"], day=day,
                title=scheduled or title or f"Day {day}", summary="", source=dict(contentStatus="draft"),
                parts=parts, partOrder=[p["id"] for p in parts], tabs=tabs, inventory=counts,
                presentation=normalize(parts, config))
    return data, sorted(errors), sorted(warnings)
