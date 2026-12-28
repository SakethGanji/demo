// HAR: `harlist` lists every request (method, URL, status, mime, size, time, auth/signature headers); `har` correlates static endpoints with it.
import fs from 'node:fs';
import { readText } from '../lib/core.js';
import { endpoints } from './endpoints.js';

const SENSITIVE = /^(authorization|proxy-authorization|cookie|x-[\w-]*(key|token|sig|signature|secret|auth|csrf|xsrf|nonce|time(stamp)?)[\w-]*|[\w-]*api[-_]?key)$/i;
const ASSET = /\.(js|mjs|css|map|html?|png|jpe?g|gif|ico|svg|woff2?|ttf)$/i;
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const load = (f) => { const h = JSON.parse(readText(f)); if (!h.log || !Array.isArray(h.log.entries)) throw new Error('not a HAR file (no log.entries)'); return h.log.entries; };
const sig = (e) => (e.request.headers || []).map((h) => h.name).filter((n) => SENSITIVE.test(n));
const pathOf = (u) => { try { const x = new URL(u); return { host: x.host, origin: x.origin, path: x.pathname.replace(/\/+$/, '') || '/' }; } catch { return null; } };

export const harlist = { noctx: true, run(ctx, o) {
  if (!o.har) throw new Error('--har FILE required');
  const entries = load(o.har), lim = [];
  const items = entries.map((e, i) => {
    let body = null; try { const b = JSON.parse((e.request.postData || {}).text || 'null'); if (b && typeof b === 'object') body = Object.keys(b).slice(0, 12); } catch {}
    return { n: i + 1, method: e.request.method, url: e.request.url, status: e.response.status, mime: (e.response.content || {}).mimeType || undefined, size: e.response.bodySize >= 0 ? e.response.bodySize : (e.response.content || {}).size, time_ms: Math.round(e.time), auth_or_signature_headers: sig(e), post_body_keys: body, websocket_messages: e._webSocketMessages ? e._webSocketMessages.length : undefined };
  });
  const st = {}; for (const i of items) st[i.status] = (st[i.status] || 0) + 1;
  const signed = items.filter((i) => i.auth_or_signature_headers.some((h) => !/^cookie$/i.test(h)));
  if (entries.some((e) => !(e.response.content || {}).text)) lim.push('response bodies are absent or not embedded in this HAR (only headers/metadata listed)');
  lim.push('header VALUES are not copied (they can be secrets); only names of authorization/signature/key/token/csrf/cookie headers are listed');
  return { summary: `${items.length} requests; status ${Object.entries(st).map(([k, v]) => k + 'x' + v).join(' ')}; ${signed.length} carry auth/signature/key headers (${[...new Set(signed.flatMap((i) => i.auth_or_signature_headers))].join(', ') || 'none'})`, items, limitations: lim };
} };

export const har = { run(ctx, o) {
  if (!o.har) throw new Error('--har FILE required');
  const lim = [...ctx.limitations], obs = new Map();
  for (const e of load(o.har)) {
    const p = pathOf(e.request.url); if (!p || ASSET.test(p.path) || p.path === '/') continue;
    const k = e.request.method + ' ' + p.origin + p.path; if (!obs.has(k)) obs.set(k, { method: e.request.method, ...p, status: [], count: 0, headers: new Set() });
    const r = obs.get(k); r.count++; r.status.push(e.response.status); sig(e).forEach((h) => r.headers.add(h));
  }
  const st = endpoints(ctx); lim.push(...st.limitations);
  const stat = st.items.filter((x) => x.kind === 'endpoint' && !/^html form/.test(x.via));
  const used = new Set(), items = [];
  for (const s of stat) {
    const t = s.url.replace(/\{[^}]*\}|:\w+/g, '\u0001').replace(/\?.*$/, '').replace(/\/\/[^/@]*@/, '//');
    const m = /^(?:https?|wss?):\/\/([^/]*)(\/.*)?$/.exec(t), host = m && !m[1].includes('\u0001') ? m[1] : null, pth = m ? (m[2] || '/') : t;
    const re = new RegExp((m ? '^' : '(^|/)') + esc(pth.replace(/^\u0001/, '')).replace(/\u0001/g, '[^/]+') + '$');
    const hit = [...obs.entries()].filter(([, r]) => (/^(UNKNOWN|REST|RESOURCE|WS|SSE)/.test(s.method) || r.method === s.method) && re.test(r.path));
    if (hit.length) { hit.forEach(([k]) => used.add(k)); items.push({ result: 'matched', method: s.method, static: s.url, observed: hit.map(([, r]) => `${r.method} ${r.origin}${r.path} x${r.count} [${[...new Set(r.status)]}]`), observed_auth_headers: [...new Set(hit.flatMap(([, r]) => [...r.headers]))], static_headers: s.headers, host_matches_static: host ? hit.every(([, r]) => r.host === host) : null }); }
    else items.push({ result: 'static_unmatched', method: s.method, static: s.url, note: 'not seen in HAR (flow may not have exercised it)' });
  }
  for (const [k, r] of obs) if (!used.has(k)) items.push({ result: 'har_unmatched', observed: `${r.method} ${r.origin}${r.path} x${r.count}`, auth_headers: [...r.headers], note: 'no static endpoint explains this request (dynamic URL, other bundle, or extractor miss)' });
  const c = (x) => items.filter((i) => i.result === x).length;
  lim.push('match: method + path template; paths only: a different recorded host (staging/local server) still matches and is flagged host_matches_static=false; assets (js/css/html/images) are ignored');
  return { summary: `${c('matched')} matched, ${c('static_unmatched')} static-only, ${c('har_unmatched')} HAR-only (${obs.size} observed non-asset requests, ${stat.length} static endpoints)`, items, limitations: lim };
} };
