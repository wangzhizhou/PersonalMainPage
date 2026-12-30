#!/usr/bin/env python3
"""Exercise the built static site at representative desktop/mobile sizes."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
import os
import base64
import subprocess
import shutil
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent.parent
out=root/'preview-evidence';out.mkdir(exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root/'Orz/public')))
Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
fixture = base64.b64decode(subprocess.check_output(['node', str(root/'scripts/test_resume_unlock.mjs'), '--fixture']))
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
                    assert page.locator('section#resume-basic-info:visible').count()==1
                    assert page.locator('#resume-basic-info .resume-facts li:visible').count()==1
                    assert page.locator('#resume-basic-info .resume-contact a[href^="mailto:"]:visible').count()==1
                    assert page.locator('#resume-basic-info .resume-links a[href*="github.com"]:visible').count()==1
                    assert page.locator('.resume-toc a').count()==5
                    assert page.locator('.resume-section-head span').first.inner_text()=='01'
                    assert page.locator('.resume-section-head span').nth(1).inner_text()=='02'
                    assert page.locator('[data-unlock], [data-lock], [data-private-pdf]').count()==0
                    assert page.locator('#resume-unlock-dialog').is_hidden()
                    assert page.locator('[data-public-pdf]').get_attribute('href').endswith('#zoom=100')
                    original_pdf=page.locator('[data-public-pdf]').get_attribute('href')
                    page.emulate_media(media='print')
                    assert page.locator('#resume-basic-info:visible').count()==0
                    assert page.locator('.resume-hero .resume-facts.resume-print-only:visible').count()==1
                    meta=page.locator('.resume-print-meta:visible').bounding_box()
                    degree=page.locator('.resume-print-meta .resume-facts li:visible').first.bounding_box()
                    mail=page.locator('.resume-print-meta .resume-contact a:visible').first.bounding_box()
                    assert abs(degree['x']-meta['x'])<2
                    assert 0<=mail['x']-(degree['x']+degree['width'])<=24

                    page.emulate_media(media='screen')
                    # Exercise encrypted supplement using synthetic data in the browser only.
                    page.route('**/resume/wangzhizhou-private.enc', lambda route: route.fulfill(status=200, content_type='application/octet-stream', body=fixture))
                    assert page.locator('[data-private-resume-value]').count()==0
                    page.locator('[data-public-pdf]').click(modifiers=['Alt'])
                    page.locator('#resume-unlock-password').fill('wrong-password')
                    page.locator('#resume-unlock-dialog [type=submit]').click()
                    page.locator('#resume-unlock-dialog [role=status]').filter(has_text='密码错误或完整版暂不可用，请重试。').wait_for()
                    assert page.locator('[data-private-resume-value]').count()==0
                    page.locator('#resume-unlock-password').fill('ci-only-fixture-not-a-real-secret-123')
                    page.locator('#resume-unlock-dialog [type=submit]').click()
                    page.locator('#resume-unlock-dialog').wait_for(state='hidden')
                    assert page.locator('#resume-basic-info [data-private-resume-value]:visible').count()==3
                    assert page.locator('.resume-public-meta a[href^="tel:"]:visible').count()==1
                    assert page.locator('[data-public-pdf]').is_visible()
                    assert page.locator('[data-public-pdf]').get_attribute('href').startswith('blob:')
                    assert page.locator('[data-public-pdf]').evaluate("async a => (await (await fetch(a.href)).text()).startsWith('%PDF-')")
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.emulate_media(media='print')
                    assert page.locator('.resume-print-meta [data-private-resume-value]:visible').count()==3
                    page.emulate_media(media='screen')
                    page.locator('[data-public-pdf]').click(modifiers=['Alt'])
                    assert page.locator('[data-private-resume-value]').count()==0
                    assert page.locator('[data-public-pdf]').get_attribute('href')==original_pdf
                    assert page.locator('[data-public-pdf]').is_visible()
                    page.locator('[data-public-pdf]').click(modifiers=['Alt'])
                    page.locator('#resume-unlock-dialog [data-cancel]').click()
                    assert page.locator('#resume-unlock-dialog').is_hidden()
                    page.reload(wait_until='networkidle')
                    assert page.locator('[data-private-resume-value]').count()==0
                    page.unroute('**/resume/wangzhizhou-private.enc')
                    # Normal site navigation remains unchanged; modified navigation opens the password dialog.
                    page.goto(base+'/',wait_until='networkidle')
                    page.locator('#menu a[data-resume-entry]').click(modifiers=['Alt'])
                    page.locator('#resume-unlock-dialog').wait_for(state='visible')
                    assert page.evaluate('location.pathname')=='/resume/'
                    assert page.evaluate('location.hash')==''
                    page.locator('#resume-unlock-dialog [data-cancel]').click()
                    assert page.locator('#resume-unlock-dialog').is_hidden()
                    assert page.locator('[data-private-resume-value]').count()==0

                # Force a paint after fonts settle; validate local font is loadable.
                assert page.evaluate("""async () => { await document.fonts.load('400 16px JokerHub CJK','王志舟'); await document.fonts.ready; return document.fonts.check('400 16px JokerHub CJK','王志舟'); }""")
                if width!=320: page.screenshot(path=str(out/f'{name}-{width}-{scheme}.png'),full_page=True)
            assert not page_errors, (width,scheme,page_errors)
            context.close()
    browser.close()
server.shutdown()
print('Chromium desktop/mobile light/dark checks passed')
