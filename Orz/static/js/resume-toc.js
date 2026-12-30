// Keep the chapter indicator and native anchor scrolling in sync with the sticky header.
const nav = document.querySelector('.resume-toc');
const page = document.querySelector('.resume-page');
if (nav && page) {
  const header = document.querySelector('.header');
  const entries = Array.from(nav.querySelectorAll('a[href^="#"]'))
    .map(link => ({ link, section: document.getElementById(link.hash.slice(1)) }))
    .filter(entry => entry.section);
  let offset = 0;
  let pending = false;

  function updateCurrent() {
    pending = false;
    if (!entries.length) return;
    let current = entries[0];
    for (const entry of entries) {
      if (entry.section.getBoundingClientRect().top <= offset + 18) current = entry;
    }
    for (const entry of entries) {
      if (entry === current) entry.link.setAttribute('aria-current', 'location');
      else entry.link.removeAttribute('aria-current');
    }
  }

  function schedule() {
    if (!pending) {
      pending = true;
      requestAnimationFrame(updateCurrent);
    }
  }

  function updateLayout() {
    const headerHeight = header?.getBoundingClientRect().height ?? 0;
    const sticky = getComputedStyle(nav).position === 'sticky';
    offset = Math.ceil(headerHeight + (sticky ? nav.getBoundingClientRect().height + 8 : 0) + 14);
    page.style.setProperty('--resume-nav-offset', offset + 'px');
    schedule();
  }

  updateLayout();
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', updateLayout, { passive: true });
  window.addEventListener('hashchange', schedule);
  if (typeof ResizeObserver !== 'undefined') {
    const observer = new ResizeObserver(updateLayout);
    observer.observe(nav);
    if (header) observer.observe(header);
  }
}
