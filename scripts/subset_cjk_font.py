#!/usr/bin/env python3
"""Regenerate the small, local CJK fallback from built HTML.

Run after Hugo builds. Requires fonttools[woff] and Noto Sans CJK SC TTC.
The browser first uses native system fonts; these fallback fonts avoid tofu
on installations without Chinese fonts. SIL OFL license accompanies files.
"""
import subprocess
from pathlib import Path
from html.parser import HTMLParser
import sys
from fontTools.ttLib import TTFont

root=Path(__file__).resolve().parent.parent
public=root/'Orz/public'
class Text(HTMLParser):
    def __init__(self):
        super().__init__();self.chars=set();self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
        for k,v in attrs:
            if k in ('alt','aria-label','title') and v:self.chars.update(v)
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.skip-=1
    def handle_data(self,text):
        if not self.skip:self.chars.update(text)
p=Text()
for f in public.rglob('*.html'):p.feed(f.read_text())
# Static interface messages inserted at runtime also require fallback glyphs.
for f in (root/'Orz/static/js').glob('*.js'): p.chars.update(f.read_text())
chars={ord(c) for c in p.chars if 0x3000 <= ord(c) <= 0x9fff or 0xff00 <= ord(c) <= 0xffef}
assert len(chars)>200
fonts=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/usr/share/fonts/opentype/noto')
for variant,weight in [('Regular','regular'),('Bold','bold')]:
    source=fonts/f'NotoSansCJK-{variant}.ttc'
    dest=root/'Orz/static/fonts'/f'jokerhub-cjk-{weight}.woff2'
    subprocess.run(['pyftsubset',str(source),'--font-number=2','--unicodes='+','.join(f'U+{c:04X}' for c in sorted(chars)),'--flavor=woff2','--output-file='+str(dest),'--name-IDs=*','--name-languages=*'],check=True)
    font=TTFont(dest)
    # Give the subset its own family name, while retaining copyright/license fields.
    name=font['name']
    for n in name.names:
        if n.nameID in (1,4,6,16):
            replacement={1:'JokerHub CJK',4:f'JokerHub CJK {variant}',6:f'JokerHubCJK-{variant}',16:'JokerHub CJK'}[n.nameID]
            n.string=replacement.encode(n.getEncoding())
    font.save(dest)
    assert chars.issubset(set(font.getBestCmap())), f'{variant} missing glyphs'
    print(f'{dest.name}: {len(chars)} glyphs, {dest.stat().st_size} bytes')
