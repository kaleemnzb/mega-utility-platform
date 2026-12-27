"""Generate configured, fully translated Telugu lessons and update their sitemap.

Draft translation batches have no live route. Each enabled day must have an
exact-source, complete manifest; indexed days additionally require explicit
owner approval. Existing English routes are rendered by the normal renderer.
"""
import argparse
import copy
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from preview import HERE, EDUCATION, TELUGU, load_preview, visible
from gyangem_education.day_v2 import render_day
from gyangem_education.language_pilot import enabled, enabled_days, indexable, locale_days

NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


def localized_day(sample, education=EDUCATION):
    versions, total = load_preview(sample, education)
    programme, day = sample["programme"], sample["day"]
    if sample.get("coverageStatus") != "all-study-blocks-translated-for-review":
        raise ValueError("Only full-coverage translations are eligible for a live route")
    if len(versions["te"]) != total or sample.get("excludedSourceBlocks"):
        raise ValueError("No untranslated student-facing block is permitted")
    data = json.loads((education / programme / f"content/day-{day:02d}.json").read_bytes())
    config = json.loads((education / programme / "config.json").read_bytes())
    if not enabled(config, day):
        raise ValueError("The Telugu lesson is not enabled")
    if indexable(config, day) and sample.get("publicationStatus") != "approved":
        raise ValueError("Indexed Telugu lessons require explicit approval")
    localized = copy.deepcopy(data)
    localized["title"] = sample["title"]["te"]
    localized["summary"] = localized["title"]
    by_id = {b["id"]: b for b in versions["te"]}
    parts = sample["studyParts"]
    if len(parts) != len(localized["parts"]):
        raise ValueError("Every original study section needs a localized title")
    used = set()
    for part, title in zip(localized["parts"], parts):
        part["title"] = title["te"]
        if not TELUGU.search(part["title"]):
            raise ValueError("Untranslated study section title")
        for sub in part["subsections"]:
            if sub.get("number") or sub.get("title"):
                raise ValueError("Numbered subsections need a separately reviewed translation")
            sub["blocks"] = [by_id[b["id"]] for b in sub["blocks"] if visible(b)]
            used.update(b["id"] for b in sub["blocks"])
    if used != set(by_id):
        raise ValueError("Unmapped localized content")
    return localized, config


def render_live(sample, education=EDUCATION):
    data, config = localized_day(sample, education)
    return render_day(data, config, locale="te")


def configured_manifests(education=EDUCATION):
    """Reject missing or duplicate configured translations before generating."""
    configs = {}
    for path in education.glob("*/config.json"):
        cfg = json.loads(path.read_bytes())
        if enabled_days(cfg):
            configs[path.parent.name] = cfg
    required = {(programme, day) for programme, cfg in configs.items() for day in enabled_days(cfg)}
    manifests = {}
    for path in sorted((HERE / "samples").glob("*.json")):
        sample = json.loads(path.read_bytes())
        key = (sample["programme"], sample["day"])
        if key in required:
            if key in manifests:
                raise ValueError(f"Duplicate locale manifest: {key}")
            manifests[key] = sample
    if required != set(manifests):
        raise ValueError(f"Missing configured manifests: {sorted(required-set(manifests))}")
    return manifests, configs


def sitemap_bytes(current, configs):
    """Preserve all existing non-locale URLs and add exactly approved locales."""
    ET.register_namespace("", NAMESPACE)
    root = ET.fromstring(current)
    tag = lambda name: "{" + NAMESPACE + "}" + name
    urls = root.findall(tag("url"))
    locations = {node.findtext(tag("loc")): node for node in urls}
    if len(locations) != len(urls):
        raise ValueError("Duplicate sitemap URLs")
    desired = {}
    supported_prefixes = (
        "https://www.gyangem.com/education/dyeo/",
        "https://www.gyangem.com/education/telangana-history-geography/",
    )
    for cfg in configs.values():
        for day in locale_days(cfg)[0]:
            english = cfg["baseUrl"] + cfg["navigation"]["dayRoutePattern"].format(day=day)
            if english not in locations:
                raise ValueError(f"English canonical missing from sitemap: {english}")
            desired[english + "te/"] = english
    for url, node in locations.items():
        if any(url.startswith(prefix + "day-") and url.endswith("/te/") for prefix in supported_prefixes) and url not in desired:
            root.remove(node)
    for url, en in desired.items():
        if url not in locations:
            node = ET.Element(tag("url"))
            ET.SubElement(node, tag("loc")).text = url
            root.insert(list(root).index(locations[en]) + 1, node)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate committed pages and sitemap without writing")
    args = parser.parse_args()
    manifests, configs = configured_manifests()
    pages = {}
    for (programme, day), sample in manifests.items():
        pages[EDUCATION / programme / f"day-{day:02d}/te/index.html"] = render_live(sample).encode("utf-8")
    sitemap = EDUCATION.parent / "sitemap.xml"
    pages[sitemap] = sitemap_bytes(sitemap.read_bytes(), configs)
    for out, content in pages.items():
        if args.check:
            if not out.exists() or out.read_bytes() != content:
                raise ValueError(f"Generated artifact out of date: {out}")
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(content)
        print("Verified" if args.check else "Generated", out.relative_to(EDUCATION.parent))


if __name__ == "__main__":
    main()
