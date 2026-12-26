"""Render offline, noindex bilingual study previews from checked v2 source blocks.

No live-site writes, automatic translation, English fallback, or sitemap updates.
"""
import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDUCATION = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "python"))
from gyangem_education.html_rendering import esc, reading_css, render_source_blocks

PROGRAMMES = {
    "dyeo": ("Deputy Educational Officer", "ఉప విద్యాధికారి (DyEO)"),
    "telangana-history-geography": ("Telangana Studies", "తెలంగాణ అధ్యయనం"),
}
TELUGU = re.compile(r"[\u0c00-\u0c7f]")
NUMBERS = re.compile(r"[0-9]+")
OPTION = re.compile(r"^\s*([A-H])\s*(?:[.)–—:-](?=\s|$)|$)")
ANSWER = re.compile(r"(?:correct answer|answer|సరైన సమాధానం|సమాధానం)\s*:\s*([A-H])(?=\s|[.)–—:-]|$)", re.I)
MATCH_PAIR = re.compile(r"^\s*([A-H])\s*[–—-]\s*(\d+)\s*$")
TRUTH = re.compile(r"(?<![\w])([AR]|\d+)\s*(?:=|–|—|-|❌|✅)?\s*(True|False|నిజం|తప్పు)", re.I)
SUPPORTED = {"paragraph", "heading", "listItem", "table"}


def git_blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def visible(block):
    return (block.get("studentFacing") is not False
            and block.get("readingRole") != "repeat"
            and block.get("type") != "sourceSpacing")


def check_text(original, translated, block_id):
    if not isinstance(original, str) or not isinstance(translated, str):
        raise ValueError(f"{block_id}: text must be a string")
    if not original.strip():
        if translated.strip():
            raise ValueError(f"{block_id}: unexpected content in empty cell")
        return
    pair = MATCH_PAIR.fullmatch(original)
    if pair and not (MATCH_PAIR.fullmatch(translated) and MATCH_PAIR.fullmatch(translated).groups() == pair.groups()):
        raise ValueError(f"{block_id}: matching answer changed")
    if not translated.strip() or not TELUGU.search(translated):
        # A numeric-only cell, acronym, or option letter can legitimately
        # remain unchanged, but English prose cannot silently pass this gate.
        if original != translated or not (re.fullmatch(r"[A-Z0-9.,%+×= /()–—:-]+", original) or original == "✅"):
            # A standalone answer label is permitted with translated label.
            raise ValueError(f"{block_id}: missing Telugu content")
    if NUMBERS.findall(original) != NUMBERS.findall(translated):
        raise ValueError(f"{block_id}: numerical values changed")
    def truth_values(text):
        return [(key.upper(), value.lower() in {"true", "నిజం"}) for key, value in TRUTH.findall(text)]
    if truth_values(original) and truth_values(original) != truth_values(translated):
        raise ValueError(f"{block_id}: assertion/statement truth value changed")
    for pattern in (OPTION, ANSWER):
        before, after = pattern.search(original), pattern.search(translated)
        if before and (not after or before[1].upper() != after[1].upper()):
            raise ValueError(f"{block_id}: option or correct-answer letter changed")


def load_preview(sample, education=EDUCATION):
    programme, day = sample["programme"], sample["day"]
    if (sample.get("status") != "preview" or programme not in PROGRAMMES
            or type(day) is not int or day < 1):
        raise ValueError("Only explicit preview manifests for supported programmes are allowed")
    raw = (education / programme / "content" / f"day-{day:02d}.json").read_bytes()
    if git_blob_sha(raw) != sample["sourceBlob"]:
        raise ValueError("English source changed; review and rebase translation before rendering")
    source = json.loads(raw)
    config = json.loads((education / programme / "config.json").read_bytes())
    if source.get("schemaVersion") != "2.0" or source["day"] != day or source["programmeId"] != config["id"]:
        raise ValueError("Source/schema mismatch")
    if source.get("source", {}).get("contentStatus") != "source-complete":
        raise ValueError("English source not complete")
    for lang in ("en", "te"):
        if not isinstance(sample["title"].get(lang), str) or not sample["title"][lang].strip():
            raise ValueError("Preview titles required")
    if not TELUGU.search(sample["title"]["te"]):
        raise ValueError("Telugu title required")

    ordered = [b for p in source["parts"] for s in p["subsections"] for b in s["blocks"]]
    positions = {b["id"]: i for i, b in enumerate(ordered)}
    if len(positions) != len(ordered):
        raise ValueError("Duplicate source block IDs")
    selection = []
    last = -1
    for start, end in sample["sections"]:
        low, high = positions[start], positions[end]
        if low <= last or high < low:
            raise ValueError("Preview ranges must be ordered, non-overlapping and contiguous within each range")
        selection.extend(b for b in ordered[low:high + 1] if visible(b))
        last = high
    ids = {b["id"] for b in selection}
    if not ids or ids != set(sample["blocks"]):
        raise ValueError("Every visible block in selected ranges must be translated exactly once")
    excluded = sample.get("excludedSourceBlocks", {})
    if not isinstance(excluded, dict) or any(
        i not in positions or not visible(ordered[positions[i]]) or i in ids
        or not isinstance(reason, str) or not reason.strip()
        for i, reason in excluded.items()
    ):
        raise ValueError("Invalid documented source exclusion")
    reviewed_hidden = sample.get("reviewedHiddenSourceBlocks", {})
    if not isinstance(reviewed_hidden, dict) or any(
        i not in positions or visible(ordered[positions[i]]) or not isinstance(reason, str) or not reason.strip()
        for i, reason in reviewed_hidden.items()
    ):
        raise ValueError("Invalid reviewed hidden source block inventory")
    if sample.get("coverageStatus") == "all-study-blocks-translated-for-review":
        all_visible = {b["id"] for b in ordered if visible(b)}
        if all_visible - ids != set(excluded):
            raise ValueError("A complete-coverage review must document every untranslated visible source block")
    elif sample.get("coverageStatus"):
        raise ValueError("Unknown preview coverage status")

    parts = sample.get("studyParts", [])
    if parts:
        expected = [
            next((b["id"] for sub in p["subsections"] for b in sub["blocks"] if b["id"] in ids), None)
            for p in source["parts"]
        ]
        expected = [i for i in expected if i is not None]
        if [p["start"] for p in parts] != expected:
            raise ValueError("Study sections must match the actual selected source-part boundaries")
        slugs = [p["id"] for p in parts]
        if len(set(slugs)) != len(slugs) or any(not re.fullmatch(r"[a-z0-9-]+", slug) for slug in slugs):
            raise ValueError("Study section IDs must be unique URL-safe slugs")
        if any(not p.get("en") or not TELUGU.search(p.get("te", "")) for p in parts):
            raise ValueError("Study section titles must exist in both languages")
    for b in ordered:
        group = b.get("questionGroup")
        if isinstance(group, dict):
            refs = set(group.get("sourceBlockRefs", [b["id"]]))
            visible_refs = {ref for ref in refs if ref in positions and visible(ordered[positions[ref]])}
            if ids & visible_refs and (not visible_refs <= ids or b["id"] not in ids):
                raise ValueError("Selected question must include all visible options, answers and explanations")
    if source.get("presentation", {}).get("mathML") or any(
        i in source.get("presentation", {}).get("illustrations", {}) for i in ids
    ):
        raise ValueError("Math and diagram localization requires its own reviewed adapter")

    translated = copy.deepcopy(selection)
    for block in translated:
        block_id, kind = block["id"], block["type"]
        value = sample["blocks"][block_id]
        if kind not in SUPPORTED:
            raise ValueError(f"{block_id}: unsupported block type")
        if kind == "table":
            original = block["rows"]
            if not isinstance(value, list) or len(original) != len(value):
                raise ValueError(f"{block_id}: table row count changed")
            for i, (old_row, new_row) in enumerate(zip(original, value)):
                if not isinstance(new_row, list) or len(old_row) != len(new_row):
                    raise ValueError(f"{block_id}: table column count changed at row {i + 1}")
                for j, (old_cell, new_cell) in enumerate(zip(old_row, new_row)):
                    # The original English and Urdu/Persian entries in a
                    # multilingual terminology table are study material, not
                    # untranslated prose. Retain those cells and Telugu terms
                    # verbatim, while requiring Telugu explanations.
                    if original[0] == ["English", "Telugu", "Urdu/Persian", "Explanation"] and i > 0 and j < 3:
                        if new_cell != old_cell:
                            raise ValueError(f"{block_id}: multilingual glossary term changed")
                    else:
                        check_text(old_cell, new_cell, block_id)
            block["rows"] = value
        else:
            check_text(block["text"], value, block_id)
            block["text"] = value
        # Source emphasis is stored as English character offsets, which
        # cannot safely be reused in Telugu. Structural roles remain intact.
        block.pop("emphasis", None)
    return {"en": selection, "te": translated}, len([b for b in ordered if visible(b)])


STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#faf6f0;color:#382a21;font:1.05rem/1.85 system-ui,"Noto Sans Telugu","Nirmala UI",Gautami,sans-serif}
main{width:min(100% - 2rem,850px);margin:1.5rem auto 4rem}
header{padding:1rem max(1rem,calc((100% - 850px)/2));background:#fffdf9;border-bottom:1px solid #decfc0}
header strong{font-size:1.2rem} h1{font-size:clamp(1.45rem,4vw,2rem);line-height:1.45}
h2{font-size:1.2rem} .toolbar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.5rem;position:sticky;top:0;z-index:20;padding:.5rem 0;background:#faf6f0;border-bottom:1px solid #e7d9ca}
.languages{display:flex;gap:.25rem;padding:.25rem;background:#f0e5d9;border:1px solid #d9bea4;border-radius:12px;max-width:100%}
.languages a{min-height:44px;padding:.42rem .85rem;display:inline-flex;align-items:center;justify-content:center;color:#503720;text-decoration:none;border-radius:9px;font-weight:650;white-space:nowrap} .languages a:not([aria-current="page"]):hover{background:#e6d4c1;text-decoration:underline}
.languages a[aria-current="page"]{background:#704a2e;color:#fff;font-weight:650}
a:focus-visible{outline:3px solid #805a20;outline-offset:3px}
.notice{background:#fff4d5;border:1px solid #d5bc7a;border-radius:10px;padding:1rem;margin:1rem 0}
.panel{background:#fffdf9;border:1px solid #e7d9ca;border-radius:12px;padding:clamp(1rem,4vw,2rem)}
.question{border:1px solid #e7d9ca;border-radius:10px;padding:1rem;margin:1rem 0}
.table-scroll{overflow:auto;margin:1rem 0} table{width:100%;border-collapse:collapse}
th,td{border:1px solid #e7d9ca;padding:.65rem;text-align:start;vertical-align:top}th{background:#eee2d4}
:lang(te){word-break:normal;line-height:1.85}
.section-nav{display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0 1.5rem}
.section-nav a{display:inline-flex;align-items:center;min-height:44px;padding:.42rem .7rem;border:1px solid #ddcbb9;background:#fffdf9;border-radius:8px;text-decoration:none;color:#503720}
.study-part{margin:0 0 1.25rem;scroll-margin-top:8rem;min-width:0}
.study-part>h2{border-bottom:1px solid #e7d9ca;padding-bottom:.5rem;margin:0 0 1rem}
.source-paragraph{white-space:pre-line}
.table-scroll{max-width:100%}
@media(max-width:520px){.toolbar{gap:.25rem}.toolbar>span{font-size:.93rem}.study-part{scroll-margin-top:10rem}.languages a{padding-inline:.7rem}}

"""


def render_preview(sample, blocks, visible_total, language):
    te = language == "te"
    name = PROGRAMMES[sample["programme"]][int(te)]
    title = sample["title"][language]
    day = sample["day"]
    count = len(blocks)
    label = "భాష" if te else "Language"
    notice = (
        f"ఇది పరిమిత అనువాద నమూనా మాత్రమే. పూర్తి రోజు పాఠం కాదు. మూల పాఠంలోని {visible_total} అంశాల్లో {count} అంశాలు ఇక్కడ ఉన్నాయి."
        if te else
        f"This is a limited translation preview, not the complete day. {count} of {visible_total} visible source blocks are included."
    )
    excluded = len(sample.get("excludedSourceBlocks", {}))
    if sample.get("coverageStatus") == "all-study-blocks-translated-for-review":
        notice = (
            f"ఇది విద్యా విషయాల అనువాద సమీక్ష నమూనా. ప్రచురణకు ఇంకా ఆమోదించబడలేదు. మూల పాఠంలోని {visible_total} అంశాల్లో {count} అంశాలు ఇక్కడ ఉన్నాయి."
            if te else
            f"Academic translation review preview — not approved for publication. {count} of {visible_total} visible source blocks are included."
        )
    if excluded:
        notice += (
            f" మూలపాఠంలోని {excluded} ఆధార / ప్రక్రియా పాఠ్య భాగాలు సమీక్ష కోసం మినహాయించబడ్డాయి."
            if te else
            f" {excluded} reference/process-text source blocks are documented for review and excluded from this preview."
        )
    links = "".join(
        f'<a href="{lang}.html" data-language-page="{lang}.html" lang="{lang}" hreflang="{lang}"'
        + (' aria-current="page"' if lang == language else '')
        + f'>{text}</a>' for lang, text in (("en", "English"), ("te", "తెలుగు"))
    )
    parts = sample.get("studyParts", [])
    if parts:
        positions = {b["id"]: i for i, b in enumerate(blocks)}
        toc = '<nav class="section-nav" aria-label="' + ("పాఠ్య విభాగాలు" if te else "Study sections") + '">' + "".join(
            f'<a href="#{esc(p["id"])}">{esc(p[language])}</a>' for p in parts) + "</nav>"
        chunks = []
        for i, part in enumerate(parts):
            start = positions[part["start"]]
            end = positions[parts[i+1]["start"]] if i+1 < len(parts) else len(blocks)
            content = render_source_blocks(blocks[start:end], {"reading": True})
            chunks.append(f'<section class="panel study-part reading-normalized" id="{esc(part["id"])}"><h2>{esc(part[language])}</h2>{content}</section>')
        body = toc + "".join(chunks)
    else:
        body = f'<article class="panel reading-normalized">{render_source_blocks(blocks, {"reading": True})}</article>' 
    # Inline the shared production navigation stylesheet to keep the offline
    # review self-contained; no live site files or scripts are modified.
    shared_navigation_css = (HERE.parent / "assets" / "study-navigation.css").read_text(encoding="utf-8")
    navigation_js = (HERE / "preview-navigation.js").read_text(encoding="utf-8")
    top_label = "పైకి" if te else "Top"
    top_aria = "పాఠం ప్రారంభానికి వెళ్లండి" if te else "Go to top"
    return f'''<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{esc(name)} · {esc(title)} · GyanGem</title>
<style>{STYLE}{reading_css()}{shared_navigation_css}</style>
</head><body><header><strong>GyanGem</strong></header><main>
<div class="toolbar"><span>{esc(name)} · {"రోజు" if te else "Day"} {day:02d}</span>
<nav class="languages" aria-label="{label}">{links}</nav></div>
<h1>{esc(title)}</h1><p class="notice">{esc(notice)}</p>
{body}</main>
<button type="button" id="gg-back-to-top" class="gg-back-to-top" aria-label="{esc(top_aria)}" hidden><span aria-hidden="true">↑</span> {esc(top_label)}</button>
<script>{navigation_js}</script></body></html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Offline preview directory outside the repository")
    args = parser.parse_args()
    out = args.out.resolve()
    if out == EDUCATION.parent or EDUCATION.parent in out.parents:
        parser.error("Use an output directory outside the live-site repository")
    for path in sorted((HERE / "samples").glob("*.json")):
        sample = json.loads(path.read_text(encoding="utf-8"))
        block_sets, total = load_preview(sample)
        folder = out / path.stem
        folder.mkdir(parents=True, exist_ok=True)
        for lang, blocks in block_sets.items():
            (folder / f"{lang}.html").write_text(render_preview(sample, blocks, total, lang), encoding="utf-8")
        print(f"{path.stem}: {len(block_sets['te'])}/{total} visible blocks; offline preview only")


if __name__ == "__main__":
    main()
