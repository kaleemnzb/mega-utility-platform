#!/usr/bin/env python3
"""Generate the GyanGem sitemap and verify public HTML discovery.

The source of truth is published, self-canonical HTML plus publication gates;
there is no hand-maintained URL list. No network or external dependencies.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import quote, unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

ORIGIN = "https://www.gyangem.com"
NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
# Legal pages are accessible through site-wide footer links; preserve the
# existing policy of omitting them from the discovery sitemap.
NON_DISCOVERY = {"privacy-policy.html", "terms-and-conditions.html",
                 "disclaimer.html", "index_backup.html", "404.html"}
INTERNAL_DIRS = {"app", "assets", "libs", "ads", "public", "tests", "tools",
                 "content", "scripts", "templates", "shared", "drafts",
                 "draft", "private", "backup", "backups", "vendor", "node_modules"}
MAX_URLS = 50_000
MAX_BYTES = 50 * 1024 * 1024


def public_path(relative: PurePosixPath) -> bool:
    return (relative.suffix.lower() == ".html" and
            not any(part.startswith((".", "_")) or part.lower() in INTERNAL_DIRS
                    for part in relative.parts[:-1]))


def url_for(relative: PurePosixPath) -> str:
    path = relative.as_posix()
    if relative.name == "index.html":
        path = path[:-len("index.html")]
    return ORIGIN + "/" + quote(path, safe="/-._~")


class Page(HTMLParser):
    def __init__(self, path: str):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.canonicals: list[str] = []
        self.robots: set[str] = set()
        self.links: list[str] = []
        self.description = ""
        self.title = ""
        self.h1 = 0
        self.redirect = False
        self.in_head = False
        self.in_title = False
        self.ads_eligible = False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "head":
            self.in_head = True
        if tag == "body":
            self.in_head = False
            self.ads_eligible = a.get("data-gg-ads-eligible") == "true"
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "h1":
            self.h1 += 1
        if not self.in_head:
            return
        if tag == "title":
            self.in_title = True
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))
        if tag == "meta":
            name = a.get("name", "").lower()
            if name in ("robots", "googlebot"):
                self.robots.update(re.split(r"[,\s]+", a.get("content", "").lower()))
            if name == "description":
                self.description = a.get("content", "").strip()
            if a.get("http-equiv", "").lower() == "refresh":
                self.redirect = True

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    @property
    def noindex(self):
        return bool({"noindex", "none"} & self.robots)


def read_pages(root: Path):
    result = {}
    for p in sorted(root.rglob("*.html")):
        rel = PurePosixPath(p.relative_to(root).as_posix())
        if not public_path(rel) or p.is_symlink():
            continue
        page = Page(rel.as_posix())
        page.feed(p.read_text(encoding="utf-8"))
        page.close()
        result[rel.as_posix()] = page
    return result


def robots_rules(text: str):
    """Collect Googlebot rules; use longest matching rule, Allow wins ties."""
    groups = []
    agents, rules = [], []
    for line in text.splitlines():
        field, sep, value = line.split("#", 1)[0].strip().partition(":")
        if not sep:
            continue
        field, value = field.lower(), value.strip()
        if field == "user-agent":
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif field in ("allow", "disallow") and agents and value:
            rules.append((field == "allow", value))
    if agents:
        groups.append((agents, rules))
    specific = [rs for aa, rs in groups if "googlebot" in aa]
    return [rule for rs in (specific or [rs for aa, rs in groups if "*" in aa]) for rule in rs]


def crawl_allowed(url, rules):
    path = urlsplit(url).path
    matches = []
    for allow, pattern in rules:
        anchored = pattern.endswith("$")
        raw = pattern[:-1] if anchored else pattern
        regex = "^" + re.escape(raw).replace(r"\*", ".*") + ("$" if anchored else "")
        if re.search(regex, path):
            matches.append((len(raw.replace("*", "")), allow))
    return max(matches, default=(0, True))[1]


def programme_gates(root):
    result = {}
    for path in root.glob("education/*/config.json"):
        cfg = json.loads(path.read_bytes())
        if cfg.get("contentModel") == "day-based":
            nav = cfg.get("navigation", {})
            result[path.parent.name] = (
                cfg.get("publicationStatus") == "active",
                set(nav.get("publishedDays", [])),
                set(cfg.get("extensions", {}).get("academicTelugu", {}).get("publishedDays", [])),
            )
    return result


def publication_allowed(path, gates):
    parts = PurePosixPath(path).parts
    if len(parts) < 3 or parts[0] != "education" or parts[1] not in gates:
        return True
    active, days, telugu = gates[parts[1]]
    if not active:
        return False
    match = re.fullmatch(r"day-(\d+)", parts[2])
    if match:
        day = int(match[1])
        return day in days and ("te" not in parts[3:-1] or day in telugu)
    return True


def expected_urls(root: Path, pages):
    errors, excluded = [], Counter()
    rules = robots_rules((root / "robots.txt").read_text(encoding="utf-8"))
    gates = programme_gates(root)
    urls = {}
    for p, page in pages.items():
        own = url_for(PurePosixPath(p))
        if p in NON_DISCOVERY:
            excluded["policy_or_backup"] += 1
            continue
        if page.noindex or page.redirect:
            excluded["noindex_or_redirect"] += 1
            continue
        if not publication_allowed(p, gates):
            excluded["unpublished"] += 1
            # Never silently include a draft marked as indexable.
            errors.append(f"Unpublished page lacks noindex: {p}")
            continue
        if len(page.canonicals) != 1:
            errors.append(f"Expected exactly one canonical on {p}")
            continue
        if page.canonicals[0] != own:
            excluded["noncanonical_alias"] += 1
            # A same-origin alias may point to another real, indexable page.
            dest = path_for_internal(root, page.canonicals[0])
            if not dest or dest not in pages or pages[dest].noindex or pages[dest].canonicals != [page.canonicals[0]]:
                errors.append(f"Canonical target missing or not indexable: {p}")
            continue
        if not crawl_allowed(own, rules):
            excluded["robots_disallowed"] += 1
            continue
        if not page.title.strip() or not page.description or page.h1 != 1:
            errors.append(f"Missing title, description or unique H1: {p}")
        if own in urls:
            errors.append(f"Duplicate canonical: {own}")
        urls[own] = p
    return urls, excluded, errors


def path_for_internal(root, absolute):
    u = urlsplit(absolute)
    if u.scheme not in ("http", "https") or u.hostname not in ("www.gyangem.com", "gyangem.com"):
        return None
    part = unquote(u.path).lstrip("/")
    candidate = root / part
    if candidate.is_dir():
        candidate = candidate / "index.html"
    # URL path traversal must never cause an external filesystem read.
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    if not candidate.is_file() or candidate.is_symlink():
        return None
    return candidate.relative_to(root).as_posix()


def link_audit(root, pages, urls):
    graph, broken = defaultdict(set), []
    for p, page in pages.items():
        own = url_for(PurePosixPath(p))
        for href in set(page.links):
            link = urljoin(own, href)
            u = urlsplit(link)
            if u.scheme not in ("http", "https") or u.hostname not in ("www.gyangem.com", "gyangem.com"):
                continue
            dest = path_for_internal(root, link)
            if dest is None:
                broken.append(f"{p} -> {href}")
            elif dest in pages:
                graph[own].add(url_for(PurePosixPath(dest)))
    # Do not rely on links from private paths or noindex placeholders.
    navigable = set(urls) | {url_for(PurePosixPath(p)) for p in NON_DISCOVERY
                            if p in pages and not pages[p].noindex}
    seen, queue = {ORIGIN + "/"}, deque([ORIGIN + "/"])
    while queue:
        for target in graph[queue.popleft()] & navigable:
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return sorted(set(broken)), sorted(set(urls) - seen)


def sitemap_bytes(urls):
    if len(urls) > MAX_URLS:
        raise ValueError("Sitemap exceeds 50,000 URLs; implement a sitemap index before publishing.")
    ET.register_namespace("", NAMESPACE)
    root = ET.Element("{" + NAMESPACE + "}urlset")
    for url in sorted(urls):
        element = ET.SubElement(root, "{" + NAMESPACE + "}url")
        ET.SubElement(element, "{" + NAMESPACE + "}loc").text = url
    ET.indent(root, space="  ")
    value = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    if len(value) > MAX_BYTES:
        raise ValueError("Sitemap exceeds 50 MB uncompressed; use a sitemap index.")
    return value


def inspect(root):
    pages = read_pages(root)
    urls, excluded, errors = expected_urls(root, pages)
    broken, unreachable = link_audit(root, pages, urls)
    errors.extend("Broken internal link: " + b for b in broken)
    errors.extend("Not reachable via crawlable links: " + u for u in unreachable)
    if not urls or ORIGIN + "/" not in urls:
        errors.append("Home page missing from sitemap")
    robots = (root / "robots.txt").read_text(encoding="utf-8")
    if f"Sitemap: {ORIGIN}/sitemap.xml" not in robots.splitlines():
        errors.append("robots.txt does not advertise the production sitemap")
    summary = {"public_html": len(pages), "indexable_sitemap_urls": len(urls),
               "reachable_sitemap_urls": len(urls) - len(unreachable),
               "academic_urls": sum(u.startswith(ORIGIN + "/education/") for u in urls),
               "excluded": dict(excluded), "broken_internal_links": len(broken),
               "unreachable_urls": len(unreachable), "errors": errors}
    return urls, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("generate", "check", "audit"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--report", type=Path, help="Write technical SEO JSON report (outside website)")
    args = parser.parse_args()
    root = args.root.resolve()
    urls, report = inspect(root)
    new = sitemap_bytes(urls)
    target = root / "sitemap.xml"
    if args.mode == "check" and (not target.is_file() or target.read_bytes() != new):
        report["errors"].append("Stale sitemap.xml: run python3 tools/site_seo.py generate")
    if args.mode == "generate" and not report["errors"]:
        target.write_bytes(new)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
