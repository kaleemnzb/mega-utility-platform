#!/usr/bin/env python3
"""Prerender the existing utility catalogue's initial, crawlable card grid.

The interactive JS catalogue remains the single data source. No new cards,
categories, routes, styles, or changes to interactive filters.
"""
import argparse
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- GG_STATIC_DIRECTORY_START -->"
END = "<!-- GG_STATIC_DIRECTORY_END -->"
STRING = r'"(?:[^"\\]|\\.)*"'
CATEGORY = re.compile(r"([a-z]+):\s*\{\s*title:\s*(" + STRING + r"),\s*tools:\s*\[(.*?)\]\s*\}", re.S)
TOOL = re.compile(r"\{\s*num:\s*(\d+),\s*name:\s*(" + STRING + r"),\s*desc:\s*(" + STRING + r"),\s*href:\s*(" + STRING + r")\s*\}")


def catalog(source):
    match = re.search(r"\bconst catalog = \{(.*?)\n\s*\};", source, re.S)
    if not match:
        raise ValueError("JS tool catalogue not found")
    groups = []
    hrefs = set()
    for key, title, body in CATEGORY.findall(match[1]):
        tools = []
        for number, name, desc, href in TOOL.findall(body):
            route = json.loads(href)
            if not re.fullmatch(r"[a-z0-9-]+\.html", route) or route in hrefs:
                raise ValueError("Unsafe or duplicate utility route: " + route)
            hrefs.add(route)
            tools.append((int(number), json.loads(name), json.loads(desc), route))
        # Fail rather than silently omit a catalogue object using new syntax.
        if not tools or len(tools) != len(re.findall(r"\bnum:\s*\d+", body)):
            raise ValueError(f"Unexpected catalogue format in {key}")
        groups.append((key, json.loads(title), tools))
    if not groups or sum(len(v[2]) for v in groups) != len(re.findall(r"\bnum:\s*\d+", match[1])):
        raise ValueError("Catalogue incomplete")
    return groups


def render(groups):
    chunks = []
    for key, title, tools in groups:
        chunks.append(f'<section class="tool-category-group" id="tool-category-{key}">')
        chunks.append(f'<div class="tool-category-head"><h3>{escape(title)}</h3><span>{len(tools)} tools</span></div>')
        chunks.append('<div class="tools-category-grid">')
        for _, title, desc, route in tools:
            slug = route[:-5]
            chunks.append(f'<a class="tool-card" href="{route}" aria-labelledby="tool-name-{slug}" aria-describedby="tool-desc-{slug}" title="{escape(title, quote=True)}">'
                          f'<img class="tool-preview" src="assets/utility-previews/{slug}.jpg" alt="" width="480" height="320" loading="lazy" decoding="async">'
                          f'<h3 id="tool-name-{slug}">{escape(title)}</h3>'
                          f'<p id="tool-desc-{slug}">{escape(desc)}</p></a>')
        chunks.append('</div></section>')
    return "\n" + "\n".join(chunks) + "\n"


def generated(source):
    groups = catalog(source)
    old = '<div class="directory-grid" id="toolsListGrid" aria-live="polite"></div>'
    base = '<div class="directory-grid is-grouped" id="toolsListGrid" aria-live="polite">'
    if BEGIN not in source:
        if source.count(old) != 1:
            raise ValueError("Unknown tool grid scaffold")
        source = source.replace(old, base + BEGIN + END + '</div>')
    if source.count(BEGIN) != 1 or source.count(END) != 1:
        raise ValueError("Duplicate tool grid markers")
    before, after = source.split(BEGIN)
    _, tail = after.split(END)
    return before + BEGIN + render(groups) + END + tail


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    target = args.root / "utility-tools.html"
    old = target.read_text(encoding="utf-8")
    result = generated(old)
    if args.check and result != old:
        raise SystemExit("Static utility grid is stale. Run tools/render_utility_directory.py.")
    if not args.check:
        target.write_text(result, encoding="utf-8")
    print("Crawlable utility cards:", sum(len(g[2]) for g in catalog(result)))


if __name__ == "__main__":
    main()
