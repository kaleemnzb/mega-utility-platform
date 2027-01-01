"""Build a static dashboard from the shared reference and approved v2.0 days."""

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from gyangem_education import language_pilot
from gyangem_education.seo import replace_dashboard_metadata
from gyangem_education.day_v2 import validate_configured_day
from gyangem_education.html_rendering import content_protection_head, esc, reading_css
from gyangem_education.study_navigation import (enhanced_navigation, navigation_head,
                                                back_to_top_button, SIDEBAR_TOGGLE)
from gyangem_education.site_brand import STYLESHEET as BRAND_STYLESHEET, tagline_markup

REFERENCE = Path(__file__).resolve().parents[1] / "templates/dashboard.html.template"


def approved_days(config, root):
    nav = config["navigation"]
    days = nav["publishedDays"]
    if config["publicationStatus"] != "active" or not days:
        raise ValueError("An active programme with published days is required.")
    directory = config["contentDirectory"]
    if not re.fullmatch(r"education/[a-z0-9-]+/content/", directory):
        raise ValueError("Invalid programme content directory.")
    entries = {}
    for day in days:
        if type(day) is not int or day in entries:
            raise ValueError("Expected unique integer day numbers.")
        path = f"{directory}day-{day:02d}.json"
        source = (root / path).read_bytes()
        data = json.loads(source)
        base = validate_configured_day(data, config)
        if data["day"] != day or not isinstance(data.get("tabs"), dict):
            raise ValueError(f"Invalid dashboard day in {path}")
        # Fetch integrity prevents a later draft replacing the approved JSON.
        digest = base64.b64encode(hashlib.sha256(source).digest()).decode("ascii")
        entries[day] = dict(path="/" + path, integrity="sha256-" + digest,
                            route=nav["dayRoutePattern"].format(day=day))
        title = data.get("title")
        if enhanced_navigation(config) and isinstance(title, str) and title.strip():
            entries[day]["title"] = title.strip()
    return base, entries


_LOAD_DAY = """
 async function loadDay(day){
  const entry=published[day];
  if(!entry)return;
  const sequence=++loadSequence;
  selectedDay=day;
  pendingDay=day;
  dayData=null;
  readingProjection=null;
  visibleSections=null;
  renderSectionButtons();
  const label="Day "+String(day).padStart(2,"0");
  dayPageLink.href=entry.route;
  dayPageLink.textContent="Open the full "+label+" study page";
  dayPageLink.hidden=false;
  dayEyebrow.textContent=label+" · "+dayCount+"-Day Learning Programme";
  topic.textContent=label;
  daySummary.textContent="Choose one of the study sections below.";
  setActiveButtons();
  renderReading();
  try{
   // Version by the approved digest so cached bytes cannot cross content revisions.
   const response=await fetch(entry.path+"?v="+encodeURIComponent(entry.integrity),{cache:"default",integrity:entry.integrity});
   if(!response.ok)throw new Error("Request failed");
   const data=await response.json();
   if(sequence!==loadSequence||selectedDay!==day)return;
   dayData=data;
   readingProjection=projectStudyDay(data);
   visibleSections=availableStudySections(data,readingProjection,sections);
   renderSectionButtons();
   topic.textContent=data.title||label;
   if(data.summary)daySummary.textContent=data.summary;
   // An old deep link or a day switch may request an empty section.
   // Replace the current entry (not push another entry) with actual content.
   const section=resolveVisibleSection(selectedSection);
   if(section!==selectedSection){
    navigateStudy(day,section,"replace",studyNavigation.read().explicit);
   }else{
    setActiveButtons();
    renderReading();
   }
  }catch(error){
   if(sequence===loadSequence&&selectedDay===day)readingBody.replaceChildren(emptyState("Could not load this day's content. Please try again later.",true));
  }finally{
   if(sequence===loadSequence)pendingDay=null;
  }
 }
"""


def day_links(published, count, dashboard_path, first, show_titles):
    """Generate crawlable published-day links; never link an unpublished day."""
    links = []
    for day in range(1, count + 1):
        label = f"Day {day:02d}"
        entry = published.get(day)
        if not entry:
            links.append(f'<button type="button" class="day-button" data-day="{day}" disabled>{label}</button>')
            continue
        title = entry.get("title") if show_titles else None
        text = (f'<span class="gg-day-number">{label}</span>'
                + (f'<span class="gg-day-topic">{esc(title)}</span>' if title else "")) if show_titles else label
        current = ' aria-current="page"' if day == first else ""
        accessible = esc(f"{label} — {title}" if title else label)
        links.append(f'<a class="day-button" data-day="{day}" href="{esc(dashboard_path + entry["route"])}"'
                     f' aria-label="{accessible}"{current}>{text}</a>')
    return "\n    ".join(links)



def reading_controls(controls, rich=False):
    # Keep the reference shell and navigation, but use one tested implementation
    # of the section projection and block renderer for every programme.
    start = controls.index(" function renderSourceBlock(")
    end = controls.index(" function renderReading()", start)
    templates = REFERENCE.parent
    reading = "\n".join(path.read_text(encoding="utf-8") for path in (
        templates.parent / "assets/study-assertion-rules.js",
        templates / "study_projection.js", templates / "study_rendering.js"))
    if rich:
        reading += "\n" + (templates / "study_rich_content.js").read_text(encoding="utf-8")
    controls = controls[:start] + "\n let readingProjection=null;\n" + reading + controls[end:]
    controls = controls.replace('const refs=Array.isArray(section.blockRefs)?section.blockRefs:[];',
                                'const refs=readingProjection?.tabs[selectedSection]||[];')
    controls = controls.replace('emptyState("Study content for this day has not been added yet.")',
                                'emptyState(pendingDay===selectedDay?"Loading this day’s study content…":"Study content is unavailable. Choose a study day to try again.")')
    controls = controls.replace("if(refs.length)renderDayBlocks(readingBody,refs,collectBlocks());",
                                "if(refs.length){renderDayBlocks(readingBody,refs,collectBlocks());"
                                "globalThis.GyanGemAssertionRules.highlightAssertionRules(readingBody);}")
    return controls.replace("readingBody.replaceChildren();",
                            'readingBody.classList.toggle("reading-normalized",!!dayData?.presentation?.reading);'
                            'readingBody.replaceChildren();')


def has_published_maps(config, root):
    """Only advertise a configured, real map catalogue with a published map."""
    if config.get("mapsPath") != "maps/":
        return False
    route = urlsplit(config["baseUrl"]).path.strip("/")
    if not re.fullmatch(r"education/[a-z0-9-]+", route):
        return False
    maps = root / route / "maps"
    if not (maps / "index.html").is_file():
        return False
    try:
        catalog = json.loads((maps / "catalog.json").read_text(encoding="utf-8"))
        entries = catalog.get("maps", [])
        return any(isinstance(entry, dict) and entry.get("published") is True
                   and isinstance(entry.get("path"), str)
                   and re.fullmatch(r"[a-z0-9-]+/", entry["path"])
                   and (maps / entry["path"] / "index.html").is_file()
                   for entry in entries)
    except (OSError, ValueError, AttributeError, TypeError):
        return False


# The map toolbar is generated with the page so a cached older shared stylesheet
# cannot leave an unstyled link or remove spacing. Keep the href for navigation.
_MAP_TOOLBAR_STYLE = """<style id="gg-map-toolbar-style">
.gg-study-toolbar.gg-map-toolbar {
    display: flex;
    align-items: stretch;
    justify-content: flex-start;
    flex-wrap: wrap;
    gap: 10px;
    margin: 0 0 10px;
}
.gg-map-toolbar > .gg-sidebar-toggle,
.gg-map-toolbar > .gg-maps-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    min-height: 44px;
    max-width: 100%;
    padding: 9px 14px;
    margin: 0;
    border: 1px solid #5a3825;
    border-radius: 12px;
    background: #694730;
    color: #fff;
    font: inherit;
    font-size: 13px;
    font-weight: 750;
    line-height: 1.4;
    text-align: center;
    text-decoration: none;
    overflow-wrap: anywhere;
    cursor: pointer;
}
.gg-map-toolbar > .gg-sidebar-toggle:hover,
.gg-map-toolbar > .gg-maps-link:hover {
    background: #533621;
    color: #fff;
    text-decoration: none;
}
.gg-map-toolbar > .gg-sidebar-toggle:focus-visible,
.gg-map-toolbar > .gg-maps-link:focus-visible {
    outline: 3px solid #c38c5c;
    outline-offset: 3px;
}
.gg-map-toolbar > [hidden] { display: none !important; }
@media (max-width: 420px) {
    .gg-study-toolbar.gg-map-toolbar { gap: 8px; }
    .gg-map-toolbar > .gg-sidebar-toggle,
    .gg-map-toolbar > .gg-maps-link { padding-inline: 10px; }
}
</style>
"""


def render_dashboard(config, root):
    base, published = approved_days(config, root)
    nav = config["navigation"]
    rich = any(config.get("extensions", {}).get(key) is True for key in ("richStudyContent", "mathStudyContent"))
    tabs = nav["studyTabs"]
    if not tabs or len({tab["id"] for tab in tabs}) != len(tabs):
        raise ValueError("Expected distinct study sections.")
    count = nav["dayCount"]
    first = min(published)
    name = esc(config["displayName"])
    description = esc(config["description"])
    # Reuse the reference styles, markup, DOM helpers and block/section rendering.
    # Boundaries deliberately fail if the reference structure changes.
    reference = REFERENCE.read_text(encoding="utf-8")
    # The shared reference header is the static template for every programme.
    if tagline_markup() not in reference or BRAND_STYLESHEET not in reference:
        raise ValueError("Update the shared dashboard reference branding before generation.")
    before, rest = reference.split(" const sections=[")
    _, rest = rest.split(" const daysList=")
    controls, rest = rest.split(" async function loadDay(day){")
    _, buttons = rest.split(" for(let day=1;day<=70;day++){")
    # Preserve the template closing markup; real day links and the shared
    # navigation controller replace the old JavaScript-generated button loop.
    _, closing = buttons.split("})();", 1)
    dashboard_path = urlsplit(base).path
    settings = json.dumps(dict(sections=tabs, published=published, dayCount=count,
                               programmeName=config["displayName"], firstDay=first, dashboardPath=dashboard_path),
                          ensure_ascii=False).replace("<", r"\u003c")
    changes = {
        '<html lang="en">': f'<html lang="{esc(config["language"])}" data-programme="{esc(config["id"])}">',
        'Explore the GyanGem Deputy Educational Officer preparation dashboard, organized by study day and learning section.': description,
        'A day-wise study dashboard for Deputy Educational Officer exam preparation.': description,
        'https://www.gyangem.com/education/dyeo/': esc(base),
        'Deputy Educational Officer': 'Study programme',
        'DyEO Preparation': name,
        'DyEO preparation dashboard': name + ' dashboard',
        'DyEO study dashboard': name + ' study dashboard',
        'Follow the 70-day learning programme and choose a study section for each day.': description,
        '70-Day Learning Programme': f'{count}-Day Learning Programme',
        'Day 01': f'Day {first:02d}',
        'Growth and Development': f'Day {first:02d}',
        ' href="day-01/"': '',
        'Master Notes': esc(tabs[0]["label"]),
        '</style>': reading_css(rich) + '.day-button:disabled{opacity:.55;cursor:not-allowed;transform:none}\n</style>',
    }
    # Single pass so inserted programme text cannot be interpreted as template syntax.
    pattern = "|".join(map(re.escape, changes))
    before = re.sub(pattern, lambda match: changes[match[0]], before)
    before = replace_dashboard_metadata(before, config, base)
    before = before.replace('<div class="days-list" id="daysList"></div>',
                            '<div class="days-list" id="daysList">\n    '
                            + day_links(published, count, dashboard_path, first, enhanced_navigation(config))
                            + '\n   </div>', 1)
    # Dashboard-specific versioning refreshes cached navigation assets after a release.
    navigation = navigation_head(config).replace('study-navigation.css"', 'study-navigation.css?v=20261231-5"')
    navigation = navigation.replace('study-navigation.js"', 'study-navigation.js?v=20261231-3"')
    before = before.replace("</head>", content_protection_head(config) + navigation + "</head>", 1)
    if config.get("syllabusPath") == "syllabus/":
        before = before.replace(' </section><div class="gg-ad-slot"',
                                ' <p><a class="syllabus-link" href="syllabus/">View the ' + str(count) + '-day syllabus</a></p>\n </section><div class="gg-ad-slot"', 1)
    published_maps = has_published_maps(config, root)
    if published_maps:
        before = before.replace("</head>", _MAP_TOOLBAR_STYLE + "</head>", 1)
    maps_link = '<a class="gg-maps-link" href="maps/">Interactive Maps</a>'
    if enhanced_navigation(config):
        toolbar = SIDEBAR_TOGGLE
        if published_maps:
            toolbar = toolbar.replace('class="gg-study-toolbar"', 'class="gg-study-toolbar gg-map-toolbar"', 1)
            toolbar = toolbar.replace("</div>", maps_link + "</div>", 1)
        before = before.replace('<section class="dashboard" aria-label=',
                                toolbar + '<section class="dashboard gg-sidebar-enabled" aria-label=', 1)
        before = before.replace('<aside class="panel days-panel" aria-labelledby="daysTitle">',
                                '<aside id="gg-days-panel" class="panel days-panel" aria-labelledby="daysTitle">', 1)
    elif published_maps:
        # Keep the map catalogue accessible even when the programme opts out of the day toggle.
        before = before.replace('<section class="dashboard" aria-label=',
                                '<div class="gg-study-toolbar gg-map-toolbar">' + maps_link + '</div>\n <section class="dashboard" aria-label=', 1)
    controls = reading_controls(controls, rich).replace('let selectedDay=1;', 'let selectedDay=firstDay;').replace(
        'let selectedSection="master-notes";', 'let selectedSection=sections[0].id;').replace(
        '"DyEO Preparation"', 'programmeName')
    if language_pilot.enabled_days(config):
        before = before.replace("</head>", language_pilot.CSS + "</head>", 1)
        before = before.replace('<div class="study-panel">',
                                '<div class="study-panel">' + language_pilot.toolbar(base + nav["dayRoutePattern"].format(day=first), day=first, dashboard_config=config), 1)
        controls = controls.replace("function setActiveButtons(){",
                                    "function setActiveButtons(){" + language_pilot.DASHBOARD_UPDATE, 1)
    load_day = _LOAD_DAY
    if enhanced_navigation(config):
        closing = closing.replace("</body>", back_to_top_button(config) + "</body>", 1)
        load_day = load_day.replace("topic.textContent=label;", "topic.textContent=entry.title||label;")
    navigation = (REFERENCE.parent / 'study_deep_links.js').read_text(encoding='utf-8')
    return (before + ' const {sections,published,dayCount,programmeName,firstDay,dashboardPath}=' + settings
            + ';\n const daysList=' + controls + load_day
            + '\n' + navigation + '\n})();' + closing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    path = args.config.resolve()
    config = json.loads(path.read_text(encoding="utf-8"))
    page = render_dashboard(config, path.parents[2])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        output.write(page)


if __name__ == "__main__":
    main()
