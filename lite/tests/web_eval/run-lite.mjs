// usage: node run-lite.mjs <cli.js> <label> [fresh|real]
import { gt, gtReal, gtR2, runLite, scoreEndpoints, scoreSecrets, scoreRules, scoreTables } from './score.mjs';
import fs from 'node:fs';
const [,, cli, label, set = 'fresh'] = process.argv; const R = (process.env.LITE_SPIKES || '/home/user/demo/lite-prototype-spikes') + '/'; const out = {};
const G = set === 'fresh' ? gt : set === 'r2' ? gtR2 : gtReal;
for (const [app, g] of Object.entries(G)) {
  if (app.startsWith('_')) continue;
  const dir = R + (set === 'fresh' ? 'fresh/' : 'fresh/') + g.dir, store = (process.env.LITE_HOME || '/tmp') + '/web-eval-store-' + label;
  const o = { app };
  const ep = runLite(cli, 'endpoints', [dir], [], store); o.partial_ep = ep.head && ep.head.partial; o.ep_err = ep.error;
  const real = ep.items.filter((e) => (e.kind === 'endpoint' || e.kind === 'literal_lead'));
  const calls = real.filter((e) => e.via !== 'literal');
  o.endpoints_calls = scoreEndpoints(g.endpoints, calls, g.tolerated || [], g);
  o.endpoints_all = scoreEndpoints(g.endpoints, real, g.tolerated || [], g);
  o.unresolved_reported = ep.items.filter((e) => e.kind === 'unresolved_site').length;
  o.graphql = ep.items.filter((e) => e.kind === 'graphql_operation').map((e) => e.name);
  const se = runLite(cli, 'secrets', [dir], [], store); o.partial_sec = se.head && se.head.partial;
  o.secrets = scoreSecrets(dir, g.secrets, g.secret_bait, g.secret_tolerated, se.items);
  const ru = runLite(cli, 'rules', [dir], [], store), co = runLite(cli, 'constants', [dir], [], store);
  o.rules = scoreRules(g.rules || [], ru.items); o.rules_partial = ru.head && ru.head.partial;
  o.tables = g.tables ? scoreTables(g.tables, co.items.concat(ru.items)) : null;
  o.gt_partial = g.partial; o.partial_any = !!(ep.head && ep.head.partial);
  out[app] = o;
}
fs.writeFileSync((process.env.LITE_EVAL_OUT || (process.env.LITE_HOME || '/tmp')) + '/result-' + label + '-' + set + '.json', JSON.stringify(out, null, 1));
for (const o of Object.values(out)) console.log(o.app, 'EP', o.endpoints_calls.found + '/' + o.endpoints_calls.gt, 'path+' + o.endpoints_calls.pathOnly, 'fp', o.endpoints_calls.fp + '/' + o.endpoints_calls.items, '| all-items fp', o.endpoints_all.fp + '/' + o.endpoints_all.items, '| SEC', o.secrets.found + '/' + o.secrets.gt, 'fp', o.secrets.fp, 'lead', o.secrets.lowLeads, '| RULES', o.rules.found + '/' + o.rules.gt, o.rules.items, '| TBL', o.tables ? o.tables.found + '/' + o.tables.gt : '-', '| partial', o.partial_ep, 'gt', o.gt_partial);
