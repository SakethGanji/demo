// Constants / tier tables: arrays of numeric records, keyword-named numeric constants.
import { walk, num, line, keyName } from '../lib/ast.js';
import { parseUnits, dedupe, buildEnv } from '../lib/units.js';

const KW = /(rate|apr|apy|fee|limit|max|min|threshold|tier|bracket|cap|interest|tax|penalt|charge|margin|ratio|pct|percent|floor|ceiling|bound|rule|score|price|discount|commission)/i;
const nameOf = (n) => { const p = n.__p; return p && p.type === 'CallExpression' && /^(constant|value|factory)$/.test(p.callee.property ? p.callee.property.name : '') && p.arguments[0].type === 'Literal' ? p.arguments[0].value : p && p.type === 'VariableDeclarator' ? p.id.name : p && p.type === 'Property' ? keyName(p) : p && p.type === 'AssignmentExpression' ? (p.left.name || (p.left.property && p.left.property.name)) : null; };
export const constants = { run(ctx) {
  const { units, errs } = parseUnits(ctx), env = buildEnv(units), nm = (x) => env.num(x); let items = [];
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'ArrayExpression' && n.elements.length >= 2 && n.elements.every(Boolean)) {
      const objs = n.elements.every((e) => e.type === 'ObjectExpression'), arrs = n.elements.every((e) => e.type === 'ArrayExpression');
      let rows = null, keys = [];
      if (objs) { rows = n.elements.map((e) => Object.fromEntries(e.properties.filter((p) => p.type === 'Property' && keyName(p) && nm(p.value) !== null).map((p) => [keyName(p), nm(p.value)]))); keys = [...new Set(rows.flatMap(Object.keys))]; if (rows.some((r) => Object.keys(r).length < 2)) rows = null; }
      else if (arrs && n.elements.length >= 3 && n.elements.every((e) => e.elements.length >= 2 && e.elements.every((x) => x && nm(x) !== null))) rows = n.elements.map((e) => e.elements.map(nm));
      if (rows) { const name = nameOf(n), kw = [name, ...keys].filter((k) => k && KW.test(k)); const sib = []; const d = n.__p && n.__p.__p;
        if (d && d.type === 'VariableDeclaration') for (const x of d.declarations) if (x.init && num(x.init) !== null) sib.push({ name: x.id.name, value: num(x.init) });
        items.push({ kind: 'table', name, rows: rows.length, data: rows, keyword_hits: kw, confidence: kw.length ? 'high' : 'low', adjacent_numeric_constants: sib.length ? sib : undefined, file: u.rel, origin: u.origin, loc: line(n) }); }
    } else if (n.type === 'ObjectExpression' && n.properties.length >= 3 && n.properties.every((p) => p.type === 'Property' && keyName(p) && nm(p.value) !== null)) { // {USD: 0, EUR: 35, ...}
      const name = nameOf(n), keys = n.properties.map(keyName);
      items.push({ kind: 'table_map', name, rows: keys.length, data: Object.fromEntries(n.properties.map((p) => [keyName(p), nm(p.value)])), keyword_hits: [name, ...keys].filter((k) => k && KW.test(k)), confidence: [name, ...keys].some((k) => k && KW.test(k)) ? 'high' : 'low', file: u.rel, origin: u.origin, loc: line(n) });
    } else if ((n.type === 'VariableDeclarator' && n.id.type === 'Identifier' && n.init && nm(n.init) !== null) || (n.type === 'Property' && keyName(n) && nm(n.value) !== null && n.__p.type === 'ObjectExpression' && n.__p.properties.length <= 12)) {
      const name = n.type === 'Property' ? keyName(n) : n.id.name, v = nm(n.type === 'Property' ? n.value : n.init);
      if (KW.test(name) && name.length > 3) items.push({ kind: 'constant', name, value: v, confidence: u.origin === 'bundle' ? 'low' : 'medium', file: u.rel, origin: u.origin, loc: line(n) });
    }
  });
  items = dedupe(items, (i) => /^table/.test(i.kind) ? 'T' + JSON.stringify(i.data) : 'C' + i.name + i.value);
  const named = items.filter((i) => /^table/.test(i.kind) && i.confidence === 'high');
  const limits = [...ctx.limitations, ...errs, 'scalar constants are found only when named with a finance/limit keyword; minified bundles with mangled names yield tables (property names survive) and constants declared next to a table, not isolated scalars', 'tables of numbers without keyword-bearing names are reported as low confidence'];
  return { summary: `${named.length} keyword tables, ${items.filter((i) => /^table/.test(i.kind)).length - named.length} other numeric tables, ${items.filter((i) => i.kind === 'constant').length} named constants`, items: items.sort((a, b) => (a.confidence === 'low') - (b.confidence === 'low')), limitations: limits, partial: errs.length > 0 };
} };
