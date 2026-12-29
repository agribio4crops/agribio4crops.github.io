#!/usr/bin/env python3
import pathlib,json,os,xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlparse,unquote
ROOT=pathlib.Path(__file__).resolve().parents[1]
DIST=ROOT/'docs'
D=json.loads((ROOT/'content/site.json').read_text())
BASE=os.environ.get('SITE_URL',D['base_url']).rstrip('/')
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.tags=[]; self.urls=[]; self.ids=[]; self.data=[]; self.title=False; self.h1=0;self.in_json=False;self.json_data=''
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);self.tags.append((tag,a))
        if tag=='h1': self.h1+=1
        if 'id' in a:self.ids.append(a['id'])
        if tag in ('a','script','link','img'):
            for k in ['href','src']:
                if k in a:self.urls.append(a[k])
        if tag=='script' and a.get('type')=='application/ld+json':self.in_json=True
    def handle_endtag(self,tag):
        if tag=='script':self.in_json=False
    def handle_data(self,data):
        if self.in_json:self.json_data+=data
pages=sorted(DIST.rglob('index.html'))
assert len(pages)==8+len(D['themes']),len(pages)
seen_titles=set();seen_desc=set();canonicals=set()
for f in pages:
    p=Parser();p.feed(f.read_text());assert p.h1==1,(f,'h1',p.h1)
    assert len(p.ids)==len(set(p.ids)),(f,'duplicate IDs')
    canonical=next(a['href'] for t,a in p.tags if t=='link' and a.get('rel')=='canonical')
    assert canonical==BASE+'/'+f.relative_to(DIST).as_posix().removesuffix('index.html'),(f,canonical)
    canonicals.add(canonical)
    desc=next(a['content'] for t,a in p.tags if t=='meta' and a.get('name')=='description')
    assert desc not in seen_desc,(f,'duplicate description')
    seen_desc.add(desc)
    title=f.read_text().split('<title>',1)[1].split('</title>',1)[0]
    assert title not in seen_titles,(f,'duplicate title')
    seen_titles.add(title)
    data=json.loads(p.json_data)
    assert any(x['@type']=='Person' for x in data['@graph']),f
    for tag,attrs in p.tags:
        if tag=='a' and 'href' in attrs and not urlparse(attrs['href']).scheme:
            assert not urlparse(attrs['href']).path.endswith('index.html'),(f,attrs['href'])
        if tag=='img':assert attrs.get('alt') and attrs.get('width') and attrs.get('height'),(f,attrs)
    if canonical==BASE+'/about/':
        profile=next(x for x in data['@graph'] if x['@type']=='ProfilePage')
        assert profile['mainEntity']['@id']==next(x['@id'] for x in data['@graph'] if x['@type']=='Person')
    for u in p.urls:
        up=urlparse(u)
        if up.scheme or up.netloc:continue
        target=(f.parent/unquote(up.path)).resolve() if up.path else f
        if target.is_dir():target=target/'index.html'
        assert target.exists(),(f,u,target)
        if up.fragment:
            other=p
            if target!=f:
                other=Parser();other.feed(target.read_text())
            assert up.fragment in other.ids,(f,u)
sitemap=ET.parse(DIST/'sitemap.xml')
locs={x.text for x in sitemap.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
assert locs==canonicals
assert 'Allow: /' in (DIST/'robots.txt').read_text()
assert 'Sitemap: '+BASE+'/sitemap.xml' in (DIST/'robots.txt').read_text()
preview=ROOT.parent/'AgriBio4Crops_Preview.html'
p=Parser();p.feed(preview.read_text());assert len(p.ids)==len(set(p.ids)), 'Preview has duplicate IDs'
for u in p.urls:
    if u.startswith('#'):assert u[1:] in p.ids,('preview',u)
    elif not urlparse(u).scheme:raise AssertionError(('preview relative dependency',u))
print(f'PASS: {len(pages)} static pages, unique titles/descriptions, canonical URLs, JSON-LD, sitemap, robots.txt, relative links and standalone preview anchors.')
