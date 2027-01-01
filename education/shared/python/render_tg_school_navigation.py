"""Render TG School Subjects directory and student dashboard shells.

The already-reviewed pilot educational body is imported unchanged from the
original pinned proof. The catalogue contains bibliographic title metadata only;
pending entries never create a study lesson route.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
from html import escape
import re
from tempfile import TemporaryDirectory
from gyangem_education.html_rendering import render_document_metadata, reading_css
from gyangem_education.site_brand import STYLESHEET, compact_brand_markup
from gyangem_education.seo import json_ld, breadcrumbs as seo_breadcrumbs
import render_student_corner as approved

BASE = approved.BASE  # preserve every published bookmark and canonical URL
DOMAIN = approved.DOMAIN
NAME = "TG School Subjects"
NAV_VERSION = "20270101-1"
SCHOOL_NAV_VERSION = "20270101-2"
SECTIONS = approved.SECTIONS
LABELS = approved.LABELS

def a(href, text, cls="", current=False, extra=""):
    attrs = (' class="'+cls+'"') if cls else ''
    if current: attrs += ' aria-current="page"'
    return f'<a href="{escape(href,quote=True)}"{attrs}{extra}>{escape(text)}</a>'

def classpath(n):
    return BASE + f"class-{n}/"

def subjectpath(n, subject):
    return classpath(n) + subject["id"] + "/"

def selection_group(kind, nav, selected):
    """Keep the next unselected navigation level open until the reader chooses it."""
    label = "classes" if kind == "classes" else "subjects"
    panel_id = "school-" + kind + "-panel"
    auto = "true" if selected else "false"
    return (f'<div class="school-selection" data-school-selection="{kind}" data-auto-collapse="{auto}">'
            f'<button type="button" class="gg-sidebar-toggle school-selection-toggle" aria-controls="{panel_id}" '
            f'aria-expanded="true" data-hide-label="Hide {label}" data-show-label="Show {label}" hidden>Hide {label}</button>'
            f'<div id="{panel_id}" class="school-selection-panel"><div class="school-selection-content">'
            + nav + '</div></div></div>')

def classes_bar(cat, active=None):
    nav = '<nav class="school-select school-classes" aria-label="Choose class">'+''.join(
        a(classpath(g["class"]),f'Class {g["class"]}',"school-button",g["class"]==active)
        for g in cat["classes"])+'</nav>'
    return selection_group("classes", nav, active is not None)

def subject_bar(grade, active=None):
    n=grade["class"]
    nav = '<nav class="school-select school-subjects" aria-label="Choose subject">'+''.join(
        a(subjectpath(n,s),s["name"],"school-button",s["id"]==active)
        for s in grade["subjects"])+'</nav>'
    return selection_group("subjects", nav, active is not None)

def trail(levels,lang="en"):
    return ('<nav class="crumb" aria-label="'+("Breadcrumb" if lang=="en" else "విభాగాల మార్గం")+'">'+
        " › ".join(a(p,t) for p,t in levels)+'</nav>')

def shell(route,title,description,body,levels,lang="en",indexed=True,alternate=()):
    canonical=DOMAIN+route
    lesson=any(path == route and code != "x-default" for code, path in alternate)
    meta=render_document_metadata(title+" | GyanGem",description,canonical,og_type="article" if lesson else "website")
    if not indexed:meta=re.sub(r'<meta name="robots"[^>]+>','<meta name="robots" content="noindex,follow">',meta)
    crumbs=[(text,DOMAIN+path) for path,text in levels]
    if levels[-1][0]!=route:crumbs.append((title,canonical))
    schema=seo_breadcrumbs(canonical,crumbs)
    page={"@type":"WebPage" if lesson else "CollectionPage","@id":canonical,"url":canonical,
          "name":title,"description":description,"inLanguage":lang,"breadcrumb":{"@id":schema["@id"]},
          "isPartOf":{"@id":DOMAIN+BASE} if lesson else {"@type":"WebSite","@id":DOMAIN+"/#website","url":DOMAIN+"/","name":"GyanGem"}}
    nodes=[page,schema]
    if lesson:nodes.insert(1,{"@type":"Article","@id":canonical+"#article","headline":title,"description":description,
                              "inLanguage":lang,"mainEntityOfPage":{"@id":canonical},
                              "publisher":{"@type":"Organization","name":"GyanGem","url":DOMAIN+"/"}})
    alt=''.join(f'<link rel="alternate" hreflang="{l}" href="{DOMAIN+p}">\n' for l,p in alternate)
    header='<header class="school-header"><a class="brand" href="/" aria-label="GyanGem.com home">'+compact_brand_markup()+'</a><nav aria-label="Site navigation">'+a("/","Home")+a(BASE,NAME)+'</nav></header>'
    assets=(STYLESHEET+'<link rel="stylesheet" href="/assets/site-protection.css">\n<script defer src="/assets/site-protection.js"></script>\n'+
        f'<link rel="stylesheet" href="/education/shared/assets/study-navigation.css?v={NAV_VERSION}">\n<script defer src="/education/shared/assets/study-navigation.js?v={NAV_VERSION}"></script>\n'+
        f'<link rel="stylesheet" href="{BASE}student-corner.css?v={SCHOOL_NAV_VERSION}">\n<script defer src="{BASE}tg-school-navigation.js?v={SCHOOL_NAV_VERSION}"></script>\n')
    top='<button type="button" id="gg-back-to-top" class="gg-back-to-top" aria-label="Go to top" hidden><span aria-hidden="true">↑</span> Top</button>'
    return ('<!doctype html>\n<html lang="'+lang+'"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'+meta+'\n'+json_ld(*nodes)+'\n'+alt+assets+
            '<style>'+reading_css(True)+'</style></head><body class="school-page">'+header+'<main id="main" class="reading-normalized">'+body+'</main><footer class="school-footer">'+a(BASE,NAME)+' · '+a("/","Home")+'</footer>'+top+'</body></html>\n')

def chapter_title(x, subject):
    prefix="Unit" if subject=="english" else "Lesson" if subject in ("telugu","hindi") else "Chapter"
    return (prefix+" "+str(x["number"])+": ") if x["number"] is not None else ""

def chapter_row(x,subject,variant,current=None):
    number=chapter_title(x,subject)
    label=escape(x["title"])
    lang="te" if variant=="te" or subject=="telugu" else "hi" if subject=="hindi" else "en" if variant in ("en","native") else ""
    la=(' lang="'+lang+'"') if lang else ""
    text=('<span class="gg-day-number">'+escape(number.rstrip(': '))+'</span>' if number else '')+'<span class="gg-day-topic"'+la+'>'+label+'</span>'
    if x["status"]=="available":
        return '<a class="day-button school-chapter available" href="'+escape(x["url"],quote=True)+'"'+(' aria-current="page"' if x["url"]==current else '')+'>'+text+'<span class="chapter-status">Available</span></a>'
    return '<button class="day-button school-chapter coming-soon" type="button" disabled>'+text+'<span class="chapter-status">Coming soon</span></button>'

def variant_group(v,subject,current=None):
    contents=''
    if v.get("note"):contents+='<p class="edition-note">'+escape(v["note"])+'</p>'
    items=v["items"]; status=v["titleStatus"]
    if not items:contents+='<p class="pending-title">Lesson titles pending verification</p>'
    else:
        last=None
        for x in items:
            part=x.get("editionPart")
            if part is not None and part!=last:contents+='<h4 class="school-part">Part '+str(part)+'</h4>';last=part
            contents+=chapter_row(x,subject,v["id"],current)
        if status=="partial":contents+='<p class="pending-title">Remaining lesson titles pending verification</p>'
    return '<section class="school-edition" id="edition-'+escape(v["id"])+'" data-school-edition="'+escape(v["id"])+'"><h3>'+escape(v["label"])+'</h3>'+contents+'</section>'

def chapter_panel(subject,current=None,chosen=None):
    variants=subject["variants"]
    if chosen:
        variants=[v for v in variants if v["id"]==chosen]
        assert len(variants)==1
    tabs=''
    if len(variants)>1:
        tabs='<nav class="school-select edition-select" aria-label="Choose textbook or course">'+''.join(
            a('#edition-'+v["id"],v["label"],"school-button",i==0,' data-school-variant="'+escape(v["id"])+'"')
            for i,v in enumerate(variants))+'</nav>'
    return ('<aside id="gg-days-panel" class="panel days-panel" aria-labelledby="chaptersTitle"><h2 class="panel-title" id="chaptersTitle">Chapters</h2>'+
            tabs+'<div class="days-list">'+''.join(variant_group(v,subject['id'],current) for v in variants)+'</div></aside>')

def dashboard(left,right):
    return ('<div class="gg-study-toolbar"><button type="button" id="gg-sidebar-toggle" class="gg-sidebar-toggle" aria-controls="gg-days-panel" aria-expanded="true" data-hide-label="Hide chapters" data-show-label="Show chapters" hidden>Hide chapters</button></div>'+
            '<div class="dashboard gg-sidebar-enabled school-dashboard">'+left+'<div class="content-column school-content">'+right+'</div></div>')

def study_controls(lang):
    return '<nav class="study-nav school-section-select" aria-label="'+("Study sections" if lang=="en" else "అభ్యాస విభాగాలు")+'">'+''.join(
        a('#'+key,label,"section-button",i==0,' data-school-section="'+key+'"') for i,(key,label) in enumerate(zip(SECTIONS,LABELS[lang])))+'</nav>'

def check_catalogue(cat):
    assert [g["class"] for g in cat["classes"]]==[6,7,8,9,10]
    urls=[]
    for g in cat["classes"]:
        assert len(set(s["id"] for s in g["subjects"]))==len(g["subjects"])
        for s in g["subjects"]:
            for v in s["variants"]:
                assert v["titleStatus"] in ("verified","partial","pending")
                assert v["titleStatus"]!="pending" or not v["items"]
                for x in v["items"]:
                    if x["status"]=="available":urls.append(x["url"])
                    else:assert x["status"]=="coming-soon" and "url" not in x
    assert len(urls)==4 and len(set(urls))==4

def build(proof,catalogue,out):
    cat=json.loads(catalogue.read_text());check_catalogue(cat);pages={}
    home=[("/","Home"),(BASE,NAME)]
    rootbody=(trail(home)+'<h1>'+NAME+'</h1><p class="page-summary">Telangana school study resources · Classes 6–10 · 2026–27</p>'+classes_bar(cat)+
        '<p class="school-inventory-note">Chapter titles appear only when verified. Content marked Coming soon is not yet published; pending titles are not guessed.</p>')
    pages[BASE]=shell(BASE,NAME+" – Telangana Classes 6–10","Telangana Class 6–10 school subjects, with verified Class 7 Mathematics pilot chapters in English and Telugu.",rootbody,home)
    with TemporaryDirectory() as tmp:
        seed=Path(tmp)/"approved";approved.build(proof,seed)  # existing exact educational source path
        for g in cat["classes"]:
            n=g["class"];cl=classpath(n);clevels=home+[(cl,f"Class {n}")]
            grid=classes_bar(cat,n)+subject_bar(g)
            body=trail(clevels)+f'<h1>Class {n}</h1><p class="page-summary">Choose a subject</p>'+grid+'<p class="school-inventory-note">Subjects shown reflect the selected GyanGem curriculum scope; language variants and textbook editions remain distinct.</p>'
            pages[cl]=shell(cl,f"Telangana Class {n} study subjects",f"Browse the Class {n} school subject and verified textbook-title inventory.",body,clevels,indexed=n==7)
            for subject in g["subjects"]:
                path=subjectpath(n,subject);levels=clevels+[(path,subject["name"])]
                current=n==7 and subject["id"]=="mathematics"
                intro=trail(levels)+f'<h1>Class {n} {escape(subject["name"])}</h1>'+classes_bar(cat,n)+subject_bar(g,subject["id"])
                note='<section class="panel school-study-panel"><h2>Select a chapter</h2><p>Choose an available chapter from the chapter list to read the notes and practice questions.</p><p class="school-inventory-note">Unfinished lessons are marked Coming soon. Unverified title lists remain pending.</p></section>' if current else '<section class="panel school-study-panel"><h2>Coming soon</h2><p>Study material is not yet published. Verified textbook titles are shown separately from pending editions.</p></section>'
                body=intro+dashboard(chapter_panel(subject),note)
                pages[path]=shell(path,f"Class {n} {subject['name']} – Telangana",f"Browse Class {n} {subject['name']} chapter titles and study availability.",body,levels,indexed=current)
                if not current:continue
                # Preserve the existing two medium chooser routes and direct study URLs.
                for chapter,(en,te) in enumerate(approved.LESSONS,1):
                    base=path+f"lesson-{chapter:02d}/";cpath=base.removeprefix(BASE)
                    lv=levels+[(base,f"Chapter {chapter}")]
                    cbody=trail(lv)+f'<h1>Chapter {chapter}: {escape(en)}</h1><p lang="te">{escape(te)}</p>'+classes_bar(cat,n)+subject_bar(g,subject["id"])+'<nav class="school-select" aria-label="Language medium">'+a(base+"en/","English Medium","school-button")+a(base+"te/","తెలుగు మాధ్యమం","school-button",extra=' lang="te"')+'</nav>'
                    pages[base]=shell(base,f"Class 7 Mathematics Chapter {chapter} – {en}",f"Choose English or Telugu medium for Class 7 Mathematics Chapter {chapter}: {en} ({te}).",cbody,lv,alternate=(("en-IN",base+"en/"),("te-IN",base+"te/"),("x-default",base)))
                    for lang,name in (("en",en),("te",te)):
                        route=base+lang+"/"; source=(seed/cpath/lang/"index.html").read_text()
                        start=source.index('<section id="master_notes"');end=source.rindex("</main>")
                        sect=source[start:end]
                        assert tuple(re.findall(r'<section id="([^"]+)"',sect))==SECTIONS
                        heading=(f"Chapter {chapter}: " if lang=="en" else f"పాఠం {chapter}: ")+name
                        choices='<nav class="mediums school-select" aria-label="Language medium">'+''.join(
                            a(base+l+"/",label,"school-button",l==lang,extra=f' lang="{l}" hreflang="{l}-IN"')
                            for l,label in (("en","English Medium"),("te","తెలుగు మాధ్యమం")))+'</nav>'
                        content='<section class="panel school-study-panel"><div class="current-day"><h2>'+escape(heading)+'</h2></div>'+choices+study_controls(lang)+'<div class="reading-body">'+sect+'</div></section>'
                        body=trail(lv,lang)+'<h1>'+escape(heading)+'</h1>'+classes_bar(cat,n)+subject_bar(g,subject["id"])+dashboard(chapter_panel(subject,route,lang),content)
                        desc=(f"Telangana Class 7 Mathematics Chapter {chapter}, {name}: comprehensive notes, MCQs, fill in the blanks, revision and a lesson test." if lang=="en" else f"తెలంగాణ 7వ తరగతి గణితం పాఠం {chapter}: {name}. సమగ్ర గమనికలు, బహుళైచ్ఛిక ప్రశ్నలు, ఖాళీల పూరణ, పునశ్చరణ మరియు పరీక్ష.")
                        pages[route]=shell(route,heading+(" – Class 7 Mathematics" if lang=="en" else " – 7వ తరగతి గణితం"),desc,body,lv,lang,True,(("en-IN",base+"en/"),("te-IN",base+"te/"),("x-default",base)))
    assert len(pages)==47,len(pages)
    for route,page in pages.items():
        out_file=out/route.removeprefix(BASE)/"index.html";out_file.parent.mkdir(parents=True,exist_ok=True);out_file.write_text(page,encoding="utf-8")
    return pages

def main():
    p=ArgumentParser(description=__doc__);p.add_argument("--proof",required=True,type=Path);p.add_argument("--catalogue",required=True,type=Path);p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    if args.out.exists() and list(args.out.iterdir()):p.error("--out must be empty")
    for route in build(args.proof,args.catalogue,args.out):print(route)
if __name__=="__main__":main()
