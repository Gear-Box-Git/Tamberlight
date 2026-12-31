// Draws every sheet in a page to its own picture. node render.cjs <page.html,page.html> <out folder>
// Also fails if writing runs off its sheet, or is too small to read from half a metre.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [pages, out] = [process.argv[2].split(','), process.argv[3]];
const SMALLEST = 13;   // CSS pixels, half a millimetre each

// Enlarges the words on each sheet until they fill it. Sheets with a full-size picture (class "fill") are left alone.
const FIT = all => all.forEach(e => {
  const [w, h] = e.dataset.size.split('x').map(Number);
  e.style.width = w * 2 + 'px'; e.style.height = h * 2 + 'px';
  if (e.querySelector('.fill')) return;
  const inner = document.createElement('div');
  inner.className = 'in';
  inner.append(...e.childNodes);
  e.append(inner);
  const box = e.getBoundingClientRect(), pad = parseFloat(getComputedStyle(e).paddingBottom) * 0.8;
  const fits = z => {
    inner.style.zoom = z;
    const flow = [...inner.children].filter(c => getComputedStyle(c).position !== 'absolute' && c.tagName !== 'STYLE');
    const tail = [...inner.children].filter(c => getComputedStyle(c).position === 'absolute' && c.style.bottom && c.dataset.over === undefined);
    const low = Math.max(...flow.map(c => c.getBoundingClientRect().bottom));
    const top = Math.min(box.bottom - pad, ...tail.map(c => c.getBoundingClientRect().top - 2));
    const wide = [...inner.querySelectorAll('td,p,h1,h2,b,svg,div,li,span')].every(c => c.getBoundingClientRect().right <= box.right - 6 || c.closest('svg svg, g'));
    return low <= top && wide;
  };
  let best = 1;
  for (let z = 1; z <= (e.classList.contains('slip') ? 6 : 1.7); z *= 1.015) if (fits(z)) best = z;
  inner.style.zoom = best;
});

(async () => {
  const browser = await chromium.launch();
  const list = [], wrong = [];
  for (const file of pages) {
    const css = '<link rel="stylesheet" href="style.css">';
    const tmp = path.join(path.dirname(file), '.' + path.basename(file));
    fs.writeFileSync(tmp, '<!doctype html><meta charset="utf-8">' + css + fs.readFileSync(file, 'utf8'));
    try {
      const byScale = {};
      const probe = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
      await probe.goto('file://' + tmp);
      await probe.evaluate(() => document.fonts.ready);
      await probe.$$eval('.s', FIT);
      const found = await probe.$$eval('.s', (all, least) => all.map(e => {
        const [w, h] = e.dataset.size.split('x').map(Number);
        const box = e.getBoundingClientRect(), bad = [];
        const words = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
        for (let t; (t = words.nextNode());) {
          if (!t.data.trim() || t.parentElement.closest('style,defs')) continue;
          const r = document.createRange(); r.selectNodeContents(t);
          const q = r.getBoundingClientRect();
          if (q.left < box.left + 1 || q.right > box.right - 1 || q.top < box.top - 6 || q.bottom > box.bottom + 4) bad.push('off the edge: ' + t.data.trim().slice(0, 40));
          if (!e.hasAttribute('data-fine') && parseFloat(getComputedStyle(t.parentElement).fontSize) < least) bad.push('too small: ' + t.data.trim().slice(0, 40));
        }
        return { name: e.id, w, h, px: Number(e.dataset.px || 2), text: e.innerText.replace(/\s+/g, ' ').trim(), bad };
      }), SMALLEST);
      for (const s of found) {
        (byScale[s.px] ||= []).push(s);
        for (const b of s.bad) wrong.push(`${path.basename(file)} #${s.name}: ${b}`);
        list.push({ name: s.name, mm: [s.w, s.h], px: s.px, text: s.text });
      }
      await probe.close();
      for (const [px, some] of Object.entries(byScale)) {
        const page = await browser.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: px / 2 });
        await page.goto('file://' + tmp);
        await page.evaluate(() => document.fonts.ready);
        await page.$$eval('.s', FIT);
        for (const s of some) await (await page.$('#' + s.name)).screenshot({ path: path.join(out, s.name + '.png') });
        await page.close();
      }
    } finally { fs.unlinkSync(tmp); }
  }
  await browser.close();
  fs.writeFileSync(path.join(out, 'list.json'), JSON.stringify(list));
  if (wrong.length) { console.error(wrong.join('\n')); process.exit(1); }
})();
