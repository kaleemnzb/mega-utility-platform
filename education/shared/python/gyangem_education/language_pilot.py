"""Day 1 bilingual pilot only; no indexing or implicit language fallback."""
from urllib.parse import urlsplit

from .html_rendering import esc
from .seo import breadcrumbs, json_ld

PILOT_PROGRAMMES = {"dyeo": "ఉప విద్యాధికారి (DyEO)", "telangana-studies": "తెలంగాణ అధ్యయనం"}
CSS = '<link rel="stylesheet" href="/education/shared/assets/study-language.css">\n'
JS = '<script src="/education/shared/assets/study-language.js" defer></script>\n'


def enabled(config, day=1):
    return (config.get("id") in PILOT_PROGRAMMES and type(day) is int and day == 1
            and config.get("extensions", {}).get("academicTeluguPilot") is True
            and day in config.get("navigation", {}).get("publishedDays", []))


def toolbar(base, language="en", dashboard=False):
    path = urlsplit(base).path.rstrip("/") + "/"
    links = []
    for lang, label, route in (("en", "English", path), ("te", "తెలుగు", path + "te/")):
        current = ' aria-current="page"' if lang == language else ""
        links.append(f'<a href="{esc(route)}" data-gg-language-page="{esc(route)}" lang="{lang}" hreflang="{lang}"{current}>{label}</a>')
    extra = ' id="gg-dashboard-language"' if dashboard else ""
    label = "భాష" if language == "te" else "Language"
    return (f'<nav class="gg-language-toolbar"{extra} aria-label="{label}">'
            f'<span>{label} · {"రోజు" if language == "te" else "Day"} 01</span>'
            f'<div class="gg-language-options">{"".join(links)}</div></nav>')


def telugu_schema(data, config, base, canonical, description):
    origin = "https://" + urlsplit(base).netloc
    title = "రోజు 01: " + data["title"]
    trail = breadcrumbs(canonical, [
        ("ముఖపుట", origin + "/"),
        (PILOT_PROGRAMMES[config["id"]], base),
        ("రోజు 01", canonical),
    ])
    page = {"@type": "WebPage", "@id": canonical, "url": canonical, "name": title,
            "description": description, "inLanguage": "te",
            "breadcrumb": {"@id": trail["@id"]}, "isPartOf": {"@id": base}}
    article = {"@type": "Article", "@id": canonical + "#article", "headline": title,
               "description": description, "inLanguage": "te",
               "mainEntityOfPage": {"@id": canonical},
               "publisher": {"@type": "Organization", "name": "GyanGem", "url": origin + "/"}}
    return json_ld(page, article, trail)


# Update the selector in the existing dashboard's synchronous reading-state
# lifecycle. Do not alter the state, fetch, selected section, or any other day.
DASHBOARD_UPDATE = """
  const languageBar=document.getElementById("gg-dashboard-language");
  if(languageBar){
   languageBar.hidden=selectedDay!==1;
   if(selectedDay===1){
    const refs=new Set(readingProjection?.tabs[selectedSection]||[]);
    const part=dayData?.parts?.find(p=>p.subsections.some(s=>s.blocks.some(b=>refs.has(b.id))));
    const anchor=part ? "#part-"+encodeURIComponent(part.number) : "";
    languageBar.querySelectorAll("a[data-gg-language-page]").forEach(a=>{
     a.href=a.dataset.ggLanguagePage+anchor;
    });
   }
  }
"""
