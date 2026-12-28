#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { makeRecord, page, decodeReport } from './lib/core.js';
import { buildContext } from './lib/sources.js';
import { TOOLS } from './tools/index.js';
import { coverage } from './lib/coverage.js';

const argv = process.argv.slice(2);
const flags = {}, pos = [];
for (let i = 0; i < argv.length; i++) { if (argv[i].startsWith('--')) { const k = argv[i].slice(2); flags[k] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true; } else pos.push(argv[i]); }
const [cmd, ...inputs] = pos;
const store = path.resolve(flags.store || './lite-evidence');
const budget = Number(flags.budget || 8192);
const usage = () => { console.error('usage: lite-web <' + Object.keys(TOOLS).concat(['analyze', 'page']).join('|') + '> <paths...> [--store DIR] [--cursor N] [--budget BYTES] [--bundle-only] [--har FILE] [--timeout MS]\n  page <evidence_id> --cursor N   re-page a stored result'); process.exit(2); };
if (!cmd) usage();

async function run(name, ins, extra = {}) {
  const t = TOOLS[name]; if (!t) usage();
  const t0 = Date.now();
  const ctx = t.noctx ? { inputs: ins, limitations: [], store } : buildContext(ins, store, { bundleOnly: !!flags['bundle-only'] });
  const params = { ...extra, bundle_only: !!flags['bundle-only'] || undefined, har: flags.har ? path.resolve(flags.har) : undefined };
  const res = await t.run(ctx, { ...flags, ...extra, store });
  if (!t.noctx && !t.nocoverage) { const cv = coverage(ctx); res.limitations = [...(res.limitations || [])]; if (cv.errs.length) { res.partial = true; res.limitations.push(...cv.errs.filter((e) => !res.limitations.includes(e))); } if (cv.reasons.length) { res.partial = true; res.limitations.unshift('PARTIAL: pattern classes this static analysis does not follow are present in the analysed code: ' + cv.reasons.join('; ')); } }
  const dr = decodeReport();
  if (dr.rows.length) {
    res.limitations = [...(res.limitations || [])];
    const nonUtf = dr.rows.filter((r) => !/^(utf-8|ascii)/.test(r.encoding));
    if (nonUtf.length) res.limitations.push('text decoding: ' + nonUtf.slice(0, 10).map((r) => `${r.file}: ${r.encoding} (confidence ${r.confidence})`).join('; ') + '; other files UTF-8/ASCII');
    else res.limitations.push(`text decoding: ${dr.rows.length} file(s) strict UTF-8/ASCII/BOM`);
    if (dr.bad.length || dr.guess.length) {
      res.partial = true;
      res.partial_reasons = [...(res.partial_reasons || []), ...dr.bad.map((r) => `decode.replacement_chars: ${r.file} has ${r.replacement_chars} U+FFFD character(s)`), ...dr.guess.map((r) => `decode.guessed_encoding: ${r.file} is not valid UTF-8, decoded as ${r.encoding} (guess)`)];
    }
  }
  const rec = makeRecord({ tool: name, inputs: ins.concat(flags.har ? [flags.har] : []), params, result: res, store, command: 'lite-web ' + argv.join(' ') });
  rec.duration_ms = Date.now() - t0;
  return { rec, items: res.items };
}
try {
  if (cmd === 'page') { const raw = JSON.parse(fs.readFileSync(path.join(store, inputs[0] + '.raw.json'), 'utf8')); console.log(JSON.stringify(page(raw.record, raw.items, Number(flags.cursor || 0), budget))); }
  else if (cmd === 'analyze') {
    const rows = [];
    for (const n of Object.keys(TOOLS).filter((x) => !TOOLS[x].optional)) { try { const { rec } = await run(n, inputs); rows.push({ tool: n, evidence_id: rec.id, partial: rec.partial, summary: rec.summary, ms: rec.duration_ms }); } catch (e) { rows.push({ tool: n, error: e.message }); } }
    const res = { summary: `${rows.length} tools run on ${inputs.join(', ')}`, items: rows, limitations: ['each row is a separate evidence record; page it with: lite-web page <evidence_id>'] };
    const rec = makeRecord({ tool: 'analyze', inputs, params: {}, result: res, store, command: 'lite-web ' + argv.join(' ') });
    console.log(JSON.stringify(page(rec, rows, 0, budget)));
  } else { const { rec, items } = await run(cmd, inputs); console.log(JSON.stringify(page(rec, items, Number(flags.cursor || 0), budget))); }
} catch (e) { console.log(JSON.stringify({ error: e.message, tool: cmd, hint: 'clear failure, nothing executed' })); process.exit(1); }
