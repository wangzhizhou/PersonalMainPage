// The only private input available to the public site is authenticated ciphertext.
const ITERATIONS = 600000;
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8', {fatal: true});
const MAX_SIZE = 8 * 1024 * 1024;

export async function decryptResume(data, password, profile) {
  const bytes = new Uint8Array(data);
  if (bytes.byteLength < 49 || bytes.byteLength > MAX_SIZE ||
      decoder.decode(bytes.slice(0, 4)) !== 'JHR1') throw new Error('Invalid envelope');
  const material = await crypto.subtle.importKey('raw', encoder.encode(password), 'PBKDF2', false, ['deriveKey']);
  const key = await crypto.subtle.deriveKey({
    name:'PBKDF2', hash:'SHA-256', salt:bytes.slice(4,20), iterations:ITERATIONS
  }, material, {name:'AES-GCM',length:256}, false, ['decrypt']);
  const plain = await crypto.subtle.decrypt({
    name:'AES-GCM', iv:bytes.slice(20,32), additionalData:encoder.encode('jokerhub-resume-v1:' + profile)
  }, key, bytes.slice(32));
  const payload = JSON.parse(decoder.decode(plain));
  if (payload.version !== 1 || payload.profile !== profile ||
      !['birthDate','hometown','phone','pdf'].every(k => typeof payload[k] === 'string' && payload[k].length > 0) ||
      payload.birthDate.length > 64 || payload.hometown.length > 128 || !/^[+0-9 ()-]{5,32}$/.test(payload.phone)) {
    throw new Error('Invalid content');
  }
  const pdf = Uint8Array.from(atob(payload.pdf), c => c.charCodeAt(0));
  if (decoder.decode(pdf.slice(0,5)) !== '%PDF-') throw new Error('Invalid PDF');
  return {birthDate:payload.birthDate, hometown:payload.hometown, phone:payload.phone, pdf};
}

// The modifier is an unobtrusive entry point, not an authentication factor.
// A fragment carries only the request to show a password box, never a secret.
const ACCESS_FRAGMENT = '#resume-access';
function setup() {
  const root = document.querySelector('[data-resume-unlock]');
  let toggle = null;
  document.addEventListener('click', event => {
    const link = event.target.closest?.('a[data-resume-entry], a[data-public-pdf]');
    if (!link || !event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
    if (link.hasAttribute('data-public-pdf') && !toggle) return;
    event.preventDefault();
    if (toggle) {
      toggle(link);
    } else {
      const destination = new URL(link.dataset.resumeEntry, location.href);
      if (destination.origin !== location.origin) return;
      destination.hash = ACCESS_FRAGMENT;
      location.assign(destination.href);
    }
  });
  if (!root) return;

  const dialog = document.getElementById('resume-unlock-dialog');
  const form = dialog.querySelector('form');
  const password = form.querySelector('input');
  const status = dialog.querySelector('[role="status"]');
  const submit = form.querySelector('[type="submit"]');
  const pdfLink = root.querySelector('[data-public-pdf]');
  const publicHref = pdfLink?.getAttribute('href');
  const webFacts = document.querySelector('#resume-basic-info .resume-facts');
  const webContact = document.querySelector('#resume-basic-info .resume-contact');
  const printFacts = document.querySelector('.resume-print-meta .resume-facts');
  const printContact = document.querySelector('.resume-print-meta .resume-contact');
  let objectUrl = null;
  let attempt = 0;
  let trigger = null;

  function reset() {
    ++attempt;
    password.value = '';
    submit.disabled = false;
    status.textContent = '';
    document.querySelectorAll('[data-private-resume-value]').forEach(n => n.remove());
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    if (publicHref) pdfLink.setAttribute('href', publicHref);
    if (dialog.open) dialog.close();
  }

  function fact(container, text, label, prepend = false) {
    if (!container) return;
    const li = document.createElement('li');
    li.dataset.privateResumeValue = '';
    const title = document.createElement('span');
    title.textContent = label;
    li.append(title, document.createTextNode(text));
    li.setAttribute('aria-label', label + '：' + text);
    if (prepend) container.prepend(li); else container.append(li);
  }
  function phone(container, text, web = false) {
    if (!container) return;
    const li = document.createElement('li');
    li.dataset.privateResumeValue = '';
    const a = document.createElement('a');
    a.href = 'tel:' + text.replace(/[ ()-]/g, '');
    if (web) {
      const label = document.createElement('strong');
      label.className = 'resume-contact-label';
      label.textContent = '电话';
      a.append(label, document.createTextNode('：'));
    }
    a.append(document.createTextNode(text));
    a.setAttribute('aria-label', '电话：' + text);
    li.append(a);
    container.prepend(li);
  }

  toggle = link => {
    if (objectUrl) {
      reset();
      link?.focus();
      return;
    }
    if (dialog.open) return;
    trigger = link || pdfLink;
    status.textContent = '';
    if (!window.isSecureContext || !window.crypto?.subtle) {
      status.textContent = '请通过 HTTPS 安全连接访问完整版。';
      submit.disabled = true;
    }
    dialog.showModal();
    password.focus();
  };

  if (location.hash === ACCESS_FRAGMENT) {
    history.replaceState(history.state, '', location.pathname + location.search);
    toggle(null);
  }

  dialog.querySelector('[data-cancel]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    ++attempt;
    password.value = '';
    submit.disabled = false;
    status.textContent = '';
    trigger?.focus();
    trigger = null;
  });
  window.addEventListener('pagehide', reset);
  form.addEventListener('submit', async e => {
    e.preventDefault();
    if (submit.disabled || !password.value) return;
    const current = ++attempt;
    const supplied = password.value;
    password.value = '';
    submit.disabled = true;
    status.textContent = '正在解锁';
    let payload;
    try {
      const response = await fetch(root.dataset.envelope, {cache:'no-store',credentials:'same-origin',redirect:'error'});
      if (!response.ok) throw new Error('Unavailable');
      payload = await decryptResume(await response.arrayBuffer(), supplied, root.dataset.profile);
    } catch {
      if (current === attempt && dialog.open) {
        status.textContent = '密码错误或完整版暂不可用，请重试。';
        submit.disabled = false;
        password.focus();
      }
      return;
    }
    if (current !== attempt || !dialog.open) return;
    fact(webFacts,payload.birthDate,'出生日期',true);
    fact(webFacts,payload.hometown,'籍贯');
    phone(webContact,payload.phone,true);
    fact(printFacts,payload.birthDate,'出生日期',true);
    fact(printFacts,payload.hometown,'籍贯');
    phone(printContact,payload.phone);
    objectUrl = URL.createObjectURL(new Blob([payload.pdf], {type:'application/pdf'}));
    if (pdfLink) pdfLink.href = objectUrl + '#zoom=100';
    dialog.close();
  });
}
if (typeof document !== 'undefined') setup();
