// List all pages of Northbank Ops (http://127.0.0.1:8102) as a role. GET only, no forms submitted.
// Usage: NODE_PATH=/opt/node22/lib/node_modules node crawl_all_pages.js [maker|checker] [out.json]
// Records per page: status, title, h1, links, forms (method/action/fields/buttons), tables (headers+row count), console errors.
// Links with delete/remove/logout/approve/reject/cancel/reset in the address are listed but NOT followed.
// Last run: 2026-12-12 after the morning release: passed as maker and checker, 91 pages each, same inventory as before (only the same 2 settings 404s).
const { chromium } = require('playwright');
const BASE = 'http://127.0.0.1:8102';
const role = process.argv[2] || 'maker';
const out = process.argv[3];
const SKIP = /delete|remove|logout|approve|reject|cancel|reset|\/role\?/i;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext();
  await ctx.addCookies([{ name: 'role', value: role, url: BASE }]);
  const seen = {}, skipped = new Set(), q = ['/'];
  while (q.length && Object.keys(seen).length < 400) {
    const u = q.shift(); if (seen[u]) continue;
    const p = await ctx.newPage(); const errs = [];
    p.on('console', m => m.type() === 'error' && errs.push(m.text()));
    p.on('pageerror', e => errs.push('pageerror ' + e.message));
    p.on('requestfailed', r => errs.push('reqfailed ' + r.url()));
    let status = null;
    try { const r = await p.goto(BASE + u, { waitUntil: 'networkidle', timeout: 15000 }); status = r.status(); } catch (e) { status = 'ERR ' + e.message.slice(0, 60); }
    const info = await p.evaluate(() => ({
      title: document.title, h1: [...document.querySelectorAll('h1,h2')].map(h => h.innerText).join(' / '),
      links: [...document.querySelectorAll('a[href]')].map(a => [a.innerText.trim(), a.getAttribute('href')]),
      forms: [...document.forms].map(f => ({ method: f.method, action: f.getAttribute('action'),
        fields: [...f.elements].filter(e => e.name).map(e => e.name + ':' + (e.type || e.tagName)),
        buttons: [...f.querySelectorAll('button,input[type=submit]')].map(x => x.innerText || x.value) })),
      tables: [...document.querySelectorAll('table')].map(t => ({ headers: [...t.querySelectorAll('th')].map(x => x.innerText), rows: t.querySelectorAll('tbody tr').length })),
      buttons: [...document.querySelectorAll('button')].map(x => x.innerText.trim()),
      text: document.body.innerText.slice(0, 600) }));
    seen[u] = { status, errs, ...info };
    for (const [, h] of info.links) {
      if (!h || h.startsWith('#') || /^(mailto|javascript|http)/.test(h) && !h.startsWith(BASE)) continue;
      const path = h.replace(BASE, '');
      if (SKIP.test(path)) { skipped.add(path); continue; }
      if (!seen[path] && !q.includes(path)) q.push(path);
    }
    await p.close();
  }
  const res = { role, pages: seen, skipped: [...skipped] };
  if (out) require('fs').writeFileSync(out, JSON.stringify(res, null, 1));
  for (const [u, s] of Object.entries(seen))
    console.log(s.status, u, '|', s.title, '|', s.h1, '| forms:', s.forms.length, 'tables:', s.tables.length, s.errs.length ? '| ERR ' + s.errs.join(';').slice(0, 100) : '');
  console.log('SKIPPED', [...skipped].join(' '));
  await b.close();
})();
