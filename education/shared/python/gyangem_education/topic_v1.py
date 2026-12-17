"""Shared topic-based lesson adapter and static HTML renderer."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from gyangem_education.html_rendering import esc, render_document_metadata


class TopicLessonError(ValueError):
    pass


def _refs(source):
    if not isinstance(source, dict):
        return ""
    values = []
    for key, label in (("reference", "Source"), ("documentId", "Document"), ("part", "Part"),
                       ("subsection", "Subsection"), ("paragraphId", "Paragraph"),
                       ("tableIndex", "Table"), ("elementIndex", "Element")):
        if source.get(key) is not None:
            values.append(f'<span><b>{label}:</b> {esc(str(source[key]))}</span>')
    values.insert(0, f'<span class="source-badge">Source type: {esc(source["sourceType"])}</span>')
    return f'<p class="source-reference">{" · ".join(values)}</p>' if values else ""


def render_content_block(block):
    """Render one schema-validated block. All source text is escaped, never interpreted as markup."""
    kind = block["type"]
    anchor = f' id="block-{esc(block["id"])}"'
    if kind == "heading":
        level = int(block["level"])
        result = f'<h{level}{anchor}>{esc(block["text"])}</h{level}>'
    elif kind == "paragraph":
        result = f'<p class="content-paragraph" data-role="{esc(block.get("role", ""))}"{anchor}>{esc(block["text"])}</p>'
    elif kind == "definition":
        result = f'<dl class="definition"{anchor}><dt>{esc(block["term"])}</dt><dd>{esc(block["text"])}</dd></dl>'
    elif kind == "example":
        title = esc(block.get("title") or "Example")
        result = f'<aside class="example"{anchor}><strong>{title}</strong><p>{esc(block["text"])}</p></aside>'
    elif kind == "list":
        tag = "ol" if block["listStyle"] == "ordered" else "ul"
        items = "".join(f'<li>{esc(value)}</li>' for value in block["items"])
        result = f'<{tag}{anchor} class="content-list">{items}</{tag}>'
    elif kind == "table":
        caption = f'<caption>{esc(block["caption"])}</caption>' if block.get("caption") else ""
        headers = "".join(f'<th scope="col">{esc(value)}</th>' for value in block["headers"])
        rows = "".join("<tr>" + "".join(f'<td>{esc(value)}</td>' for value in row) + "</tr>" for row in block["rows"])
        result = f'<div class="table-scroll" tabindex="0" role="region" aria-label="Scrollable table"><table{anchor}>{caption}<thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table></div>'
    elif kind == "questionGroup":
        qtype = block["questionType"]
        label = "Official Previous Year Question" if block["classification"] == "pyq" else "Practice question"
        if qtype == "mcq":
            label += " · " + ("Multiple answers" if block["answerMode"] == "multiple" else "Single answer")
        parts = [f'<article class="question" id="block-{esc(block["id"])}" data-question-type="{esc(qtype)}">',
                 f'<p class="question-kind">{label} · {esc(qtype.replace("-", " ").title())}</p>',
                 f'<p class="question-prompt">{esc(block["prompt"])}</p>']
        options = block.get("options", [])
        if options:
            tag = "ol" if qtype == "mcq" else "ul"
            parts.append(f'<{tag} class="question-options">')
            for option in options:
                parts.append(f'<li id="option-{esc(block["id"])}:{esc(option["id"])}"><span class="option-id">{esc(option["id"])}</span> {esc(option["text"])}</li>')
            parts.append(f'</{tag}>')
        answer = block.get("answer")
        if answer is not None:
            if qtype == "mcq":
                selected = answer if isinstance(answer, list) else [answer]
                lookup = {option["id"]: option["text"] for option in options}
                values = "; ".join(f'{esc(ident)}: {esc(lookup[ident])}' for ident in selected)
                parts.append(f'<p class="answer"><strong>Answer:</strong> {values}</p>')
            elif isinstance(answer, list):
                parts.append('<div class="answer"><strong>Answer:</strong><ul>')
                parts.extend(f'<li>{esc(item)}</li>' for item in answer)
                parts.append("</ul></div>")
            else:
                parts.append(f'<p class="answer"><strong>Answer:</strong> {esc(answer)}</p>')
        if block.get("explanation"):
            parts.append(f'<p class="explanation"><strong>Explanation:</strong> {esc(block["explanation"])}</p>')
        if block.get("sourceExam"):
            exam = block["sourceExam"]
            year = f' ({esc(str(exam["year"]))})' if exam.get("year") is not None else ""
            parts.append(f'<p class="exam-reference">Examination: {esc(exam["name"])}{year}</p>')
        parts.append(_refs(block.get("source")))
        parts.append("</article>")
        return "".join(parts)
    elif kind == "revisionNote":
        result = f'<aside class="revision-note"{anchor}><strong>Revision point</strong><p>{esc(block["text"])}</p></aside>'
    elif kind == "callout":
        title = esc(block.get("title") or block["tone"].replace("-", " ").title())
        result = f'<aside class="callout tone-{esc(block["tone"])}"{anchor}><strong>{title}</strong><p>{esc(block["text"])}</p></aside>'
    elif kind == "quote":
        attribution = f'<footer>{esc(block["attribution"])}</footer>' if block.get("attribution") else ""
        result = f'<blockquote{anchor}><p>{esc(block["text"])}</p>{attribution}</blockquote>'
    else:
        raise TopicLessonError(f'Unsupported content block type {kind!r} (ID {block.get("id", "<unknown>")}).')
    return result + _refs(block.get("source"))


def validate_publication(config, lesson, track_id=None):
    if config.get("contentModel") != "topic-based":
        raise TopicLessonError("Programme configuration must use contentModel 'topic-based'.")
    if lesson.get("programmeId") != config.get("id"):
        raise TopicLessonError("Lesson programmeId does not match the selected programme.")
    track = None
    tracks = config.get("navigation", {}).get("tracks", []) if config.get("navigation", {}).get("mode") == "tracks" else []
    if len({item["id"] for item in tracks}) != len(tracks):
        raise TopicLessonError("Duplicate track IDs in programme configuration.")
    if tracks:
        if not track_id:
            raise TopicLessonError("This programme requires --track with a configured track ID.")
        track = next((value for value in tracks if value.get("id") == track_id), None)
        if track is None:
            raise TopicLessonError(f"Track {track_id!r} is not configured under this programme.")
        if lesson.get("trackId") != track_id:
            raise TopicLessonError("Lesson trackId does not match the selected track.")
    elif track_id is not None or "trackId" in lesson:
        raise TopicLessonError("A --track was supplied for a programme without tracks.")
    if config.get("publicationStatus") != "active":
        raise TopicLessonError("Programme is not active for publication.")
    if track and track.get("publicationStatus") != "active":
        raise TopicLessonError(f"Track {track_id!r} is not active for publication.")
    if lesson.get("publicationStatus") != "published":
        raise TopicLessonError("Lesson must have publicationStatus 'published' before rendering.")
    blocks = lesson.get("blocks")
    ids = [block.get("id") for block in blocks]
    if len(ids) != len(set(ids)):
        raise TopicLessonError("Duplicate content block IDs are not allowed.")
    orders = [block["order"] for block in blocks]
    if orders != sorted(set(orders)):
        raise TopicLessonError("Block order must increase strictly in source order.")

    def has_content(block):
        if block["type"] == "heading":
            return False
        if block["type"] == "table":
            return any(cell.strip() for row in block["rows"] for cell in row)
        if block["type"] == "list":
            return any(item.strip() for item in block["items"])
        return bool(block["prompt" if block["type"] == "questionGroup" else "text"].strip())

    if not any(has_content(block) for block in blocks):
        raise TopicLessonError("A lesson needs substantive content beyond headings or empty tables.")
    for block in blocks:
        if block["type"] == "table" and any(len(row) != len(block["headers"]) for row in block["rows"]):
            raise TopicLessonError(f'Table {block["id"]} has inconsistent row widths.')
        options = block.get("options", [])
        if block.get("questionType") != "mcq" and len({option["id"] for option in options}) != len(options):
            raise TopicLessonError(f'Duplicate option IDs in {block["id"]}.')
    return track


def _canonical(base_url, lesson_id, root_url):
    parsed = urlsplit(base_url)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {"www.gyangem.com", "gyangem.com"}:
        raise TopicLessonError("Programme baseUrl must use the approved GyanGem HTTPS domain.")
    if parsed.query or parsed.fragment or not re.fullmatch(r"/education/(?:[a-z0-9-]+/)*[a-z0-9-]+/?", parsed.path):
        raise TopicLessonError("Programme baseUrl must use an /education/ route.")
    return f'{root_url.rstrip("/")}{parsed.path.rstrip("/")}/{lesson_id}/'


def render_topic_lesson(config, lesson, *, track_id=None, root_url="https://www.gyangem.com"):
    validate_with_shared_contract(config, lesson)
    track = validate_publication(config, lesson, track_id)
    if root_url.rstrip("/") != "https://www.gyangem.com":
        raise TopicLessonError("Canonical root URL must be https://www.gyangem.com.")
    language = lesson["language"]
    base = track["baseUrl"] if track else config["baseUrl"]
    canonical = _canonical(base, lesson["id"], root_url)
    programme = config["displayName"]
    track_name = track.get("displayName") if track else None
    title = lesson["title"]
    meta_title = f'{title} | {track_name + " | " if track_name else ""}{programme} | GyanGem'
    description = lesson.get("description") or f'{title} study notes for {track_name + " - " if track_name else ""}{programme}.'
    hierarchy = [lesson["unit"]["title"], lesson["chapter"]["title"]]
    if lesson.get("topic"):
        hierarchy.append(lesson["topic"]["title"])
    hierarchy_html = ' <span aria-hidden="true">›</span> '.join(esc(item) for item in hierarchy)
    crumbs = []
    for parent in (config, track):
        if parent:
            url = parent["baseUrl"]
            _canonical(url, lesson["id"], root_url)
            name = esc(parent["displayName"])
            index = Path(__file__).resolve().parents[4] / urlsplit(url).path.lstrip("/") / "index.html"
            crumbs.append(f'<a href="{esc(url)}">{name}</a>' if index.is_file() else name)
    crumbs.append(f'<span aria-current="page">{esc(title)}</span>')
    breadcrumb = ' <span aria-hidden="true">›</span> '.join(crumbs)
    blocks_html = "".join(render_content_block(block) for block in lesson["blocks"])
    metadata = render_document_metadata(meta_title, description, canonical)
    return f'''<!doctype html>
<html lang="{esc(language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{metadata}
<style>
:root{{--ink:#382a21;--muted:#61544a;--line:#e7d9ca;--paper:#faf6f0;--green:#eef4e9;--green-line:#dce7d4;--education-body-size:18px;--education-body-line:1.72;--education-table-size:16px;--education-table-line:1.55;--education-compact-body-size:16px;--education-compact-body-line:1.75;--education-compact-table-size:15px;--education-compact-table-line:1.55}}

*{{box-sizing:border-box}}
body{{overflow-wrap:anywhere;margin:0;background:radial-gradient(ellipse at 0 0,#f2e3d2 0,transparent 38%),var(--paper);color:var(--ink);font:16px/1.72 Inter,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
a{{color:#72492f}}
a:focus-visible{{outline:3px solid #c38c5c;outline-offset:3px}}
.wrap{{width:min(100% - 32px,920px);margin:0 auto}}
header{{background:#fffdf9;border-bottom:1px solid var(--line)}}
.nav{{min-height:62px;display:flex;align-items:center;justify-content:space-between;gap:14px}}
.brand{{font-weight:850;color:#493326;text-decoration:none;font-size:20px}}
.brand span{{color:#90562a}}
.breadcrumbs{{margin:22px 0 8px;color:var(--muted);font-size:14px}}
.breadcrumbs a{{text-decoration:none}}
main{{padding:0 0 54px}}
h1{{margin:8px 0;color:#493326;font-size:clamp(28px,5vw,42px);line-height:1.18}}
.hierarchy{{color:var(--muted);margin:0 0 20px}}
article.lesson-content{{background:linear-gradient(140deg,#f0f5eb,#e9f1e3);border:1px solid var(--green-line);border-radius:16px;padding:clamp(18px,4vw,32px);font-size:var(--education-body-size);line-height:var(--education-body-line);overflow-wrap:anywhere}}
.lesson-content h2,.lesson-content h3,.lesson-content h4,.lesson-content h5,.lesson-content h6{{color:#493326;line-height:1.32;margin:1.25em 0 .5em}}
.lesson-content h2{{font-size:1.35em}}
.lesson-content h3{{font-size:1.2em}}
.lesson-content p{{margin:.25em 0 1em}}
.definition,.example,.revision-note,.callout,.question{{margin:1em 0;padding:1em 1.1em;border:1px solid #d5e0cd;border-radius:12px;background:#ffffffa8}}
.definition dt{{font-weight:750;color:#34402f}}
.definition dd{{margin:.3em 0 0}}
.example>p,.revision-note>p,.callout>p{{margin:.3em 0 0}}
.content-list{{padding-left:1.5em}}
.content-list li+li{{margin-top:.25em}}
.table-scroll{{width:100%;overflow-x:auto;margin:1em 0;border:1px solid #d5e0cd;border-radius:9px;background:#ffffffb5}}
table{{width:100%;border-collapse:collapse;font-size:var(--education-table-size);line-height:var(--education-table-line)}}
caption{{padding:9px;text-align:left;font-weight:700}}
th,td{{padding:9px 11px;border:1px solid #dbe5d4;text-align:left;vertical-align:top;overflow-wrap:anywhere}}
th{{background:#e4eddd}}
.question-kind,.source-reference,.exam-reference{{font-size:.82em;color:var(--muted)}}
.question-kind{{font-weight:750;text-transform:uppercase;letter-spacing:.03em}}
.question-options{{list-style:none;padding-left:1em}}
.option-id{{font-weight:750}}
.source-reference span+span{{margin-left:.3em}}
.source-badge{{display:inline-block;padding:.1em .5em;border-radius:999px;background:#e4eddd;color:#34402f}}
blockquote{{margin:1em 0;padding:.4em 1.1em;border-left:4px solid #a67a56;color:#514237}}
blockquote footer{{font-size:.85em;color:var(--muted)}}
footer.page-footer{{padding:18px 0;border-top:1px solid var(--line);color:var(--muted);font-size:14px}}
@media(max-width:600px){{.wrap{{width:calc(100% - 24px)}}
.nav{{min-height:56px}}
article.lesson-content{{padding:16px;font-size:var(--education-compact-body-size);line-height:var(--education-compact-body-line)}}
table{{font-size:var(--education-compact-table-size);line-height:var(--education-compact-table-line)}}
}}

.lesson-content :is(p,li,td,th,dd){{white-space:pre-wrap}}
</style>
</head>
<body>
<header><div class="wrap nav"><a class="brand" href="{esc(root_url.rstrip("/"))}/">GyanGem<span>.com</span></a></div></header>
<div class="wrap"><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="{esc(root_url.rstrip("/"))}/">Home</a> <span aria-hidden="true">›</span> {breadcrumb}</nav>
<main data-lesson-id="{esc(lesson['id'])}"><h1>{esc(title)}</h1><p class="hierarchy">{hierarchy_html}</p><p class="hierarchy">{esc(track_name + " · " if track_name else "")}{esc(programme)}</p>
<article class="lesson-content" aria-label="Lesson content">{_refs(lesson.get("source"))}{blocks_html}</article></main>
</div>
<footer class="page-footer"><div class="wrap"><a href="{esc(root_url.rstrip("/"))}/">GyanGem home</a></div></footer>
</body></html>'''


def validate_with_shared_contract(config, lesson):
    helper = Path(__file__).resolve().parents[2] / "tests" / "validate-topic-input.mjs"
    result = subprocess.run(["node", str(helper)], input=json.dumps([config, lesson], allow_nan=False),
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise TopicLessonError((result.stderr or result.stdout).strip() or "Topic input validation failed.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate and render one published topic-based lesson.")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--lesson", type=Path, required=True)
    parser.add_argument("--track")
    parser.add_argument("--root-url", default="https://www.gyangem.com")
    parser.add_argument("--out", type=Path, required=True, help="Destination HTML file.")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        lesson = json.loads(args.lesson.read_text(encoding="utf-8"))
        output = render_topic_lesson(config, lesson, track_id=args.track, root_url=args.root_url)
        destination = args.out
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(output, encoding="utf-8", newline="\n")
        print(f"Generated {destination}")
        return 0
    except (OSError, ValueError) as error:
        print(f"Topic lesson not generated: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
