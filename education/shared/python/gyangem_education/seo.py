"""Search metadata for published day-based education pages only.

Derive names and navigation from the validated programme and lesson, not from
guessed keywords, unpublished routes, or a claim that Google has indexed them.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .html_rendering import esc, render_document_metadata


_CS_DETAILS = json.loads(Path(__file__).with_name("computer_science_seo.json").read_text(encoding="utf-8"))
_CS_TITLES = {
    "Digital Logic and Computer Hardware": "Boolean Algebra, Logic Gates & Digital Logic",
    "Data Science and Statistical Computing; Machine Learning Classification": "Data Science & Machine Learning Classification",
    "Emerging Technologies in Computer Science": "Emerging Technologies: IoT, Blockchain & Quantum Computing",
    "Integrated Revision, Practical Consolidation and Examination Preparation": "Computer Science Revision & Exam Preparation",
}
_PROGRAMMES = {
    "dyeo": ("DyEO", "Deputy Educational Officer (DyEO) exam"),
    "telangana-studies": ("Telangana Studies", "Telangana Studies exam preparation"),
    "computer-science": ("Computer Science", "Computer Science Degree Lecturer exam"),
    "hindi-sahitya": ("हिंदी साहित्य", "हिंदी साहित्य"),
}


def clean(value):
    return " ".join(str(value or "").split())


def programme_names(config):
    name = clean(config["displayName"])
    return _PROGRAMMES.get(config["id"], (name, name))


def page_language(config):
    return config.get("language", "en")


def day_metadata(data, config):
    subject, search_context = programme_names(config)
    day, count = data["day"], config["navigation"]["dayCount"]
    topic = clean(data["title"])
    is_cs = config["id"] == "computer-science"
    title_topic = _CS_TITLES.get(topic, topic) if is_cs else topic
    title_subject = subject
    # The topic comes first; avoid redundant subject words and do not cut a
    # technical term mid-phrase just to meet an arbitrary character limit.
    if subject.casefold() in title_topic.casefold():
        title_subject = ""
    elif config["id"] == "telangana-studies" and "telangana" in title_topic.casefold():
        title_subject = ""
    elif is_cs and len(title_topic) > 44:
        title_subject = "CS"
    hindi = page_language(config).split("-")[0] == "hi"
    day_label = f"दिन {day:02d}" if hindi else f"Day {day:02d}"
    label = " ".join(filter(None, (title_subject, day_label)))
    title = f"{title_topic} – {label} | GyanGem"
    if hindi:
        description = f"{topic} — {subject} के {count}-दिवसीय अध्ययन कार्यक्रम का दिन {day:02d}।"
        return title, description

    details = _CS_DETAILS.get(topic) if is_cs else None
    if details:
        # These specific descriptions are reviewed against the published CS
        # syllabus and lesson. Renaming a lesson falls back to its current title.
        description = f"Day {day:02d} of Computer Science Degree Lecturer preparation: {details}."
    else:
        if config["id"] == "telangana-studies":
            context = "Telangana Studies"
        elif config["id"] == "dyeo":
            context = "DyEO exam preparation"
        elif is_cs:
            context = "Computer Science Degree Lecturer preparation"
        else:
            context = search_context
        description = f"{topic}. Day {day:02d} of the {count}-day {context} programme."
    # Do not advertise previous-year questions or a mock test on a page where
    # only ordinary study/practice material is present. Add verified features
    # only where they fit naturally and where the source exposes those tabs.
    tabs = data.get("tabs", {})
    has = lambda key: bool(tabs.get(key, {}).get("blockRefs"))
    extra = []
    if has("master-notes"):
        extra.append("Study notes")
    if has("mcq-practice"):
        extra.append("MCQs")
    elif has("analytical-questions"):
        extra.append("practice questions")
    if has("revision-points"):
        extra.append("revision")
    if extra:
        feature = ", ".join(extra) + "." if len(extra) > 1 else extra[0] + "."
        if len(description) + len(feature) + 1 <= 160:
            description += " " + feature
    return title, description


def dashboard_metadata(config):
    count = config["navigation"]["dayCount"]
    subject, _ = programme_names(config)
    if config["id"] == "computer-science":
        return (f"Computer Science Degree Lecturer Exam: {count}-Day Study Plan | GyanGem",
                f"Prepare for the Computer Science Degree Lecturer exam with {count} days of study notes, MCQs, worked examples and revision organized by day.")
    if config["id"] == "dyeo":
        return (f"DyEO Exam Preparation: {count}-Day Study Plan | GyanGem",
                f"Prepare for the Deputy Educational Officer (DyEO) exam with {count} days of study notes, practice questions and revision organized by day.")
    if config["id"] == "telangana-studies":
        return (f"Telangana Studies: {count}-Day Exam Preparation | GyanGem",
                f"Study Telangana history, geography, the statehood movement, culture and heritage with {count} days of notes, practice questions and revision.")
    if page_language(config).split("-")[0] == "hi":
        return (f"{subject}: {count}-दिवसीय अध्ययन योजना, नोट्स व MCQ | GyanGem",
                f"{subject} के {count} दिनों में विस्तृत नोट्स, प्रश्नोत्तर, बहुविकल्पीय प्रश्न और पुनरावृत्ति बिंदु दिनवार पढ़ें।")
    return f"{subject}: {count}-Day Study Plan | GyanGem", clean(config["description"])


def syllabus_metadata(config):
    count = config["navigation"]["dayCount"]
    subject, _ = programme_names(config)
    if config["id"] == "computer-science":
        return (f"Computer Science Degree Lecturer: {count}-Day Syllabus | GyanGem",
                f"Browse the {count}-day Computer Science syllabus covering programming, data structures, databases, networks, AI, machine learning and other core topics.")
    if config["id"] == "dyeo":
        return (f"DyEO Exam Preparation: {count}-Day Syllabus | GyanGem",
                f"Browse the {count}-day DyEO preparation syllabus covering educational psychology, pedagogy, research, school administration and educational management.")
    if page_language(config).split("-")[0] == "hi":
        return (f"{subject}: {count}-दिवसीय पाठ्यक्रम | GyanGem",
                f"{subject} का {count}-दिवसीय पाठ्यक्रम, दिनवार विषय और प्रकाशित पाठ।")
    return (f"{subject}: {count}-Day Syllabus | GyanGem",
            f"Browse the {count}-day {subject} syllabus, with a day-wise topic list and links to published study pages.")


def json_ld(*nodes):
    payload = json.dumps({"@context": "https://schema.org", "@graph": nodes},
                         ensure_ascii=False, separators=(",", ":"))
    # Prevent even untrusted imported titles from closing a script element.
    payload = (payload.replace("<", r"\u003c").replace(">", r"\u003e")
               .replace("&", r"\u0026").replace("\u2028", r"\u2028").replace("\u2029", r"\u2029"))
    return f'<script type="application/ld+json">{payload}</script>'


def breadcrumbs(canonical, crumbs):
    return {"@type": "BreadcrumbList", "@id": canonical + "#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": pos, "name": name, "item": url}
                for pos, (name, url) in enumerate(crumbs, 1)
            ]}


def day_schema(data, config, base, canonical, description, breadcrumb_name):
    origin = "https://" + urlsplit(base).netloc
    day = data["day"]
    headline = f"Day {day:02d}: {clean(data['title'])}"
    trail = breadcrumbs(canonical, [
        ("Home", origin + "/"), (breadcrumb_name, base), (f"Day {day:02d}", canonical)
    ])
    page = {"@type": "WebPage", "@id": canonical, "url": canonical,
            "name": headline, "description": description, "inLanguage": page_language(config),
            "breadcrumb": {"@id": trail["@id"]}, "isPartOf": {"@id": base}}
    article = {"@type": "Article", "@id": canonical + "#article", "headline": headline,
               "description": description, "inLanguage": page_language(config),
               "mainEntityOfPage": {"@id": canonical},
               "publisher": {"@type": "Organization", "name": "GyanGem", "url": origin + "/"},
               "about": {"@type": "Thing", "name": clean(data["title"])}}
    return json_ld(page, article, trail)


def collection_schema(config, canonical, title, description, *, syllabus=False):
    origin = "https://" + urlsplit(canonical).netloc
    base = config["baseUrl"].rstrip("/") + "/"
    name = clean(config["displayName"])
    title = title.removesuffix(" | GyanGem")
    node = {"@type": "CollectionPage", "@id": canonical, "url": canonical,
            "name": title, "description": description, "inLanguage": page_language(config),
            "isPartOf": {"@id": base} if syllabus else
                        {"@type": "WebSite", "@id": origin + "/#website",
                         "url": origin + "/", "name": "GyanGem"}}
    trail_items = [("Home", origin + "/"), (name, base)]
    if syllabus:
        trail_items.append(("Syllabus", canonical))
    trail = breadcrumbs(canonical, trail_items)
    node["breadcrumb"] = {"@id": trail["@id"]}
    return json_ld(node, trail)


def replace_dashboard_metadata(html, config, base):
    title, description = dashboard_metadata(config)
    metadata = render_document_metadata(title, description, base, og_type="website")
    schema = collection_schema(config, base, title, description)
    # The original reference has one contiguous metadata block between the
    # viewport and style. Never scan or replace lesson text or script content.
    pattern = r'<meta name="description"[^>]*>.*?<title>[^<]*</title>'
    updated, count = re.subn(pattern, lambda _: metadata + "\n" + schema, html, count=1, flags=re.S)
    if count != 1:
        raise ValueError("Dashboard metadata block not found")
    return updated


DAY_NAV_CSS = '''
.gg-day-pagination{display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;margin:24px 0 0}
.gg-day-pagination a{display:block;max-width:100%;padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:#fffdf9;color:#72492f;overflow-wrap:anywhere;font-weight:650;text-decoration:none}
.gg-day-pagination a:hover{text-decoration:underline}
.gg-day-pagination .gg-next-day{margin-inline-start:auto}
'''


def adjacent_day_navigation(config, day):
    nav = config["navigation"]
    published = sorted(set(nav["publishedDays"]))
    index = published.index(day)
    links = []
    for offset, label, css, arrow in (
        (-1, "Previous day", "gg-previous-day", "←"),
        (1, "Next day", "gg-next-day", "→"),
    ):
        target = index + offset
        if not 0 <= target < len(published):
            continue
        number = published[target]
        route = nav["dayRoutePattern"].format(day=number)
        text = f"{arrow} {label}: Day {number:02d}" if offset < 0 else f"{label}: Day {number:02d} {arrow}"
        links.append(f'<a class="{css}" href="../{esc(route)}">{esc(text)}</a>')
    return '<nav class="gg-day-pagination" aria-label="Adjacent study days">' + "".join(links) + "</nav>" if links else ""
