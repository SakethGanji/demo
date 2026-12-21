// Constants / tier tables: arrays of numeric records, keyword-named numeric constants.
import { walk, num, line, keyName } from '../lib/ast.js';
import { parseUnits, dedupe } from '../lib/units.js';

const KW = /(rate|apr|apy|fee|limit|max|min|threshold|tier|bracket|cap|interest|tax|penalt|charge|margin|ratio|pct|percent|floor|ceiling|bound|rule|score|price|discount|commission)/i;
const nameOf = (n) => { const p = n.__p; return p && p.type === 'VariableDeclarator' ? p.id.name : p && p.type === 'Property' ? keyName(p) : p && p.type === 'AssignmentExpression' ? (p.left.name || (p.left.property && p.left.property.name)) : null; };
export const constants = { run(ctx) {
  const { units, errs } = parseUnits(ctx); let items = [];
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'ArrayExpression' && n.elements.length >= 2 && n.elements.every(Boolean)) {
      const objs = n.elements.every((e) => e.type === 'ObjectExpression'), arrs = n.elements.every((e) => e.type === 'ArrayExpression');
      let rows = null, keys = [];
      if (objs) { rows = n.elements.map((e) => Object.fromEntries(e.properties.filter((p) => p.type === 'Property' && keyName(p) && num(p.value) !== null).map((p) => [keyName(p), num(p.value)]))); keys = [...new Set(rows.flatMap(Object.keys))]; if (rows.some((r) => Object.keys(r).length < 2)) rows = null; }
      else if (arrs && n.elements.length >= 3 && n.elements.every((e) => e.elements.length >= 2 && e.elements.every((x) => x && num(x) !== null))) rows = n.elements.map((e) => e.elements.map(num));
      if (rows) { const name = nameOf(n), kw = [name, ...keys].filter((k) => k && KW.test(k)); const sib = []; const d = n.__p && n.__p.__p;
        if (d && d.type === 'VariableDeclaration') for (const x of d.declarations) if (x.init && num(x.init) !== null) sib.push({ name: x.id.name, value: num(x.init) });
        items.push({ kind: 'table', name, rows: rows.length, data: rows, keyword_hits: kw, confidence: kw.length ? 'high' : 'low', adjacent_numeric_constants: sib.length ? sib : undefined, file: u.rel, origin: u.origin, loc: line(n) }); }
    } else if ((n.type === 'VariableDeclarator' && n.id.type === 'Identifier' && n.init && num(n.init) !== null) || (n.type === 'Property' && keyName(n) && num(n.value) !== null && n.__p.type === 'ObjectExpression' && n.__p.properties.length <= 12)) {
      const name = n.type === 'Property' ? keyName(n) : n.id.name, v = num(n.type === 'Property' ? n.value : n.init);
      if (KW.test(name) && name.length > 3) items.push({ kind: 'constant', name, value: v, confidence: u.origin === 'bundle' ? 'low' : 'medium', file: u.rel, origin: u.origin, loc: line(n) });
    }
  });
  items = dedupe(items, (i) => i.kind === 'table' ? 'T' + JSON.stringify(i.data) : 'C' + i.name + i.value);
  const named = items.filter((i) => i.kind === 'table' && i.confidence === 'high');
  const limits = [...ctx.limitations, ...errs, 'scalar constants are found only when named with a finance/limit keyword; minified bundles with mangled names yield tables (property names survive) and constants declared next to a table, not isolated scalars', 'tables of numbers without keyword-bearing names are reported as low confidence'];
  return { summary: `${named.length} keyword tables, ${items.filter((i) => i.kind === 'table').length - named.length} other numeric tables, ${items.filter((i) => i.kind === 'constant').length} named constants`, items: items.sort((a, b) => (a.confidence === 'low') - (b.confidence === 'low')), limitations: limits, partial: errs.length > 0 };
} };
