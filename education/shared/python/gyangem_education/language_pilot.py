"""Approved Telugu locales and review-only routes for the two programmes."""
from urllib.parse import urlsplit

from .html_rendering import esc
from .seo import breadcrumbs, json_ld

PILOT_PROGRAMMES = {"dyeo": "ఉప విద్యాధికారి (DyEO)", "telangana-studies": "తెలంగాణ అధ్యయనం"}
CSS = '<link rel="stylesheet" href="/education/shared/assets/study-language.css">\n'
JS = '<script src="/education/shared/assets/study-language.js" defer></script>\n'


def locale_days(config):
    """Return separate explicitly approved and review-only day sets."""
    if config.get("id") not in PILOT_PROGRAMMES:
        return (), ()
    nav = config.get("navigation", {})
    settings = config.get("extensions", {}).get("academicTelugu", {})
    if not isinstance(settings, dict):
        raise ValueError("Invalid academic Telugu settings")
    def checked(key):
        days = settings.get(key, [])
        if not isinstance(days, list) or any(type(day) is not int or day not in nav.get("publishedDays", []) for day in days):
            raise ValueError("Telugu days must be explicitly listed published English days")
        if len(days) != len(set(days)):
            raise ValueError("Duplicate Telugu day")
        return tuple(sorted(days))
    approved, review = checked("publishedDays"), checked("reviewDays")
    if set(approved) & set(review):
        raise ValueError("A Telugu lesson cannot be both published and review-only")
    return approved, review


def enabled_days(config):
    approved, review = locale_days(config)
    return tuple(sorted(approved + review))


def enabled(config, day=1):
    return type(day) is int and day in enabled_days(config)


def indexable(config, day):
    return type(day) is int and day in locale_days(config)[0]


def alternates(english_url):
    return (f'<link rel="alternate" hreflang="en" href="{esc(english_url)}">\n'
            f'<link rel="alternate" hreflang="te" href="{esc(english_url + "te/")}">\n')


def toolbar(base, language="en", *, day=1, dashboard_config=None):
    path = urlsplit(base).path.rstrip("/") + "/"
    links = []
    for lang, label, route in (("en", "English", path), ("te", "తెలుగు", path + "te/")):
        current = ' aria-current="page"' if lang == language else ""
        links.append(f'<a href="{esc(route)}" data-gg-language-page="{esc(route)}" lang="{lang}" hreflang="{lang}"{current}>{label}</a>')
    extra = ""
    if dashboard_config is not None:
        programme_path = urlsplit(dashboard_config["baseUrl"]).path.rstrip("/") + "/"
        days = enabled_days(dashboard_config)
        extra = (f' id="gg-dashboard-language" data-gg-language-days="{",".join(map(str, days))}"'
                 f' data-gg-programme-path="{esc(programme_path)}"'
                 + (' hidden' if day not in days else ''))
    label = "భాష" if language == "te" else "Language"
    return (f'<nav class="gg-language-toolbar"{extra} aria-label="{label}">'
            f'<span data-gg-language-day>{label} · {"రోజు" if language == "te" else "Day"} {day:02d}</span>'
            f'<div class="gg-language-options">{"".join(links)}</div></nav>')


def telugu_adjacent(config, day, base):
    """Link to Telugu counterparts only when explicitly approved or in review."""
    published = sorted(set(config["navigation"]["publishedDays"]))
    pos = published.index(day)
    items = []
    for offset, css, prefix, suffix in ((-1, "gg-previous-day", "← ", ""), (1, "gg-next-day", "", " →")):
        target = pos + offset
        if not 0 <= target < len(published):
            continue
        number = published[target]
        route = base + config["navigation"]["dayRoutePattern"].format(day=number)
        has_te = enabled(config, number)
        if has_te:
            route += "te/"
        note = "" if has_te else " (English)"
        items.append(f'<a class="{css}" href="{esc(route)}">{prefix}రోజు {number:02d}{note}{suffix}</a>')
    return '<nav class="gg-day-pagination" aria-label="ఇతర అధ్యయన రోజులు">' + "".join(items) + "</nav>" if items else ""


def telugu_schema(data, config, base, canonical, description):
    origin = "https://" + urlsplit(base).netloc
    day = data["day"]
    title = f"రోజు {day:02d}: " + data["title"]
    trail = breadcrumbs(canonical, [
        ("ముఖపుట", origin + "/"),
        (PILOT_PROGRAMMES[config["id"]], base),
        (f"రోజు {day:02d}", canonical),
    ])
    page = {"@type": "WebPage", "@id": canonical, "url": canonical, "name": title,
            "description": description, "inLanguage": "te",
            "breadcrumb": {"@id": trail["@id"]}, "isPartOf": {"@id": base}}
    article = {"@type": "Article", "@id": canonical + "#article", "headline": title,
               "description": description, "inLanguage": "te",
               "mainEntityOfPage": {"@id": canonical},
               "publisher": {"@type": "Organization", "name": "GyanGem", "url": origin + "/"}}
    return json_ld(page, article, trail)


# Update only the selector. Do not alter the reading state, fetch, or other days.
DASHBOARD_UPDATE = """
  const languageBar=document.getElementById("gg-dashboard-language");
  if(languageBar){
   const available=languageBar.dataset.ggLanguageDays.split(",").map(Number).includes(selectedDay);
   languageBar.hidden=!available;
   if(available){
    const number=String(selectedDay).padStart(2,"0");
    languageBar.querySelector("[data-gg-language-day]").textContent="Language · Day "+number;
    const route=languageBar.dataset.ggProgrammePath+"day-"+number+"/";
    const refs=new Set(readingProjection?.tabs[selectedSection]||[]);
    const part=dayData?.parts?.find(p=>p.subsections.some(s=>s.blocks.some(b=>refs.has(b.id))));
    const anchor=part ? "#part-"+encodeURIComponent(part.number) : "";
    languageBar.querySelectorAll("a[data-gg-language-page]").forEach(a=>{
     a.dataset.ggLanguagePage=route+(a.lang==="te"?"te/":"");
     a.href=a.dataset.ggLanguagePage+anchor;
    });
   }
  }
"""
