"""Render an approved day-wise syllabus using the configured programme identity."""

import argparse
import json
from pathlib import Path

from gyangem_education.html_rendering import content_protection_head, esc, render_document_metadata
from gyangem_education.seo import syllabus_metadata, collection_schema
from gyangem_education.site_brand import STYLESHEET, compact_brand_markup
from gyangem_education.study_navigation import navigation_head, back_to_top_button


def render_syllabus(config, rows):
    count = config["navigation"]["dayCount"]
    if (config["publicationStatus"] != "active" or config.get("syllabusPath") != "syllabus/"
            or [r["day"] for r in rows] != list(range(1, count + 1))):
        raise ValueError("Expected an active programme and a complete, ordered day-wise syllabus.")
    published = set(config["navigation"]["publishedDays"])
    base = config["baseUrl"]
    name = config["displayName"].replace(" Preparation", "")
    title = f"{name} {count}-Day Syllabus"
    meta_title, description = syllabus_metadata(config)
    canonical = base + "syllabus/"
    items = []
    for row in rows:
        day = row["day"]
        topic = esc(row["title"])
        number = f"Day {day:02d}"
        label = f'<a href="../day-{day:02d}/">{number}</a>' if day in published else number
        items.append(f'<tr><th scope="row">{label}</th><td><strong>{topic}</strong>'
                     f'<span class="unit">{esc(row["unit"])}</span></td><td>{esc(row["coverage"])}</td></tr>')
    return f'''<!doctype html>
<html lang="{esc(config["language"])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{render_document_metadata(meta_title, description, canonical, og_type="website")}
{collection_schema(config, canonical, meta_title, description, syllabus=True)}
<style>
:root{{--ink:#382a21;--muted:#76685e;--line:#e7d9ca;--paper:#faf6f0}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif}}
.wrap{{width:min(100% - 32px,1140px);margin:auto}}header{{background:#fffdf9;border-bottom:1px solid var(--line)}}
.nav{{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:66px}}.brand{{font-weight:850;color:#493326;text-decoration:none;font-size:20px}}
nav{{display:flex;gap:14px;flex-wrap:wrap}}a{{color:#72492f}}a:focus-visible{{outline:3px solid #c38c5c;outline-offset:3px}}
main{{padding:26px 0 52px}}h1{{font-size:clamp(26px,4vw,38px);line-height:1.2;color:#493326;margin:18px 0}}
.table-scroll{{overflow:auto;border:1px solid var(--line);border-radius:12px;background:#fffdf9}}table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}}thead th{{background:#e9f1e3}}
tbody th{{white-space:nowrap}}td:nth-child(2){{width:29%}}.unit{{display:block;color:var(--muted);font-size:12px;margin-top:4px}}
footer{{border-top:1px solid var(--line);padding:20px 0;color:var(--muted);font-size:13px}}
@media(max-width:580px){{.wrap{{width:calc(100% - 24px)}}.nav{{flex-direction:column;align-items:flex-start;padding:12px 0}}table{{min-width:620px}}}}
</style>
{content_protection_head(config)}{navigation_head(config)}{STYLESHEET}<link rel="stylesheet" href="/ads/ads.css">
<script src="/ads/ads-config.js" defer></script>
<script src="/ads/ads.js" defer></script>
</head>
<body data-gg-ads-eligible="true">
<header><div class="wrap nav"><a class="brand" href="/" aria-label="GyanGem.com home">{compact_brand_markup()}</a><nav aria-label="Main navigation"><a href="/">Home</a><a href="../">Study dashboard</a><a href="/utility-tools.html">Utility Tools</a></nav></div></header>
<main class="wrap"><a href="../">← Back to study dashboard</a><h1>{esc(title)}</h1>
<div class="table-scroll" tabindex="0" role="region" aria-label="Day-wise syllabus table"><table><thead><tr><th scope="col">Day</th><th scope="col">Topic</th><th scope="col">Major Coverage (Original Text + Audited Additions)</th></tr></thead><tbody>
{chr(10).join(items)}
</tbody></table></div><div class="gg-ad-slot" data-gg-ad-slot="syllabus-after-content" role="complementary" aria-label="Advertisement" hidden></div>
</main>
<footer><div class="wrap"><a href="../">Return to study dashboard</a> · <a href="/">GyanGem home</a><br><strong>Legal:</strong> <a href="/privacy-policy.html">Privacy Policy</a> · <a href="/terms-and-conditions.html">Terms &amp; Conditions</a> · <a href="/disclaimer.html">Disclaimer</a> · <strong>Connect:</strong> <a href="/#contact">Follow GyanGem</a></div></footer>
{back_to_top_button(config)}</body></html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render_syllabus(json.loads(args.config.read_bytes()), json.loads(args.data.read_bytes()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
