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

// Constant environment with real lexical scoping: Identifier -> folded string via the nearest binding scope;
// property name -> folded string (name-based, unique values only). Reassigned or non-constant bindings resolve to nothing.
const FN = /Function/;
const blockScope = (n, isVar) => { let a = n.__p; while (a) { if (FN.test(a.type) || a.type === 'Program' || (!isVar && /^(BlockStatement|ForStatement|ForInStatement|ForOfStatement|SwitchStatement|CatchClause|StaticBlock)$/.test(a.type))) return a; a = a.__p; } return n; };
const patNames = (p, out = []) => { if (!p) return out; if (p.type === 'Identifier') out.push(p.name); else if (p.type === 'ObjectPattern') p.properties.forEach((x) => patNames(x.value || x.argument, out)); else if (p.type === 'ArrayPattern') p.elements.forEach((x) => patNames(x, out)); else if (p.type === 'AssignmentPattern') patNames(p.left, out); else if (p.type === 'RestElement') patNames(p.argument, out); return out; };
export class Env {
  constructor() { this.scopes = new Map(); this.props = new Map(); this.pend = []; this.assigns = []; }
  bind(scope, name, init) { if (!this.scopes.has(scope)) this.scopes.set(scope, new Map()); const m = this.scopes.get(scope); m.set(name, m.has(name) ? { init: null, v: null } : { init, v: undefined }); }
  addUnit(ast) {
    walk(ast, (n) => {
      if (n.type === 'VariableDeclarator') { const sc = blockScope(n, n.__p.kind === 'var'); if (n.id.type === 'Identifier') this.bind(sc, n.id.name, n.init); else for (const x of patNames(n.id)) this.bind(sc, x, null); }
      else if (n.type === 'Property' && keyName(n)) this.pend.push(n);
      else if (n.type === 'AssignmentExpression') this.assigns.push(n);
      else if (n.type === 'CatchClause') for (const x of patNames(n.param)) this.bind(n, x, null);
      else if (FN.test(n.type)) { for (const p of n.params) for (const x of patNames(p)) this.bind(n, x, null); if (n.id && n.type === 'FunctionDeclaration') this.bind(blockScope(n, true), n.id.name, null); else if (n.id) this.bind(n, n.id.name, null); }
      else if (n.type === 'ClassDeclaration' && n.id) this.bind(blockScope(n, false), n.id.name, null);
    });
  }
  find(node, name) { let a = node.__p; while (a) { const m = this.scopes.get(a); if (m && m.has(name)) return m.get(name); a = a.__p; } return null; }
  resolve() {
    for (const a of this.assigns) if (a.left.type === 'Identifier') { const b = this.find(a, a.left.name); if (b) b.init = null; }
    for (let pass = 0; pass < 4; pass++) {
      for (const m of this.scopes.values()) for (const b of m.values()) if (b.v === undefined || b.v === null && b.init) {
        if (!b.init || (b.init.type === 'Literal' && typeof b.init.value !== 'string')) { b.v = null; continue; }
        const f = fold(b.init, this, false); if (f && f.every((x) => x.s !== undefined)) b.v = f.map((x) => x.s).join('');
      }
      if (pass === 0) for (const n of this.pend) { const f = fold(n.value, this, false); if (f && f.every((x) => x.s !== undefined) && n.value.type !== 'Literal' || (n.value.type === 'Literal' && typeof n.value.value === 'string')) { const k = keyName(n), v = f.map((x) => x.s).join(''); if (!this.props.has(k)) this.props.set(k, new Set()); this.props.get(k).add(v); } }
    }
  }
  lookup(node) {
    if (node.type === 'Identifier') { const b = this.find(node, node.name); if (b && typeof b.v === 'string') return { v: b.v, shadowed: false, via: 'const ' + node.name }; }
    else if (node.type === 'MemberExpression' && !node.computed) { const s = this.props.get(node.property.name); if (s && s.size === 1) return { v: [...s][0], shadowed: false, via: 'config property .' + node.property.name }; }
    return null;
  }
}
// fold(): returns array of {s:text} | {d:name} (dynamic placeholder) or null when nothing string-like.
// `notes` collects how constants were resolved.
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
    case 'Identifier': case 'MemberExpression': {
      const l = env && env.lookup(n);
      if (l) { out = [{ s: l.v }]; notes.push(l.via + (l.shadowed ? ' (name also bound elsewhere)' : '')); }
      break;
    }
    case 'CallExpression': // "a".concat(b, "c")
      if (n.callee.type === 'MemberExpression' && n.callee.property.name === 'concat' && !n.callee.computed) {
        const a = r(n.callee.object); if (a) { out = [...a]; for (const x of n.arguments) out.push(...(r(x) || [dyn(x)])); }
      }
      break;
    case 'NewExpression': // new URL(path, base)
      if (n.callee.name === 'URL' && n.arguments.length === 2) { const p = r(n.arguments[0]), b = r(n.arguments[1]); if (p && b) out = [...b, ...p]; }
      break;
  }
  if (out && top && !out.some((x) => x.s)) return null;
  return out;
}
const dyn = (n) => ({ d: n.type === 'Identifier' ? n.name : n.type === 'MemberExpression' && !n.computed ? (n.object.name || '?') + '.' + n.property.name : '?' });
export const render = (parts) => parts.map((p) => (p.s !== undefined ? p.s : '{' + p.d + '}')).join('');
