"""Shared safe HTML and source-block rendering for static education pages.

Typed adapters remain responsible for interpreting their own source hierarchy.
"""

import html
import re
from xml.etree import ElementTree as ET
from pathlib import Path


def content_protection_head(config):
    """Optional browser-level copying deterrent; public content is not access-controlled."""
    if config.get("contentProtection", True) is not True:
        return ""
    return """<style id="gg-content-protection-css">
body, body * {
    -webkit-user-select: none;
    -moz-user-select: none;
    user-select: none;
    -webkit-touch-callout: none;
}
body :is(input, textarea, select, [contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]),
body :is([contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]) * {
    -webkit-user-select: text;
    -moz-user-select: text;
    user-select: text;
    -webkit-touch-callout: default;
}
</style>
<script id="gg-content-protection-js">
(function () {
    "use strict";
    function protect(event) {
        const target = event.target;
        if (target instanceof Element &&
            (target.closest("input, textarea, select") || target.isContentEditable)) return;
        event.preventDefault();
    }
    for (const type of ["contextmenu", "selectstart", "copy"]) {
        document.addEventListener(type, protect, {capture: true});
    }
})();
</script>
"""


def reading_css(rich=False):
    base = Path(__file__).with_name("reading.css").read_text(encoding="utf-8")
    return base + (Path(__file__).with_name("rich_study.css").read_text(encoding="utf-8") if rich else "")


def esc(value):
    return html.escape(str(value or ""), quote=True)

MATH_DELIMITER = re.compile(r"\\\[.*?\\\]|\\\(.*?\\\)", re.S)
MATH_NS = "http://www.w3.org/1998/Math/MathML"
MATH_TAGS = set("math semantics annotation mrow mi mn mo mtext mspace mfrac msqrt mroot msub msup msubsup munder mover munderover mtable mtr mtd mstyle menclose mphantom mpadded".split())
MATH_ATTRS = set("display encoding stretchy notation scriptlevel displaystyle mathvariant lspace rspace fence rowspacing columnalign columnspacing separator width accent linethickness height depth voffset columnspan rowspan".split())


def validated_mathml(markup):
    """Only self-contained native MathML, with no links, foreign HTML or scripts."""
    if not isinstance(markup, str) or "<!" in markup or "<?" in markup:
        return None
    try:
        root = ET.fromstring(markup)
    except ET.ParseError:
        return None
    if root.tag != f"{{{MATH_NS}}}math":
        return None
    for element in root.iter():
        if not element.tag.startswith(f"{{{MATH_NS}}}") or element.tag.split("}", 1)[1] not in MATH_TAGS:
            return None
        if any(attr not in MATH_ATTRS for attr in element.attrib):
            return None
    return markup


def render_math_segments(text, presentation, plain):
    formulas = presentation.get("mathML", {})
    if not formulas:
        return plain(0, len(text))
    result, cursor = [], 0
    for match in MATH_DELIMITER.finditer(text):
        markup = validated_mathml(formulas.get(match[0]))
        if markup is None:
            continue
        # Keep native MathML overflow visible. A normal HTML wrapper owns
        # horizontal scrolling and reserves space for tall glyphs; direct
        # overflow on a MathML block clips equations in Chromium.
        if ET.fromstring(markup).get("display") == "block":
            markup = f'<span class="study-math-display">{markup}</span>'
        result.extend((plain(cursor, match.start()), markup))
        cursor = match.end()
    result.append(plain(cursor, len(text)))
    return "".join(result)


def render_text(value, presentation):
    text = str(value or "")
    return render_math_segments(text, presentation,
        lambda start, end: _render_plain_text(text[start:end], presentation))


def _render_plain_text(value, presentation):
    text = str(value or "")
    highlights = presentation.get("highlightTerms", [])
    bold_terms = presentation.get("boldTerms", [])
    kinds = {term.casefold(): "mark" for term in highlights}
    kinds.update({term.casefold(): "strong" for term in bold_terms if term.casefold() not in kinds})
    terms = sorted(kinds, key=len, reverse=True)
    if not terms:
        return esc(text)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(term) for term in terms) + r")(?!\w)", re.IGNORECASE)
    output = []
    cursor = 0
    for match in pattern.finditer(text):
        output.append(esc(text[cursor:match.start()]))
        tag = kinds[match.group(0).casefold()]
        css_class = "concept-highlight" if tag == "mark" else "key-term"
        output.append(f'<{tag} class="{css_class}">{esc(match.group(0))}</{tag}>')
        cursor = match.end()
    output.append(esc(text[cursor:]))
    return "".join(output)


def group_blocks(parts):
    result = []
    for part in parts:
        result.append(("part", part))
        for subsection in part.get("subsections", []):
            result.append(("subsection", subsection))
            result.extend(("block", block) for block in subsection.get("blocks", []))
    return result


def numbering_type(fmt):
    return {
        "decimal": "1", "upperRoman": "I", "lowerRoman": "i",
        "upperLetter": "A", "lowerLetter": "a",
    }.get(fmt)


def block_text(block, presentation):
    text = block.get("text", "")
    if not presentation.get("reading"):
        return render_text(text, presentation)
    if not presentation.get("mathML"):
        pieces, cursor = [], 0
        for start, end, tag in block.get("emphasis", []):
            if tag in ("strong", "mark") and cursor <= start < end <= len(text):
                pieces.append(esc(text[cursor:start]))
                pieces.append(f"<{tag}>{esc(text[start:end])}</{tag}>")
                cursor = end
        return "".join(pieces) + esc(text[cursor:])
    def plain(start, end):
        pieces, cursor = [], start
        for a, b, tag in block.get("emphasis", []):
            a, b = max(a, start), min(b, end)
            if tag in ("strong", "mark") and cursor <= a < b <= end:
                pieces.append(esc(text[cursor:a]))
                pieces.append(f"<{tag}>{esc(text[a:b])}</{tag}>")
                cursor = b
        return "".join(pieces) + esc(text[cursor:end])
    return render_math_segments(text, presentation, plain)


def render_block(block, lookup, rendered_groups, presentation):
    if block.get("studentFacing") is False:
        return ""
    kind = block.get("type")
    role = block.get("readingRole") if presentation.get("reading") else None
    if role == "repeat":
        return ""
    if role in ("heading", "subheading"):
        tag = "h3" if role == "heading" else "h4"
        return f'<{tag} class="study-{role}">{block_text(block, presentation)}</{tag}>'
    if kind == "paragraph" and role in ("prompt", "option", "answer", "explanation"):
        answer_label = block.get("answerLabel", "") if role == "answer" else ""
        if presentation.get("richStudyContent"):
            if re.fullmatch(r"[A-H]", answer_label) and (match := re.match(r"(?i)^(?:in)?correct\s*[–—:-]\s*(\S.*)$", block.get("text", ""))):
                explanation = re.sub(r"(?i)^answer\s*[:：]\s*" + answer_label + r"\s*", "", match[1], count=1)
                return f'<p class="source-paragraph study-answer">Correct answer: {esc(answer_label)}. {render_text(explanation, presentation)}</p>'
        elif re.fullmatch(r"[A-H]", answer_label) and (match := re.match(r"(?i)^correct\s*[–—:-]\s*(\S.*)$", block.get("text", ""))):
            explanation = re.sub(r"(?i)^answer\s*[:：]\s*" + answer_label + r"\s*", "", match[1], count=1)
            return f'<p class="source-paragraph study-answer">Correct answer: {esc(answer_label)}. {render_text(explanation, presentation) if presentation.get("mathML") else esc(explanation)}</p>'
        label = block.get("optionLabel", "") if role == "option" else ""
        prefix = esc(label) + ". " if re.fullmatch(r"[A-H]", label) else ""
        return f'<p class="source-paragraph study-{role}">{prefix}{block_text(block, presentation)}</p>'
    if kind == "sourceSpacing":
        return ""
    if kind == "heading":
        return f'<h4>{block_text(block, presentation)}</h4>'
    if kind == "paragraph":
        return f'<p class="source-paragraph">{block_text(block, presentation)}</p>'
    if kind == "listItem":
        listdata = block.get("list") or {}
        fmt = listdata.get("format", "bullet")
        tag = "ol" if fmt != "bullet" else "ul"
        start = int(listdata.get("ordinal", listdata.get("start", 1)))
        type_attr = numbering_type(fmt)
        attrs = f' start="{start}"' if tag == "ol" and start > 1 else ""
        if type_attr:
            attrs += f' type="{type_attr}"'
        marker = esc(listdata.get("markerTemplate", ""))
        qtype = f' data-question-type="{esc(block.get("questionType"))}"' if block.get("questionType") else ""
        return f'<{tag}{attrs} class="source-list"{qtype}><li data-marker="{marker}">{block_text(block, presentation)}</li></{tag}>'
    if kind == "table":
        rows = block.get("rows", [])
        if not rows:
            return ""
        out = ['<div class="table-scroll"><table><tbody>']
        for row_index, row in enumerate(rows):
            out.append("<tr>")
            for cell in row:
                tag = "th" if row_index == 0 else "td"
                scope = ' scope="col"' if row_index == 0 else ""
                out.append(f"<{tag}{scope}>{render_text(cell, presentation)}</{tag}>")
            out.append("</tr>")
        out.append("</tbody></table></div>")
        return "".join(out)
    return ""


def illustration_html(block_id, presentation):
    item = presentation.get("illustrations", {}).get(block_id, {})
    data = item.get("data", "")
    caption = item.get("caption", "")
    if not re.fullmatch(r"data:image/svg\+xml;base64,[A-Za-z0-9+/]+={0,2}", data):
        return ""
    return (f'<figure class="study-illustration"><img loading="lazy" src="{esc(data)}" '
            f'alt="{esc(caption)}"><figcaption>{esc(caption)} <span>Original GyanGem diagram</span></figcaption></figure>')


def render_source_blocks(blocks, presentation, post_block_html=None):
    """Render ordered source blocks; optional trusted fragments are adapter-owned."""
    post_block_html = post_block_html or {}
    lookup = {b["id"]: b for b in blocks}
    rendered_groups = set()
    output = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if block.get("studentFacing") is False:
            index += 1
            continue
        group = block.get("questionGroup")
        if isinstance(group, dict):
            refs = group.get("sourceBlockRefs", [block["id"]])
            output.append(f'<article class="question" data-question-type="{esc(group.get("questionType"))}">')
            for ref in refs:
                child = lookup.get(ref)
                if child:
                    output.append(render_block(child, lookup, rendered_groups, presentation))
                    if child.get("studentFacing") is not False:
                        output.append(post_block_html.get(ref, "") + illustration_html(ref, presentation))
                    rendered_groups.add(ref)
            output.append("</article>")
            index += 1
            continue
        if block["id"] in rendered_groups:
            index += 1
            continue
        if block.get("type") == "listItem":
            listdata = block.get("list") or {}
            fmt = listdata.get("format", "bullet")
            tag = "ol" if fmt != "bullet" else "ul"
            type_attr = numbering_type(fmt)
            start = int(listdata.get("ordinal", listdata.get("start", 1)))
            attrs = (f' start="{start}"' if tag == "ol" and start > 1 else "") + (f' type="{type_attr}"' if type_attr else "")
            items = []
            while index < len(blocks) and blocks[index].get("type") == "listItem" and blocks[index].get("list", {}).get("listId") == listdata.get("listId"):
                if blocks[index].get("studentFacing") is not False:
                    items.append(f'<li>{block_text(blocks[index], presentation)}</li>')
                index += 1
            qtype = f' data-question-type="{esc(block.get("questionType"))}"' if block.get("questionType") else ""
            literal = " literal" if listdata.get("literal") else ""
            output.append(f'<{tag}{attrs} class="source-list{literal}"{qtype}>{"".join(items)}</{tag}>')
            continue
        output.append(render_block(block, lookup, rendered_groups, presentation))
        output.append(post_block_html.get(block["id"], "") + illustration_html(block["id"], presentation))
        index += 1
    return "".join(output)




def render_document_metadata(title, description, canonical, *, og_type="article"):
    """Render the shared indexable article metadata in its stable source order."""
    return "\n".join((
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{esc(description)}">',
        '<meta name="robots" content="index,follow,max-image-preview:large">',
        '<meta name="theme-color" content="#493326">',
        f'<link rel="canonical" href="{esc(canonical)}">',
        f'<meta property="og:type" content="{esc(og_type)}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(description)}">',
        f'<meta property="og:url" content="{esc(canonical)}">',
        '<meta property="og:site_name" content="GyanGem">',
        '<meta name="twitter:card" content="summary">',
    ))
