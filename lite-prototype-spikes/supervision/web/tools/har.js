// HAR correlation: static endpoints vs observed requests, unmatched in both directions.
import fs from 'node:fs';
import { endpoints } from './endpoints.js';
const norm = (p) => p.replace(/\/+$/, '') || '/';
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const toRe = (tmpl) => new RegExp('(^|/)' + tmpl.split(/\{[^}]*\}/).map(esc).join('[^/]+') + '$');
export const har = { run(ctx, o) {
  if (!o.har) throw new Error('--har FILE required');
  const h = JSON.parse(fs.readFileSync(o.har, 'utf8')), lim = [...ctx.limitations];
  const obs = new Map();
  for (const e of h.log.entries) { let u; try { u = new URL(e.request.url); } catch { continue; } const p = norm(u.pathname); if (/\.(js|css|map|html|png|ico|svg|woff2?)$/i.test(p) || p === '/') continue; const k = e.request.method + ' ' + p; if (!obs.has(k)) obs.set(k, { method: e.request.method, path: p, host: u.host, status: [], count: 0, body_keys: null }); const r = obs.get(k); r.count++; r.status.push(e.response.status); try { const b = JSON.parse((e.request.postData || {}).text || 'null'); if (b && typeof b === 'object') r.body_keys = Object.keys(b); } catch {} }
  const st = endpoints(ctx); lim.push(...st.limitations);
  const stat = st.items.filter((x) => x.kind !== 'base_url');
  const used = new Set(), items = [];
  for (const s of stat) {
    let path = s.path_template; try { if (/^https?:/.test(path)) path = new URL(path.replace(/\{[^}]*\}/g, 'x')).pathname + ''; } catch {}
    const re = toRe(s.base || /^https?:/.test(s.path_template) ? new URL(s.url.replace(/\{[^}]*\}/g, 'x'), 'http://x').pathname.replace(/x/g, '{x}') : path);
    const re2 = toRe(path.startsWith('/') ? path : '/' + path);
    const hit = [...obs.entries()].filter(([, r]) => (s.method === 'UNKNOWN' || r.method === s.method) && (re.test(r.path) || re2.test(r.path)));
    if (hit.length) { for (const [k] of hit) used.add(k); items.push({ result: 'matched', method: s.method, static: s.url, observed: hit.map(([, r]) => `${r.method} ${r.path} x${r.count} [${[...new Set(r.status)]}]`), match: 'path template (suffix, host ignored)' + (s.method === 'UNKNOWN' ? '; method not known statically' : ''), body_keys_static: s.body_keys, body_keys_observed: hit[0][1].body_keys, body_keys_agree: s.body_keys && hit[0][1].body_keys ? s.body_keys.slice().sort().join() === hit[0][1].body_keys.slice().sort().join() : null }); }
    else items.push({ result: 'static_unmatched', method: s.method, static: s.url, note: 'not seen in HAR (flow may not have exercised it)' });
  }
  for (const [k, r] of obs) if (!used.has(k)) items.push({ result: 'har_unmatched', observed: `${r.method} ${r.path} x${r.count}`, host: r.host, note: 'no static endpoint explains this request (dynamic URL, other bundle, or extractor miss)' });
  const c = (x) => items.filter((i) => i.result === x).length;
  lim.push('match is by path template with host ignored; static base URLs that differ from the recorded host are not treated as a mismatch');
  return { summary: `${c('matched')} matched, ${c('static_unmatched')} static-only, ${c('har_unmatched')} HAR-only (${obs.size} observed groups, ${stat.length} static)`, items, limitations: lim };
} };
