// Validation-rule finder: conditions (regex tests, numeric bounds, length checks) guarding a user-facing message.
import { walk, num, line, snippet } from '../lib/ast.js';
import { parseUnits } from '../lib/units.js';

const MSG = /\b(must|invalid|required|exceeds?|minimum|maximum|at least|at most|between|too (long|short|large|small|high|low)|not allowed|cannot|can't|should|digits?|only|please)\b/i;
const CMP = new Set(['<', '>', '<=', '>=', '===', '!==', '==', '!=', '%']);
const ctxName = (n) => { let f = n; while (f && !/Function/.test(f.type)) f = f.__p; if (!f) return null; const p = f.__p; return f.id ? f.id.name : p && p.type === 'VariableDeclarator' ? p.id.name : p && p.type === 'Property' && p.key ? p.key.name || p.key.value : '(anonymous)'; };
function msgs(n, out = []) { walk(n, (c) => { if (c !== n && /Function/.test(c.type)) return false; if (c.type === 'Literal' && typeof c.value === 'string' && c.value.length > 6 && c.value.length < 160 && MSG.test(c.value)) out.push(c.value); if (c.type === 'TemplateLiteral') { const s = c.quasis.map((q) => q.value.cooked).join('?'); if (MSG.test(s) && s.length < 160) out.push(s); } }); return out; }
function preds(test, src) {
  const out = [];
  walk(test, (c) => {
    if (c !== test && /Function/.test(c.type)) return false;
    if (c.type === 'Literal' && c.regex) out.push({ type: 'regex', pattern: '/' + c.regex.pattern + '/' + c.regex.flags });
    else if (c.type === 'BinaryExpression' && CMP.has(c.operator)) {
      const l = num(c.left), r = num(c.right);
      if (r !== null && l === null) out.push({ type: c.operator === '%' ? 'modulo' : 'compare', subject: snippet(src, c.left, 40), op: c.operator, value: r });
      else if (l !== null && r === null) out.push({ type: 'compare', subject: snippet(src, c.right, 40), op: c.operator, value: l, flipped: true });
    }
  });
  return out;
}
export const rules = { run(ctx, o) {
  const { units, errs } = parseUnits(ctx), items = [];
  for (const u of units) walk(u.ast, (n) => {
    let test, body;
    if (n.type === 'IfStatement') { test = n.test; body = n.consequent; }
    else if (n.type === 'LogicalExpression' && (n.operator === '&&' || n.operator === '||')) { test = n.left; body = n.right; }
    else if (n.type === 'ConditionalExpression') { test = n.test; body = n.consequent; }
    else return;
    const m = msgs(body); if (!m.length) return;
    const p = preds(test, u.src); if (!p.length) return;
    items.push({ kind: p.some((x) => x.type === 'regex') && p.some((x) => x.type !== 'regex') ? 'mixed' : p[0].type === 'regex' ? 'regex' : 'numeric', message: m[0], predicates: p, fires_when: snippet(u.src, test, 110), function: ctxName(n), file: u.rel, origin: u.origin, loc: line(n),
      reading: 'message shown when the condition is TRUE, i.e. the rule is the negation of the predicates' });
  });
  if (o['include-bare-regex']) for (const u of units) walk(u.ast, (n) => { if (n.type === 'Literal' && n.regex && /^\^.*\$$/.test(n.regex.pattern)) items.push({ kind: 'bare-anchored-regex', predicates: [{ type: 'regex', pattern: '/' + n.regex.pattern + '/' + n.regex.flags }], file: u.rel, loc: line(n) }); });
  // dedupe identical rules
  const seen = new Set(), uniq = items.filter((i) => { const k = i.message + JSON.stringify(i.predicates.map((x) => ({ ...x, subject: undefined }))); if (seen.has(k)) return false; seen.add(k); return true; });
  return { summary: `${uniq.length} guarded validation rules (regex ${uniq.filter((i) => i.kind === 'regex').length}, numeric ${uniq.filter((i) => i.kind === 'numeric').length}, mixed ${uniq.filter((i) => i.kind === 'mixed').length})`, items: uniq,
    limitations: [...ctx.limitations, ...errs, 'only rules that guard a human-readable message are found; rules that silently clamp/return or live in another function are missed', 'bounds are the literals in the condition: semantic (inclusive/exclusive) meaning is for the reader, see fires_when'], partial: errs.length > 0 };
} };
