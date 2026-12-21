// Parse every analysis unit once; parse failures are reported (never silently dropped).
import fs from 'node:fs';
import { parse, Env, walk } from './ast.js';
export function parseUnits(ctx) {
  const out = [], errs = [];
  for (const u of ctx.units) {
    const src = u.text !== undefined ? u.text : fs.readFileSync(u.path, 'utf8');
    try { out.push({ ...u, src, ast: parse(src) }); } catch (e) { errs.push(`parse failed ${u.rel}: ${e.message}`); }
  }
  return { units: out, errs };
}
export function buildEnv(units) { const env = new Env(); for (const u of units) env.addUnit(u.ast, u.rel); env.resolve(); return env; }
export { walk };
export function dedupe(items, keyFn) { const m = new Map(); for (const i of items) { const k = keyFn(i); if (!m.has(k)) m.set(k, i); else m.get(k).also_in = [...(m.get(k).also_in || []), i.file].slice(0, 3); } return [...m.values()]; }
