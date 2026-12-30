#!/usr/bin/env python3
"""Exercise the built static site at representative desktop/mobile sizes."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import os
import json
import shutil
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent.parent
out=root/'preview-evidence';out.mkdir(exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root/'Orz/public')))
Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
private_origin='https://jokerhub-v2-review.minimaxim8192.chatgpt.site'
fixture = json.dumps(dict(version=1,profile='wangzhizhou',birthDate='示例日期',education='示例学历',hometown='示例籍贯',phone='00000000000'), ensure_ascii=False)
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
                if name!='resume':
                    assert '王志舟' not in page.locator('body').inner_text()
                    assert '王志舟' not in page.title()
                    assert page.locator('a[href^="mailto:"]').count()==0
                if name=='home':
                    assert page.locator('h1').inner_text()=='Joker'
                    assert page.locator('.product-card').count()==6
                    assert page.locator('.product-card .portfolio-icon svg').count()==6
                    assert page.locator('.product-card .portfolio-org').count()==0
                    assert page.locator('.hero-portrait-image').evaluate('(i)=>i.complete&&i.naturalWidth>0')
                    assert page.locator('.hero-portrait-image').get_attribute('src').endswith('joker-avatar.webp')
                    assert page.locator('.hero-portrait-image').evaluate('(i)=>i.naturalWidth===768 && i.naturalHeight===768')
                    portrait=page.locator('.hero-refined > img.hero-portrait-image')
                    assert portrait.count()==1 and page.locator('.hero-card, .hero-card-note').count()==0
                    image=portrait.bounding_box()
                    assert abs(image['width']-image['height'])<=1
                    if width>1024:
                        assert abs(image['width']-230)<=1
                    elif width<=700:
                        assert 0<image['width']<=144
                    assert portrait.evaluate("(i)=>{const s=getComputedStyle(i);return s.borderTopWidth==='1px' && s.paddingTop==='0px' && s.objectFit==='cover'}")

                if name in ('products','resume'):
                    # The shared date note is visible, outside the title card and directly above navigation.
                    note=page.locator('.page-update-note')
                    stamp=note.locator('time')
                    assert note.count()==1 and stamp.count()==1 and stamp.is_visible()
                    assert stamp.get_attribute('datetime')
                    hero=page.locator('.page-heading' if name=='products' else '.resume-hero')
                    nav=page.locator('.portfolio-filters' if name=='products' else '.resume-toc')
                    hero_box=hero.bounding_box()
                    note_box=note.bounding_box()
                    stamp_box=stamp.bounding_box()
                    nav_box=nav.bounding_box()
                    assert 4<=note_box['y']-hero_box['y']-hero_box['height']<=15, (name,width,note_box,hero_box)
                    assert abs(stamp_box['x']+stamp_box['width']-hero_box['x']-hero_box['width'])<=4
                    assert 4<=nav_box['y']-note_box['y']-note_box['height']<=16
                    assert note.evaluate("(n)=>parseFloat(getComputedStyle(n).fontSize)<=13 && parseFloat(getComputedStyle(n).fontWeight)<=400")
                    assert hero.locator('.page-update-note, .resume-updated').count()==0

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
                    assert '王志舟' in page.locator('h1').inner_text()
                    assert page.locator('.resume-photo').get_attribute('src').endswith('avatar.jpg')
                    assert page.locator('section#resume-basic-info:visible').count()==1
                    assert page.locator('#resume-basic-info .resume-facts li:visible').count()==0
                    assert page.locator('#resume-basic-info .resume-facts').is_hidden()
                    assert '硕士研究生' in page.locator('#resume-education').inner_text()
                    assert page.locator('#resume-basic-info .resume-contact a[href^="mailto:"]:visible').count()==1
                    assert page.locator('#resume-basic-info .resume-links a[href*="github.com"]').count()==0
                    assert page.locator('.header-social a[href*="github.com"]:visible').count()==(1 if width>360 else 0)
                    assert page.locator('a[href*="github.com"]:visible').count()>=1
                    # Skill labels line up with the first tag row, not the
                    # middle of a wrapped group; on mobile they stack tightly.
                    skills=page.locator('#resume-skills .resume-definition')
                    assert skills.count()==6
                    boxes=[]
                    for row in skills.all():
                        label=row.locator('.resume-definition-label').bounding_box()
                        tags=row.locator('.resume-tags')
                        first=tags.locator('span').first.bounding_box()
                        group=tags.bounding_box()
                        assert tags.evaluate("(t)=>t.scrollWidth<=t.clientWidth+1")
                        assert abs(first['x']-group['x'])<=1
                        if width>768:
                            assert abs(label['y']+label['height']/2-first['y']-first['height']/2)<=2, (width,label,first)
                            assert first['x']-label['x']>=120
                        else:
                            assert abs(label['x']-first['x'])<=1
                            assert 5<=first['y']-label['y']-label['height']<=7, (width,label,first)
                        boxes.append(first)
                    assert max(b['x'] for b in boxes)-min(b['x'] for b in boxes)<=1
                    assert page.locator('.resume-toc a').count()==5
                    toc=page.locator('.resume-toc')
                    tabs=toc.locator('a')
                    nav_box=toc.bounding_box()
                    tab_boxes=[tabs.nth(i).bounding_box() for i in range(tabs.count())]
                    assert all(b['width']>=44 and b['height']>=44 for b in tab_boxes), (width,tab_boxes)
                    assert max(b['y'] for b in tab_boxes)-min(b['y'] for b in tab_boxes)<2
                    assert all(nav_box['x']<=b['x'] and b['x']+b['width']<=nav_box['x']+nav_box['width']+1 for b in tab_boxes)
                    education_tab=toc.locator('a[href="#resume-education"]')
                    education_tab.click()
                    page.wait_for_function("location.hash==='#resume-education' && document.querySelector('.resume-toc a[aria-current=location]')?.hash==='#resume-education'")
                    assert toc.locator('[aria-current="location"]').count()==1
                    section=page.locator('#resume-education')
                    section_box=section.bounding_box()
                    header_bottom=page.locator('.header').bounding_box()['y']+page.locator('.header').bounding_box()['height']
                    assert section_box['y']>=header_bottom-1
                    if width>768:
                        assert section_box['y']>=toc.bounding_box()['y']+toc.bounding_box()['height']-1
                    schools=section.locator('.resume-school-link')
                    assert schools.count()==2
                    for i,url in enumerate(('https://www.tju.edu.cn/','https://www.ncu.edu.cn/')):
                        school=schools.nth(i)
                        school.scroll_into_view_if_needed()
                        image=school.locator('img')
                        page.wait_for_function("(img)=>img.complete && img.naturalWidth===192 && img.naturalHeight===192",arg=image.element_handle())
                        assert school.get_attribute('href')==url
                        assert school.get_attribute('target')=='_blank' and 'noopener' in school.get_attribute('rel')
                        assert school.bounding_box()['width']>=44 and school.bounding_box()['height']>=44
                        context.route(url, lambda route: route.fulfill(status=200,content_type='text/html',body='<title>Official school site test</title>'))
                        with page.expect_popup() as opened:
                            school.click()
                        popup=opened.value
                        popup.wait_for_load_state('domcontentloaded')
                        assert popup.url==url
                        popup.close()
                        context.unroute(url)
                    page.goto(base+path,wait_until='networkidle')

                    assert page.locator('.resume-section-head span').first.inner_text()=='01'
                    assert page.locator('.resume-section-head span').nth(1).inner_text()=='02'
                    assert page.locator('[data-unlock], [data-lock], [data-private-pdf]').count()==0
                    assert page.locator('#resume-unlock-dialog').count()==0
                    assert page.locator('[data-public-pdf]').get_attribute('href').endswith('#zoom=100')
                    original_pdf=page.locator('[data-public-pdf]').get_attribute('href')
                    page.emulate_media(media='print')
                    assert not stamp.is_visible()
                    assert page.locator('.resume-school-link:visible, .resume-toc:visible').count()==0
                    assert page.locator('#resume-basic-info:visible').count()==0
                    # The original print stylesheet deliberately hides external GitHub links.
                    assert page.locator('.resume-links.resume-print-only a[href*="github.com"]').count()==1
                    assert page.locator('.resume-links.resume-print-only a[href*="github.com"]:visible').count()==0
                    assert page.locator('.resume-hero .resume-facts.resume-print-only:visible').count()==0
                    meta=page.locator('.resume-print-meta:visible').bounding_box()
                    mail=page.locator('.resume-print-meta .resume-contact a:visible').first.bounding_box()
                    assert abs(mail['x']-meta['x'])<2

                    page.emulate_media(media='screen')
                    # Test public-to-private navigation with a *local* emulation
                    # of the companion's origin. Never send requests to the real
                    # protected Site or place real private information in CI.
                    def companion(route):
                        url=urlsplit(route.request.url)
                        assert url.scheme=='https' and url.netloc==urlsplit(private_origin).netloc
                        local=base+url.path+('?' + url.query if url.query else '')
                        response=route.fetch(url=local)
                        route.fulfill(response=response)
                    context.route(private_origin+'/**',companion)
                    # Test real modifier / hover semantics with fictional data only.
                    requests=[]
                    public_private_requests=[]
                    def reject_public_private(route):
                        public_private_requests.append(route.request.url)
                        route.fulfill(status=404,body='Not published')
                    context.route(base+'/resume/wangzhizhou-full.*',reject_public_private)
                    def provide_full(route):
                        requests.append(route.request.url)
                        route.fulfill(status=200, content_type='application/json', body=fixture)
                    page.route(private_origin+'/resume/wangzhizhou-full.json',provide_full)
                    nav=page.locator('#menu a[data-resume-entry]')
                    pdf=page.locator('[data-public-pdf]')
                    assert nav.locator('[data-standard-label]').is_visible()
                    assert not nav.locator('[data-alt-label]').is_visible()
                    assert not pdf.locator('[data-alt-label]').is_visible()
                    nav.hover()
                    initial_width=nav.bounding_box()['width']
                    page.keyboard.down('Alt')
                    assert nav.locator('[data-alt-label]').is_visible()
                    assert nav.locator('[data-alt-label]').inner_text()=='完整简历'
                    assert not nav.locator('[data-standard-label]').is_visible()
                    assert nav.bounding_box()['width'] > initial_width + 8, (width, initial_width, nav.bounding_box())
                    page.keyboard.up('Alt')
                    assert nav.locator('[data-standard-label]').is_visible()
                    assert not nav.locator('[data-alt-label]').is_visible()
                    assert abs(nav.bounding_box()['width']-initial_width)<1
                    # Reverse order: hold Option first, then hover the PDF.
                    page.locator('h1').hover()
                    pdf_width=pdf.bounding_box()['width']
                    page.keyboard.down('Alt')
                    pdf.hover()
                    assert pdf.locator('[data-alt-label]').is_visible()
                    assert pdf.locator('[data-alt-label]').inner_text()=='预览完整 PDF'
                    assert pdf.bounding_box()['width']>pdf_width+8
                    page.locator('h1').hover()
                    assert not pdf.locator('[data-alt-label]').is_visible()
                    page.keyboard.up('Alt')
                    assert abs(pdf.bounding_box()['width']-pdf_width)<1
                    assert len(requests)==0
                    assert page.locator('[data-private-resume-value]').count()==0
                    assert page.locator('#resume-basic-info .resume-facts').is_hidden()
                    # The alternate PDF opens directly, normal PDF remains public.
                    page.evaluate("window.open = (url) => {window.__openedResumePdf=url;}")
                    pdf.click(modifiers=['Alt'])
                    assert page.evaluate('window.__openedResumePdf')==private_origin+'/resume/wangzhizhou-full.pdf#zoom=100'
                    assert pdf.get_attribute('href')==original_pdf
                    nav.click(modifiers=['Alt'])
                    page.locator('[data-resume-mode=full]').wait_for()
                    assert page.evaluate('location.origin')==private_origin
                    assert requests==[private_origin+'/resume/wangzhizhou-full.json']
                    assert page.locator('#resume-basic-info [data-private-resume-value]:visible').count()==4
                    assert '示例学历' in page.locator('#resume-basic-info .resume-facts').inner_text()
                    assert page.locator('#resume-basic-info a[href^="tel:"]:visible').count()==1
                    assert pdf.get_attribute('href').endswith('wangzhizhou-full.pdf#zoom=100')
                    assert pdf.locator('[data-standard-label]').inner_text()=='预览完整 PDF'
                    assert nav.locator('[data-standard-label]').inner_text()=='完整简历'
                    assert pdf.locator('[data-standard-label]').is_visible()
                    assert pdf.bounding_box()['width']>pdf_width+8
                    nav.click()
                    assert page.locator('[data-resume-mode=full]').count()==1

                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.emulate_media(media='print')
                    assert page.locator('.resume-print-meta [data-private-resume-value]:visible').count()==4
                    page.emulate_media(media='screen')
                    page.evaluate("window.open = (url) => {window.__openedResumePdf=url;}")
                    pdf.hover()
                    page.keyboard.down('Alt')
                    assert pdf.locator('[data-alt-label]').inner_text()=='预览公开 PDF'
                    assert pdf.locator('[data-alt-label]').is_visible()
                    page.keyboard.up('Alt')
                    pdf.click(modifiers=['Alt'])
                    assert page.evaluate('window.__openedResumePdf')==original_pdf
                    nav.click(modifiers=['Alt'])
                    assert page.locator('[data-private-resume-value]').count()==0
                    assert page.locator('#resume-basic-info .resume-facts').is_hidden()
                    assert pdf.get_attribute('href')==original_pdf
                    assert pdf.locator('[data-standard-label]').inner_text()=='预览 PDF'
                    assert abs(pdf.bounding_box()['width']-pdf_width)<1
                    assert page.locator('[data-resume-mode=public]').count()==1
                    # From another page, Option navigation goes straight to complete mode, without a dialog.
                    page.goto(base+'/',wait_until='networkidle')
                    page.locator('#menu a[data-resume-entry]').click(modifiers=['Alt'])
                    page.locator('[data-resume-mode=full]').wait_for()
                    assert page.evaluate('location.origin')==private_origin
                    assert all(r.startswith(private_origin+'/') for r in requests)
                    assert page.evaluate('location.pathname')=='/resume/'
                    assert page.evaluate('location.hash')==''
                    assert page.locator('[data-private-resume-value]').count()==8
                    assert page.locator('[data-public-pdf] [data-standard-label]').inner_text()=='预览完整 PDF'
                    assert page.locator('[data-public-pdf]').get_attribute('href').endswith('wangzhizhou-full.pdf#zoom=100')
                    page.reload(wait_until='networkidle')
                    assert page.locator('[data-resume-mode=public]').count()==1
                    assert page.locator('[data-private-resume-value]').count()==0
                    assert page.locator('#resume-basic-info .resume-facts').is_hidden()
                    # A manually entered full fragment on the public origin is
                    # also redirected; private data is never requested there.
                    page.goto(base+'/resume/#resume-full',wait_until='networkidle')
                    page.locator('[data-resume-mode=full]').wait_for()
                    assert page.evaluate('location.origin')==private_origin
                    assert all(r.startswith(private_origin+'/') for r in requests)
                    page.unroute(private_origin+'/resume/wangzhizhou-full.json')
                    context.unroute(private_origin+'/**',companion)
                    page.goto(base+path,wait_until='networkidle')
                    assert not public_private_requests
                    context.unroute(base+'/resume/wangzhizhou-full.*',reject_public_private)
                    assert page.locator('[data-resume-status]').is_hidden()
                    assert page.locator('#resume-unlock-dialog').count()==0

                # Force a paint after fonts settle; validate local font is loadable.
                assert page.evaluate("""async () => { await document.fonts.load('400 16px JokerHub CJK','王志舟'); await document.fonts.ready; return document.fonts.check('400 16px JokerHub CJK','王志舟'); }""")
                if width!=320: page.screenshot(path=str(out/f'{name}-{width}-{scheme}.png'),full_page=True)
                if name=='resume': page.locator('#resume-skills').screenshot(path=str(out/f'skills-{width}-{scheme}.png'))
            assert not page_errors, (width,scheme,page_errors)
            context.close()
    browser.close()
server.shutdown()
print('Chromium desktop/mobile light/dark checks passed')
