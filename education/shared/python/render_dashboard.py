"""Build a static dashboard from the shared reference and approved v2.0 days."""

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path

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
  selectedDay=day;
  dayData=null;
  dayPageLink.hidden=true;
  dayPageLink.removeAttribute("href");
  const label="Day "+String(day).padStart(2,"0");
  dayEyebrow.textContent=label+" · "+dayCount+"-Day Learning Programme";
  topic.textContent=label;
  daySummary.textContent="Choose one of the study sections below.";
  setActiveButtons();
  renderReading();
  try{
   const response=await fetch(entry.path,{cache:"no-store",integrity:entry.integrity});
   if(!response.ok)throw new Error("Request failed");
   const data=await response.json();
   if(selectedDay!==day)return;
   dayData=data;
   topic.textContent=data.title||label;
   if(data.summary)daySummary.textContent=data.summary;
   dayPageLink.href=entry.route;
   dayPageLink.textContent="Open the full "+label+" study page";
   dayPageLink.hidden=false;
   renderReading();
  }catch(error){
   if(selectedDay===day)readingBody.replaceChildren(emptyState("Could not load this day's content. Please try again later.",true));
  }
 }
"""


_DAY_BUTTON_LABEL = """const dayLabel="Day "+String(day).padStart(2,"0");
  const dayNumber=document.createElement("span");
  dayNumber.className="gg-day-number";
  dayNumber.textContent=dayLabel;
  button.appendChild(dayNumber);
  const title=published[day]?.title;
  if(title){
   const topicLabel=document.createElement("span");
   topicLabel.className="gg-day-topic";
   topicLabel.textContent=title;
   button.appendChild(topicLabel);
  }
  button.setAttribute("aria-label",title?dayLabel+" — "+title:dayLabel);"""


_STUDY_TEXT = """
 function studyText(parent,tag,block){
  if(!dayData.presentation?.reading)return addEmphasizedText(parent,tag,block.text||"");
  const role=block.readingRole;
  if(role==="repeat")return;
  if(role==="heading")tag="h5";
  const node=document.createElement(tag);
  if(role)node.className="study-"+role;
  // Python offsets count Unicode code points, not UTF-16 code units.
  const text=Array.from(block.text||"");
  let cursor=0;
  for(const [start,end,kind] of block.emphasis||[]){
   if(!["strong","mark"].includes(kind)||start<cursor||end<=start||end>text.length)continue;
   node.append(text.slice(cursor,start).join(""));
   addText(node,kind,text.slice(start,end).join(""));
   cursor=end;
  }
  node.append(text.slice(cursor).join(""));
  parent.appendChild(node);
  return node;
 }
"""


_SOURCE_LIST_METADATA = """
 function applySourceListMetadata(list,block){
  const meta=block.list||{};
  list.className=meta.literal?"source-list literal":"source-list";
  if(list.tagName==="OL"){
   const start=meta.ordinal??meta.start;
   if(Number.isInteger(start)&&start>=0)list.start=start;
   const type={decimal:"1",upperRoman:"I",lowerRoman:"i",upperLetter:"A",lowerLetter:"a"}[meta.format];
   if(type)list.type=type;
  }
 }
"""


def reading_controls(controls):
    controls = controls.replace('function renderSourceBlock(', _STUDY_TEXT + ' function renderSourceBlock(')
    for parent, tag, block in (("parent", "h6", "block"), ("parent", "p", "block"),
                               ("list", "li", "block"), ("list", "li", "next.block")):
        controls = controls.replace(f'addEmphasizedText({parent},"{tag}",{block}.text||"")',
                                    f'studyText({parent},"{tag}",{block})')
    # The template uses single lists inside question groups and grouped lists
    # elsewhere. Both must retain the actual Word ordinal and marker format.
    marker = 'list.className="source-list";'
    if controls.count(marker) != 2:
        raise ValueError("Expected both shared source list constructors.")
    controls = controls.replace('function renderSourceBlock(', _SOURCE_LIST_METADATA + ' function renderSourceBlock(')
    controls = controls.replace(marker, 'applySourceListMetadata(list,block);')
    controls = controls.replace('if(list.tagName==="OL"&&block.list&&block.list.ordinal>1)list.start=block.list.ordinal;', '')
    # Preserve non-consecutive source ordinals after filtering/restarts.
    controls = controls.replace(
        'const li=studyText(list,"li",next.block);',
        'const li=studyText(list,"li",next.block);\n'
        '     if(li&&list.tagName==="OL"&&Number.isInteger(next.block.list.ordinal))li.value=next.block.list.ordinal;')
    return controls.replace("readingBody.replaceChildren();",
                            'readingBody.classList.toggle("reading-normalized",!!dayData?.presentation?.reading);'
                            'readingBody.replaceChildren();')


def render_dashboard(config, root):
    base, published = approved_days(config, root)
    nav = config["navigation"]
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
    settings = json.dumps(dict(sections=tabs, published=published, dayCount=count,
                               programmeName=config["displayName"], firstDay=first),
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
        '</style>': reading_css() + '.day-button:disabled{opacity:.55;cursor:not-allowed;transform:none}\n</style>',
    }
    # Single pass so inserted programme text cannot be interpreted as template syntax.
    pattern = "|".join(map(re.escape, changes))
    before = re.sub(pattern, lambda match: changes[match[0]], before)
    before = before.replace("</head>", content_protection_head(config) + navigation_head(config) + "</head>", 1)
    if config.get("syllabusPath") == "syllabus/":
        before = before.replace(' </section><div class="gg-ad-slot"',
                                ' <p><a class="day-page-link" href="syllabus/">View the ' + str(count) + '-day syllabus</a></p>\n </section><div class="gg-ad-slot"', 1)
    if enhanced_navigation(config):
        before = before.replace('<section class="dashboard" aria-label=',
                                SIDEBAR_TOGGLE + '<section class="dashboard gg-sidebar-enabled" aria-label=', 1)
        before = before.replace('<aside class="panel days-panel" aria-labelledby="daysTitle">',
                                '<aside id="gg-days-panel" class="panel days-panel" aria-labelledby="daysTitle">', 1)
    controls = reading_controls(controls).replace('let selectedDay=1;', 'let selectedDay=firstDay;').replace(
        'let selectedSection="master-notes";', 'let selectedSection=sections[0].id;').replace(
        '"DyEO Preparation"', 'programmeName')
    buttons = buttons.replace('button.dataset.day=String(day);',
                              'button.dataset.day=String(day);\n  button.disabled=!published[day];')
    buttons = buttons.replace('loadDay(1);', 'loadDay(firstDay);')
    load_day = _LOAD_DAY
    if enhanced_navigation(config):
        label_text = 'button.textContent="Day "+String(day).padStart(2,"0");'
        if buttons.count(label_text) != 1:
            raise ValueError("Expected the shared day button template.")
        buttons = buttons.replace(label_text, _DAY_BUTTON_LABEL)
        buttons = buttons.replace("</body>", back_to_top_button(config) + "</body>", 1)
        load_day = load_day.replace("topic.textContent=label;", "topic.textContent=entry.title||label;")
    return (before + ' const {sections,published,dayCount,programmeName,firstDay}=' + settings
            + ';\n const daysList=' + controls + load_day
            + ' for(let day=1;day<=dayCount;day++){' + buttons)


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
