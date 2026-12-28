// Validation rules: regex tests, numeric/length/range comparisons (constants resolved), enum membership, declarative constraints.
// A condition is a rule when it guards a human-readable message / error sink, or sits in a validator-like function or object.
import { readText } from '../lib/core.js';
import { walk, num, line, snippet, keyName, chain } from '../lib/ast.js';
import { parseUnits, buildEnv } from '../lib/units.js';

const MSG = /\b(must|invalid|required|exceeds?|minimum|maximum|at least|at most|between|too (long|short|large|small|high|low)|not allowed|cannot|can't|should|digits?|only|please|unknown|unsupported|out of range|failed)\b/i;
const SINK = /^(push|error|addError|setError|reject|fail|alert|showError|setCustomValidity|invalid)$/;
const VALIDATOR = /valid|check|verify|luhn|rule|assert|ensure|schema|constraint|checksum/i;
const CMP = new Set(['<', '>', '<=', '>=', '===', '!==', '==', '!=', '%']);
const DECL = /^(minlength|maxlength|minLength|maxLength|pattern)$/;
const fnName = (f) => { const p = f.__p; return f.id ? f.id.name : p && p.type === 'VariableDeclarator' ? p.id.name : p && /Property|MethodDefinition/.test(p.type) && p.key ? p.key.name || p.key.value : p && p.type === 'AssignmentExpression' ? chain(p.left) : null; };
function validatorCtx(n) { for (let a = n, d = 0; a && d < 14; a = a.__p, d++) { if (/Function/.test(a.type) && VALIDATOR.test(fnName(a) || '')) return true; if (a.type === 'Property' && VALIDATOR.test(keyName(a) || '')) return true; if (a.type === 'VariableDeclarator' && VALIDATOR.test(a.id.name || '')) return true; if (a.type === 'CallExpression' && VALIDATOR.test(chain(a.callee) || '')) return true; if (a.type === 'AssignmentExpression' && VALIDATOR.test(chain(a.left) || '')) return true; } return false; }
function msgs(n, out = []) { walk(n, (c) => { if (c !== n && /Function/.test(c.type)) return false; if (c.type === 'Literal' && typeof c.value === 'string' && c.value.length > 6 && c.value.length < 160 && MSG.test(c.value)) out.push(c.value); if (c.type === 'TemplateLiteral') { const s = c.quasis.map((q) => q.value.cooked).join('?'); if (MSG.test(s) && s.length < 160) out.push(s); } const cn = c.type === 'CallExpression' && (c.callee.property ? c.callee.property.name : c.callee.name || ''), a0 = c.type === 'CallExpression' && c.arguments[0];
    if (cn && SINK.test(cn) && (cn !== 'push' || (a0 && (a0.type === 'Literal' || a0.type === 'TemplateLiteral') && /\s/.test(snippet('', a0, 0) || (a0.value || '') + (a0.quasis ? a0.quasis[0].value.cooked : ''))) || /err|invalid|problem|issue/i.test(chain(c.callee.object || c.callee) || ''))) out.push('(error sink: ' + (c.callee.property ? c.callee.property.name : c.callee.name) + ')'); }); return out; }
export const rules = { run(ctx, o) {
  const { units, errs } = parseUnits(ctx), env = buildEnv(units), items = [];
  const enumArr = (n) => { const d = env.deref(n); return d && d.type === 'ArrayExpression' && d.elements.length >= 2 && d.elements.every((e) => e && e.type === 'Literal' && /string|number/.test(typeof e.value)) ? d.elements.map((e) => e.value) : null; };
  const rx = (n) => { const d = env.deref(n); return d && d.type === 'Literal' && d.regex ? '/' + d.regex.pattern + '/' + d.regex.flags : null; };
  function preds(test, src) {
    const out = [];
    walk(test, (c) => {
      if (c !== test && /Function/.test(c.type)) return false;
      if (c.type === 'CallExpression' && c.callee.type === 'MemberExpression') {
        const nm = c.callee.property.name, r = /^(test|exec)$/.test(nm) ? rx(c.callee.object) : /^(match|search)$/.test(nm) ? rx(c.arguments[0] || c) : null;
        if (r) out.push({ type: 'regex', pattern: r, subject: snippet(src, c.arguments[0] || c.callee.object, 40) });
        else if (/^(includes|indexOf)$/.test(nm) && enumArr(c.callee.object)) out.push({ type: 'enum', values: enumArr(c.callee.object), subject: snippet(src, c.arguments[0], 40) });
      } else if (c.type === 'BinaryExpression' && CMP.has(c.operator) && !(c.__p.type === 'BinaryExpression' && CMP.has(c.__p.operator))) {
        const l = env.num(c.left), r = env.num(c.right);
        if ((l === null) === (r === null)) return;
        if (/^[!=]=/.test(c.operator) && Math.abs(r !== null ? r : l) <= 3) return; // ===0/1/2: state checks, not limits
        const side = r !== null ? c.right : c.left, subj = r !== null ? c.left : c.right, via = side.type === 'Identifier' || side.type === 'MemberExpression' ? snippet(src, side, 40) : undefined;
        if (/^(Literal|Identifier)$/.test(subj.type) && subj.type === 'Literal') return;
        out.push({ type: c.operator === '%' ? 'modulo' : /length/.test(snippet(src, subj, 60)) ? 'length' : 'compare', subject: snippet(src, subj, 40), op: c.operator, value: r !== null ? r : l, flipped: r === null || undefined, constant: via });
      }
    });
    return out;
  }
  const add = (n, u, test, body, why) => {
    const p = preds(test, u.src); if (!p.length) return;
    items.push({ kind: p.every((x) => x.type === 'regex') ? 'regex' : p.some((x) => x.type === 'enum') ? 'enum' : p.some((x) => x.type === 'length') ? 'length' : 'numeric', message: body ? msgs(body)[0] : undefined, predicates: p, fires_when: snippet(u.src, test, 110), guard: why, function: (() => { let f = n.__p; while (f && !/Function/.test(f.type)) f = f.__p; return f && fnName(f) || '(anonymous)'; })(), file: u.rel, origin: u.origin, loc: line(n) });
  };
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'IfStatement') { const m = msgs(n.consequent); if (m.length) add(n, u, n.test, n.consequent, 'message/sink in branch'); else if (validatorCtx(n) && /Return|Throw/.test(n.consequent.type + ((n.consequent.body || [{}])[0] || {}).type)) add(n, u, n.test, n.consequent, 'validator function'); }
    else if (n.type === 'LogicalExpression' && (n.operator === '&&' || n.operator === '||')) { if (msgs(n.right).length) add(n, u, n.left, n.right, 'message after ||/&&'); else if (n.__p.type !== 'LogicalExpression' && validatorCtx(n) && /^(Return|Arrow)/.test(n.__p.type)) add(n, u, n, null, 'validator function'); }
    else if (n.type === 'ConditionalExpression' && msgs(n.consequent).length + msgs(n.alternate).length) add(n, u, n.test, n.consequent, 'message in ternary');
    else if ((n.type === 'ReturnStatement' && n.argument || n.type === 'ArrowFunctionExpression' && n.expression) && validatorCtx(n)) { const e = n.type === 'ReturnStatement' ? n.argument : n.body; if (e.type !== 'SequenceExpression' && !msgs(e).length) add(n, u, e, null, 'validator function'); }
    else if (n.type === 'Property' && DECL.test(keyName(n) || '') && (n.value.type === 'Literal' || n.value.type === 'TemplateLiteral') && n.__p.type === 'ObjectExpression') items.push({ kind: 'declarative', constraint: keyName(n), value: n.value.regex ? n.value.regex.pattern : n.value.value, file: u.rel, loc: line(n), guard: 'constraint object' });
    else if (n.type === 'ObjectExpression' && n.properties.length >= 3 && n.properties.every((p) => p.type === 'Property' && p.value.type === 'Literal' && typeof p.value.value === 'string' && /^[A-Z][A-Z0-9_]+$/.test(keyName(p) || ''))) items.push({ kind: 'enum', values: Object.fromEntries(n.properties.map((p) => [keyName(p), p.value.value])), file: u.rel, loc: line(n), guard: 'object of UPPER_CASE string constants' });
  });
  for (const f of ctx.files.filter((x) => /\.html?$/i.test(x.path))) { const t = ctx.units.length ? require_read(f) : ''; const re = /<(?:input|textarea|select)\b[^>]*>/gi; let m; while ((m = re.exec(t))) { const a = /\b(ng-pattern|pattern|ng-minlength|minlength|ng-maxlength|maxlength)\s*=\s*["']([^"']+)["']/gi; let x; while ((x = a.exec(m[0]))) items.push({ kind: 'html_attribute', constraint: x[1], value: x[2], file: f.rel, guard: 'form control attribute' }); } }
  const seen = new Set(), uniq = items.filter((i) => { const k = (i.message || '') + JSON.stringify(i.predicates ? i.predicates.map((x) => ({ ...x, subject: undefined })) : [i.constraint, i.value, i.values]); if (seen.has(k)) return false; seen.add(k); return true; });
  const c = (k) => uniq.filter((i) => i.kind === k).length;
  return { summary: `${uniq.length} validation rules (regex ${c('regex')}, numeric ${c('numeric')}, length ${c('length')}, enum ${c('enum')}, declarative/attribute ${c('declarative') + c('html_attribute')})`, items: uniq,
    limitations: [...ctx.limitations, ...errs, 'a condition is reported when it guards a message/error sink or sits in a validator-like function/object; silent clamping, schema DSLs (yup/zod method chains) and rules whose bounds are runtime values are missed', 'in minified code function names are mangled: only message-guarded rules are found there', 'bounds are the literals/constants in the condition (resolved through constants): inclusive/exclusive meaning is for the reader, see fires_when'], partial: errs.length > 0 };
} };
import fs from 'node:fs';
const require_read = (f) => readText(f.path);
