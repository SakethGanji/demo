// Source-map recovery, ASAR reading, analysis-unit selection. All static; nothing is executed.
import fs from 'node:fs';
import path from 'node:path';
import { collect, read, sha256 } from './core.js';

const safeRel = (s) => s.replace(/^[a-z-]+:\/\/\/?/i, '').replace(/^(\.\.\/|\.\/|\/)+/, '').split('/').filter((x) => x && x !== '..' && x !== '.').join('/').replace(/[?#:*"<>|]/g, '_');
const isDep = (s) => /(^|\/)node_modules\//.test(s) || /(^|\/)webpack\/(runtime|bootstrap)/.test(s);

export function readMap(text) { const m = JSON.parse(text); return { sources: m.sources || [], content: m.sourcesContent || [], file: m.file }; }
export function mapFor(jsFile, jsText) { // find the map for a bundle: inline data URI, sourceMappingURL, or <file>.map
  const m = /\/\/[#@] sourceMappingURL=(\S+)\s*$/m.exec(jsText.slice(-2000));
  if (m && m[1].startsWith('data:')) return { inline: Buffer.from(m[1].split(',')[1], 'base64').toString('utf8'), ref: 'inline' };
  const cands = [m && path.resolve(path.dirname(jsFile), m[1]), jsFile + '.map'].filter(Boolean);
  for (const c of cands) if (fs.existsSync(c)) return { path: c, ref: m ? m[1] : null };
  return m ? { missing: m[1] } : null;
}
// Write recovered sources below outDir (path-traversal safe). Returns manifest.
export function recoverSources(mapText, outDir, tag) {
  const { sources, content } = readMap(mapText);
  const items = [];
  sources.forEach((s, i) => {
    const rel = safeRel(s) || 'unnamed-' + i;
    const dep = isDep(s);
    if (typeof content[i] !== 'string') { items.push({ source: s, dependency: dep, content: false }); return; }
    const dest = path.join(outDir, tag, rel);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, content[i]);
    items.push({ source: s, dependency: dep, content: true, bytes: Buffer.byteLength(content[i]), path: dest });
  });
  return items;
}

// ASAR: 4-byte pickle header, JSON directory, concatenated payload. We parse it ourselves (no unpacking via Electron).
export function readAsar(file) {
  const fd = fs.openSync(file, 'r');
  const h = Buffer.alloc(16); fs.readSync(fd, h, 0, 16, 0);
  const pickleSize = h.readUInt32LE(4), jsonLen = h.readUInt32LE(12);
  const jb = Buffer.alloc(jsonLen); fs.readSync(fd, jb, 0, jsonLen, 16);
  const tree = JSON.parse(jb.toString('utf8')), base = 8 + pickleSize, list = [];
  const rec = (node, p) => { for (const [n, e] of Object.entries(node.files || {})) { const q = p ? p + '/' + n : n; if (e.files) rec(e, q); else list.push({ rel: q, size: e.size, offset: Number(e.offset || 0), unpacked: !!e.unpacked, link: e.link }); } };
  rec(tree, '');
  return { fd, base, list, extract(e) { const b = Buffer.alloc(e.size); fs.readSync(fd, b, 0, e.size, base + e.offset); return b; } };
}
export function extractAsar(file, outDir) {
  const a = readAsar(file), written = [], skipped = [];
  for (const e of a.list) {
    const rel = safeRel(e.rel);
    if (e.unpacked || e.link || !/\.(js|mjs|cjs|json|html|htm|map|txt|css)$/i.test(rel)) { skipped.push({ rel: e.rel, size: e.size, reason: e.unpacked ? 'unpacked (stored outside archive)' : e.link ? 'symlink' : 'non-text extension' }); continue; }
    const dest = path.join(outDir, rel); fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, a.extract(e)); written.push(dest);
  }
  fs.closeSync(a.fd);
  return { written, skipped, count: a.list.length };
}

// Build the working context for a tool: expand asar archives, recover sources from maps, choose units to analyse.
export function buildContext(inputs, store, opts = {}) {
  const work = path.join(store, 'work', sha256(inputs.map((i) => path.resolve(i)).join('|')).slice(0, 12));
  const limitations = [];
  let roots = [];
  for (const i of inputs) {
    if (/\.asar$/i.test(i)) { const r = extractAsar(i, path.join(work, 'asar', path.basename(i))); roots.push(path.join(work, 'asar', path.basename(i))); if (r.skipped.length) limitations.push(`${r.skipped.length} asar entries not extracted (unpacked/non-text)`); }
    else roots.push(i);
  }
  const { files, skipped } = collect(roots);
  for (const s of skipped) limitations.push(`skipped ${s.path}: ${s.reason}`);
  const jsFiles = files.filter((f) => /\.(js|mjs|cjs|jsx)$/i.test(f.path));
  const maps = new Map(); // js path -> map
  const recovered = [];
  const doMap = (mapText, jsPath, tag) => { try { recovered.push(...recoverSources(mapText, path.join(work, 'src'), tag).map((x) => ({ ...x, bundle: jsPath }))); } catch (e) { limitations.push(`bad source map for ${jsPath}: ${e.message}`); } };
  for (const f of jsFiles) {
    const m = mapFor(f.path, read(f).slice(-2000));
    if (!m) continue;
    if (m.missing) { limitations.push(`${f.rel}: sourceMappingURL=${m.missing} not found next to bundle`); continue; }
    doMap(m.inline || fs.readFileSync(m.path, 'utf8'), f.path, sha256(f.path).slice(0, 6)); maps.set(f.path, m.path || 'inline');
  }
  for (const f of files.filter((x) => x.path.endsWith('.map') && ![...maps.values()].includes(x.path)))
    doMap(read(f), f.path, sha256(f.path).slice(0, 6));
  const appSources = recovered.filter((r) => r.content && !r.dependency && /\.(jsx?|mjs|cjs|tsx?|vue)$/.test(r.source.split('?')[0]));
  const useSrc = appSources.length > 0 && !opts.bundleOnly;
  let units;
  units = jsFiles.map((f) => ({ rel: f.rel, path: f.path, origin: 'bundle' }));
  if (useSrc) { units = appSources.map((r) => ({ rel: r.source, path: r.path, origin: 'sourcemap' })).concat(units); limitations.push(`analysed ${appSources.length} application sources recovered from source map(s) PLUS the ${jsFiles.length} bundle file(s) (maps can be incomplete: concatenated/inlined modules may be missing from sources); results de-duplicated, source-map names preferred; --bundle-only to skip maps`); }
  // HTML: inline <script> bodies become analysis units; <form action> become form endpoints
  const forms = [];
  for (const f of files.filter((x) => /\.html?$/i.test(x.path))) {
    const t = read(f); let k = 0, m;
    const sre = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    while ((m = sre.exec(t))) if (!/\bsrc\s*=/i.test(m[1]) && m[2].trim() && !/type\s*=\s*["']?(text\/(template|x-)|application\/(ld\+)?json)/i.test(m[1])) units.push({ rel: f.rel + '#inline' + ++k, text: m[2], origin: 'html' });
    const fre = /<form\b[^>]*>/gi, attr = (s, a) => (new RegExp('\\b' + a + '\\s*=\\s*["\']([^"\']*)["\']', 'i').exec(s) || [])[1];
    while ((m = fre.exec(t))) { const act = attr(m[0], 'action'); if (act && !/^(#|javascript:)/i.test(act.trim())) forms.push({ action: act.trim(), method: (attr(m[0], 'method') || 'GET').toUpperCase(), file: f.rel }); }
  }
  return { inputs, work, files, jsFiles, units, forms, recovered, maps, limitations, useSrc, bundleText: () => jsFiles.map((f) => read(f)).join('\n') };
}
