#!/usr/bin/env python3
"""Generate a static, indexable DyEO day page from its source JSON."""

import argparse
import html
import json
import re
from pathlib import Path


def esc(value):
    return html.escape(str(value or ""), quote=True)

def render_text(value, presentation):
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


def render_block(block, lookup, rendered_groups, presentation):
    if block.get("studentFacing") is False:
        return ""
    kind = block.get("type")
    if kind == "sourceSpacing":
        return ""
    if kind == "heading":
        return f'<h4>{render_text(block.get("text"), presentation)}</h4>'
    if kind == "paragraph":
        return f'<p class="source-paragraph">{render_text(block.get("text"), presentation)}</p>'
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
        return f'<{tag}{attrs} class="source-list"{qtype}><li data-marker="{marker}">{render_text(block.get("text"), presentation)}</li></{tag}>'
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


def render_source_blocks(blocks, presentation):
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
                    items.append(f'<li>{render_text(blocks[index].get("text"), presentation)}</li>')
                index += 1
            qtype = f' data-question-type="{esc(block.get("questionType"))}"' if block.get("questionType") else ""
            output.append(f'<{tag}{attrs} class="source-list"{qtype}>{"".join(items)}</{tag}>')
            continue
        output.append(render_block(block, lookup, rendered_groups, presentation))
        index += 1
    return "".join(output)


def render_day(data, root_url):
    if data.get("source", {}).get("contentStatus") != "source-complete":
        raise ValueError("Refusing to generate a day page until its source content is marked source-complete.")
    if not data.get("parts") or not any(sub.get("blocks") for part in data["parts"] for sub in part.get("subsections", [])):
        raise ValueError("Refusing to generate a page for an empty or placeholder day.")
    day = int(data["day"])
    title = data["title"]
    presentation = data.get("presentation", {})
    page_name = f"day-{day:02d}"
    canonical = f"{root_url}/education/dyeo/{page_name}/"
    meta_title = f"Day {day:02d} DyEO Preparation: {title} | GyanGem"
    description = f"Day {day:02d} of the DyEO preparation programme: source-organized notes, tables, PYQs, practice questions and revision material on {title}."
    blocks_by_sub = {sub["id"]: sub.get("blocks", []) for part in data.get("parts", []) for sub in part.get("subsections", [])}
    toc = "".join(f'<li><a href="#part-{esc(part["number"])}">{esc(part["title"])}</a></li>' for part in data.get("parts", []))
    content = []
    for part in data.get("parts", []):
        content.append(f'<section class="source-part" id="part-{esc(part["number"])}"><h2>{esc(part["title"])}</h2>')
        for subsection in part.get("subsections", []):
            if subsection.get("number"):
                section_title = subsection.get("title") or f'Part {subsection["number"]}'
                content.append(f'<section class="source-subsection"><h3>{esc(section_title)}</h3>')
            else:
                content.append('<section class="source-subsection">')
            content.append(render_source_blocks(blocks_by_sub.get(subsection["id"], []), presentation))
            content.append("</section>")
        content.append("</section>")
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(meta_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#493326">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{esc(meta_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:site_name" content="GyanGem">
<meta name="twitter:card" content="summary">
<style>
:root{{--ink:#382a21;--muted:#76685e;--coffee:#8b5e3c;--line:#e7d9ca;--paper:#faf6f0;--green:#eef4e9;--green-line:#dce7d4;--education-body-size:18px;--education-body-line:1.72;--education-table-size:16px;--education-table-line:1.55;--education-compact-body-size:16px;--education-compact-body-line:1.75;--education-compact-table-size:15px;--education-compact-table-line:1.55}}
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 0 0,#f2e3d2 0,transparent 38%),var(--paper);color:var(--ink);font:16px/1.72 Inter,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
a{{color:#72492f}}a:focus-visible{{outline:3px solid #c38c5c;outline-offset:3px}}.wrap{{width:min(100% - 32px,1020px);margin:0 auto}}
header{{background:#fffdf9;border-bottom:1px solid var(--line)}}.nav{{min-height:66px;display:flex;align-items:center;justify-content:space-between;gap:12px}}.brand{{font-weight:850;color:#493326;text-decoration:none;font-size:20px}}.brand span{{color:#b57a48}}.nav-links{{display:flex;gap:17px;flex-wrap:wrap;font-size:13px}}
main{{padding:26px 0 52px}}.breadcrumbs{{margin:0 0 17px;color:var(--muted);font-size:13px}}.breadcrumbs a{{text-decoration:none}}.dashboard-back-link{{display:inline-flex;align-items:center;gap:8px;margin:0 0 18px;padding:10px 15px;border:1px solid #d9bea4;border-radius:999px;background:linear-gradient(135deg,#f3e5d5,#ead4be);color:#543824;text-decoration:none;font-weight:750;box-shadow:0 5px 14px #49332612}}.dashboard-back-link:hover{{background:#ead4be}}.key-term{{font-weight:750;color:#493326}}.concept-highlight{{padding:0 .16em;border-radius:.2em;background:#f4e4c6;color:#493326;-webkit-box-decoration-break:clone;box-decoration-break:clone}}h1{{max-width:850px;margin:0 0 8px;color:#493326;font-size:clamp(28px,5vw,42px);line-height:1.15;letter-spacing:-.8px}}.intro{{margin:0 0 22px;color:var(--muted)}}.toc{{padding:17px 20px;margin:20px 0 30px;background:#fffdf9;border:1px solid var(--line);border-radius:14px}}.toc h2{{margin:0 0 8px;font-size:18px}}.toc ol{{margin:0;padding-left:20px}}.source-part{{margin:28px 0;padding:22px;background:linear-gradient(140deg,#f0f5eb,#e9f1e3);border:1px solid var(--green-line);border-radius:17px;font-size:var(--education-body-size);line-height:var(--education-body-line)}}.source-part h2{{margin:0 0 18px;color:#493326;font-size:clamp(21px,3.2vw,27px);line-height:1.3}}.source-subsection h3{{margin:21px 0 10px;color:#493326;font-size:19px;line-height:1.35}}.source-subsection h4{{margin:20px 0 8px;color:#34402f;font-size:16px;line-height:1.4}}.source-paragraph{{margin:0 0 12px;white-space:pre-wrap}}.source-list{{padding-left:24px;margin:9px 0 15px}}.source-list li{{padding:2px 0}}.table-scroll{{max-width:100%;overflow:auto;margin:13px 0 19px;border:1px solid #d5e0cd;border-radius:10px;background:#ffffffaa}}table{{width:100%;border-collapse:collapse;font-size:var(--education-table-size);line-height:var(--education-table-line)}}th,td{{padding:9px 11px;border-right:1px solid #dbe5d4;border-bottom:1px solid #dbe5d4;text-align:left;vertical-align:top;white-space:pre-wrap}}th{{background:#e4eddd;color:#34402f}}.question{{margin:13px 0;padding:15px 17px;border:1px solid #d7e2cf;border-radius:12px;background:#ffffff80}}.question p:last-child{{margin-bottom:0}}footer{{padding:20px 0;border-top:1px solid var(--line);color:var(--muted);font-size:13px}}@media(max-width:580px){{.wrap{{width:calc(100% - 24px)}}.source-part{{padding:16px}}.nav{{align-items:flex-start;padding:12px 0;flex-direction:column}}}}
</style>
</head>
<body>
<header><div class="wrap nav"><a class="brand" href="{esc(root_url)}/">GyanGem<span>.com</span></a><nav class="nav-links" aria-label="Main navigation"><a href="{esc(root_url)}/">Home</a><a href="../">DyEO programme</a><a href="{esc(root_url)}/utility-tools.html">Utility Tools</a></nav></div></header>
<main class="wrap"><a class="dashboard-back-link" href="{esc(root_url)}/education/dyeo/">← Back to 70-Day DyEO Dashboard</a><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="{esc(root_url)}/">Home</a> › <a href="../">DyEO Preparation</a> › Day {day:02d}</nav>
<article><h1>Day {day:02d}: {esc(title)}</h1><p class="intro">Day {day:02d} of the 70-day Deputy Educational Officer preparation programme.</p>
<nav class="toc" aria-label="Day contents"><h2>Day {day:02d} contents</h2><ol>{toc}</ol></nav>
{''.join(content)}</article></main>
<footer><div class="wrap"><a href="../">Return to the DyEO programme</a> · <a href="{esc(root_url)}/">GyanGem home</a></div></footer>
</body></html>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path(__file__).parents[1] / "content/day-01.json")
    parser.add_argument("--root-url", default="https://www.gyangem.com")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = json.loads(args.data.read_text(encoding="utf-8"))
    out = args.out or args.data.parents[1] / f"day-{int(data['day']):02d}/index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_day(data, args.root_url.rstrip("/")), encoding="utf-8")
    print(f"Generated {out}")


if __name__ == "__main__":
    main()
