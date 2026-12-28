// Parse every analysis unit once; parse failures are reported (never silently dropped).
import fs from 'node:fs';
import { parse, Env, walk } from './ast.js';
import { readText } from './core.js';
// Deeply nested expressions (3000-term `"a"+"b"+...` chains in vendor bundles) parse fine but overflow the recursive constant folder:
// such a file is skipped and reported (partial) instead of aborting the whole tool.
export function tooDeep(ast, max = 1000) {
  const st = [[ast, 0]]; let top = 0;
  while (st.length) {
    const [n, d] = st.pop(); if (d > top) top = d; if (d > max) return top;
    for (const k in n) { if (k === '__p' || k === 'loc') continue; const v = n[k]; if (Array.isArray(v)) { for (const c of v) if (c && typeof c.type === 'string') st.push([c, d + 1]); } else if (v && typeof v.type === 'string') st.push([v, d + 1]); }
  }
  return 0;
}
export function parseUnits(ctx) {
  const out = [], errs = [];
  for (const u of ctx.units) {
    const src = u.text !== undefined ? u.text : readText(u.path);
    try { const ast = parse(src), deep = tooDeep(ast); if (deep) errs.push(`skipped ${u.rel}: expression nesting deeper than ${deep - 1} levels (vendor bundle?) cannot be folded safely`); else out.push({ ...u, src, ast }); } catch (e) { errs.push(`parse failed ${u.rel}: ${e.message}`); }
  }
  return { units: out, errs };
}
export function buildEnv(units) { const env = new Env(); for (const u of units) env.addUnit(u.ast, u.rel); env.resolve(); return env; }
export { walk };
export function dedupe(items, keyFn) { const m = new Map(); for (const i of items) { const k = keyFn(i); if (!m.has(k)) m.set(k, i); else m.get(k).also_in = [...(m.get(k).also_in || []), i.file].slice(0, 3); } return [...m.values()]; }
