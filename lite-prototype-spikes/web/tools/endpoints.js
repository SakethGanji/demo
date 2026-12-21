// Endpoint extraction by AST. Call sites (fetch, XHR, axios + instances, $.ajax/get/post, $http/$resource, Angular HttpClient, WebSocket,
// EventSource, sendBeacon, Backbone url/urlRoot, form actions, GraphQL operations); strings are constant-folded (templates, concat,
// config objects, environment defaults); wrapper functions are followed (path and/or method taken from the caller's arguments).
import { walk, fold, render, line, keyName, snippet, chain, dyn } from '../lib/ast.js';
import { parseUnits, buildEnv } from '../lib/units.js';

const HTTP = /^(get|post|put|delete|patch|head|options|del)$/;
const NOISE = /(w3\.org|lodash\.com|openjsf\.org|github\.com|mozilla\.org|reactjs\.org|momentjs\.com|npmjs|ecma-international|json-schema\.org|underscorejs|localhost$|apache\.org|opensource\.org|spdx\.org|swagger\.io\/docs|facebook\.com|twitter\.com|instagram\.com|soundcloud|tiktok|example\.com\/?$|react\.dev|angular\.dev|sentry\.io|\[::)/i;
const abs = (s) => /^(https?|wss?):\/\/[^\s/]+/i.test(s);
const urlLike = (s) => abs(s) || /^\/(api|v\d+|rest|ws|graphql|services?|rpc|auth|oauth|admin|internal|legacy|cgi-bin)\b/i.test(s) || /\/api\//.test(s);
const pathLike = (s) => /^\/[\w.~-]/.test(s) && !/\s/.test(s) && s.length > 2;
const pnames = (F) => F.params.map((p) => (p.type === 'Identifier' ? p.name : p.type === 'AssignmentPattern' && p.left.type === 'Identifier' ? p.left.name : null));
const fnOf = (n) => { let f = n.__p; while (f && !/Function/.test(f.type)) f = f.__p; return f; };
const objProp = (o, ...names) => o && o.type === 'ObjectExpression' ? o.properties.find((p) => p.type === 'Property' && names.includes(keyName(p))) : null;
// is dynamic part i a whole path (BASE + path), as opposed to a path variable (/items/ + id)?
const pathy = (parts, i) => i === 0 || !/[\/=?&:]$/.test(parts[i - 1].s || '') || /path|url|uri|endpoint|route/i.test(parts[i].d);

export function endpoints(ctx) {
  const { units, errs } = parseUnits(ctx), env = buildEnv(units);
  const found = [], other = [], wrapB = new Map(), wrapS = new Map(), wrappers = [], insts = new Map(), calls = [];
  let nWrapper = 0;

  // ---- clients: axios.create({baseURL}) instances and axios.defaults.baseURL = X
  const baseOf = (valueNode) => { const notes = [], f = fold(valueNode, env, true, notes); return f ? { parts: f, notes } : null; };
  const instKey = (node) => { if (node.type === 'Identifier') { const b = env.find(node, node.name); return b || node.name; } return chain(node); };
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'CallExpression' && n.callee.type === 'MemberExpression' && n.callee.property.name === 'create' && n.arguments[0]) {
      const p = objProp(n.arguments[0], 'baseURL', 'baseUrl'), t = n.__p;
      if (p) { const tk = t.type === 'VariableDeclarator' ? instKey(t.id) : t.type === 'AssignmentExpression' ? instKey(t.left) : null; if (tk) insts.set(tk, baseOf(p.value) || { parts: null }); }
    } else if (n.type === 'AssignmentExpression' && n.left.type === 'MemberExpression' && /^(baseURL|baseUrl)$/.test(n.left.property.name || '') && /defaults$/.test(chain(n.left.object) || '')) insts.set(instKey(n.left.object.object), baseOf(n.right) || { parts: null });
    else if (n.type === 'AssignmentExpression' && n.left.type === 'MemberExpression' && /headers/.test(chain(n.left.object) || '') || (n.type === 'Property' && keyName(n) === 'setHeaders' && n.value.type === 'ObjectExpression')) {
      const hs = n.type === 'Property' ? n.value.properties.map(keyName) : [n.left.computed ? n.left.property.value : n.left.property.name];
      other.push({ kind: 'header_injection', headers: hs.filter(Boolean), file: u.rel, loc: line(n), note: 'request header set by code (interceptor/default); applies to calls of that client' });
    }
  });

  // ---- method specs: {s:'GET'} literal | {param} method taken from a parameter | {initParam} method inside an options parameter
  const fmethod = (v, F) => { const f = fold(v, env, true); if (f && f.every((x) => x.s !== undefined)) return { s: render(f).toUpperCase() }; if (v.type === 'Identifier' && F && pnames(F).includes(v.name)) return { param: v.name }; return { s: 'UNKNOWN' }; };
  const optsMethod = (o, dflt, F) => {
    if (!o) return { s: dflt };
    const srcs = o.type === 'ObjectExpression' ? [o, ...o.properties.filter((p) => p.type === 'SpreadElement').map((p) => p.argument)] : o.type === 'CallExpression' && chain(o.callee) === 'Object.assign' ? o.arguments : [o];
    for (const x of srcs) {
      const p = objProp(x, 'method', 'type'); if (p) return fmethod(p.value, F);
      if (x.type === 'Identifier' && F && pnames(F).includes(x.name)) return { initParam: x.name };
    }
    return srcs.some((x) => x.type === 'Identifier' || x.type === 'CallExpression') ? { s: dflt, note: 'method may come from a variable options object' } : { s: dflt };
  };

  // ---- classify a call/new expression into a request site
  function classify(n) {
    const F = fnOf(n), a = n.arguments;
    if (n.type === 'NewExpression') { const nm = n.callee.name; if (/^(WebSocket|EventSource)$/.test(nm) && a[0]) return { u: a[0], m: { s: nm === 'WebSocket' ? 'WS' : 'SSE' }, via: 'new ' + nm, known: true }; if (nm === 'Request' && a[0]) return { u: a[0], m: optsMethod(a[1], 'GET', F), via: 'new Request', known: true }; return null; }
    const k = n.callee, name = k.type === 'Identifier' ? k.name : k.type === 'MemberExpression' ? (k.computed ? (k.property.type === 'Literal' ? String(k.property.value) : null) : k.property.name) : null;
    if (!name) return null;
    const root = k.type === 'MemberExpression' ? chain(k.object) : null, ik = k.type === 'MemberExpression' && k.object.type !== 'CallExpression' ? instKey(k.object) : null;
    const inst = ik && insts.has(ik) ? insts.get(ik) : null, known = !!inst || /^(\$|jQuery|axios|\$http|http|this\.http|this\.\$http|\$\.ajax)$/.test(root || '');
    const cfg = a[0] && a[0].type === 'ObjectExpression' ? objProp(a[0], 'url', 'uri') : null;
    let s = null;
    if (name === 'fetch' || name === 'sendBeacon') s = a[0] && { u: a[0], m: name === 'fetch' ? optsMethod(a[1], 'GET', F) : { s: 'POST' }, opts: a[1], via: name, known: true };
    else if ((/^(ajax|request|axios|\$http)$/.test(name) || (cfg && a.length === 1 && objProp(a[0], 'method', 'type'))) && (cfg || (a[0] && /^(ajax|axios|\$http)$/.test(name)))) {
      if (cfg) s = { u: cfg.value, m: optsMethod(a[0], 'GET', F), opts: a[0], via: name + '(config)', known: true };
      else if (/^(ajax|axios)$/.test(name) && a[0].type !== 'ObjectExpression') s = { u: a[0], m: optsMethod(a[1], 'GET', F), opts: a[1], via: name, known: true };
    } else if (name === 'request' && a.length >= 2 && a[0].type === 'Literal') s = { u: a[1], m: fmethod(a[0], F), opts: a[2], via: '.request(method,url)', known };
    else if (HTTP.test(name) && k.type === 'MemberExpression' && a[0]) s = { u: a[0], m: { s: name === 'del' ? 'DELETE' : name.toUpperCase() }, opts: /^(post|put|patch)$/.test(name) ? a[2] : a[1], via: '.' + name + '()', known };
    else if (name === 'open' && a.length >= 2 && (a[0].type === 'Literal' || a[0].type === 'Identifier') && k.type === 'MemberExpression') s = { u: a[1], m: fmethod(a[0], F), via: 'XMLHttpRequest.open', known: a[0].type === 'Literal' && /^[A-Za-z]{3,7}$/.test(a[0].value) };
    else if (/^(getJSON|getScript)$/.test(name) && a[0]) s = { u: a[0], m: { s: 'GET' }, via: '$.' + name, known: true };
    else if (name === 'load' && k.type === 'MemberExpression' && k.object.type === 'CallExpression' && /^(\$|jQuery)$/.test(k.object.callee.name || '') && a[0] && a[0].type !== 'FunctionExpression') s = { u: a[0], m: { s: 'GET' }, via: '$(sel).load', known: true };
    else if (name === '$resource' && a[0]) { s = { u: a[0], m: { s: 'RESOURCE' }, via: '$resource', known: true }; const acts = a[2]; if (acts && acts.type === 'ObjectExpression') for (const p of acts.properties) { const url = objProp(p.value, 'url'), me = objProp(p.value, 'method'); if (url) site(n, { u: url.value, m: me ? fmethod(me.value, F) : { s: 'GET' }, via: '$resource action', known: true, inst }); } }
    if (s) s.inst = inst;
    return s;
  }
  const hdrs = (o) => { const h = o && objProp(o, 'headers'); return h && h.value.type === 'ObjectExpression' ? h.value.properties.map(keyName).filter(Boolean) : []; };

  // ---- site handling: fold URL; either emit, or register as a wrapper when path/method come from parameters
  function site(n, s) {
    if (s.u.type === 'ConditionalExpression') { site(n, { ...s, u: s.u.consequent }); return site(n, { ...s, u: s.u.alternate }); } // cond ? a : b: both targets are reachable
    const u = unitOf(n), notes = [], F = fnOf(n);
    const dynFold = (x) => fold(x, env, false, notes) || (x.type === 'BinaryExpression' && x.operator === '+' ? [...dynFold(x.left), ...dynFold(x.right)] : [dyn(x)]);
    let parts = fold(s.u, env, true, notes) || (/^(BinaryExpression|MemberExpression)$/.test(s.u.type) ? dynFold(s.u) : null);
    if (!parts && s.u.type === 'Identifier' && F && pnames(F).includes(s.u.name)) parts = [dyn(s.u)];
    if (!parts) return other.push({ kind: 'unresolved_site', via: s.via, method: s.m.s || 'param', reason: 'URL is a runtime value the static folder cannot resolve', expr: snippet(u.src, s.u, 90), file: u.rel, loc: line(n) });
    const o = { parts, m: s.m, via: s.via, known: s.known, inst: s.inst, headers: hdrs(s.opts), notes, n, u, node: s.u };
    finish(o);
  }
  function finish(o) {
    const F = fnOf(o.n), pn = F ? pnames(F) : [];
    const dep = o.parts.some((p, i) => p.d && pn.includes(p.d) && pathy(o.parts, i)), mdep = (o.m.param && pn.includes(o.m.param)) || (o.m.initParam && pn.includes(o.m.initParam));
    if (F && (dep || mdep)) {
      const w = { id: ++nWrapper, o, F, params: pn, uses: 0 }; wrappers.push(w);
      const p = F.__p, own = p && p.__p && p.__p.__p;
      if (p && p.type === 'VariableDeclarator' && p.id.type === 'Identifier') wrapB.set(env.find(p, p.id.name) || p.id.name, w);
      else if (F.id) wrapB.set(env.find(F, F.id.name) || F.id.name, w);
      else if (p && p.type === 'AssignmentExpression' && chain(p.left)) wrapS.set(chain(p.left), w);
      else if (p && /^(Property|MethodDefinition)$/.test(p.type) && p.key) { const nm = p.key.name || p.key.value, ow = p.type === 'MethodDefinition' ? 'this' : own && own.type === 'VariableDeclarator' ? own.id.name : p.__p.__p && p.__p.__p.type === 'AssignmentExpression' ? chain(p.__p.__p.left) : null; if (ow) wrapS.set(ow + '.' + nm, w); }
      return true;
    }
    emit(o);
  }
  const unitOf = (n) => { let r = n; while (r.__p) r = r.__p; return units.find((x) => x.ast === r) || units[0]; };

  function emit(o) {
    const { parts } = o, lim = [];
    if (!parts.some((p) => p.s)) return other.push({ kind: 'unresolved_site', via: o.via, reason: 'URL has no literal part (fully runtime value)', expr: render(parts), file: o.u.rel, loc: line(o.node) });
    let tmpl = render(parts), conf = 'high', info = o.notes.length ? [...new Set(o.notes)].join('; ') : null, resolution = null;
    const isAbs = abs(tmpl);
    if (NOISE.test(tmpl) || (!isAbs && !/\/|\.\w{2,5}(\?|$)|^\{/.test(tmpl))) return; // a bare token like 'summary' is a map key, not a URL
    if (!o.known && !urlLike(tmpl) && !pathLike(tmpl) && !(parts[0].d && parts[1] && /^\//.test(parts[1].s || ''))) return;
    if (!o.known && !isAbs && !pathLike(tmpl) && !tmpl.startsWith('{')) return;
    if (parts[0].d !== undefined) { lim.push(`URL begins with runtime value {${parts[0].d}}: base unresolved` + (parts[0].env ? ' (environment constant)' : '')); conf = 'medium'; resolution = 'unresolved'; }
    else if (o.notes.some((x) => /default value/.test(x))) resolution = 'default of a runtime override';
    else if (isAbs) resolution = 'resolved';
    const dyns = parts.filter((x) => x.d !== undefined && x !== parts[0]).map((x) => x.d); if (dyns.length) lim.push('dynamic segment(s) from runtime value: ' + [...new Set(dyns)].join(', '));
    if (o.notes.some((x) => /default value/.test(x))) lim.push('base uses a default; a runtime override exists: ' + o.notes.find((x) => /default value/.test(x)));
    let url = tmpl; if (/^[a-z]+:\/\/[^/@]*:[^/@]*@/i.test(url)) { url = url.replace(/\/\/[^/@]*@/, '//***:***@'); lim.push('URL embeds credentials (masked here): see secrets tool'); }
    const base = o.inst && o.inst.parts ? render(o.inst.parts) : null, bases = new Set(); 
    if (!isAbs && tmpl.startsWith('/') && o.inst && base) { url = base.replace(/\/$/, '') + tmpl; info = (info ? info + '; ' : '') + 'client baseURL ' + base; resolution = /\{/.test(base) ? 'unresolved' : 'resolved'; if (/\{/.test(base)) lim.push('client baseURL is a runtime value: ' + base); }
    else if (!isAbs && tmpl.startsWith('/') && o.inst && !base) lim.push('client created without a resolvable baseURL');
    if (o.m.note) lim.push(o.m.note);
    found.push({ kind: 'endpoint', method: o.m.s || 'UNKNOWN', url, path_template: tmpl, base_resolution: resolution, base: info, confidence: conf, headers: o.headers.length ? o.headers : undefined, file: o.u.rel, origin: o.u.origin, loc: line(o.node), via: o.via, limitations: lim });
  }

  // ---- pass 1: every call site
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'CallExpression') { calls.push(n); const s = classify(n); if (s && s.u) site(n, s); }
    else if (n.type === 'NewExpression') { const s = classify(n); if (s && s.u) site(n, s); }
    else if (n.type === 'Property' && /^(url|urlRoot)$/.test(keyName(n) || '') && n.__p.__p && n.__p.__p.type === 'CallExpression' && chain(n.__p.__p.callee) && /\.extend$/.test(chain(n.__p.__p.callee))) site(n, { u: n.value, m: { s: 'REST (Backbone)' }, via: 'Backbone ' + keyName(n), known: true });
  });
  // ---- pass 2: instantiate wrappers at their call sites (wrappers of wrappers: up to 5 rounds)
  const seen = new Set(); let more = true;
  for (let round = 0; round < 5 && more; round++) {
    more = false; const before = wrappers.length;
    for (const n of calls) {
      const w = n.callee.type === 'Identifier' ? wrapB.get(env.find(n, n.callee.name) || n.callee.name) : wrapS.get(chain(n.callee));
      if (!w || fnOf(n) === w.F || seen.has(n.start + ':' + w.id + ':' + n.end)) continue;
      seen.add(n.start + ':' + w.id + ':' + n.end); w.uses++;
      const arg = (name) => n.arguments[w.params.indexOf(name)], sub = [], notes = [...w.o.notes];
      for (const p of w.o.parts) { if (p.d !== undefined && w.params.includes(p.d)) { const a = arg(p.d); sub.push(...((a && fold(a, env, false, notes)) || (a ? [dyn(a)] : [p]))); } else sub.push(p); }
      let m = w.o.m;
      if (m.param) { const a = arg(m.param), f = a && fold(a, env, true); m = f && f.every((x) => x.s !== undefined) ? { s: render(f).toUpperCase() } : { s: 'UNKNOWN', note: 'method passed as a runtime value' }; }
      else if (m.initParam) { const a = arg(m.initParam); m = a && a.type === 'ObjectExpression' ? optsMethod(a, 'GET', fnOf(n)) : a ? { s: 'UNKNOWN', note: 'options passed as a variable' } : { s: 'GET' }; }
      const merged = []; for (const x of sub) { const l = merged[merged.length - 1]; if (l && l.s !== undefined && x.s !== undefined) l.s += x.s; else merged.push({ ...x }); }
      finish({ ...w.o, parts: merged, m, n, u: unitOf(n), node: n, via: w.o.via + ' via wrapper', notes });
    }
    more = wrappers.length > before;
  }
  for (const w of wrappers) if (!w.uses) other.push({ kind: 'unresolved_site', via: w.o.via, reason: 'request path/method comes from a function parameter and no call of that function was found (or it is exported/dynamic)', expr: render(w.o.parts), file: w.o.u.rel, loc: line(w.o.n) });

  // ---- GraphQL operations, bare URL literals, HTML forms
  const consumed = new Set(found.map((x) => x.file + ':' + x.loc));
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'Literal' && typeof n.value === 'string' || n.type === 'TemplateLiteral') {
      const txt = n.type === 'Literal' ? n.value : n.quasis.map((q) => q.value.cooked).join('?');
      const m = txt.length < 4000 && /^\s*(query|mutation|subscription)\s+(\w+)?\s*(\([^)]*\))?\s*\{\s*([\w:]+)?/.exec(txt);
      if (m) { other.push({ kind: 'graphql_operation', type: m[1], name: m[2] || '(anonymous)', root_field: m[4] || null, file: u.rel, loc: line(n) }); return; }
      if (n.type === 'Literal' && !consumed.has(u.rel + ':' + line(n)) && (abs(txt) || (/^\/[\w-]+\/[\w./{}-]+$/.test(txt) && txt.length > 5)) && !NOISE.test(txt) && !/\.(js|css|png|svg|html)$/.test(txt) && !/^\/(\w+\/)?\w*$/.test(txt) && !(n.__p && /Import|Export/.test(n.__p.type))) other.push({ kind: 'literal_lead', method: 'UNKNOWN', url: txt, confidence: 'low', file: u.rel, loc: line(n), via: 'literal', limitations: ['URL-like string with no recognised request call attached'] });
    }
  });
  for (const f of ctx.forms || []) found.push({ kind: 'endpoint', method: f.method, url: f.action, path_template: f.action, confidence: 'high', file: f.file, via: 'html form action', limitations: [] });

  // ---- dedupe
  const m = new Map();
  for (const e of found) { const k = e.method + ' ' + e.url.replace(/\{[^}]*\}/g, '{}'); const o = m.get(k); if (!o) m.set(k, { ...e, count: 1 }); else o.count++; }
  const items = [...m.values()].sort((a, b) => ({ high: 0, medium: 1, low: 2 }[a.confidence] - { high: 0, medium: 1, low: 2 }[b.confidence]) || a.url.localeCompare(b.url));
  const known = new Set(items.map((x) => x.url.replace(/\{[^}]*\}/g, '{}')));
  const uniqOther = [], sk = new Set(); for (const x of other) { const k = JSON.stringify([x.kind, x.url, x.name, x.expr, x.headers, x.file, x.loc]); if (sk.has(k) || (x.kind === 'literal_lead' && (known.has(x.url.replace(/\{[^}]*\}/g, '{}')) || items.some((e) => e.url.startsWith(x.url))))) continue; sk.add(k); uniqOther.push(x); }
  const unres = uniqOther.filter((x) => x.kind === 'unresolved_site').length, gq = uniqOther.filter((x) => x.kind === 'graphql_operation').length;
  const baseSet = [...new Set([...insts.values()].filter((b) => b.parts).map((b) => render(b.parts)))];
  const lim = [...ctx.limitations, ...errs];
  if (baseSet.length) lim.push('client baseURL value(s): ' + baseSet.join(' | '));
  if (unres) lim.push(`${unres} request site(s) with a runtime URL or an uncalled wrapper are listed as kind=unresolved_site, not as endpoints (library internals appear here too)`);
  lim.push('constants are folded through lexical scopes, script-level globals across files, object-literal config chains and `x || default`; values read from fetched JSON, the DOM or server-side injection stay unresolved');
  const nEp = items.length, withBase = items.filter((x) => x.base_resolution === 'unresolved').length;
  return { summary: `${nEp} endpoints (${items.filter((x) => x.method !== 'UNKNOWN').length} with method, ${withBase} with unresolved base), ${gq} GraphQL operations, ${unres} unresolved request sites, in ${units.length} units`, items: [...items, ...uniqOther], limitations: lim, partial: errs.length > 0 || unres > 0 };
}
