// An alternate action, deliberately not an authentication mechanism.
// Complete data must be served only from an independently authorized deployment.
// GitHub Pages contains no private payload. The companion enforces access on
// the page, JSON, and PDF at the hosting layer, regardless of the shortcut.
const PRIVATE_ORIGIN = 'https://jokerhub-v2-review.minimaxim8192.chatgpt.site';
const PRIVATE_RESUME = new URL('/resume/#resume-full', PRIVATE_ORIGIN);
const PRIVATE_PDF = new URL('/resume/wangzhizhou-full.pdf#zoom=100', PRIVATE_ORIGIN);
const privateHost = location.origin === PRIVATE_ORIGIN;
const FULL_FRAGMENT = '#resume-full';
const root = document.querySelector('[data-resume-mode]');
const status = document.querySelector('[data-resume-status]');
const pdfLink = root?.querySelector('[data-public-pdf]');
const publicPdf = pdfLink?.getAttribute('href');
const webFacts = document.querySelector('#resume-basic-info .resume-facts');
const webContact = document.querySelector('#resume-basic-info .resume-contact');
const printFacts = document.querySelector('.resume-print-meta .resume-facts');
const printContact = document.querySelector('.resume-print-meta .resume-contact');
const links = [...document.querySelectorAll('a[data-resume-entry],a[data-public-pdf]')].filter(link => link.querySelector('[data-alt-label]'));
let optionHeld = false;
let full = false;
let pending = null;
let generation = 0;
let statusTimer;

function render() {
  for (const link of links) {
    const isPdf = link.hasAttribute('data-public-pdf');
    const standard = isPdf ? (full ? '预览完整 PDF' : '预览 PDF') : (full ? '完整简历' : '简历');
    const alternate = isPdf
      ? (full ? '预览公开 PDF' : '预览完整 PDF')
      : (full ? '公开简历' : '完整简历');
    const normal = link.querySelector('[data-standard-label]');
    const label = link.querySelector('[data-alt-label]');
    if (normal.textContent !== standard) normal.textContent = standard;
    if (label.textContent !== alternate) label.textContent = alternate;
    const active = optionHeld && (link.matches(':hover') || link.matches(':focus-visible'));
    link.toggleAttribute('data-alternate-active',active);
    if (active) link.setAttribute('data-alternate-active','true');
    const originalTitle = link.dataset.originalTitle;
    if (originalTitle !== undefined) link.title = active ? alternate : (full ? standard : originalTitle);
  }
}

for (const link of links) {
  if (link.hasAttribute('title')) link.dataset.originalTitle = link.title;
  for (const name of ['pointerenter','pointerleave','focus','blur']) {
    link.addEventListener(name, event => {
      if (event instanceof PointerEvent) optionHeld = event.altKey;
      render();
    });
  }
}
document.addEventListener('keydown',event => {
  if (event.altKey || event.key === 'Alt') { optionHeld = true; render(); }
});
document.addEventListener('keyup',event => {
  if (!event.altKey || event.key === 'Alt') { optionHeld = false; render(); }
});
window.addEventListener('blur',() => { optionHeld = false; render(); });

function showStatus(text, clear = false) {
  if (!status) return;
  clearTimeout(statusTimer);
  status.textContent = text;
  status.hidden = !text;
  if (clear) statusTimer = setTimeout(() => { status.hidden = true; status.textContent = ''; },3500);
}

function fact(container,text,label,prepend=false) {
  if (!container) return;
  const li = document.createElement('li');
  li.dataset.privateResumeValue = '';
  const title = document.createElement('span');
  title.textContent = label;
  li.append(title,document.createTextNode(text));
  li.setAttribute('aria-label',label+'：'+text);
  if(prepend) container.prepend(li); else container.append(li);
  container.hidden = false;
}
function phone(container,text,web=false) {
  if (!container) return;
  const li = document.createElement('li');
  li.dataset.privateResumeValue = '';
  const a = document.createElement('a');
  a.href = 'tel:' + text.replace(/[ ()-]/g,'');
  if (web) {
    const label = document.createElement('strong');
    label.className = 'resume-contact-label';
    label.textContent = '电话';
    a.append(label,document.createTextNode('：'));
  }
  a.append(document.createTextNode(text));
  a.setAttribute('aria-label','电话：'+text);
  li.append(a);
  container.prepend(li);
}

function reset() {
  generation++;
  pending?.abort();
  pending = null;
  full = false;
  document.querySelectorAll('[data-private-resume-value]').forEach(n=>n.remove());
  for (const container of [webFacts,printFacts]) if (container && !container.children.length) container.hidden = true;
  if (publicPdf) pdfLink.setAttribute('href',publicPdf);
  if (root) root.dataset.resumeMode = 'public';
  showStatus('');
  render();
}

async function toggleFull() {
  if (!root || !privateHost) return;
  if (full || pending) { reset(); return; }
  const current = ++generation;
  pending = new AbortController();
  showStatus('正在切换');
  try {
    const response = await fetch(root.dataset.fullData,{cache:'no-store',credentials:'same-origin',redirect:'error',signal:pending.signal});
    if (!response.ok) throw new Error('Unavailable');
    const payload = await response.json();
    if (payload.version !== 1 || payload.profile !== root.dataset.profile ||
        !['birthDate','education','hometown','phone'].every(k=>typeof payload[k]==='string' && payload[k].length>0) ||
        payload.birthDate.length>64 || payload.education.length>64 || payload.hometown.length>128 || !/^[+0-9 ()-]{5,32}$/.test(payload.phone)) throw new Error('Invalid content');
    if (current!==generation) return;
    fact(webFacts,payload.education,'学历');
    fact(webFacts,payload.birthDate,'出生日期',true);
    fact(webFacts,payload.hometown,'籍贯');
    phone(webContact,payload.phone,true);
    fact(printFacts,payload.education,'学历');
    fact(printFacts,payload.birthDate,'出生日期',true);
    fact(printFacts,payload.hometown,'籍贯');
    phone(printContact,payload.phone);
    full = true;
    root.dataset.resumeMode = 'full';
    if (pdfLink) pdfLink.href = root.dataset.fullPdf+'#zoom=100';
    showStatus('');
    render();
  } catch {
    if (current===generation) showStatus('完整版暂不可用',true);
  } finally {
    if (current===generation) pending=null;
  }
}

document.addEventListener('click',event=>{
  const link=event.target.closest?.('a[data-resume-entry],a[data-public-pdf]');
  if (!link || !links.includes(link) || event.ctrlKey || event.metaKey || event.shiftKey || event.button!==0) return;
  if (!event.altKey) {
    // In complete mode the plain resume link refers to the current complete resume.
    // Preserve the mode on same-page navigation; the alternate action remains public.
    if (root && full && link.hasAttribute('data-resume-entry')) {
      event.preventDefault();
      window.scrollTo({top:0,behavior:'auto'});
    }
    return;
  }
  if (link.hasAttribute('data-public-pdf')) {
    if (!root || !publicPdf) return;
    event.preventDefault();
    // The download gesture is intercepted; open the alternate PDF directly.
    const alternate = full ? publicPdf : (privateHost ? root.dataset.fullPdf+'#zoom=100' : PRIVATE_PDF.href);
    window.open(alternate,'_blank','noopener');
    return;
  }
  event.preventDefault();
  if (!privateHost) {
    location.assign(PRIVATE_RESUME.href);
  } else if (root) {
    void toggleFull();
  } else {
    const target=new URL(link.dataset.resumeEntry,location.href);
    if (target.origin!==location.origin) return;
    target.hash=FULL_FRAGMENT;
    location.assign(target.href);
  }
});

if (root && location.hash===FULL_FRAGMENT) {
  if (privateHost) {
    history.replaceState(history.state,'',location.pathname+location.search);
    void toggleFull();
  } else {
    location.replace(PRIVATE_RESUME.href);
  }
}
window.addEventListener('pagehide',()=>{optionHeld=false;reset();});
render();
