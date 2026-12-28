// Honest coverage: pattern classes this static analysis cannot follow. Any hit makes `partial` true for every tool.
import path from 'node:path';
import { walk, line } from './ast.js';
import { parseUnits } from './units.js';

export function coverage(ctx) {
  if (ctx.__coverage) return ctx.__coverage;
  const { units, errs } = parseUnits(ctx), c = { eval: [], dynamic_function: [], dynamic_import: [], computed_call: [], string_timer: [], obfuscated_strings: 0 };
  const have = new Set(ctx.files.map((f) => path.basename(f.path)));
  for (const u of units) {
    if (/_0x[0-9a-f]{4,6}\(/.test(u.src) && (u.src.match(/_0x[0-9a-f]{4,6}\(/g) || []).length > 20) c.obfuscated_strings++;
    walk(u.ast, (n) => {
      const here = () => u.rel + ':' + line(n);
      if (n.type === 'ImportExpression' || (n.type === 'CallExpression' && n.callee.type === 'Import')) { const a = n.source || n.arguments[0]; if (!(a && a.type === 'Literal' && have.has(path.basename(String(a.value))))) c.dynamic_import.push(here()); }
      else if (n.type === 'CallExpression') {
        const k = n.callee;
        if (k.type === 'Identifier' && k.name === 'eval') c.eval.push(here());
        else if (k.type === 'Identifier' && /^(setTimeout|setInterval)$/.test(k.name) && n.arguments[0] && n.arguments[0].type === 'Literal' && typeof n.arguments[0].value === 'string') c.string_timer.push(here());
        else if (k.type === 'MemberExpression' && k.computed && k.property.type !== 'Literal') c.computed_call.push(here());
      } else if (n.type === 'NewExpression' && n.callee.type === 'Identifier' && n.callee.name === 'Function') c.dynamic_function.push(here());
    });
  }
  const reasons = Object.entries(c).filter(([, v]) => (Array.isArray(v) ? v.length : v)).map(([k, v]) => (Array.isArray(v) ? `${k} x${v.length} (e.g. ${v[0]})` : `${k} detected`));
  return (ctx.__coverage = { reasons, errs, counts: c });
}
