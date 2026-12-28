// Parsing, walking and string constant-folding for JS (never executes anything).
import * as acorn from 'acorn';

export function parse(src) {
  const o = { ecmaVersion: 'latest', locations: true, allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true, allowImportExportEverywhere: true };
  try { return acorn.parse(src, { ...o, sourceType: 'module' }); } catch (e1) {
    try { return acorn.parse(src, { ...o, sourceType: 'script' }); } catch (e2) { throw e1; }
  }
}
// Iterative pre-order walk; sets node.__p (parent) so callers can climb.
export function walk(root, visit) {
  const st = [root]; if (root.__p === undefined) root.__p = null;
  while (st.length) {
    const n = st.pop();
    if (visit(n) === false) continue;
    const kids = [];
    for (const k in n) {
      if (k === '__p' || k === 'loc') continue;
      const v = n[k];
      if (Array.isArray(v)) { for (const c of v) if (c && typeof c.type === 'string') { c.__p = n; kids.push(c); } }
      else if (v && typeof v.type === 'string') { v.__p = n; kids.push(v); }
    }
    for (let i = kids.length - 1; i >= 0; i--) st.push(kids[i]);
  }
}
export const line = (n) => n.loc.start.line + ':' + n.loc.start.column;
export const keyName = (p) => (p.computed ? null : p.key.type === 'Identifier' ? p.key.name : typeof p.key.value === 'string' ? p.key.value : null);
export const calleeName = (c) => (c.type === 'Identifier' ? c.name : c.type === 'MemberExpression' && !c.computed ? c.property.name : null);
export const num = (n) => (n.type === 'Literal' && typeof n.value === 'number' ? n.value : n.type === 'UnaryExpression' && n.operator === '-' && n.argument.type === 'Literal' && typeof n.argument.value === 'number' ? -n.argument.value : null);
export const snippet = (src, n, max = 70) => { const s = src.slice(n.start, n.end); return s.length > max ? s.slice(0, max) + '...' : s; };

// Constant environment with real lexical scoping: Identifier -> folded string via the nearest binding scope (script-level
// bindings are shared across files = browser globals); member chains (cfg.api.host, window.__CFG.x) resolve through object
// literals; property name -> folded string (unique values only). Reassigned or non-constant bindings resolve to nothing.
const FN = /Function/;
const blockScope = (n, isVar) => { let a = n.__p; while (a) { if (FN.test(a.type) || a.type === 'Program' || (!isVar && /^(BlockStatement|ForStatement|ForInStatement|ForOfStatement|SwitchStatement|CatchClause|StaticBlock)$/.test(a.type))) return a; a = a.__p; } return n; };
const patNames = (p, out = []) => { if (!p) return out; if (p.type === 'Identifier') out.push(p.name); else if (p.type === 'ObjectPattern') p.properties.forEach((x) => patNames(x.value || x.argument, out)); else if (p.type === 'ArrayPattern') p.elements.forEach((x) => patNames(x, out)); else if (p.type === 'AssignmentPattern') patNames(p.left, out); else if (p.type === 'RestElement') patNames(p.argument, out); return out; };
// dotted chain of an Identifier/MemberExpression/this, e.g. window.__CFG.api.host (null when it contains computed parts)
export const chain = (n) => (n.type === 'Identifier' ? n.name : n.type === 'ThisExpression' ? 'this' : n.type === 'MemberExpression' && !n.computed ? (chain(n.object) && chain(n.object) + '.' + n.property.name) || null
  : n.type === 'MemberExpression' && n.property.type === 'Literal' ? (chain(n.object) && chain(n.object) + '.' + n.property.value) || null : n.type === 'MetaProperty' ? 'import.meta' : null);
export class Env {
  constructor() { this.scopes = new Map(); this.props = new Map(); this.pend = []; this.assigns = []; this.propNote = new Map(); this.exports = new Map(); this.nprops = new Map(); this.reg = new Map(); this.busy = new Set(); this.globalCand = new Map(); }
  bind(scope, name, init) {
    if (!this.scopes.has(scope)) this.scopes.set(scope, new Map()); const m = this.scopes.get(scope);
    const b = m.has(name) ? { init: null, v: null } : { init, v: undefined }; m.set(name, b);
    if (scope.type === 'Program' && scope.__script) { if (!this.globalCand.has(name)) this.globalCand.set(name, []); this.globalCand.get(name).push(b); }
  }
  register(c, node) { if (c) this.reg.set(c, this.reg.has(c) ? null : node); } // null = defined more than once: ambiguous
  addUnit(ast, name = '') {
    const base = name.split('/').pop().split('#')[0], ex = new Map(); this.exports.set(base, { prog: ast, map: ex });
    ast.__script = !ast.body.some((x) => /^(Import|Export)/.test(x.type));
    walk(ast, (n) => {
      if (n.type === 'VariableDeclarator') { const sc = blockScope(n, n.__p.kind === 'var'); if (n.id.type === 'Identifier') { this.bind(sc, n.id.name, n.init); if (sc.type === 'Program' && n.init) this.register(n.id.name, n.init); } else for (const x of patNames(n.id)) this.bind(sc, x, null); }
      else if (n.type === 'Property' && keyName(n)) { this.pend.push(n); const v = num(n.value); if (v !== null) { const k = keyName(n); this.nprops.set(k, this.nprops.has(k) && this.nprops.get(k) !== v ? NaN : v); } }
      else if (n.type === 'AssignmentExpression') { this.assigns.push(n); if (n.operator === '=' && n.left.type === 'MemberExpression') this.register(chain(n.left), n.right); }
      else if (n.type === 'UpdateExpression' && n.argument.type === 'Identifier') this.assigns.push({ left: n.argument });
      else if (n.type === 'ImportDeclaration' && n.source) for (const sp of n.specifiers) { this.bind(ast, sp.local.name, null); this.scopes.get(ast).get(sp.local.name).alias = { file: String(n.source.value).split('/').pop(), name: sp.type === 'ImportSpecifier' ? sp.imported.name || sp.imported.value : 'default' }; }
      else if (n.type === 'ExportNamedDeclaration' && !n.source) { for (const sp of n.specifiers) ex.set(sp.exported.name || sp.exported.value, sp.local.name); if (n.declaration && n.declaration.declarations) for (const d of n.declaration.declarations) if (d.id.type === 'Identifier') ex.set(d.id.name, d.id.name); }
      else if (n.type === 'CallExpression' && n.callee.type === 'MemberExpression' && n.callee.property.name === 'd' && n.arguments[1] && n.arguments[1].type === 'ArrayExpression') { const el = n.arguments[1].elements; for (let i = 0; i + 2 < el.length; i += 3) if (el[i] && el[i].type === 'Literal') this.pend.push({ type: 'Property', computed: false, key: el[i], value: el[i + 2], __p: n }); } // webpack 5 export table: d(exports, [name, 0, value, ...])
      else if (n.type === 'CatchClause') for (const x of patNames(n.param)) this.bind(n, x, null);
      else if (FN.test(n.type)) { for (const p of n.params) for (const x of patNames(p)) this.bind(n, x, null); if (n.id && n.type === 'FunctionDeclaration') this.bind(blockScope(n, true), n.id.name, null); else if (n.id) this.bind(n, n.id.name, null); }
      else if (n.type === 'ClassDeclaration' && n.id) this.bind(blockScope(n, false), n.id.name, null);
    });
  }
  find(node, name) {
    for (let a = node.__p; a; a = a.__p) { const m = this.scopes.get(a); if (m && m.has(name)) { const b = m.get(name); if (!b.alias) return b; const t = this.exports.get(b.alias.file), loc = t && t.map.get(b.alias.name); return (loc && this.scopes.get(t.prog) && this.scopes.get(t.prog).get(loc)) || null; } }
    const g = this.globalCand.get(name); return g && g.length === 1 ? g[0] : null; // script-level global shared across files
  }
  // the node a name/member chain refers to, when it has exactly one constant definition
  deref(n, depth = 4) {
    if (!n || depth < 0) return n;
    if (n.type === 'Identifier') { const b = this.find(n, n.name); return b && b.init ? this.deref(b.init, depth - 1) : n; }
    if (n.type === 'MemberExpression') {
      const c = chain(n), r = c && this.reg.get(c); if (r) return this.deref(r, depth - 1);
      const o = this.deref(n.object, depth - 1), key = n.computed ? (n.property.type === 'Literal' ? String(n.property.value) : null) : n.property.name;
      if (o && o.type === 'ObjectExpression' && key) { const p = o.properties.find((x) => x.type === 'Property' && keyName(x) === key); if (p) return this.deref(p.value, depth - 1); }
    }
    return n;
  }
  num(n, depth = 4) {
    if (!n || depth < 0) return null;
    const lit = num(n); if (lit !== null) return lit;
    if (n.type === 'Identifier' && n.name === 'Infinity') return Infinity;
    if (n.type === 'Identifier' || n.type === 'MemberExpression') { const d = this.deref(n); if (d !== n) return this.num(d, depth - 1); const v = n.type === 'MemberExpression' && !n.computed && this.nprops.get(n.property.name); return typeof v === 'number' && !Number.isNaN(v) && /^(max|min|limit|rate|fee|cap|thresh)/i.test(n.property.name) ? v : null; }
    if (n.type === 'BinaryExpression' && /^[-+*\/]$/.test(n.operator)) { const a = this.num(n.left, depth - 1), b = this.num(n.right, depth - 1); if (a !== null && b !== null) return n.operator === '+' ? a + b : n.operator === '-' ? a - b : n.operator === '*' ? a * b : a / b; }
    return null;
  }
  resolve() {
    for (const a of this.assigns) if (a.left.type === 'Identifier') { const b = this.find(a.left, a.left.name); if (b) b.init = null; }
    for (let pass = 0; pass < 4; pass++) {
      for (const m of this.scopes.values()) for (const b of m.values()) if (b.v === undefined || b.v === null && b.init) {
        if (!b.init || (b.init.type === 'Literal' && typeof b.init.value !== 'string')) { b.v = null; continue; }
        const nt = []; const f = fold(b.init, this, false, nt); if (f && f.every((x) => x.s !== undefined)) { b.v = f.map((x) => x.s).join(''); b.note = nt.find((x) => /default value/.test(x)); }
      }
      if (pass === 0) for (const n of this.pend) { const vn = n.value.type === 'ArrowFunctionExpression' && n.value.expression ? n.value.body : n.value; const nt = [], f = fold(vn, this, false, nt); if (f && f.every((x) => x.s !== undefined) && vn.type !== 'Literal' || (vn.type === 'Literal' && typeof vn.value === 'string')) { const k = keyName(n), v = f.map((x) => x.s).join(''); if (!this.props.has(k)) this.props.set(k, new Set()); this.props.get(k).add(v); const dn = nt.find((x) => /default value/.test(x)); if (dn) this.propNote.set(k, dn); } }
    }
  }
  lookup(node) {
    if (node.type === 'Identifier') { const b = this.find(node, node.name); if (b && typeof b.v === 'string') return { v: b.v, via: 'const ' + node.name + (b.note ? ' (' + b.note + ')' : '') }; }
    else if (node.type === 'MemberExpression') {
      const d = this.deref(node); if (d !== node && !this.busy.has(d)) { this.busy.add(d); let f; const nt = []; try { f = fold(d, this, false, nt); } finally { this.busy.delete(d); } if (f && f.every((x) => x.s !== undefined)) return { v: render(f), via: 'config ' + chain(node) + (nt.find((x) => /default value/.test(x)) ? ' (' + nt.find((x) => /default value/.test(x)) + ')' : '') }; }
      if (!node.computed) { const s = this.props.get(node.property.name); if (s && s.size === 1) return { v: [...s][0], via: 'config property .' + node.property.name + (this.propNote.has(node.property.name) ? ' (' + this.propNote.get(node.property.name) + ')' : '') }; }
    }
    return null;
  }
}
// fold(): returns array of {s:text} | {d:name} (dynamic placeholder) or null when nothing string-like.
// `notes` collects how constants were resolved.
const WRAP = /^(encodeURIComponent|encodeURI|String|Number|escape|parseInt|toString)$/;
export function fold(n, env, top = true, notes = []) {
  const r = (x) => fold(x, env, false, notes);
  let out = null;
  switch (n.type) {
    case 'Literal': out = typeof n.value === 'string' || typeof n.value === 'number' ? [{ s: String(n.value) }] : null; break;
    case 'TemplateLiteral': {
      out = [];
      n.quasis.forEach((q, i) => { if (q.value.cooked) out.push({ s: q.value.cooked }); if (n.expressions[i]) out.push(...(r(n.expressions[i]) || [dyn(n.expressions[i])])); });
      break;
    }
    case 'BinaryExpression':
      if (n.operator === '+') { const a = r(n.left), b = r(n.right); if (a || b) out = [...(a || [dyn(n.left)]), ...(b || [dyn(n.right)])]; }
      break;
    case 'LogicalExpression': // cfg.override || 'default': the default is the answer when the override is a runtime value
      if (n.operator === '||' || n.operator === '??') { const a = r(n.left); if (a && a.every((x) => x.s !== undefined)) out = a; else { const b = r(n.right); if (b) { out = b; notes.push('default value; runtime override ' + (chain(n.left) || '?')); } } }
      break;
    case 'Identifier': case 'MemberExpression': {
      const l = env && env.lookup(n);
      if (l) { out = [{ s: l.v }]; notes.push(l.via); }
      break;
    }
    case 'CallExpression': // "a".concat(b, "c"), encodeURIComponent(x)
      if (n.callee.type === 'MemberExpression' && n.callee.property.name === 'concat' && !n.callee.computed) {
        const a = r(n.callee.object); if (a) { out = [...a]; for (const x of n.arguments) out.push(...(r(x) || [dyn(x)])); }
      } else if (n.callee.type === 'MemberExpression' && n.callee.property.name === 'join' && !n.callee.computed) { // ['a','b'].join('') or parts.join('_') with parts bound to an array literal
        const o = n.callee.object.type === 'ArrayExpression' ? n.callee.object : (env && env.deref ? env.deref(n.callee.object) : null), sa = n.arguments[0], sep = !sa ? ',' : sa.type === 'Literal' ? String(sa.value) : null;
        if (o && o.type === 'ArrayExpression' && sep !== null) { const ps = []; let ok = true; o.elements.forEach((el, i) => { const f = el && r(el); if (!f || !f.every((x) => x.s !== undefined)) ok = false; else { if (i) ps.push({ s: sep }); ps.push(...f); } }); if (ok && ps.length) { out = ps; notes.push('array join'); } }
      } else if (WRAP.test(n.callee.name || '') && n.arguments[0]) out = r(n.arguments[0]) || [dyn(n.arguments[0])];
      break;
    case 'NewExpression': // new URL(path, base)
      if (n.callee.name === 'URL' && n.arguments.length === 2) { const p = r(n.arguments[0]), b = r(n.arguments[1]); if (p && b) out = [...b, ...p]; }
      break;
  }
  if (out && top && !out.some((x) => x.s)) return null;
  return out;
}
export const dyn = (n) => { const c = chain(n); return { d: n.type === 'Identifier' ? n.name : c || '?', env: !!(c && /^(process\.env|import\.meta\.env)\./.test(c)) }; };
export const render = (parts) => parts.map((p) => (p.s !== undefined ? p.s : '{' + p.d + '}')).join('');
