// Library/version inventory from version strings, banners, license files and source-map node_modules paths.
import fs from 'node:fs';
import { read } from '../lib/core.js';

const FP = { lodash: /__lodash_hash_undefined__|lodash/g, moment: /moment/g, axios: /axios|Axios/g, jquery: /jQuery|jquery/g, react: /__SECRET_INTERNALS|react\.element/g, vue: /Vue|__vue/g, angular: /angular/gi, 'core-js': /core-js/g, bootstrap: /bootstrap/gi, underscore: /_\.VERSION|underscore/g, dayjs: /dayjs/g, rxjs: /rxjs/g, backbone: /Backbone/g, handlebars: /Handlebars/g, d3: /\bd3\b/g, 'chart.js': /Chart\.js|chart\.js/g };
const near = (t, idx, min = 1) => { const w = t.slice(Math.max(0, idx - 8000), idx + 300); let best = null; for (const [n, re] of Object.entries(FP)) { re.lastIndex = 0; let c = 0; while (re.exec(w)) c++; if (c && (!best || c > best.c)) best = { n, c }; } return best && best.c >= min ? best.n : null; };
export const libs = { run(ctx) {
  const lib = new Map(); const get = (n) => { if (!lib.has(n)) lib.set(n, { name: n, versions: new Set(), evidence: [], bytes: 0 }); return lib.get(n); };
  const lim = [...ctx.limitations];
  for (const f of ctx.jsFiles) {
    const t = read(f); let m;
    const re1 = /\b(?:VERSION|version)\s*=\s*["'](\d+\.\d+\.\d+(?:[-+.][\w.]+)?)["']/g;
    while ((m = re1.exec(t))) { const n = near(t, m.index); if (n) { const l = get(n); l.versions.add(m[1]); l.evidence.push(`${f.rel}: VERSION="${m[1]}" near ${n} code`); } }
    const re4 = /\b(?:var|let|const)\s+\w+\s*=\s*["'](\d+\.\d+\.\d+)["']/g; while ((m = re4.exec(t))) { const n = near(t, m.index, 1); if (n) { const l = get(n); l.versions.add(m[1]); l.weak = true; l.evidence.push(`${f.rel}: bare version const "${m[1]}" (weak: name inferred from nearby code)`); } }
    const re2 = /\[([A-Za-z][\w.-]*) v(\d+\.\d+\.\d+)\]/g; while ((m = re2.exec(t))) { const l = get(m[1].toLowerCase()); l.versions.add(m[2]); l.evidence.push(`${f.rel}: banner string [${m[1]} v${m[2]}]`); }
    const re3 = /\/\*!?\s*\n?\s*\*?\s*(?:@license\s+)?([A-Za-z][\w.-]{2,30})\s+v?(\d+\.\d+\.\d+)/g; while ((m = re3.exec(t))) { const l = get(m[1].toLowerCase()); l.versions.add(m[2]); l.evidence.push(`${f.rel}: license banner ${m[1]} ${m[2]}`); }
  }
  for (const f of ctx.files.filter((x) => /LICENSE|\.txt$/i.test(x.path) && x.size < 5e6)) { const t = read(f); for (const m of t.matchAll(/(?:^|\n)\s*\*?\s*(?:@license\s*\n?\s*\*?\s*)?([A-Z][\w.-]{2,30}) <https?:\/\/\S+>/g)) get(m[1].toLowerCase()).evidence.push(`${f.rel}: license text names ${m[1]}`); }
  for (const r of ctx.recovered) { const m = /node_modules\/((?:@[^/]+\/)?[^/]+)\//.exec(r.source); if (!m) continue; const l = get(m[1]); l.bytes += r.bytes || 0; l.modules = (l.modules || 0) + 1; if (!l.evidence.includes('source map: node_modules path')) l.evidence.push('source map: node_modules path'); }
  const items = [...lib.values()].map((l) => ({ name: l.name, versions: [...l.versions], version_status: l.weak && l.versions.size === 1 ? 'weak' : l.versions.size === 1 ? 'found' : l.versions.size ? 'ambiguous' : 'unknown', bytes_in_map: l.bytes || undefined, modules: l.modules, evidence: l.evidence.slice(0, 4) })).sort((a, b) => (b.bytes_in_map || 0) - (a.bytes_in_map || 0) || a.name.localeCompare(b.name));
  lim.push('versions come from string literals near library fingerprints; renamed/stripped builds will show name without version; a library absent here may still be present');
  return { summary: `${items.length} libraries: ` + items.slice(0, 8).map((i) => i.name + (i.versions[0] ? '@' + i.versions.join('/') : '')).join(', '), items, limitations: lim };
} };
