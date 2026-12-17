"""Ordered Word import. Source positions are private review keys, never filenames."""
import re
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

DAY = re.compile(r"(?i)(?<![a-z])day[\s._–-]*0*(\d+)(?!\d)")
SCHEDULE = re.compile(r"(?i)syllabus|time[ -]?table|schedule")
RULES = {
    "master-notes": r"textbook|foundation|advanced understanding|exam(?:ination)? mastery",
    "analytical-questions": r"question\s*(?:and|&)?\s*answer|analytical questions|q\s*&\s*a",
    "mcq-practice": r"\bmcqs?\b|multiple choice",
    "revision-points": r"revision (?:list|points|notes)|master revision",
    "practice-recall": r"memory links?|practice (?:and )?recall|recall exercises?",
    "mock-test": r"\bmock test\b",
}
QUESTION = re.compile(r"(?i)^\s*(?:q(?:uestion)?\s*[.:#-]?\s*\d+|\d+\s*[.)]|q\s*:)")
ANSWER = re.compile(r"(?i)^\s*(?:correct\s+)?ans(?:wer)?\b|^उत्तर\s*[:：]")
OPTION = re.compile(r"(?i)^\s*\(?[a-h][.):]")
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
    for row in doc.tables[0].rows:
        cells = [c.text.strip() for c in row.cells]
        match = re.fullmatch(r"(?i)(?:day\s*[-:]?\s*)?(\d+)[.)]?", cells[0])
        if not match:
            continue
        day = int(match[1])
        title = " | ".join(filter(None, cells[1:]))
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


def exclude_pictures(doc, warnings, excluded):
    """Remove picture-only containers from the in-memory body, never opening media."""
    paragraphs = doc.element.body.xpath(".//w:p")
    for position, paragraph in enumerate(paragraphs, 1):
        occurrence = 0
        for run_index, run in enumerate(paragraph.xpath("./w:r|./w:hyperlink/w:r"), 1):
            for node in list(run):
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


def blocks_from(doc, day, errors, warnings):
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
                warnings.add("HTML uses one heading level for source headings. Check the Word hierarchy.")
                b.update(type="heading", level=int(heading[1]))
            elif listing:
                b.update(type="listItem", list=listing)
            paragraphs = [item]
        formatting = []
        for pi, paragraph in enumerate(paragraphs):
            if isinstance(item, Table) and paragraph._p.xpath("./w:pPr/w:numPr"):
                warnings.add(f"Table {index}: Word list markers inside cells are omitted in HTML.")
            if paragraph._p.xpath(".//w:rPr/*"):
                warnings.add("HTML cannot reproduce Word run-level formatting. Bold and highlight match terms "
                             "across the day, not individual runs. Check colors and other styles.")
            for ri, run in enumerate(paragraph.runs):
                if run.bold or run.font.highlight_color:
                    formatting.append(dict(paragraph=pi, run=ri, text=run.text, bold=bool(run.bold),
                                           highlight=str(run.font.highlight_color or "")))
            xml_text = "".join(node.text or "" for node in paragraph._p.iter(qn("w:t")))
            if xml_text != paragraph.text.replace("\t", "").replace("\n", ""):
                errors.add(f"Unmatched Word text at {index}")
            if paragraph._p.xpath("./w:hyperlink"):
                warnings.add(f"Hyperlink at {index} retained as text")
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
        if child.tag not in {qn("w:p"), qn("w:tbl"), qn("w:sectPr")}:
            errors.add("Unsupported body structure: " + child.tag.split("}")[-1])
    return blocks, dict(counts, extractedBlocks=len(blocks),
                        sourceParagraphs=len(doc.element.body.xpath("./w:p")),
                        sourceTables=len(doc.element.body.xpath("./w:tbl")),
                        extractedTables=counts["tables"], extractedParagraphs=counts["paragraphs"])


def extract(raw, day, config, scheduled="", rules=None, *, excluded_images=None):
    errors, warnings = set(), set()
    doc = Document(BytesIO(raw))
    exclude_pictures(doc, warnings, [] if excluded_images is None else excluded_images)
    blocks, counts = blocks_from(doc, day, errors, warnings)
    tabs = {t["id"]: dict(title=t["label"], blockRefs=[]) for t in config["navigation"]["studyTabs"]}
    default = "master-notes" if "master-notes" in tabs else next(
        (key for key in tabs if key not in {"pyqs", "mock-test"}), None)
    if not default:
        raise ValueError("Configure a general study section for unclassified material")
    rules = RULES if rules is None else rules
    title = next((b["text"].strip() for b in blocks if b.get("text", "").strip()), "")
    if scheduled and title.casefold() != scheduled.casefold():
        warnings.add(f"Compare schedule title with document: {title}")
    if not any(b["type"] in ("paragraph", "listItem") and b["text"].strip() or
               any(c.strip() for row in b.get("rows", []) for c in row) for b in blocks):
        errors.add("No substantive body content")

    headings = {}
    for i, b in enumerate(blocks):
        text = b.get("text", "").strip()
        normalized = re.sub(r"[^\w\s]+", " ", text.casefold())
        normalized = " ".join(normalized.split())
        if re.search(r"(?i)prompt|\.docx|continue generating|as an ai|shall i|next part|progress update|let me know", text):
            warnings.add(f'{b["id"]}: check workflow or conversation text')
        if not text or QUESTION.match(text) or ANSWER.match(text):
            continue
        part = re.search(r"\bpart\s*(\d+|[ivx]+)\b", normalized)
        if not (part or b["type"] == "heading" or len(text) < 95 and
                (text.isupper() or text.endswith(":") or len(text.split()) <= 5 and not text.endswith((".", "?")))):
            continue
        matches = [key for key, pattern in rules.items()
                   if key in tabs and key != "pyqs" and re.search(pattern, normalized, re.I)]
        if part or matches:
            headings[i] = (part[1] if part else None, matches)
    # A repeated opening outline often lists all parts before the actual body.
    last = {part: i for i, (part, _) in headings.items() if part}
    if any("TOPICS" == b.get("text", "").strip().rstrip(":").upper() for b in blocks):
        warnings.add("Check standalone TOPICS label against following paragraphs")
    active, question, answered, options = [default], None, False, set()
    parts = []
    def start(label):
        n = len(parts)+1
        parts.append(dict(id=f"part-{n}", number=str(n), title=label,
                          subsections=[dict(id=f"p{n}-main", number=None, title=None, blocks=[])]))
    for i, b in enumerate(blocks):
        text = b.get("text", "").strip()
        ident = b["id"]
        if i in headings:
            part, matches = headings[i]
            if part and last[part] != i:
                warnings.add(f"{ident}: possible introductory outline")
            else:
                if question and not answered:
                    warnings.add(f'{question["id"]}: no answer identified')
                question = None
                if len(matches) != 1:
                    warnings.add(f"{ident}: review section assignment {matches}")
                active = matches[:1] or [default]
                if "mcq-practice" in matches and "revision-points" in matches:
                    warnings.add(f"{ident}: split combined MCQ and revision material manually")
                if "practice-recall" in matches and default not in active:
                    active.append(default)
                if part:
                    start(text)
                b["type"] = "heading"
        if not parts:
            start(scheduled or title or f"Day {day}")
        parts[-1]["subsections"][0]["blocks"].append(b)
        if b["type"] == "sourceSpacing":
            continue
        if question and text and not (OPTION.match(text) or ANSWER.match(text) or
                                     EXPLANATION.match(text) or QUESTION.match(text)):
            # Do not move a later answer ahead of intervening source blocks.
            if not answered:
                warnings.add(f'{question["id"]}: review question boundary')
            question = None
        if QUESTION.match(text) and b["type"] != "heading":
            if question and not answered:
                warnings.add(f'{question["id"]}: no answer identified')
            question, answered, options = b, False, set()
            b["questionGroup"] = dict(questionType="question", sourceBlockRefs=[ident])
        elif ANSWER.match(text) or OPTION.match(text) or EXPLANATION.match(text):
            if not question:
                warnings.add(f"{ident}: unmatched option, answer or explanation")
            else:
                question["questionGroup"]["sourceBlockRefs"].append(ident)
                if ANSWER.match(text):
                    if answered:
                        warnings.add(f"{ident}: repeated answer")
                    answered = True
                    key = re.search(r"(?i)[:.\s]\s*\(?([a-h])\b", text)
                    if key and options and key[1].lower() not in options:
                        warnings.add(f"{ident}: answer outside options")
                elif OPTION.match(text):
                    option = text.lstrip("(")[0].lower()
                    if option in options:
                        warnings.add(f"{ident}: repeated option")
                    options.add(option)
                    question["questionGroup"]["questionType"] = "mcq"
        if b["type"] == "table":
            text = "\n".join(cell for row in b["rows"] for cell in row)
            if re.search(r"(?i)prompt|\.docx|continue generating|as an ai|progress update", text):
                warnings.add(f"{ident}: check table for workflow text")
        if re.search(r"(?i)\bpyqs?\b|previous year", text):
            warnings.add(f"{ident}: verify provenance before PYQ assignment")
        b["tabs"] = list(active)
    if question and not answered:
        warnings.add(f'{question["id"]}: no answer identified')
    by_id = {b["id"]: b for b in blocks}
    for b in blocks:
        group = b.get("questionGroup")
        if group and group["questionType"] == "mcq" and "mcq-practice" in tabs:
            for ref in group["sourceBlockRefs"]:
                child = by_id[ref]
                if "mcq-practice" not in child["tabs"]:
                    child["tabs"].append("mcq-practice")
        for tab in b["tabs"]:
            tabs[tab]["blockRefs"].append(b["id"])
    counts["questionGroups"] = sum("questionGroup" in b for b in blocks)
    counts["mappedBlocks"] = sum(bool(b["tabs"]) for b in blocks)
    counts["spacingBlocks"] = sum(b["type"] == "sourceSpacing" for b in blocks)
    if not headings:
        warnings.add("No recognized section boundaries. Review default mapping.")
    terms = lambda key: list(dict.fromkeys(f["text"] for b in blocks for f in b.get("formatting", [])
                                          if f[key] and f["text"].strip()))
    data = dict(schemaVersion="2.0", programmeId=config["id"], day=day,
                title=scheduled or title or f"Day {day}", summary="", source=dict(contentStatus="draft"),
                parts=parts, partOrder=[p["id"] for p in parts], tabs=tabs, inventory=counts,
                presentation=dict(highlightTerms=terms("highlight"), boldTerms=terms("bold")))
    return data, sorted(errors), sorted(warnings)
