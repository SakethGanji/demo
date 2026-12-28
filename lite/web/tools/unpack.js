// Unpack / deobfuscate: Wakaru (supervised) when available, source-map recovery, prettier fallback. Target code is only parsed.
import fs from 'node:fs';
import path from 'node:path';
import { supervise, read } from '../lib/core.js';

async function which() {
  if (process.env.REA_WAKARU_COMMAND && fs.existsSync(process.env.REA_WAKARU_COMMAND)) return process.env.REA_WAKARU_COMMAND;
  if (process.env.LITE_WAKARU_COMMAND && fs.existsSync(process.env.LITE_WAKARU_COMMAND)) return process.env.LITE_WAKARU_COMMAND;
  const r = await supervise('sh', ['-c', 'command -v wakaru'], { timeout: 3000 }); return r.stdout.trim() || null;
}
export const unpack = { async run(ctx, o) {
  const out = path.resolve(o.out || path.join(ctx.work, 'unpacked')), items = [], lim = [...ctx.limitations];
  const wk = await which(), prl = (await supervise('sh', ['-c', 'command -v prlimit'], { timeout: 3000 })).stdout.trim();
  let partial = false;
  if (ctx.recovered.length) items.push({ method: 'source-map', recovered: ctx.recovered.filter((r) => r.content).length, without_content: ctx.recovered.filter((r) => !r.content).length, dir: path.join(ctx.work, 'src') });
  for (const f of ctx.jsFiles) {
    const dir = path.join(out, path.basename(f.path)); fs.mkdirSync(dir, { recursive: true });
    if (wk) {
      const args = ['--unpack', '--provenance', '-o', dir, f.path];
      const [cmd, a] = prl ? [prl, ['--as=4294967296', '--cpu=120', wk, ...args]] : [wk, args];
      const r = await supervise(cmd, a, { timeout: Number(o.timeout || 120000) });
      const n = fs.existsSync(dir) ? fs.readdirSync(dir, { recursive: true }).length : 0;
      if (r.code === 0 && n) { items.push({ method: 'wakaru --unpack', input: f.rel, out: dir, files: n, command: [cmd, ...a].join(' ') }); continue; }
      partial = true; lim.push(`wakaru failed on ${f.rel}: ${r.timedOut ? 'timeout' : 'exit ' + r.code} ${r.stderr.slice(0, 160)}; fell back to prettier`);
    } else lim.push('wakaru not found (set REA_WAKARU_COMMAND or LITE_WAKARU_COMMAND or put on PATH); using prettier only: no module splitting, names stay minified');
    try { const prettier = await import('prettier'); const dest = path.join(dir, 'pretty.js'); fs.writeFileSync(dest, await prettier.format(read(f), { parser: 'babel' })); items.push({ method: 'prettier', input: f.rel, out: dest, files: 1 }); }
    catch (e) { partial = true; lim.push(`prettier failed on ${f.rel}: ${e.message.split('\n')[0]}`); }
  }
  lim.push('unpacked output is for reading, not proven runtime-equivalent; webpack scope-hoisting can mix app and library code in one module');
  return { summary: `${items.length} unpack result(s) under ${out}`, items, limitations: lim, partial };
} };
