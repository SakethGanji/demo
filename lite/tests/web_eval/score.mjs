// Scorer: compares tool output with hand-written ground truth (gt.json / gt-real.json). Same logic for every tool.
import fs from 'node:fs'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
const ROOT = process.env.LITE_SPIKES || '/home/user/demo/lite-prototype-spikes'; const HERE = new URL('.', import.meta.url).pathname;
export const gt = JSON.parse(fs.readFileSync(HERE + 'gt.json', 'utf8'));
export const gtReal = JSON.parse(fs.readFileSync(HERE + 'gt-real.json', 'utf8'));
export const gtR2 = JSON.parse(fs.readFileSync(HERE + 'gt-r2.json', 'utf8'));
const TBL = { LOAN_BANDS: '0.189', TAX: '44725', OVERDRAFT_FEE: '34', WIRE_FEE: '45', FEE_SCHEDULE: '9999.99', RATES: '0.0425', maxUploadMb: '12', LIMITS: '75000', TAX_BRACKETS: '0.32', MDR: '0.0275', PAYOUT_TIERS: '0.019', MAX_PAYMENT: '100000', SHIPPING: '12.5', DISCOUNTS: 'pct', MAX_QTY: '999', FEES: '0.25', BANDS: '250000' };
const normP = (s) => (s || '').replace(/\/\/[^/@]*@/, '//').replace(/\{[^}]*\}/g, '{}').replace(/\?.*$/, '').replace(/:\w+/g, '{}').replace(/\/+$/, '');
const mth = (m) => (m || '').toUpperCase();
export function matchEndpoint(g, e) {
  const gp = normP(g.p), ep = normP(e.url || e.path_template || '');
  const pathOk = ep === gp || ep.endsWith(gp.startsWith('/') || /^https?:|^wss?:/.test(gp) ? gp : '/' + gp) || (ep.includes('{}') && gp.includes('{}') && ep.replace(/\{\}/g, '').endsWith(gp.replace(/\{\}/g, '')));
  if (!pathOk) return 0;
  const m = mth(e.method);
  return g.m === '*' || m === g.m || (g.m === 'GET' && m === 'REQUEST') ? 2 : 1; // 2 = path+method, 1 = path only
}
export function scoreEndpoints(G, items, tol = [], app = null) {
  const found = [], pathOnly = [], used = new Set();
  for (const g of G) { let best = 0; items.forEach((e, i) => { const r = matchEndpoint(g, e); if (r > best) { best = r; if (r === 2) used.add(i); } }); if (best === 2) found.push(g); else if (best === 1) pathOnly.push(g); }
  // path-only matches also mark the items as explained
  const explained = items.map((e) => G.some((g) => matchEndpoint(g, e)) || tol.some((t) => (e.url || '').includes(t)));
  const fp = items.filter((e, i) => !explained[i]);
  const needAbs = (g) => /^[a-z]+:/.test(g.p) || (app && /^https?:/.test(app.base || '') && !(app.sameOrigin || []).some((x) => g.p.includes(x)));
  const needing = G.filter(needAbs), gotAbs = needing.filter((g) => found.includes(g) && items.some((e) => matchEndpoint(g, e) === 2 && /^[a-z]+:\/\//i.test(e.url || ''))).length;
  return { gt: G.length, found: found.length, needFullUrl: needing.length, gotFullUrl: gotAbs, pathOnly: pathOnly.length, missed: G.filter((g) => !found.includes(g) && !pathOnly.includes(g)).map((g) => g.m + ' ' + g.p), items: items.length, fp: fp.length, fpList: fp.slice(0, 12).map((e) => mth(e.method) + ' ' + (e.url || '').slice(0, 90)) };
}
const mask = (s) => (s.length <= 12 ? s.slice(0, 3) + '***' : s.slice(0, 6) + '...' + s.slice(-3));
export function tokenOf(dir, needle) { // expand a needle to the enclosing string literal in the shipped files
  const walk = (p, out = []) => { const st = fs.statSync(p); if (st.isDirectory()) for (const n of fs.readdirSync(p)) walk(path.join(p, n), out); else if (/\.(js|html|mjs|env|json)$/.test(p)) out.push(p); return out; };
  for (const f of walk(dir)) { const t = fs.readFileSync(f, 'utf8'); const i = t.indexOf(needle); if (i < 0) continue; let a = i, b = i + needle.length; while (a > 0 && !/['"`\s=]/.test(t[a - 1])) a--; while (b < t.length && !/['"`\s]/.test(t[b])) b++; return t.slice(a, b); }
  return null;
}
export function scoreSecrets(dir, needles, bait, tolerated, items) {
  const rows = (needles || []).map((n) => { const tok = tokenOf(dir, n); return { n, tok }; });
  const lenOf = (v) => { const m = /\(len (\d+)\)/.exec(v || ''); return m ? +m[1] : null; };
  const hit = (it, tok) => tok && ((lenOf(it.value) !== null && lenOf(it.value) >= tok.length && lenOf(it.value) <= tok.length + 7 && (it.value || '').replace(/ \(len \d+\)/, '').endsWith(tok.slice(-3))) || (it.value || '').includes(tok.slice(0, 6)) || (it.value || '').includes(mask(tok).slice(0, 8)) || (tok.length > 12 && (it.value || '').includes(tok.slice(-3)) && (it.value||'').includes(tok.slice(0,3))));
  const found = rows.filter((r) => items.some((it) => it.confidence !== 'info' && hit(it, r.tok)));
  const foundHM = rows.filter((r) => items.some((it) => /^(high|medium)$/.test(it.confidence) && hit(it, r.tok)));
  const explainedTok = [...rows, ...(bait || []).map((n) => ({ tok: tokenOf(dir, n) })), ...(tolerated || []).map((n) => ({ tok: tokenOf(dir, n) }))];
  const hm = items.filter((it) => /^(high|medium)$/.test(it.confidence));
  const fp = hm.filter((it) => !explainedTok.some((r) => hit(it, r.tok)) && !rows.some((r) => hit(it, r.tok)));
  const baitHits = (bait || []).filter((b) => { const t = tokenOf(dir, b); return items.some((it) => /^(high|medium)$/.test(it.confidence) && hit(it, t)); });
  return { gt: rows.length, found: found.length, foundHM: foundHM.length, missed: rows.filter((r) => !found.includes(r)).map((r) => r.n.slice(0, 24)), highMedItems: hm.length, fp: fp.length, fpList: fp.slice(0, 8).map((i) => i.kind + ' ' + i.value), lowLeads: items.filter((i) => i.confidence === 'low').length, baitHigh: baitHits.length, missingToken: rows.filter((r) => !r.tok).length };
}
const clean = (s) => s.replace(/[\\"' ]/g, '');
export function scoreRules(needles, ruleItems, tableItems) {
  const rj = ruleItems.map((i) => clean(JSON.stringify(i)));
  const rows = needles.map((n) => {
    const alts = n.split('|'); const ok = (j) => alts.some((a) => { if (/^length:/.test(a)) { const nums = a.slice(7).split('..'); return /length/.test(j) && nums.some((x) => new RegExp('(^|[^0-9.])' + x.replace('.', '\\.') + '([^0-9]|$)').test(j)); } if (/^[\d.]+$/.test(a)) return new RegExp('(^|[^0-9.])' + a.replace('.', '\\.') + '([^0-9]|$)').test(j); return j.includes(clean(a)); });
    return { n, ok: rj.some(ok) };
  });
  return { gt: rows.length, found: rows.filter((r) => r.ok).length, missed: rows.filter((r) => !r.ok).map((r) => r.n), items: ruleItems.length };
}
export function scoreTables(names, items) {
  const j = items.map((i) => JSON.stringify(i));
  const rows = names.map((n) => ({ n, ok: j.some((s) => s.includes(TBL[n] || n)) }));
  return { gt: rows.length, found: rows.filter((r) => r.ok).length, missed: rows.filter((r) => !r.ok).map((r) => r.n) };
}
export function runLite(cli, tool, dirs, extra = [], store = (process.env.LITE_HOME || '/tmp') + '/web-eval-store') {
  const r = spawnSync('node', [cli, tool, ...dirs, '--store', store, '--budget', '1000', ...extra], { encoding: 'utf8', maxBuffer: 1 << 28, timeout: 300000 });
  let head; try { head = JSON.parse(r.stdout); } catch { return { error: (r.stdout + r.stderr).slice(0, 300), items: [] }; }
  if (head.error) return { error: head.error, items: [] };
  const raw = JSON.parse(fs.readFileSync(head.raw_path, 'utf8'));
  return { head, items: raw.items, record: raw.record };
}
