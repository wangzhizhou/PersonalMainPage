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

function setup() {
  const root = document.querySelector('[data-resume-unlock]');
  if (!root) return;
  const dialog = document.getElementById('resume-unlock-dialog');
  const form = dialog.querySelector('form');
  const password = form.querySelector('input');
  const status = dialog.querySelector('[role="status"]');
  const submit = form.querySelector('[type="submit"]');
  const unlock = root.querySelector('[data-unlock]');
  const lock = root.querySelector('[data-lock]');
  const publicPdf = root.querySelector('[data-public-pdf]');
  const privatePdf = root.querySelector('[data-private-pdf]');
  const meta = document.getElementById('resume-basic-info');
  const printFacts = document.querySelector('.resume-print-meta .resume-facts');
  const printContact = document.querySelector('.resume-print-meta .resume-contact');
  let objectUrl = null;
  let attempt = 0;

  function reset() {
    ++attempt;
    password.value = '';
    submit.disabled = false;
    status.textContent = '';
    document.querySelectorAll('[data-private-resume-value]').forEach(n => n.remove());
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    privatePdf.removeAttribute('href');
    privatePdf.hidden = true;
    lock.hidden = true;
    unlock.hidden = false;
    if (publicPdf) publicPdf.hidden = false;
    if (dialog.open) dialog.close();
  }
  function item(container, text, label, phone = false) {
    if (!container) return;
    const li = document.createElement('li');
    li.dataset.privateResumeValue = '';
    const value = document.createElement(phone ? 'a' : 'span');
    value.textContent = text;
    if (phone) value.href = 'tel:' + text.replace(/[ ()-]/g,'');
    if (container === meta) {
      const icon = document.querySelector('#resume-unlock-icon-' + (phone ? 'phone' : label === '出生日期' ? 'calendar' : 'pin'));
      li.append(icon.content.cloneNode(true));
    }
    if (label) value.setAttribute('aria-label', label + '：' + text);
    // Print facts use plain text: the print template hides label spans.
    if (container === printFacts && !phone) {
      li.textContent = text;
      li.setAttribute('aria-label', label + '：' + text);
    } else li.append(value);
    if (container === meta) {
      const next = meta.querySelector(phone ? 'a[href*="github.com"]' : 'a[href^="mailto:"]');
      meta.insertBefore(li, next ? next.closest('li') : null);
    } else container.append(li);
  }
  unlock.addEventListener('click', () => {
    status.textContent = '';
    if (!window.isSecureContext || !crypto.subtle) {
      status.textContent = '请通过 HTTPS 安全连接访问完整版。';
      submit.disabled = true;
    }
    dialog.showModal();
    password.focus();
  });
  dialog.querySelector('[data-cancel]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    ++attempt;
    password.value = '';
    submit.disabled = false;
    status.textContent = '';
  });
  lock.addEventListener('click', () => { reset(); unlock.focus(); });
  window.addEventListener('pagehide', reset);
  form.addEventListener('submit', async e => {
    e.preventDefault();
    if (submit.disabled) return;
    if (!password.value) return;
    const current = ++attempt;
    const supplied = password.value;
    password.value = '';
    submit.disabled = true;
    status.textContent = '正在解锁';
    let payload;
    try {
      const response = await fetch(root.dataset.envelope, {cache:'no-store',credentials:'same-origin',redirect:'error'});
      if (!response.ok) throw new Error('Unavailable');
      const buffer = await response.arrayBuffer();
      payload = await decryptResume(buffer, supplied, root.dataset.profile);
    } catch {
      if (current === attempt && dialog.open) {
        status.textContent = '密码错误或完整版暂不可用，请重试。';
        submit.disabled = false;
        password.focus();
      }
      return;
    }
    if (current !== attempt || !dialog.open) return;
    item(meta, payload.birthDate, '出生日期');
    item(meta, payload.hometown, '籍贯');
    item(meta, payload.phone, '电话', true);
    item(printFacts, payload.birthDate, '出生日期');
    item(printFacts, payload.hometown, '籍贯');
    item(printContact, payload.phone, '电话', true);
    objectUrl = URL.createObjectURL(new Blob([payload.pdf], {type:'application/pdf'}));
    privatePdf.href = objectUrl + '#zoom=100';
    privatePdf.hidden = false;
    lock.hidden = false;
    unlock.hidden = true;
    if (publicPdf) publicPdf.hidden = true;
    dialog.close();
    lock.focus();
  });
}
if (typeof document !== 'undefined') setup();
