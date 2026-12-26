"""Generate the two explicitly enabled Day 1 Telugu test pages.

The English pages are rendered by their normal day renderer. This generator
requires full visible-source coverage and an exact source revision. Telugu
test pages are noindex, have no ads and are not added to the sitemap.
"""
import copy
import json
from pathlib import Path

from preview import HERE, EDUCATION, TELUGU, load_preview, visible
from gyangem_education.day_v2 import render_day
from gyangem_education.language_pilot import enabled


def localized_day(sample, education=EDUCATION):
    versions, total = load_preview(sample, education)
    programme = sample["programme"]
    if sample["day"] != 1 or sample.get("coverageStatus") != "all-study-blocks-translated-for-review":
        raise ValueError("Only the full-coverage Day 1 review is eligible for the live test")
    if len(versions["te"]) != total or sample.get("excludedSourceBlocks"):
        raise ValueError("No untranslated student-facing block is permitted")
    data = json.loads((education / programme / "content/day-01.json").read_bytes())
    config = json.loads((education / programme / "config.json").read_bytes())
    if not enabled(config):
        raise ValueError("The live pilot is not enabled")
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


def main():
    for path in sorted((HERE / "samples").glob("*.json")):
        sample = json.loads(path.read_text(encoding="utf-8"))
        page = render_live(sample)
        out = EDUCATION / sample["programme"] / "day-01/te/index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8", newline="\n")
        print("Generated", out.relative_to(EDUCATION))


if __name__ == "__main__":
    main()
