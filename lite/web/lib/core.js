// Evidence records, paging/budget, file collection, supervised child processes.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn } from 'node:child_process';

export const VERSION = '0.1.0';
export const sha256 = (b) => crypto.createHash('sha256').update(b).digest('hex');
export function canon(v) {
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  if (v && typeof v === 'object')
    return '{' + Object.keys(v).sort().filter((k) => v[k] !== undefined).map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
  return JSON.stringify(v);
}

const TEXT_EXT = new Set(['.js', '.mjs', '.cjs', '.jsx', '.ts', '.map', '.html', '.htm', '.json', '.txt', '.env', '.yml', '.yaml', '.xml', '.properties', '.ini', '.config', '.conf']);
// Collect every text-like file. NO size cutoff. Binary (NUL in first 8 KB) files are listed as skipped, never silently dropped.
export function collect(inputs) {
  const files = [], skipped = [];
  const visit = (p, root) => {
    const st = fs.statSync(p);
    if (st.isDirectory()) {
      for (const n of fs.readdirSync(p).sort()) { if (n !== '.git') visit(path.join(p, n), root); }
    } else if (TEXT_EXT.has(path.extname(p).toLowerCase()) || root === p) {
      const fd = fs.openSync(p, 'r'); const b = Buffer.alloc(Math.min(8192, st.size)); fs.readSync(fd, b, 0, b.length, 0); fs.closeSync(fd);
      if (b.includes(0)) skipped.push({ path: p, reason: 'binary (NUL byte)', size: st.size });
      else files.push({ path: p, rel: path.relative(path.dirname(root === p ? p : root), p) || path.basename(p), size: st.size });
    }
  };
  for (const i of inputs) { const abs = path.resolve(i); visit(abs, abs); }
  return { files, skipped };
}
// Shared text decoding (mirrors lite/textdecode.py): BOM -> strict UTF-8 -> windows-1252 -> latin1; never a silent U+FFFD. Every file read is recorded in DECODED.
const DECODED = new Map();
export function readText(p) {
  if (DECODED.has(p)) return DECODED.get(p).text;
  const b = fs.readFileSync(p); let text, enc = 'utf-8', conf = 'high', n = 0;
  const strict = (e, x) => new TextDecoder(e, { fatal: true }).decode(x);
  if (b[0] === 0xff && b[1] === 0xfe) { text = new TextDecoder('utf-16le').decode(b.subarray(2)); enc = 'utf-16le (BOM)'; }
  else if (b[0] === 0xfe && b[1] === 0xff) { text = new TextDecoder('utf-16be').decode(b.subarray(2)); enc = 'utf-16be (BOM)'; }
  else {
    const x = b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf ? b.subarray(3) : b;
    try { text = strict('utf-8', x); if (!x.some((c) => c > 127)) enc = 'ascii'; }
    catch { try { text = strict('windows-1252', x); enc = 'cp1252'; conf = 'medium'; } catch { text = x.toString('latin1'); enc = 'iso-8859-1'; conf = 'low'; } }
  }
  n = (text.match(/\ufffd/g) || []).length; if (n) conf = 'low';
  DECODED.set(p, { text, enc, conf, n });
  return text;
}
export function decodeReport() {
  const rows = [...DECODED].map(([p, d]) => ({ file: path.basename(p), encoding: d.enc, confidence: d.conf, replacement_chars: d.n }));
  const bad = rows.filter((r) => r.replacement_chars), guess = rows.filter((r) => r.confidence !== 'high' && !r.replacement_chars);
  return { rows, bad, guess };
}
export const read = (f) => readText(f.path);
export function inputHash(inputs) {
  const rows = [];
  const visit = (p) => {
    const st = fs.statSync(p);
    if (st.isDirectory()) for (const n of fs.readdirSync(p).sort()) visit(path.join(p, n));
    else rows.push(path.basename(p) + ':' + sha256(fs.readFileSync(p)));
  };
  for (const i of inputs) visit(path.resolve(i));
  return rows.length === 1 ? rows[0].split(':')[1] : sha256(rows.join('\n'));
}

// Supervised child process: own process group, wall-clock timeout, output cap, whole group killed on exit/timeout.
export function supervise(cmd, args, { timeout = 60000, maxOut = 4e6, cwd } = {}) {
  return new Promise((resolve) => {
    const c = spawn(cmd, args, { detached: true, stdio: ['ignore', 'pipe', 'pipe'], cwd });
    let out = '', err = '', timedOut = false, capped = false;
    const kill = () => { try { process.kill(-c.pid, 'SIGKILL'); } catch {} };
    const t = setTimeout(() => { timedOut = true; kill(); }, timeout);
    const take = (s, d) => (s.length < maxOut ? s + d : ((capped = true), s));
    c.stdout.on('data', (d) => (out = take(out, d)));
    c.stderr.on('data', (d) => (err = take(err, d)));
    c.on('error', (e) => { clearTimeout(t); resolve({ code: -1, stdout: out, stderr: String(e), timedOut, capped }); });
    c.on('close', (code) => { clearTimeout(t); kill(); resolve({ code, stdout: out, stderr: err, timedOut, capped }); });
  });
}

const clip = (v) => (typeof v === 'string' && v.length > 240 ? v.slice(0, 240) + '...[+' + (v.length - 240) + ']' : v);
const clipDeep = (v) => (Array.isArray(v) ? v.map(clipDeep) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, clipDeep(x)])) : clip(v));

// Build an evidence record (id = sha256 of canonical JSON of everything except `created`), persist the full raw output, return it.
export function makeRecord({ tool, inputs, params, result, store, command }) {
  const raw = canon(result.items);
  const rec = {
    tool, tool_version: VERSION, runtime: 'node ' + process.version,
    input: { paths: inputs.map((p) => path.resolve(p)), sha256: inputHash(inputs) },
    command, parameters: params || {},
    partial: !!result.partial, partial_reasons: result.partial_reasons || [], summary: result.summary, limitations: result.limitations || [],
    total_items: result.items.length, raw_sha256: sha256(raw),
  };
  rec.id = sha256(canon(rec));
  rec.created = new Date().toISOString();
  fs.mkdirSync(store, { recursive: true });
  rec.raw_path = path.resolve(store, rec.id + '.raw.json');
  fs.writeFileSync(rec.raw_path, JSON.stringify({ record: rec, items: result.items }, null, 1));
  return rec;
}

// Page of a record: summary first, items packed until the byte budget (default 8 KB) is reached.
export function page(rec, items, cursor = 0, budget = 8192) {
  const head = {
    evidence_id: rec.id, tool: rec.tool, tool_version: rec.tool_version, input_sha256: rec.input.sha256,
    command: rec.command, parameters: rec.parameters, partial: rec.partial, summary: rec.summary,
    limitations: rec.limitations.slice(0, 8), total_items: items.length, raw_path: rec.raw_path,
  };
  if (rec.limitations.length > 8) head.limitations.push(`...${rec.limitations.length - 8} more in raw_path`);
  const out = [];
  let size = JSON.stringify(head).length + 120, i = cursor;
  for (; i < items.length; i++) {
    const it = clipDeep(items[i]); const s = JSON.stringify(it).length + 1;
    if (size + s > budget && out.length) break;
    if (size + s > budget) { out.push({ truncated: true, note: 'item exceeds page budget; see raw_path', index: i }); i++; break; }
    out.push(it); size += s;
  }
  return { ...head, cursor, items: out, next_cursor: i < items.length ? i : null };
}
