#!/usr/bin/env python3
"""Exercise the built static site at representative desktop/mobile sizes."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
import os
import shutil
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent.parent
out=root/'preview-evidence';out.mkdir(exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root/'Orz/public')))
Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
chrome=shutil.which('google-chrome') or shutil.which('google-chrome-stable')
with sync_playwright() as p:
    browser=p.chromium.launch(**({'executable_path':chrome} if chrome else {}),args=['--no-sandbox'])
    for width,height in ((1440,900),(390,844),(320,680)):
        for scheme in ('light','dark') if width!=320 else ('light',):
            context=browser.new_context(viewport={'width':width,'height':height},color_scheme=scheme,device_scale_factor=1)
            page=context.new_page()
            page_errors=[]
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("console", lambda message: page_errors.append(message.text) if message.type=="error" else None)
            for name,path in [('home','/'),('products','/products/'),('resume','/resume/'),('404','/404.html')]:
                page.goto(base+path,wait_until='networkidle')
                page.locator('h1').wait_for(state='visible')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (name,width,scheme)
                if name=='home':
                    assert page.locator('.product-card').count()==6
                    assert page.locator('.product-card .portfolio-icon svg').count()==6
                    assert page.locator('.product-card .portfolio-org').count()==0
                    assert page.locator('.hero-portrait-image').evaluate('(i)=>i.complete&&i.naturalWidth>0')
                if name=='products':
                    assert page.locator('.showcase-card').count()==11
                    if width<=700:
                        assert page.locator('.portfolio-filters').evaluate('(n)=>n.scrollWidth<=n.clientWidth+1')
                    page.locator('.group-nav a[href="#orzmc"]').click()
                    assert page.evaluate('location.hash')=='#orzmc'
                    assert page.locator('.showcase-card:visible').count()==3
                    page.locator('.portfolio-details summary:visible').first.click()
                    assert page.locator('.portfolio-details[open]:visible').count()==1
                    page.locator('.group-nav a[href="#all"]').click()
                    assert page.locator('.showcase-card:visible').count()==11
                    page.goto(base+path,wait_until='networkidle')
                if name=='resume':
                    assert page.locator('.resume-hero .resume-public-meta:visible').count()==1
                    assert page.locator('.resume-public-meta li:visible').count()==3
                    assert page.locator('section#resume-basic-info').count()==0
                    assert page.locator('.resume-public-meta a[href^="mailto:"]:visible').count()==1
                    assert page.locator('.resume-public-meta a[href*="github.com"]:visible').count()==1
                    assert page.locator('.resume-toc a').count()==4
                    assert page.locator('.resume-section-head span').first.inner_text()=='01'
                    page.emulate_media(media='print')
                    assert page.locator('.resume-public-meta:visible').count()==0
                    assert page.locator('.resume-hero .resume-facts.resume-print-only:visible').count()==1
                    meta=page.locator('.resume-print-meta:visible').bounding_box()
                    degree=page.locator('.resume-print-meta .resume-facts li:visible').first.bounding_box()
                    mail=page.locator('.resume-print-meta .resume-contact a:visible').first.bounding_box()
                    assert abs(degree['x']-meta['x'])<2
                    assert 0<=mail['x']-(degree['x']+degree['width'])<=24

                    page.emulate_media(media='screen')
                # Force a paint after fonts settle; validate local font is loadable.
                assert page.evaluate("""async () => { await document.fonts.load('400 16px JokerHub CJK','王志舟'); await document.fonts.ready; return document.fonts.check('400 16px JokerHub CJK','王志舟'); }""")
                if width!=320: page.screenshot(path=str(out/f'{name}-{width}-{scheme}.png'),full_page=True)
            assert not page_errors, (width,scheme,page_errors)
            context.close()
    browser.close()
server.shutdown()
print('Chromium desktop/mobile light/dark checks passed')
