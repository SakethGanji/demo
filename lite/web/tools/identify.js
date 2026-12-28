// Bundle identification: signatures in code + map sources. Heuristic; evidence for each verdict is listed.
import { read } from '../lib/core.js';
import { readMap } from '../lib/sources.js';
import fs from 'node:fs';

const SIG = {
  webpack: [/__webpack_require__|__webpack_modules__/, /webpackChunk\w*|webpackJsonp\w*/, /\/\*! For license information please see/, /webpack:\/\//, /\.O\(|\.d=\(|\.o=\(/],
  esbuild: [/__defProp|__commonJS|__esm\b|__toESM|__export\b/, /var \w+=Object\.defineProperty;var \w+=\(\w,\w\)=>\{for\(var \w in \w\)/, /^\/\/ (src|node_modules|lib|app)\/[^\n]+$/m],
  vite: [/__vite__|vite\/modulepreload-polyfill|import\.meta\.env|__VITE_/, /"modulepreload"|relList\.supports/],
  rollup: [/Object\.defineProperty\(exports,\s*['"]__esModule['"]/, /^'use strict';\s*\n/m, /^(export|import) .* from '[^']+';$/m],
  browserify: [/\(function\(\)\{function r\(e,n,t\)|require=function/, /\},\{\}\],\d+:\[function\(require,module,exports\)/],
  parcel: [/parcelRequire|\$parcel\$/],
  'obfuscator.io': [/_0x[0-9a-f]{4,6}\(/, /var _0x[0-9a-f]{4,}=\[/],
};
export const identify = { run(ctx) {
  const items = [];
  for (const f of ctx.jsFiles) {
    const t = read(f), lines = t.split('\n').length, minified = t.length / lines > 400 || (lines < 20 && t.length > 5000);
    const v = [];
    for (const [k, res] of Object.entries(SIG)) { const hits = res.filter((r) => r.test(t)); if (hits.length) v.push({ bundler: k, matched_signatures: hits.length, of: res.length }); }
    const mp = ctx.maps.get(f.path); let mapSources = null;
    if (mp && mp !== 'inline') { try { const m = readMap(fs.readFileSync(mp, 'utf8')); mapSources = m.sources.length; if (m.sources.some((s) => s.startsWith('webpack://'))) v.push({ bundler: 'webpack', matched_signatures: 1, of: 1, via: 'map sources webpack://' }); } catch {} }
    v.sort((a, b) => b.matched_signatures / b.of - a.matched_signatures / a.of);
    items.push({ file: f.rel, bytes: f.size, lines, minified, source_map: mp ? (mp === 'inline' ? 'inline' : 'present') : null, map_sources: mapSources, verdict: v[0] ? v[0].bundler : 'unknown/plain', confidence: !v.length ? 'none' : v[0].matched_signatures >= 2 || v[0].via ? 'high' : 'low', candidates: v });
  }
  const asar = ctx.inputs.filter((i) => /\.asar$/i.test(i));
  return { summary: `${items.length} JS files: ` + [...new Set(items.map((i) => i.verdict))].join(', ') + (asar.length ? `; ${asar.length} ASAR archive(s) expanded` : ''), items, limitations: [...ctx.limitations, 'signature-based; minified output may hide markers; scope-hoisted (rollup/esbuild/webpack concat) bundles are detected less reliably'] };
} };
