"""Shared v2.0 static day-page renderer."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from gyangem_education.html_rendering import content_protection_head, esc, reading_css, render_document_metadata, render_source_blocks
from gyangem_education.study_navigation import navigation_head, back_to_top_button
from gyangem_education.seo import day_metadata, day_schema, adjacent_day_navigation, DAY_NAV_CSS
from gyangem_education.site_brand import STYLESHEET as BRAND_STYLESHEET, compact_brand_markup


_AD_SLOT = '<div class="gg-ad-slot" data-gg-ad-slot="{name}" role="complementary" aria-label="Advertisement" hidden></div>'
_DAY_ONE_END_SLOT = _AD_SLOT.format(name="study-end")
_DAY_ONE_MID_SLOT = _AD_SLOT.format(name="study-mid-content")


def validate_day_publication(data):
    """Enforce the existing source-complete publication gate."""
    if data.get("source", {}).get("contentStatus") != "source-complete":
        raise ValueError("Refusing to generate a day page until its source content is marked source-complete.")
    if not data.get("parts") or not any(sub.get("blocks") for part in data["parts"] for sub in part.get("subsections", [])):
        raise ValueError("Refusing to generate a page for an empty or placeholder day.")


def validate_configured_day(data, config):
    """Shared publication checks for full pages and dashboard entries."""
    nav = config.get("navigation", {})
    if config.get("publicationStatus") != "active":
        raise ValueError("Programme must be active.")
    if (config.get("contentModel") != "day-based" or nav.get("mode") != "days"
            or config.get("contentSchemaVersion") != "2.0" or data.get("schemaVersion") != "2.0"
            or nav.get("dayRoutePattern") != "day-{day:02d}/"):
        raise ValueError("Expected day-based v2.0 content and navigation.")
    programme = config["id"]
    if data.get("programmeId", programme) != programme:
        raise ValueError("Day belongs to another programme.")
    day, count = data.get("day"), nav.get("dayCount")
    if type(day) is not int or type(count) is not int or not 1 <= day <= count:
        raise ValueError("Day outside configured programme duration.")
    if day not in nav.get("publishedDays", []):
        raise ValueError("Day is not listed for publication.")
    validate_day_publication(data)
    base = config["baseUrl"].rstrip("/") + "/"
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/education/[a-z0-9-]+/", base):
        raise ValueError("Expected an HTTPS programme URL under /education/.")
    return base


def render_day(data, config, root_url=None):
    base = validate_configured_day(data, config)
    nav = config["navigation"]
    programme = config["id"]
    day, count = data["day"], nav["dayCount"]
    if root_url:
        root_url = root_url.rstrip("/")
        base = root_url + urlsplit(base).path
    else:
        root_url = "https://" + urlsplit(base).netloc
    canonical = base + nav["dayRoutePattern"].format(day=day)
    title = data["title"]
    presentation = data.get("presentation", {})
    # Preserve the published abbreviations and two hidden placements on DyEO Day 1.
    # The shared ads.js adds a hidden end-of-lesson placement to every approved
    # day page at runtime, including future subjects, without changing note HTML.
    legacy = programme == "dyeo" and config["displayName"] == "Deputy Educational Officer (DyEO) Preparation"
    name = "DyEO" if legacy else config["displayName"]
    full_name = "Deputy Educational Officer" if legacy else name
    destination = "Dashboard" if legacy else "programme"
    meta_title, description = day_metadata(data, config)
    seo_schema = day_schema(data, config, base, canonical, description, name + " Preparation")
    normalized = presentation.get("reading")
    part_class = "source-part reading-normalized" if normalized else "source-part"
    blocks_by_sub = {sub["id"]: sub.get("blocks", []) for part in data.get("parts", []) for sub in part.get("subsections", [])}
    toc = "".join(f'<li><a href="#part-{esc(part["number"])}">{esc(part["title"])}</a></li>' for part in data.get("parts", []))
    content = []
    post_block_html = (
        {"d1-p1-main-b0032": _DAY_ONE_END_SLOT}
        if legacy and day == 1
        else {}
    )
    for part in data.get("parts", []):
        content.append(f'<section class="{part_class}" id="part-{esc(part["number"])}"><h2>{esc(part["title"])}</h2>')
        for subsection in part.get("subsections", []):
            if subsection.get("number"):
                section_title = subsection.get("title") or f'Part {subsection["number"]}'
                content.append(f'<section class="source-subsection"><h3>{esc(section_title)}</h3>')
            else:
                content.append('<section class="source-subsection">')
            content.append(render_source_blocks(
                blocks_by_sub.get(subsection["id"], []),
                presentation,
                post_block_html=post_block_html,
            ))
            content.append("</section>")
        content.append("</section>")
        if legacy and day == 1 and str(part.get("number")) == "2":
            content.append(_DAY_ONE_MID_SLOT)
    rendered_content = "".join(content)
    return f'''<!doctype html>
<html lang="{esc(config['language'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{render_document_metadata(meta_title, description, canonical)}
{seo_schema}
<style>
:root{{--ink:#382a21;--muted:#76685e;--coffee:#8b5e3c;--line:#e7d9ca;--paper:#faf6f0;--green:#eef4e9;--green-line:#dce7d4;--education-body-size:18px;--education-body-line:1.72;--education-table-size:16px;--education-table-line:1.55;--education-compact-body-size:16px;--education-compact-body-line:1.75;--education-compact-table-size:15px;--education-compact-table-line:1.55}}
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 0 0,#f2e3d2 0,transparent 38%),var(--paper);color:var(--ink);font:16px/1.72 Inter,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
a{{color:#72492f}}a:focus-visible{{outline:3px solid #c38c5c;outline-offset:3px}}.wrap{{width:min(100% - 32px,1020px);margin:0 auto}}
header{{background:#fffdf9;border-bottom:1px solid var(--line)}}.nav{{min-height:66px;display:flex;align-items:center;justify-content:space-between;gap:12px}}.brand{{font-weight:850;color:#493326;text-decoration:none;font-size:20px}}.brand span{{color:#b57a48}}.nav-links{{display:flex;gap:17px;flex-wrap:wrap;font-size:13px}}
main{{padding:26px 0 52px}}.breadcrumbs{{margin:0 0 17px;color:var(--muted);font-size:13px}}.breadcrumbs a{{text-decoration:none}}.dashboard-back-link{{display:inline-flex;align-items:center;gap:8px;margin:0 0 18px;padding:10px 15px;border:1px solid #d9bea4;border-radius:999px;background:linear-gradient(135deg,#f3e5d5,#ead4be);color:#543824;text-decoration:none;font-weight:750;box-shadow:0 5px 14px #49332612}}.dashboard-back-link:hover{{background:#ead4be}}.key-term{{font-weight:750;color:#493326}}.concept-highlight{{padding:0 .16em;border-radius:.2em;background:#f4e4c6;color:#493326;-webkit-box-decoration-break:clone;box-decoration-break:clone}}h1{{max-width:850px;margin:0 0 8px;color:#493326;font-size:clamp(28px,5vw,42px);line-height:1.15;letter-spacing:-.8px}}.intro{{margin:0 0 22px;color:var(--muted)}}.toc{{padding:17px 20px;margin:20px 0 30px;background:#fffdf9;border:1px solid var(--line);border-radius:14px}}.toc h2{{margin:0 0 8px;font-size:18px}}.toc ol{{margin:0;padding-left:20px}}.source-part{{margin:28px 0;padding:22px;background:linear-gradient(140deg,#f0f5eb,#e9f1e3);border:1px solid var(--green-line);border-radius:17px;font-size:var(--education-body-size);line-height:var(--education-body-line)}}.source-part h2{{margin:0 0 18px;color:#493326;font-size:clamp(21px,3.2vw,27px);line-height:1.3}}.source-subsection h3{{margin:21px 0 10px;color:#493326;font-size:19px;line-height:1.35}}.source-subsection h4{{margin:20px 0 8px;color:#34402f;font-size:16px;line-height:1.4}}.source-paragraph{{margin:0 0 12px;white-space:pre-wrap}}.source-list{{padding-left:24px;margin:9px 0 15px}}.source-list li{{padding:2px 0}}.table-scroll{{max-width:100%;overflow:auto;margin:13px 0 19px;border:1px solid #d5e0cd;border-radius:10px;background:#ffffffaa}}table{{width:100%;border-collapse:collapse;font-size:var(--education-table-size);line-height:var(--education-table-line)}}th,td{{padding:9px 11px;border-right:1px solid #dbe5d4;border-bottom:1px solid #dbe5d4;text-align:left;vertical-align:top;white-space:pre-wrap}}th{{background:#e4eddd;color:#34402f}}.question{{margin:13px 0;padding:15px 17px;border:1px solid #d7e2cf;border-radius:12px;background:#ffffff80}}.question p:last-child{{margin-bottom:0}}footer{{padding:20px 0;border-top:1px solid var(--line);color:var(--muted);font-size:13px}}@media(max-width:580px){{.wrap{{width:calc(100% - 24px)}}.source-part{{padding:16px}}.nav{{align-items:flex-start;padding:12px 0;flex-direction:column}}}}
{reading_css(presentation.get("richStudyContent", False)) if normalized else ""}{DAY_NAV_CSS}</style>

<link rel="stylesheet" href="/ads/ads.css">
<script src="/ads/ads-config.js" defer></script>
<script src="/ads/ads.js" defer></script>
{content_protection_head(config)}{navigation_head(config)}{BRAND_STYLESHEET}</head>
<body data-gg-ads-eligible="true">
<header><div class="wrap nav"><a class="brand" href="{esc(root_url)}/" aria-label="GyanGem.com home">{compact_brand_markup()}</a><nav class="nav-links" aria-label="Main navigation"><a href="{esc(root_url)}/">Home</a><a href="../">{esc(name)} programme</a><a href="{esc(root_url)}/utility-tools.html">Utility Tools</a></nav></div></header>
<main class="wrap"><a class="dashboard-back-link" href="{esc(base)}">← Back to {count}-Day {esc(name)} {destination}</a><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="{esc(root_url)}/">Home</a> › <a href="../">{esc(name)} Preparation</a> › Day {day:02d}</nav>
<article><h1>Day {day:02d}: {esc(title)}</h1><p class="intro">Day {day:02d} of the {count}-day {esc(full_name)} preparation programme.</p><div class="gg-ad-slot" data-gg-ad-slot="study-intro" role="complementary" aria-label="Advertisement" hidden></div>
<nav class="toc" aria-label="Day contents"><h2>Day {day:02d} contents</h2><ol>{toc}</ol></nav>
{rendered_content}</article>{adjacent_day_navigation(config, day)}</main>
<footer><div class="wrap"><a href="../">Return to the {esc(name)} programme</a> · <a href="{esc(root_url)}/">GyanGem home</a><br><strong>Legal:</strong> <a href="/privacy-policy.html">Privacy Policy</a> · <a href="/terms-and-conditions.html">Terms &amp; Conditions</a> · <a href="/disclaimer.html">Disclaimer</a> · <strong>Connect:</strong> <a href="/#contact">Follow GyanGem</a></div></footer>
{back_to_top_button(config)}</body></html>'''




def main(default_config=None):
    parser = argparse.ArgumentParser(description="Render a configured v2.0 study day.")
    parser.add_argument("--config", type=Path, default=default_config, required=default_config is None)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--root-url")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    programme_dir = args.config.parent
    source = args.data or programme_dir / "content/day-01.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    page_html = render_day(data, config, args.root_url)
    output_dir = source.parents[1] if default_config and args.data and not args.out else programme_dir
    out = args.out or output_dir / f"day-{data['day']:02d}/index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page_html, encoding="utf-8", newline="\n")
    print(f"Generated {out}")
