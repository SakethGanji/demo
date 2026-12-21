// Endpoint extraction by AST: string/template/concat folding, config-derived base URLs, HTTP method, body keys.
import { walk, fold, render, line, keyName, calleeName, snippet } from '../lib/ast.js';
import { parseUnits, buildEnv } from '../lib/units.js';

const METHODS = new Set(['get', 'post', 'put', 'delete', 'patch', 'head', 'options', 'request', 'del']);
const NOISE = /(w3\.org|lodash\.com|openjsf\.org|github\.com|mozilla\.org|reactjs\.org|momentjs\.com|npmjs|ecma-international|json-schema\.org|underscorejs|localhost$)/i;
const urlLike = (s) => /^(https?|wss?):\/\/[^\s/]+/i.test(s) || /^\/(api|v\d+|rest|graphql|services?|rpc|ws|auth|oauth|admin|internal)\b/i.test(s) || /\/api\//.test(s);
const pathLike = (s) => /^\/[\w.~-]/.test(s) && !/\s/.test(s) && s.length > 2;

export function endpoints(ctx) {
  const { units, errs } = parseUnits(ctx), env = buildEnv(units);
  const found = [], consumed = new Set(), wrappers = new Map(), bases = new Set();
  for (const u of units) walk(u.ast, (n) => { // axios.create({baseURL}) / {baseURL: ...}
    if (n.type === 'Property' && /^(baseURL|baseUrl|apiBase|API_BASE|apiUrl|API_URL)$/i.test(keyName(n) || '')) { const f = fold(n.value, env); if (f && f.every((x) => x.s !== undefined) && /^(https?:\/\/|\/)/.test(render(f))) bases.add(render(f)); }
  });
  const baseList = [...bases];

  function add(u, n, urlNode, method, extra = {}) {
    const notes = [], f = fold(urlNode, env, true, notes);
    if (!f) return false;
    const tmpl = render(f), lead = f[0], lim = [];
    let confidence = extra.confidence || 'high', baseInfo = null;
    const isAbs = /^(https?|wss?):\/\//i.test(tmpl);
    if (!urlLike(tmpl) && !extra.call) return false;
    if (!isAbs && !pathLike(tmpl) && !tmpl.startsWith('{')) { if (!(extra.call && tmpl.includes('/'))) return false; }
    if (NOISE.test(tmpl)) return false;
    if (lead.d !== undefined) { lim.push(`URL begins with runtime value {${lead.d}}: base unresolved`); confidence = 'medium'; }
    const dyn = f.filter((x) => x.d !== undefined).map((x) => x.d);
    if (dyn.length) lim.push(`dynamic segment(s) from runtime value: ${[...new Set(dyn)].join(', ')}`);
    if (notes.some((x) => x.includes('also bound'))) { lim.push('constant resolved by name; same name bound elsewhere in file (minified scope ambiguity)'); confidence = 'medium'; }
    if (notes.length) baseInfo = [...new Set(notes)].join('; ');
    let full = tmpl;
    if (!isAbs && tmpl.startsWith('/') && extra.call && baseList.length === 1) { full = baseList[0].replace(/\/$/, '') + tmpl; baseInfo = 'baseURL config ' + baseList[0] + ' (assumed to be the client used here)'; }
    else if (!isAbs && tmpl.startsWith('/') && baseList.length > 1) lim.push('multiple baseURL values in app; relative path not attributed: ' + baseList.join(' | '));
    if (!extra.call) confidence = confidence === 'high' ? 'low' : confidence, lim.push('bare string literal, no HTTP call attached (method unknown)');
    if (!method) method = 'UNKNOWN';
    found.push({ method, url: full, path_template: tmpl, base: baseInfo, confidence, body_keys: extra.body || null, file: u.rel, origin: u.origin, loc: line(urlNode), via: extra.via || 'literal', limitations: lim, _node: n });
    mark(urlNode); return found[found.length - 1];
  }
  const mark = (n) => { consumed.add(n); walk(n, (c) => { consumed.add(c); }); };
  const objProp = (o, name) => o && o.type === 'ObjectExpression' ? o.properties.find((p) => p.type === 'Property' && keyName(p) === name) : null;
  const bodyKeys = (n) => {
    if (!n) return null;
    if (n.type === 'ObjectExpression') return n.properties.map((p) => (p.type === 'Property' ? keyName(p) : '...spread')).filter(Boolean);
    if (n.type === 'CallExpression' && calleeName(n.callee) === 'stringify' && n.arguments[0]) return bodyKeys(n.arguments[0]);
    return null;
  };
  const methodOf = (opts, dflt) => { const p = objProp(opts, 'method'); const f = p && fold(p.value, env); return f ? render(f).toUpperCase() : dflt; };

  for (const u of units) walk(u.ast, (n) => {
    if (consumed.has(n)) return false;
    if (n.type === 'CallExpression') {
      const name = calleeName(n.callee), a = n.arguments;
      let rec = null;
      if (name === 'fetch' && a[0]) rec = add(u, n, a[0], methodOf(a[1], 'GET'), { call: true, via: 'fetch', body: bodyKeys((objProp(a[1], 'body') || {}).value) });
      else if (METHODS.has(name) && a[0] && n.callee.type === 'MemberExpression') {
        const isReq = name === 'request';
        if (isReq && a[0].type === 'ObjectExpression') { const p = objProp(a[0], 'url'); if (p) rec = add(u, n, p.value, methodOf(a[0], 'GET'), { call: true, via: 'request(config)', body: bodyKeys((objProp(a[0], 'data') || {}).value) }); }
        else if (!isReq) {
          const isBody = /^(post|put|patch)$/.test(name);
          rec = add(u, n, a[0], name === 'del' ? 'DELETE' : name.toUpperCase(), { call: true, via: '.' + name + '()', body: isBody ? bodyKeys(a[1]) : null });
        }
      } else if (name === 'ajax' || (a[0] && a[0].type === 'ObjectExpression' && (name === 'axios' || name === 'ajax' || name === '$'))) {
        const o = a.find((x) => x.type === 'ObjectExpression'), p = objProp(o, 'url') || objProp(o, 'uri');
        if (p) rec = add(u, n, p.value, methodOf(o, 'GET').toUpperCase() || 'GET', { call: true, via: name + '(config)', body: bodyKeys((objProp(o, 'data') || {}).value) });
      } else if (name === 'open' && a.length >= 2 && a[0].type === 'Literal' && /^[A-Za-z]+$/.test(a[0].value || '')) rec = add(u, n, a[1], String(a[0].value).toUpperCase(), { call: true, via: 'XMLHttpRequest.open' });
      else if (name === 'sendBeacon' && a[0]) rec = add(u, n, a[0], 'POST', { call: true, via: 'sendBeacon' });
      else if (/^(getJSON|get|post)$/.test(name || '') && n.callee.type === 'MemberExpression' && /^(\$|jQuery)$/.test(n.callee.object.name || '') && a[0]) rec = add(u, n, a[0], name === 'post' ? 'POST' : 'GET', { call: true, via: '$.' + name });
      if (rec && /^(POST|PUT|PATCH)$/.test(rec.method)) { const ba = a[name === 'fetch' ? 1 : 1]; if (ba && ba.type === 'Identifier') { let f = n; while (f && !/Function/.test(f.type)) f = f.__p; const pi = f ? f.params.findIndex((p) => p.name === ba.name) : -1; if (pi >= 0) { rec._fn = f; rec._pi = pi; } } }
      if (rec) { // wrapper detection: const quote = (b) => client.post('/x', b)
        let f = n; while (f && !/Function/.test(f.type)) f = f.__p;
        if (f && f.params.length) { const d = f.__p; const nm = d && d.type === 'VariableDeclarator' ? d.id.name : f.id ? f.id.name : d && d.type === 'Property' ? keyName(d) : null; if (nm) wrappers.set(nm, rec); }
      }
    } else if (n.type === 'NewExpression' && /^(WebSocket|EventSource)$/.test(n.callee.name || '') && n.arguments[0]) add(u, n, n.arguments[0], n.callee.name === 'WebSocket' ? 'WS' : 'SSE', { call: true, via: 'new ' + n.callee.name });
  });
  // second pass: bare literals not attached to a call
  for (const u of units) walk(u.ast, (n) => {
    if (consumed.has(n)) return false;
    if (!/^(Literal|TemplateLiteral|BinaryExpression)$/.test(n.type)) return;
    if (n.type === 'BinaryExpression' && n.operator !== '+') return;
    if (n.__p && n.__p.type === 'BinaryExpression' && n.__p.operator === '+') return; // outer handles it
    if (n.type === 'Literal' && typeof n.value !== 'string') return;
    if (n.__p && /ImportDeclaration|ExportAllDeclaration|ExportNamedDeclaration/.test(n.__p.type)) return;
    add(u, n, n, null, { call: false });
  });
  // call-site body keys through wrappers
  const FNS = found.filter((x) => x._fn);
  for (const u of units) walk(u.ast, (n) => {
    if (n.type !== 'CallExpression') return;
    const iife = FNS.find((w) => w._fn === n.callee), nm = calleeName(n.callee), w = iife || wrappers.get(nm);
    if (!w || !w._fn || !/^(POST|PUT|PATCH)$/.test(w.method)) return;
    const arg = n.arguments[w._pi]; if (!arg || arg.type !== 'ObjectExpression') return;
    const keys = bodyKeys(arg);
    w.body_keys = [...new Set([...(w.body_keys || []), ...keys])]; w.body_note = `keys from call site(s) of ${nm}() (union)`;
  });
  // dedupe
  const m = new Map();
  for (const e of found) {
    const k = e.method + ' ' + e.url.replace(/\{[^}]*\}/g, '{}'); const o = m.get(k);
    if (!o) { delete e._node; delete e._fn; delete e._pi; m.set(k, { ...e, count: 1 }); } else { o.count++; if (e.body_keys && !o.body_keys) o.body_keys = e.body_keys; }
  }
  let items = [...m.values()];
  for (const e of items) { e.kind = e.method === 'UNKNOWN' && /^https?:\/\/[^/]+(\/v?\d+|\/api)?\/?$/.test(e.url) ? 'base_url' : 'endpoint'; }
  // drop UNKNOWN literal duplicates that a real call already captured
  const calls = new Set(items.filter((x) => x.method !== 'UNKNOWN').map((x) => x.path_template));
  items = items.filter((x) => !(x.method === 'UNKNOWN' && calls.has(x.path_template)));
  if (ctx.useSrc) { const bt = ctx.bundleText(); for (const e of items.filter((x) => x.origin === 'sourcemap')) { const lit = e.path_template.split(/\{[^}]*\}/).sort((a, b) => b.length - a.length)[0]; const tail = lit.replace(/^https?:\/\/[^/]*/, '').slice(-18); e.in_bundle = tail.length > 3 ? bt.includes(tail) : null; if (e.in_bundle === false) e.limitations.push('literal not present in shipped bundle (tree-shaken/dead code?)'); } }
  const rank = { high: 0, medium: 1, low: 2 };
  items.sort((a, b) => rank[a.confidence] - rank[b.confidence] || a.url.localeCompare(b.url));
  const lim = [...ctx.limitations, ...errs];
  if (baseList.length) lim.push('baseURL config(s) found: ' + baseList.join(' | '));
  lim.push('constants resolved through lexical scopes (const/let/var, reassignment disables) and config property names; request bodies assigned from variables are not resolved; headers/auth not extracted here');
  const hi = items.filter((x) => x.method !== 'UNKNOWN').length; const nb = items.filter((x) => x.kind === 'base_url').length;
  return { summary: `${items.length - nb} endpoint candidates + ${nb} base URL(s) (${hi} with HTTP method, ${items.filter((x) => x.confidence === 'high').length} high confidence) in ${units.length} units (${ctx.useSrc ? 'recovered sources + bundle' : 'bundle code'})`, items, limitations: lim, partial: errs.length > 0 };
}
