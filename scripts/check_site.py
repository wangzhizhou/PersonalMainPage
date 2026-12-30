#!/usr/bin/env python3
"""Check product data, generated links, public-resume boundary and SEO."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import yaml
import fitz

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / 'Orz/public'
class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.text = []
        self.skip = 0
        self.feed(path.read_text())
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag in ("script", "style"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.skip -= 1
    def handle_data(self, data):
        if not self.skip: self.text.append(data)
    def classes(self, name):
        return [a for _, a in self.tags if name in a.get('class','').split()]
data = yaml.safe_load((ROOT/'Orz/data/showcase.yaml').read_text())
items = [p for g in data['groups'] for p in g['products']]
assert len({p['name'] for p in items}) == len(items)
for p in items:
    assert sum(bool(l.get('primary')) for l in p['links']) == 1, p['name']
    assert all(urlsplit(l['url']).scheme == 'https' for l in p['links'])
    if p.get('image'):
        assert (ROOT/'Orz/static'/p['image']).is_file(), p['name']
for group in ('focus','representative'):
    ranks = sorted(p['rank'] for p in items if p.get('home') == group)
    assert ranks == [1,2,3], (group,ranks)
pages = {f:Page(PUBLIC/f) for f in ('index.html','products/index.html','resume/index.html','404.html')}
assert len(pages['index.html'].classes('product-card')) == 6
assert len(pages['products/index.html'].classes('showcase-card')) == len(items)
assert len([a for t,a in pages['products/index.html'].tags if t=='a' and a.get('data-filter')]) == len(data['groups'])+1
canonical = next(a['href'] for t,a in pages['index.html'].tags if t=='link' and a.get('rel')=='canonical')
base = urlsplit(canonical)
for name,page in pages.items():
    assert sum(t=='h1' for t,a in page.tags) == 1, name
    assert not re.search(r'[\u2190-\u21ff\u2600-\u27bf\U0001f000-\U0001faff·©−]', ''.join(page.text)), name
    if name != '404.html':
        assert any(t=='meta' and a.get('property')=='og:image' for t,a in page.tags), name
    for tag,a in page.tags:
        url = a.get('src') if tag=='img' else a.get('href') if tag in ('a','link') else None
        if not url or url.startswith(('#','mailto:','data:')): continue
        u=urlsplit(url)
        if u.scheme and u.scheme != 'https' or u.netloc and u.netloc!=base.netloc: continue
        if not u.path: continue
        path = unquote(u.path)
        if base.path!='/' and path.startswith(base.path):path=path[len(base.path):]
        target = PUBLIC/path.lstrip('/')
        if target.is_dir():target=target/'index.html'
        assert target.is_file(), (name,url)
from fontTools.ttLib import TTFont
chars=set(ord(c) for page in pages.values() for c in ''.join(page.text) if 0x3000<=ord(c)<=0x9fff or 0xff00<=ord(c)<=0xffef)
for weight in ('regular','bold'):
    font=TTFont(PUBLIC/f'fonts/jokerhub-cjk-{weight}.woff2')
    assert chars.issubset(set(font.getBestCmap())), weight
resume=yaml.safe_load((ROOT/'Orz/data/resumes/wangzhizhou.yaml').read_text())
# The actual name and direct personal email belong to the resume only.
real_name = resume['person']['name']
resume_email = next(c['value'] for c in resume['contacts'] if c['type']=='email')
for path in PUBLIC.rglob('*'):
    if path.is_file() and path.suffix in {'.html', '.xml', '.json', '.js', '.txt', '.svg'} and path != PUBLIC/'resume/index.html':
        content = path.read_text()
        assert real_name not in content, f'Personal name outside resume: {path.relative_to(PUBLIC)}'
        assert resume_email not in content, f'Personal contact outside resume: {path.relative_to(PUBLIC)}'
assert real_name in (PUBLIC/'resume/index.html').read_text()
assert resume_email in (PUBLIC/'resume/index.html').read_text()
home_html = (PUBLIC/'index.html').read_text()
assert '"name":"Joker"' in home_html
assert not {'birthDate','hometown'} & resume['person'].keys()
assert not any(c['type']=='phone' for c in resume['contacts'])
html=(PUBLIC/'resume/index.html').read_text()
assert 'data-resume-mode' in html and 'resume-mode.js' in html
assert 'resume-unlock-dialog' not in html and 'type=password' not in html
assert 'data-resume-entry' in (PUBLIC/'index.html').read_text()
# Institution marks are local assets, and their destinations remain the official sites.
education=next(s for s in resume['sections'] if s['id']=='education')
expected={'天津大学':'https://www.tju.edu.cn/','南昌大学':'https://www.ncu.edu.cn/'}
assert len(education['entries'])==len(expected)
school_links=pages['resume/index.html'].classes('resume-school-link')
assert {a['href'] for a in school_links}==set(expected.values())
for entry in education['entries']:
    institution=entry['institution']
    assert institution['homepage']==expected[entry['title']]
    assert urlsplit(institution['source']).netloc==urlsplit(institution['homepage']).netloc
    assert 0<(PUBLIC/institution['logo'].lstrip('/')).stat().st_size<30000
assert 'resume-toc.js' in html

assert 'data-unlock' not in html and 'data-lock' not in html and 'data-private-pdf' not in html
assert 'id=resume-basic-info' in html or 'id="resume-basic-info"' in html
assert 'data-private-resume-value' not in html
assert not (PUBLIC/'resume/wangzhizhou-full.json').exists()
assert not (PUBLIC/'resume/wangzhizhou-full.pdf').exists()
assert 'tel:' not in html and not re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)',html)
pdf=fitz.open(PUBLIC/'resume/wangzhizhou-resume.pdf')
assert len(pdf)==2 and pdf[0].get_images()
# The public PDF must not merely redact fields while leaving their former slots.
head=fitz.Rect(0,60,pdf[0].rect.width,125)
degree='硕士研究生'
assert not any(f['label']=='学历' for f in resume['person'].get('facts',[]))
email=next(c for c in resume['contacts'] if c['type']=='email')
name_box=pdf[0].search_for(resume['person']['name'],clip=head)
degree_box=pdf[0].search_for(degree,clip=head)
email_box=pdf[0].search_for(email['value'],clip=head)
assert len(name_box)==len(email_box)==1 and len(degree_box)==0
assert abs(email_box[0].x0-name_box[0].x0)<2
assert any(degree in p.get_text() for p in pdf), 'Education background must retain degree'
assert any(l.get('uri')==email['href'] and l['from'].intersects(email_box[0]) for l in pdf[0].get_links())

for p in pdf:
    assert not re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)',p.get_text())
    assert not any(str(l.get('uri','')).startswith('tel:') for l in p.get_links())
assert '"@type":"Person"' in (PUBLIC/'index.html').read_text()
assert 'joker-avatar.webp' in (PUBLIC/'index.html').read_text()
assert (PUBLIC/'images/joker-avatar.webp').stat().st_size < 7803
assert resume['person']['photo']=='/images/avatar.jpg'
assert (PUBLIC/'images/avatar.jpg').is_file()

assert '"@type":"BlogPosting"' not in html
print(f'Site verified: {len(items)} products, 6 highlights, {len(pages)} pages, public 2-page PDF')
