#!/usr/bin/env python3
"""Generate a portable, fully static academic site from content/site.json."""
import json, html, pathlib, shutil, os, re, sys, base64, mimetypes
from xml.sax.saxutils import escape as xesc
from urllib.parse import urlparse
from datetime import datetime
import hashlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
D = json.loads((ROOT/'content/site.json').read_text())
BASE = os.environ.get('SITE_URL',D['base_url']).rstrip('/')
assert BASE.startswith('https://'), 'Set a real HTTPS deployment URL'
OUT=ROOT/'docs'
if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir()
shutil.copytree(ROOT/'assets',OUT/'assets')
# Fingerprinted stylesheet avoids stale CDN/browser copies on updated pages.
STYLE_HASH=hashlib.sha256((ROOT/'assets/style.css').read_bytes()).hexdigest()[:12]
STYLE_VERSIONED=f'style-{STYLE_HASH}.css'
shutil.copy2(ROOT/'assets/style.css',OUT/'assets'/STYLE_VERSIONED)
(OUT/'.nojekyll').touch()
# Preserve public search-engine ownership verification files across builds.
for verification_file in (ROOT/'verification').glob('google*.html'):
    shutil.copy2(verification_file, OUT/verification_file.name)
E=lambda x: html.escape(str(x),quote=True)
def url(path=''): return BASE+'/'+path
def a(link,label,cls=''): return f'<a href="{E(link)}"'+(f' class="{cls}"' if cls else '')+f'>{E(label)}</a>'
def href(current,target): return ('../'*current.count('/') + target) or './'
def link(current,target,label,cls=''): return a(href(current,target),label,cls)
def button(current,target,label,kind=''):return link(current,target,label,'button '+kind)
def sec(body,cls='',id=''): return f'<section class="section {cls}"'+(f' id="{id}"' if id else '')+f'><div class="wrap">{body}</div></section>'
def intro(title,desc,current, parent=None):
    crumb=''
    if parent: crumb=f'<div class="crumbs">{link(current,"","Home")} / {link(current,"research/","Research")} / {E(title)}</div>'
    return f'<section class="page-intro"><div class="wrap">{crumb}<h1>{E(title)}</h1><p>{E(desc)}</p></div></section>'
def profiles(): return ''.join(a(p['url'],p['label']) for p in D['profiles'])
def heading(title,desc=''):return f'<div class="section-head"><h2>{E(title)}</h2>{f"<p>{E(desc)}</p>" if desc else ""}</div>'
NAV=[('about/','About'),('research/','Research'),('publications/','Publications'),('projects/','Projects'),('people/','People'),('insights/','Insights'),('contact/','Contact')]
P={p['id']:p for p in D['publications']}
T={t['slug']:t for t in D['themes']}
def nav(current):
    return ''.join(f'<a href="{href(current,p)}"'+(' aria-current="page"' if current==p else '')+(' class="contact-link"' if p=='contact/' else '')+f'>{label}</a>' for p,label in NAV)
def header(current):
    return f'<a class="skip" href="#main">Skip to content</a><header class="site-header"><div class="wrap header-inner"><a class="brand" href="{href(current,"")}"><span class="mark" aria-hidden="true">AB</span><span class="brand-name">AgriBio4Crops<small>Tan Boon Chin Lab</small></span></a><nav class="nav" aria-label="Main navigation">{nav(current)}</nav></div></header>'
def footer(current):
    return f'<footer class="footer"><div class="wrap"><div class="footer-main"><div><h2>AgriBio4Crops</h2><p>Tan Boon Chin Lab · Universiti Malaya</p><p>{a("mailto:"+D["email"],D["email"])}</p></div><nav aria-label="Footer navigation">{nav(current)}</nav></div><div class="fine"><span>© 2026 AgriBio4Crops</span><span>Plant science & biotechnology · Kuala Lumpur, Malaysia</span></div></div></footer>'
def pub_url(p):return p.get("url") or ("https://doi.org/"+p["doi"] if p.get("doi") else "")
def pub(p):
    target=pub_url(p)
    title=a(target,p["title"]) if target else E(p["title"])
    names=p.get("author_text") or ", ".join(p["authors"])
    journal=p.get("journal_details") or p["journal"]
    detail=a(target,("DOI: "+p["doi"] if p.get("doi") else ("Institutional record" if "umexpert.um.edu.my" in target else "Publisher record"))) if target else '<span>No DOI located</span>'
    if "resolver not confirmed" in p.get("doi_status",""):
        detail=a(target,"Institutional publication record")+f' · DOI reported by UM: {E(p["doi"])} (resolution not confirmed)' 
    if p.get("doi_scope"):detail+=" · "+E(p["doi_scope"])
    return f'<article class="pub-item" data-publication data-category="{E(p["category"])}" data-year="{p["year"]}" id="paper-{p["id"]}"><div class="pub-year">{p["year"]}</div><div><h3 class="pub-title">{title}</h3><p class="pub-meta">{E(names)}<br><em>{E(journal)}</em> · {E(p["type"])} · {E(p["category"])}</p><div class="pub-links">{detail}</div></div></article>'
def pubs(items):return '<div class="pub-list">'+''.join(pub(p) for p in items)+'</div>'
def research(current):
    return '<div class="research-grid">'+''.join(f'<article class="research-card"><h3>{link(current,"research/"+t["slug"]+"/",t["title"])}</h3><p>{E(t["short"])}</p>{link(current,"research/"+t["slug"]+"/","Research details","detail")}</article>' for t in D['themes'])+'</div>'
def project_list(current):
    return '<div class="list-cards">'+''.join(f'<article class="list-card" id="project-{p["theme"]}"><h3>{E(p["title"])}</h3><p>{E(p["text"])}</p>{link(current,"research/"+p["theme"]+"/","Related research theme")}</article>' for p in D['projects'])+'</div>'
def highlight(p,anchor=False):
    anchor_attr=f' id="insight-{p["id"]}"' if anchor else ""
    return f'<article class="highlight"{anchor_attr}><p class="meta">{p["year"]} · {E(p["journal"])}</p><h3>{E(p["title"])}</h3><p>{E(p["summary"])}</p>{a("https://doi.org/"+p["doi"],"Read the publication")}</article>'
def highlights(items,anchor=False):return '<div class="highlights">'+''.join(highlight(p,anchor) for p in items)+'</div>'
def picture(src,alt,w,h,current='',cls='',eager=False):
    rel='../'*current.count('/')
    priority=' fetchpriority="high"' if eager else ""
    return f'<img class="{cls}" src="{rel}{E(src)}" alt="{E(alt)}" width="{w}" height="{h}" loading="{"eager" if eager else "lazy"}" decoding="async"{priority}>'
def portrait(current='',eager=False):
    return picture(D["portrait"],"Assoc. Prof. Dr. Tan Boon Chin in a laboratory",462,308,current,"portrait",eager)
def research_figure(x,current):
    credit=a(x["source"],x["credit"])
    if x.get("license"):credit+=' · '+a(x["license"],x.get("license_label","License"))
    return f'<figure class="research-figure">{picture(x["src"],x["alt"],x["w"],x["h"],current)}<figcaption><strong>{E(x["caption"])}</strong><br>{credit}</figcaption></figure>'
def research_photos(theme,current):
    imgs=[x for x in D.get("research_images",[]) if x["theme"]==theme]
    if not imgs:return ""
    cards="".join(research_figure(x,current) for x in imgs)
    cls="figure-grid single" if len(imgs)==1 else "figure-grid"
    return f'<h2>Research in images</h2><div class="{cls}">'+cards+'</div>'
def research_theme_detail(t,current):
    imgs=[x for x in D.get("research_images",[]) if x["theme"]==t["slug"]]
    visual=research_figure(imgs[0],current) if imgs else ""
    approaches="".join('<li>'+E(v)+'</li>' for v in t["approaches"])
    return f'<article class="list-card theme-detail" id="theme-{t["slug"]}"><div class="theme-text"><h3>{E(t["title"])}</h3><p>{E(t["detail"])}</p><ul class="inline-list">{approaches}</ul></div>{visual}</article>'
def engagement(current='',limit=None):
    photos=D.get("engagement_photos",[])
    if limit is not None:
        photos=[x for x in photos if x.get("homepage",True)][:limit]
    else:
        photos=sorted(photos,key=lambda x:datetime.strptime(x["date"],"%d %B %Y"),reverse=True)
    def card(x):
        credit=x.get("credit","Photo: CEBAR, Universiti Malaya")
        credit_html=a(x["source"],credit) if x.get("source") else E(credit)
        if x.get("reference"):credit_html+=' · '+a(x["reference"],x.get("reference_label","More information"))
        images=[x]+x.get("additional_photos",[])
        visuals="".join(picture(y["src"],y["alt"],y["w"],y["h"],current) for y in images)
        pair=len(images)>1
        if pair:visuals=f'<div class="engagement-pair">{visuals}</div>'
        return f'<article class="engagement-card{" engagement-wide" if pair else ""}">{visuals}<div class="engagement-copy"><p class="meta">{E(x["date"])}</p><h3>{E(x["caption"])}</h3><p>{E(x["detail"])}</p><p class="credit">{credit_html}</p></div></article>'
    return '<div class="engagement-grid">'+''.join(card(x) for x in photos)+'</div>'
def profile_content(current=''):
    return f'<div class="split"><div class="textblock"><h2>Research profile</h2><p>{E(D["profile"])}</p><p>Our research connects mechanistic questions in plant science with agricultural and biotechnology applications.</p><div class="topic-links">{profiles()}</div></div><div class="stack"><figure class="profile-photo">{portrait(current)}<figcaption>Laboratory portrait · AgriBio4Crops</figcaption></figure><div class="profile-panel"><h3>Academic appointments & leadership</h3><ul class="inline-list">{"".join("<li>"+E(x)+"</li>" for x in D["appointments"])}</ul></div><div class="profile-panel"><h3>Education</h3><ul class="inline-list">{"".join("<li>"+E(x)+"</li>" for x in D["education"])}</ul></div></div></div>'
def publication_content(current):
    categories=sorted(set(p['category'] for p in D['publications']))
    years=sorted(set(p['year'] for p in D['publications']),reverse=True)
    controls='<div class="pub-toolbar"><label for="pub-search">Search publications<input type="search" id="pub-search" placeholder="Title, author, journal or year" data-publication-search></label><label for="pub-category">Research topic<select id="pub-category" data-publication-category><option value="">All topics</option>'+''.join(f'<option value="{E(c)}">{E(c)}</option>' for c in categories)+'</select></label><label for="pub-year">Year<select id="pub-year" data-publication-year><option value="">All years</option>'+''.join(f'<option value="{y}">{y}</option>' for y in years)+'</select></label></div><p class="count" data-publication-count role="status" aria-live="polite"></p>'
    return controls+pubs(D['publications'])+'<p class="count">Publication list reconciled with '+a('https://umexpert.um.edu.my/cv_dashboard_view.php?viewid=boonchin','UMExpert')+' and publisher or scholarly records. See '+a(D['profiles'][2]['url'],'Google Scholar')+' for further updates.</p>'
def team_content(current):
    data=D["people"]
    def card(m):
        img=m.get("photo")
        crop=m.get("crop","")
        picclass="personpic"+(" "+crop if crop else "")
        visual=f'<div class="{E(picclass)}">{picture(img["src"],img["alt"],img["w"],img["h"],current)}</div>' if img else ""
        role=f'<p class="people-role">{E(m["role"])}</p>' if m.get("role") else ""
        desc=f'<p>{E(m["description"])}</p>' if m.get("description") else ""
        profile=f'<p class="profilelink">{a(m["profile_url"],"Professional profile")}</p>' if m.get("profile_url") else ""
        return f'<article class="personcard{" hasphoto" if img else ""}">{visual}<div class="personcopy">{role}<h3>{E(m["name"])}</h3>{desc}{profile}</div></article>'
    def people_section(id,title,note,body,soft=False):
        return f'<section class="people-section{" soft" if soft else ""}" id="{id}"><div class="wrap">{heading(title,note)}{body}</div></section>'
    def grid(items,cls="people-grid"):return f'<div class="{cls}">'+''.join(card(m) for m in items)+'</div>'
    def roster(rows):
        return '<ul class="roster">'+''.join(f'<li><strong>{E(n)}</strong><span>{E(label)}</span></li>' for n,label in rows)+'</ul>'
    navs=[("leadership","Research team"),("gallery","Lab group photos"),("phd","PhD students"),("masters","Master’s supervision"),("alumni","Alumni"),("interns","Interns")]
    innernav='<div class="wrap"><nav class="people-nav" aria-label="People sections">'+''.join(a("#"+i,t) for i,t in navs)+'</nav></div>'
    pi=f'<article class="pi-card"><div class="pi-pic">{picture(D["portrait"],D["display_name"],462,308,current)}</div><div><p class="eyebrow">Principal investigator</p><h3>{E(D["display_name"])}</h3><p>Director, Centre for Research in Biotechnology for Agriculture (CEBAR), Universiti Malaya</p><p>Plant molecular biology, crop resilience, plant biotechnology and molecular farming.</p><p>{link(current,"about/","Academic profile")}</p></div></article>'
    research=people_section("leadership","Research team","Principal investigator and postdoctoral researchers.",pi+grid(data["postdocs"],"postdoc-row"))
    gallery='<div class="group-gallery">'+''.join(f'<figure class="group-photo{" featured-group" if i==0 else ""}">{picture(m["src"],m["alt"],m["w"],m["h"],current)}</figure>' for i,m in enumerate(data["group_photos"]))+'</div>'
    photos=people_section("gallery","Lab group photos","",gallery,True)
    students=data["students"]
    phd=people_section("phd","PhD students","",grid([dict(name=m["name"],role="PhD",description="Active student"+(" · Registered at "+m["institution"] if m.get("institution") else "")) for m in students if m["degree"]=="PhD" and m["status"]=="Current student"]),True)
    master_current=[dict(name=m["name"],role="Master’s",description="Active student") for m in students if m["degree"]=="Master’s" and m["status"]=="Current student"]
    master_previous=[dict(name=m["name"],role="Master’s",description=m.get("historical_note","Previously listed candidate")) for m in students if m["degree"]=="Master’s" and m["status"] not in ("Current student","Graduated")]
    masters=people_section("masters","Master’s supervision","Current and previously listed Master’s candidates.",grid(master_current+master_previous))
    featured_names={m["name"].removeprefix("Dr. ") for m in data["featured_alumni"]}
    postdoc_alumni={m["name"].removeprefix("Dr. ") for m in data["postdocs"] if "alumnus" in m["role"]}
    other_phd=[(m["name"],"PhD · Graduated") for m in students if m["degree"]=="PhD" and m["status"]=="Graduated" and m["name"] not in featured_names|postdoc_alumni]
    other_phd.extend((n,"PhD · Postdoctoral Fellow") for n in sorted(postdoc_alumni))
    alumni=people_section("alumni","Alumni","",grid(data["featured_alumni"],"people-grid alumni-featured")+'<h3 class="roster-heading">PhD graduates</h3>'+roster(other_phd)+'<h3 class="roster-heading">Master’s graduates</h3>'+roster([(m["name"],"Master’s · Graduated") for m in students if m["degree"]=="Master’s" and m["status"]=="Graduated"]),True)
    interns=people_section("interns","Internship students","",roster([(m["name"],m["affiliation"]) for m in data["interns"]]))
    return innernav+research+photos+phd+masters+alumni+interns

def contact_content():
    return f'<div class="split"><div class="textblock"><h2>Research collaborations</h2><p>We welcome enquiries from researchers, universities and industry partners interested in plant stress biology, crop biotechnology, plant molecular farming and sustainable agriculture.</p><h3>Prospective postgraduate students</h3><p>Send a brief introduction, your academic background, research interests and a CV. Research opportunities and funding are subject to availability; please enquire before applying.</p></div><div class="profile-panel"><h3>Contact Dr Tan Boon Chin</h3><p>{E(D["affiliation"])}</p><p>Kuala Lumpur, Malaysia</p><div class="actions">{a("mailto:"+D["email"],D["email"],"button")}</div><div class="topic-links" style="margin-top:1.2rem">{profiles()}</div></div></div>'
def home():
    current=''
    panel=f'<aside class="hero-portrait" aria-label="Academic portrait"><figure>{portrait(current,True)}<figcaption>Dr Tan Boon Chin · Plant biotechnology research</figcaption></figure><div class="focus-panel"><p class="focus-label">Research focus</p><h2>From molecular mechanisms to resilient crops.</h2>'+''.join(link(current,'research/'+t['slug']+'/',t['title']) for t in D['themes'][:3])+'</div></aside>'
    hero=f'<section class="hero"><div class="wrap hero-layout"><div><p class="eyebrow">Plant science & biotechnology</p><h1>Plant biotechnology for resilient crops.</h1><p class="person">{E(D["display_name"])}</p><p class="affil">Plant biotechnologist · Universiti Malaya, Malaysia<br>Director, Centre for Research in Biotechnology for Agriculture (CEBAR)</p><p class="intro">We investigate how plants respond to their environment and translate molecular discoveries into approaches for resilient crops, sustainable agriculture and high-value bioproducts.</p><div class="actions">{button(current,"research/","Explore our research","primary")}{button(current,"publications/","View publications","secondary")}</div></div>{panel}</div></section>'
    strip='<div class="profile-strip"><div class="wrap"><strong>Academic profiles</strong>'+profiles()+'</div></div>'
    res=sec(heading('Our research','Five connected themes spanning fundamental plant biology and applied biotechnology.')+research(current),id='research')
    p=sec(heading('Selected publications','Explore verified journal articles and reviews by Dr Tan and collaborators.')+pubs([P[i] for i in D['featured_publications']])+f'<div class="actions">{button(current,"publications/","Explore publications")}</div>','soft',id='publications')
    about=sec(f'<div class="split"><div><p class="eyebrow">Principal investigator</p><h2>{E(D["display_name"])}</h2></div><div><p>{E(D["profile"])}</p><div class="actions">{button(current,"about/","Academic profile")}</div></div></div>',id='about')
    hi=sec(heading('Research highlights','Selected findings and their scientific relevance.')+highlights([P['brmyb2'],P['pandan']])+f'<div class="actions">{button(current,"insights/","More research insights")}</div>','soft',id='insights')
    contact=sec('<div class="split"><div><h2>Let’s advance plant science together.</h2></div><div><p>Connect with us for research partnerships, postgraduate enquiries and scientific exchange.</p><div class="actions">'+a("mailto:"+D["email"],"Contact Dr Tan","button")+'</div></div></div>','dark',id='contact')
    eng=sec(heading('Research connections','Scientific exchange and engagement with researchers and industry.')+engagement(current,4)+f'<div class="actions">{button(current,"insights/","Explore research and engagement")}</div>',id='engagement')
    return hero+strip+res+about+p+hi+eng+contact
PERSON={"@type":"Person","@id":url("about/")+"#person","name":D["name"],"alternateName":"Tan Boon Chin","honorificPrefix":"Assoc. Prof. Dr.","jobTitle":"Associate Professor; Director, CEBAR","url":url("about/"),"worksFor":{"@type":"CollegeOrUniversity","name":"Universiti Malaya","url":"https://www.um.edu.my/"},"sameAs":[p['url'] for p in D['profiles'] if p['label']!='CEBAR'],"knowsAbout":[t['title'] for t in D['themes']]}
PERSON["image"]=url(D["portrait"])
PERSON["description"]=D["profile"]
PERSON["affiliation"]={"@type":"ResearchOrganization","name":"Centre for Research in Biotechnology for Agriculture (CEBAR)","url":"https://cebar.um.edu.my/"}
ORG={"@type":"ResearchOrganization","@id":url()+"#lab","name":"AgriBio4Crops","alternateName":"Tan Boon Chin Lab","url":url(),"parentOrganization":{"@type":"CollegeOrUniversity","name":"Universiti Malaya","url":"https://www.um.edu.my/"},"member":{"@id":PERSON["@id"]}}
def article_data(p):
    d={"@type":"Chapter" if p["type"]=="Book chapter" else "ScholarlyArticle","headline":p["title"],"name":p["title"],"datePublished":str(p["year"]),"isPartOf":{"@type":"Book" if p["type"]=="Book chapter" else "Periodical","name":p["journal"]}}
    if p["authors"]:d["author"]=[{"@type":"Person","name":n,**({"@id":PERSON["@id"]} if n==D["name"] else {})} for n in p["authors"]]
    if p.get("doi") and not p.get("doi_scope") and "resolver not confirmed" not in p.get("doi_status",""):
        d["sameAs"]="https://doi.org/"+p["doi"];d["identifier"]={"@type":"PropertyValue","propertyID":"DOI","value":p["doi"]}
    elif p.get("url"):d["sameAs"]=p["url"]
    return d
PAGES={}
def page(path,title,desc,body,extra=None):
    PAGES[path]=(title,desc,body,extra or [])
page('', 'Tan Boon Chin – Plant Biotechnologist, Universiti Malaya','Assoc. Prof. Dr. Tan Boon Chin leads AgriBio4Crops, a plant biotechnology research lab at Universiti Malaya, focusing on crop resilience, plant molecular biology and molecular farming.',home(),[article_data(P[i]) for i in D['featured_publications']])
page('about/','Dr Tan Boon Chin | Academic Profile & Research Expertise','Biography, academic leadership, education and research expertise of Associate Professor Dr Tan Boon Chin, Director of CEBAR at Universiti Malaya.',intro('Assoc. Prof. Dr. Tan Boon Chin','Plant biotechnologist and principal investigator at Universiti Malaya, Malaysia.','about/')+sec(profile_content('about/')))
page('research/','Plant Biotechnology Research in Malaysia | AgriBio4Crops','Explore plant stress biology, crop genetic improvement, plant molecular farming, plant–microbe interactions and plant bioproducts research at AgriBio4Crops.',intro('Plant biotechnology research','From crop stress biology to plant-made bioproducts: five interconnected research themes.','research/')+sec(research('research/')))
for t in D['themes']:
    path='research/'+t['slug']+'/'
    project_links=[link(path,'projects/#project-'+p['theme'],p['title']) for p in D['projects'] if p['theme']==t['slug']]
    insight_links=[link(path,'insights/#insight-'+i,P[i]['title']) for i in t['pubs'] if P[i].get('summary')]
    related_links=[link(path,'research/'+slug+'/',T[slug]['title']) for slug in t['related']]
    def link_list(items):return '<ul class="inline-list">'+''.join('<li>'+item+'</li>' for item in items)+'</ul>'
    connections=sec(heading('Explore related research')+('<h3>Research projects</h3>'+link_list(project_links) if project_links else '')+('<h3>Research insights</h3>'+link_list(insight_links) if insight_links else '')+'<h3>Connected research themes</h3>'+link_list(related_links)+f'<div class="actions">{button(path,"publications/","Full publication list")}{button(path,"contact/","Discuss research collaboration","secondary")}</div>')
    body=intro(t['seo_heading'],t['short'],path,True)+sec(f'<div class="split"><div class="textblock"><h2>Research direction</h2><p>{E(t["detail"])}</p><h3>Scientific questions</h3><p>{E(t["context"])}</p></div><div class="profile-panel"><h3>Research approaches</h3><ul class="inline-list">'+''.join('<li>'+E(x)+'</li>' for x in t['approaches'])+'</ul></div></div>')+(sec(research_photos(t['slug'],path),'soft') if research_photos(t['slug'],path) else '')+sec(heading('Related publications')+pubs([P[i] for i in t['pubs']]),'soft')+connections
    page(path,t['seo_title']+' | AgriBio4Crops',t['seo_description'],body,[article_data(P[i]) for i in t['pubs']])
page('publications/','Tan Boon Chin Publications | Plant Biotechnology Research','Bibliography of Tan Boon Chin: journal articles, reviews and book chapters in plant biotechnology, crop resilience and molecular farming.',intro('Publications','Browse the bibliography by keyword, research topic or year. DOI and publisher links are provided where available.','publications/')+sec(publication_content('publications/')),[article_data(p) for p in D['publications']])
page('projects/','Crop Biotechnology & Molecular Farming Projects | AgriBio4Crops','Explore the research directions of AgriBio4Crops, including drought responses, precision crop biotechnology and plant-made biologics.',intro('Plant biotechnology research projects','Current research directions connect molecular discovery with crop and biotechnology applications.','projects/')+sec(project_list('projects/')))
page('people/','Tan Boon Chin Lab – Researchers, Students & Alumni | AgriBio4Crops','Meet Tan Boon Chin, the postdoctoral researchers, postgraduate students, alumni and interns of AgriBio4Crops at Universiti Malaya.',intro('People','Meet the researchers, postgraduate students and alumni who contribute to our work in plant science and biotechnology.','people/')+team_content('people/'))
news=''.join(f'<article class="highlight"><p class="meta">{E(n["date"])}</p><h3>{E(n["title"])}</h3><p>{E(n["description"])}</p></article>' for n in D['news'])
page('insights/','Plant Science Research Insights & Engagement | AgriBio4Crops','Research highlights from selected peer-reviewed publications in plant stress, molecular farming and plant metabolic engineering.',intro('Research highlights','Discover the scientific questions and contributions behind selected publications.','insights/')+sec(highlights([p for p in D['publications'] if p.get('summary')],True)+ (f'<div class="highlights">{news}</div>' if news else ''))+sec(heading('Research engagement')+engagement('insights/'),'soft'),[article_data(p) for p in D['publications'] if p.get('summary')])
page('contact/','Plant Biotechnology Collaboration & Postgraduate Enquiries | Tan Boon Chin','Contact Tan Boon Chin at Universiti Malaya for plant biotechnology research collaborations and postgraduate enquiries.',intro('Collaborate & join us','Research partnerships, postgraduate opportunities and scientific exchange.','contact/')+sec(contact_content()))
def shell(path,title,desc,body,extra,preview=False):
    rel='../'*path.count('/')
    canonical=url(path)
    crumbs=[{"@type":"ListItem","position":1,"name":"Home","item":url()}]
    if path.startswith('research/') and path.count('/')>1:crumbs.append({"@type":"ListItem","position":2,"name":"Research","item":url('research/')})
    if path:crumbs.append({"@type":"ListItem","position":len(crumbs)+1,"name":title.split(' | ')[0],"item":canonical})
    webpage={"@type":"ProfilePage" if path=="about/" else ("CollectionPage" if path in ("publications/","insights/") else "WebPage"),"@id":canonical+"#webpage","name":title,"url":canonical,"description":desc,"inLanguage":"en","isPartOf":{"@id":url()+"#website"}}
    if path=="about/":webpage["mainEntity"]={"@id":PERSON["@id"]}
    elif not path:webpage["about"]=[{"@id":PERSON["@id"]},{"@id":ORG["@id"]}]
    graph=[PERSON,ORG,{"@type":"WebSite","@id":url()+"#website","name":"AgriBio4Crops","alternateName":"Tan Boon Chin Lab","inLanguage":"en","url":url(),"publisher":{"@id":ORG["@id"]}},webpage]+([{"@type":"BreadcrumbList","itemListElement":crumbs}] if path else [])+extra
    structured=json.dumps({"@context":"https://schema.org","@graph":graph},ensure_ascii=False).replace('</','<\\/')
    meta=f'<meta name="description" content="{E(desc)}"><meta name="author" content="{E(D["name"])}"><meta name="robots" content="index,follow"><link rel="canonical" href="{E(canonical)}"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{E(canonical)}"><meta property="og:site_name" content="AgriBio4Crops"><meta name="twitter:card" content="summary"><meta name="twitter:title" content="{E(title)}"><meta name="twitter:description" content="{E(desc)}"><script type="application/ld+json">{structured}</script>'
    if D.get('social_image'):
        meta+=f'<meta property="og:image" content="{E(url(D["social_image"]))}"><meta name="twitter:image" content="{E(url(D["social_image"]))}">'
    if D.get('google_verification'): meta+=f'<meta name="google-site-verification" content="{E(D["google_verification"])}">'
    css_name=STYLE_VERSIONED
    return f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title>{meta}<link rel="stylesheet" href="{rel}assets/{css_name}"><link rel="icon" type="image/svg+xml" href="{rel}assets/favicon.svg"><script src="{rel}assets/site.js" defer></script></head><body>{header(path)}<main id="main">{body}</main>{footer(path)}</body></html>'
for path,(title,desc,body,extra) in PAGES.items():
    f=OUT/path/'index.html';f.parent.mkdir(parents=True,exist_ok=True);f.write_text(shell(path,title,desc,body,extra),encoding='utf-8')
(OUT/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'  <url><loc>{xesc(url(path))}</loc></url>\n' for path in PAGES)+'</urlset>\n')
(OUT/'robots.txt').write_text('User-agent: *\nAllow: /\n\nSitemap: '+url('sitemap.xml')+'\n')
(OUT/'404.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Page not found | AgriBio4Crops</title></head><body><h1>Page not found</h1><p><a href="'+E(url())+'">Return to AgriBio4Crops</a></p></body></html>')
# Reviewable, single-file offline preview with the same visual language and working anchors.
# The deployed version is multi-page; this file is deliberately not included in dist.
mapping={'./':'#main','about/':'#about-detail','research/':'#research-detail','publications/':'#publications-detail','projects/':'#projects-detail','people/':'#people-detail','insights/':'#insights-detail','contact/':'#contact-detail'}
def rewrite(s):
    s=re.sub(r'href="(?:\.\./)*research/([^"/]+)/"',lambda m:f'href="#theme-{m.group(1)}"',s)
    for old,new in mapping.items():s=s.replace(f'href="{old}"',f'href="{new}"')
    return s
preview=rewrite(home())
theme_detail=''.join(research_theme_detail(t,'') for t in D['themes'])
preview+=sec('<h2>Research themes in detail</h2><div class="list-cards">'+theme_detail+'</div>','',id='research-detail')
preview+=sec(profile_content(''),'soft',id='about-detail')+sec('<h2>Publication list</h2>'+publication_content(''),'',id='publications-detail')
preview+=sec('<h2>Research directions</h2>'+rewrite(project_list('')),'soft',id='projects-detail')+sec('<h2>People</h2>','',id='people-detail')+rewrite(team_content(''))
preview+=sec('<h2>Research highlights</h2>'+highlights([p for p in D['publications'] if p.get('summary')])+heading('Research engagement')+engagement(''),'soft',id='insights-detail')+sec(contact_content(),'',id='contact-detail')
preview=preview.replace('data-publication data-category','data-preview-publication data-category',3)
# Keep unique IDs: home and details share publication records.
preview=re.sub(r'id="paper-([^"]+)"',lambda m:'id="preview-paper-'+m.group(1)+'"',preview,count=3)
def embed_image(m):
    asset=ROOT/m.group(1)
    mime=mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
    return 'src="data:'+mime+';base64,'+base64.b64encode(asset.read_bytes()).decode()+'"'
preview=re.sub(r'src="(assets/[^"]+)"',embed_image,preview)
css=(ROOT/'assets/style.css').read_text()
js=(ROOT/'assets/site.js').read_text()
review='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>AgriBio4Crops – Private Review Preview</title><style>'+css+'</style></head><body><div class="preview-notice">Private review preview · Not published. The deployment version uses separate, indexable pages.</div>'+rewrite(header(''))+'<main id="main">'+preview+'</main>'+rewrite(footer(''))+'<script>'+js+'</script></body></html>'
(ROOT.parent/'AgriBio4Crops_Preview.html').write_text(review,encoding='utf-8')
print(f'Built {len(PAGES)} indexable pages: {BASE}')
