// Route listing: hash routes, location.hash comparisons, router-config objects, history pushes.
import { walk, line, keyName, calleeName } from '../lib/ast.js';
import { parseUnits } from '../lib/units.js';
export const routes = { run(ctx) {
  const { units, errs } = parseUnits(ctx), m = new Map();
  const add = (route, kind, u, n, extra) => { const k = kind + '|' + route; if (!m.has(k)) m.set(k, { route, kind, file: u.rel, loc: line(n), ...extra }); };
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'Literal' && typeof n.value === 'string' && /^#!?\/[\w\-./:{}*]*$/.test(n.value) && n.value.length > 2) {
      const p = n.__p, ctxHash = p && (p.type === 'BinaryExpression' || (p.type === 'CallExpression' && /^(startsWith|endsWith|includes|indexOf)$/.test(calleeName(p.callee) || '')) || p.type === 'SwitchCase');
      add(n.value, 'hash', u, n, { compared_to_location_hash: !!ctxHash, confidence: ctxHash ? 'high' : 'medium' });
    } else if (n.type === 'Property' && keyName(n) === 'path' && n.value.type === 'Literal' && typeof n.value.value === 'string' && /^\/[\w\-./:*{}]*$|^\*$/.test(n.value.value) && n.__p.type === 'ObjectExpression') {
      const sib = n.__p.properties.map(keyName);
      if (sib.some((k) => /^(component|element|redirectTo|children|loadChildren|loadComponent|render|Component|name|meta|lazy)$/.test(k))) add(n.value.value, 'path-router', u, n, { siblings: sib.filter((k) => k !== 'path'), confidence: 'high' });
    } else if (n.type === 'Property' && keyName(n) === 'url' && n.value.type === 'Literal' && /^\/[\w\-./:]*$/.test(n.value.value || '') && n.__p.properties.some((p) => /^(templateUrl|controller|template|views)$/.test(keyName(p) || ''))) add(n.value.value, 'angular-state', u, n, { confidence: 'high' });
    else if (n.type === 'CallExpression' && calleeName(n.callee) === 'when' && n.arguments[0] && n.arguments[0].type === 'Literal' && /^\//.test(n.arguments[0].value)) add(n.arguments[0].value, 'ngRoute', u, n, { confidence: 'high' });
    else if (n.type === 'CallExpression' && /^(pushState|replaceState)$/.test(calleeName(n.callee) || '') && n.arguments[2] && n.arguments[2].type === 'Literal') add(String(n.arguments[2].value), 'history', u, n, { confidence: 'medium' });
  });
  const items = [...m.values()].sort((a, b) => a.kind.localeCompare(b.kind) || a.route.localeCompare(b.route));
  return { summary: `${items.length} routes (${items.filter((i) => i.kind === 'hash').length} hash)`, items, limitations: [...ctx.limitations, ...errs, 'route structure is from literals only; guards, lazy chunks and dynamically built routes are not resolved; hash routes from non-literal parsing (regex over location.hash) are missed'], partial: errs.length > 0 };
} };
