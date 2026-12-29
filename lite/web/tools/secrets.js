import { createHash } from 'node:crypto';
// Secrets/config scan over ALL text files (no size cutoff): regex patterns, header/AST folding, entropy.
import fs from 'node:fs';
import { read } from '../lib/core.js';
import { parse, walk, fold, render, keyName, line } from '../lib/ast.js';
import { buildEnv, tooDeep } from '../lib/units.js';
import { readMap } from '../lib/sources.js';

const PAT = [
  ['stripe_live_secret', /\bsk_live_[0-9A-Za-z]{10,}/g, 'high'], ['stripe_test_secret', /\bsk_test_[0-9A-Za-z]{10,}/g, 'medium'], ['stripe_publishable_live', /\bpk_live_[0-9A-Za-z]{10,}/g, 'low'],
  ['aws_access_key_id', /\b(AKIA|ASIA)[0-9A-Z]{16}\b/g, 'high'], ['github_token', /\bgh[pousr]_[0-9A-Za-z]{30,}/g, 'high'], ['slack_token', /\bxox[abprs]-[0-9A-Za-z-]{10,}/g, 'high'],
  ['google_api_key', /\bAIza[0-9A-Za-z_-]{35}\b/g, 'high'], ['private_key_block', /-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----/g, 'high'],
  ['jwt', /\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{5,}/g, 'medium'], ['url_with_credentials', /\b[a-z][a-z0-9+.-]*:\/\/[^\s/:@"'`]+:[^\s/@"'`]+@[^\s"'`]+/gi, 'high'],
  ['bearer_literal', /\bBearer\s+[A-Za-z0-9._~+\/-]{12,}=*/g, 'medium'],
  // value patterns (independent of any variable name): signing/webhook secrets, cloud, SaaS, tokens
  ['signing_or_webhook_secret_whsec', /\bwhsec_[0-9A-Za-z]{16,}/g, 'high'], ['stripe_restricted_key', /\brk_(live|test)_[0-9A-Za-z]{10,}/g, 'high'], ['sendgrid_key', /\bSG\.[\w-]{16,}\.[\w-]{16,}/g, 'high'],
  ['slack_webhook_url', /https:\/\/hooks\.slack\.com\/services\/T[A-Z0-9]+\/B[A-Z0-9]+\/[A-Za-z0-9]+/g, 'high'], ['discord_webhook_url', /discord(?:app)?\.com\/api\/webhooks\/\d+\/[\w-]+/g, 'high'],
  ['generic_webhook_url', /https?:\/\/[^\s"'`]*\/(?:webhooks?|hooks)\/[A-Za-z0-9_\/-]{16,}/g, 'medium'], ['mapbox_token', /\b[ps]k\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/g, 'medium'],
  ['gcp_oauth_client_secret', /\bGOCSPX-[\w-]{20,}/g, 'high'], ['gcp_access_token', /\bya29\.[\w-]{30,}/g, 'high'], ['npm_token', /\bnpm_[A-Za-z0-9]{36}\b/g, 'high'], ['twilio_api_key', /\bSK[0-9a-f]{32}\b/g, 'medium'],
  ['stripe_test_publishable', /\bpk_test_[0-9A-Za-z]{10,}/g, 'low'], ['analytics_id_ga_universal', /\bUA-\d{4,10}-\d{1,4}\b/g, 'info'], ['analytics_id_ga4', /\bG-[A-Z0-9]{8,12}\b/g, 'info'], ['analytics_id_gtm', /\bGTM-[A-Z0-9]{4,8}\b/g, 'info'],
  ['azure_storage_key', /AccountKey=[A-Za-z0-9+\/=]{40,}/g, 'high'], ['basic_auth_literal', /\bBasic\s+[A-Za-z0-9+\/]{16,}={0,2}/g, 'medium'],
];
// AWS secret access key is a bare 40-char string: report it when it sits within 400 chars after an AKIA/ASIA key id (same config block)
const AWS_SECRET = /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b[\s\S]{0,400}?["'`]([A-Za-z0-9\/+=]{40})["'`]/g;
const KEYW = /(secret|token|passw(or)?d|passwd|api[-_]?key|apikey|credential|private[-_]?key|auth[-_]?key|client[-_]?secret)/i;
const KEYLIKE = /(?:[a-z0-9]Key|[a-z0-9]_key|^key|^apikey|^appkey|Token|^dsn)$/;
const HDR = /^(authorization|proxy-authorization|x-[\w-]*(key|token|sig|signature|secret|auth|password)|[\w-]*(api[-_]?key|token))$/i;
const REV_ALL = process.env.LITE_WEB_REVEAL === '1', REV_KEYS = new Set((process.env.LITE_WEB_REVEAL_KEYS || '').split(',').filter(Boolean)), RAW = new Map();   // reveal=true / reveal_keys= (exact finding name) from the Python wrapper
const mask = (s) => { if (REV_ALL) return s; const m = `****(len ${s.length}, sha256 ${createHash('sha256').update('lite-mask:' + s).digest('hex').slice(0, 8)})`; if (REV_KEYS.size) RAW.set(m, s); return m; };      // no characters of the secret are shown: length + stable sha256 prefix only
export const H = (s) => { const m = {}; for (const c of s) m[c] = (m[c] || 0) + 1; return -Object.values(m).reduce((a, n) => a + (n / s.length) * Math.log2(n / s.length), 0); };

function scanText(text, rel, out, depSrc) {
  for (const [kind, re, conf] of PAT) { re.lastIndex = 0; let m; while ((m = re.exec(text))) out.push({ kind, confidence: conf, value: conf === 'info' ? m[0] : mask(m[0]), file: rel, offset: m.index, method: 'pattern' }); }
  AWS_SECRET.lastIndex = 0; let w; while ((w = AWS_SECRET.exec(text))) out.push({ kind: 'aws_secret_access_key', confidence: 'high', value: mask(w[1]), file: rel, offset: w.index, method: 'pattern (40 chars adjacent to AWS key id)' });
  void depSrc;
}
function scanAst(text, rel, out, dep) {
  let ast; try { ast = parse(text); } catch (e) { return `AST scan skipped for ${rel}: ${e.message.split('\n')[0]} (regex scan still ran)`; }
  if (tooDeep(ast)) return `AST scan skipped for ${rel}: expression nesting too deep to fold safely (regex scan still ran)`;
  const env = buildEnv([{ ast }]);
  walk(ast, (n) => {
    if (n.type === 'BinaryExpression' && n.operator === '+' && !(n.__p.type === 'BinaryExpression' && n.__p.operator === '+')) { // split tokens: 'pk_test_' + 'abc...' -> value patterns run on the folded string
      const f = fold(n, env); if (f && f.length && f.every((x) => x.s !== undefined)) { const v = render(f), k = out.length; scanText(v, rel, out); for (let i = k; i < out.length; i++) { out[i].loc = line(n); out[i].method = 'pattern on folded concatenation'; }  if (v.length >= 16 && out.length === k && /^[A-Za-z0-9+\/_=.-]+$/.test(v) && /\d/.test(v) && /[A-Za-z]/.test(v) && H(v) >= 3.4 && f.filter((x) => x.s !== undefined).length >= 2 && !/^(https?:|\/)/.test(v)) out.push({ kind: 'split_secret_literal', confidence: 'low', value: mask(v), entropy: +H(v).toFixed(2), file: rel, loc: line(n), method: 'constant-folded concatenation of literals looks like a key/token' }); }
    }
    if ((n.type === 'Property' || (n.type === 'AssignmentExpression' && n.operator === '=' && n.left.type === 'MemberExpression' && !n.left.computed)) && !dep) {
      const k = n.type === 'Property' ? keyName(n) : n.left.property.name, val = n.type === 'Property' ? n.value : n.right;
      if (k && KEYLIKE.test(k) && val.type === 'Literal' && typeof val.value === 'string') { const v = val.value; if (/^[\w.-]{10,80}$/.test(v) && /\d/.test(v) && /[A-Za-z]/.test(v) && !/^(https?:|\/)/.test(v)) out.push({ kind: 'key_like_property', confidence: 'low', name: k, value: mask(v), file: rel, loc: line(n), method: 'property name looks like a key' }); }
    }
    if (n.type === 'Property') { // header/credential keyed values
      const k = keyName(n);
      if (k && (HDR.test(k) || KEYW.test(k)) && !dep) { const f = fold(n.value, env); if (f && f.every((x) => x.s !== undefined)) { const v = render(f); if (v.length >= 6 && !/\s/.test(v.replace(/^Bearer /i, '')) && (HDR.test(k) || !/^[a-z-]+$/.test(v))) out.push({ kind: HDR.test(k) ? 'credential_in_header' : 'credential_named_property', confidence: HDR.test(k) ? 'high' : 'medium', name: k, value: mask(v), file: rel, loc: line(n), method: 'ast (resolved through constants)' }); } else if (f && HDR.test(k)) out.push({ kind: 'credential_header_runtime_value', confidence: 'info', name: k, value: render(f), file: rel, loc: line(n), method: 'ast' }); }
    } else if (n.type === 'VariableDeclarator' && n.id.type === 'Identifier' && KEYW.test(n.id.name) && n.init && !dep) {
      const f = fold(n.init, env); if (f && f.every((x) => x.s !== undefined)) { const v = render(f); if (v.length >= 8 && !/\s/.test(v)) out.push({ kind: 'credential_named_variable', confidence: 'medium', name: n.id.name, value: mask(v), file: rel, loc: line(n), method: 'ast' }); }
    } else if (n.type === 'BinaryExpression' && n.operator === '+' && n.left.type === 'Literal' && typeof n.left.value === 'string' && /[?&](key|api_?key|token|access_token|secret|sig|signature|auth|password)=$/i.test(n.left.value)) {
      const f = fold(n.right, env); if (f && f.every((x) => x.s !== undefined) && render(f).length >= 8) out.push({ kind: 'credential_in_url_query', confidence: 'high', value: mask(render(f)), name: n.left.value.slice(-12), file: rel, loc: line(n), method: 'ast concat (query parameter context)' });
    } else if (n.type === 'BinaryExpression' && n.operator === '+' && n.left.type === 'Literal' && /^(Bearer|Basic|Token)\s*$/i.test(String(n.left.value)) && !(n.__p.type === 'BinaryExpression' && n.__p.operator === '+' && n.__p.left === n)) {
      const f = fold(n.right, env); if (f && f.every((x) => x.s !== undefined)) out.push({ kind: 'auth_header_literal', confidence: 'high', value: String(n.left.value).trim() + ' ' + mask(render(f)), file: rel, loc: line(n), method: 'ast concat' });
    } else if (n.type === 'Literal' && typeof n.value === 'string' && !dep) {
      const v = n.value;
      if (v.length >= 20 && v.length <= 200 && /^[A-Za-z0-9+\/_=-]+$/.test(v) && !/^(https?:|\/)/.test(v)) { const h = H(v); if (h >= 4.3 || (/^[0-9a-f]+$/i.test(v) && v.length >= 32 && h >= 3.4)) out.push({ kind: 'high_entropy_string', confidence: 'low', value: mask(v), entropy: +h.toFixed(2), file: rel, loc: line(n), method: 'entropy' }); }
      else if (/^[\w.-]{3,24}:[A-Za-z0-9!@#$%^&*._-]{8,40}$/.test(v) && /[A-Z!@#$%^&*]/.test(v.split(':')[1]) && /[a-z]/i.test(v.split(':')[1]) && /\d/.test(v.split(':')[1]) && !/^(https?|wss?|ftp|urn|data|file|mailto|xlink|xmlns)$/i.test(v.split(':')[0]) && !/^\d+:/.test(v)) out.push({ kind: 'credential_pair_literal', confidence: 'medium', value: mask(v), file: rel, loc: line(n), method: 'user:password shaped literal' });
      else if (KEYW.test(v) && /^[\w.-]{10,60}$/.test(v) && /\d|[-_]/.test(v) && /(token|secret|passw|key)[-_]?[\w]*\d/i.test(v)) out.push({ kind: 'keyword_in_literal', confidence: 'low', value: mask(v), file: rel, loc: line(n), method: 'keyword' });
    }
  });
  return null;
}
export const secrets = { run(ctx) {
  const out = [], lim = [...ctx.limitations];
  let bytes = 0, scanned = 0;
  for (const f of ctx.files) {
    let text; try { text = read(f); } catch (e) { lim.push(`could not read ${f.rel}: ${e.message}`); continue; }
    bytes += f.size; scanned++;
    if (f.path.endsWith('.map')) {
      try { const m = readMap(text); m.sources.forEach((s, i) => { const c = m.content[i]; if (typeof c !== 'string') return; const dep = /node_modules/.test(s); scanText(c, f.rel + '!' + s, out, dep); if (/\.(jsx?|mjs|ts)$/.test(s)) { const w = scanAst(c, f.rel + '!' + s, out, dep); if (w) lim.push(w); } }); continue; } catch { lim.push(`${f.rel}: not parseable as source map; scanned as raw text`); }
    }
    scanText(text, f.rel, out, false);
    if (/\.(js|mjs|cjs|jsx)$/.test(f.path)) { const w = scanAst(text, f.rel, out, false); if (w) lim.push(w); }
    else if (/\.html?$/.test(f.path)) { const re = /<script[^>]*>([\s\S]*?)<\/script>/gi; let m; while ((m = re.exec(text))) if (m[1].trim()) { const w = scanAst(m[1], f.rel + '#inline', out, false); if (w) lim.push(w); } }
    else if (/\.(json|env|ya?ml|properties|ini|conf|config|txt|xml)$/.test(f.path)) { const re = /^\s*["']?([\w.-]*(?:secret|token|passw(?:or)?d|api[-_]?key|credential)[\w.-]*)["']?\s*[:=]\s*["']?([^\s"',]{6,})/gim; let m; while ((m = re.exec(text))) out.push({ kind: 'credential_in_config', confidence: 'medium', name: m[1], value: mask(m[2]), file: f.rel, offset: m.index, method: 'config key=value' }); }
  }
  // dedupe on kind+value+name (same secret found via map and bundle collapses into one with all locations)
  const m = new Map();
  for (const e of out) { const k = e.kind + '|' + e.value + '|' + (e.name || ''); const o = m.get(k); if (!o) m.set(k, { ...e, locations: [e.file + (e.loc ? ':' + e.loc : '')] }); else if (o.locations.length < 6) o.locations.push(e.file + (e.loc ? ':' + e.loc : '')); }
  const rank = { high: 0, medium: 1, low: 2, info: 3 };
  const items = [...m.values()].map(({ file, loc, offset, ...r }) => (REV_KEYS.size && r.name && REV_KEYS.has(String(r.name).toLowerCase()) && RAW.has(r.value) ? { ...r, value: RAW.get(r.value) } : r)).sort((a, b) => rank[a.confidence] - rank[b.confidence]);
  lim.push(`scanned ${scanned} files, ${bytes} bytes, no per-file size cutoff; values are masked in output (full value only in the source file)`, 'low-confidence entropy/keyword hits are leads, not findings; absence of hits does not prove absence of secrets (e.g. split or computed at runtime)');
  const c = (x) => items.filter((i) => i.confidence === x).length;
  return { summary: `${items.length} distinct findings: ${c('high')} high, ${c('medium')} medium, ${c('low')} low, ${c('info')} info (${scanned} files, ${bytes} bytes scanned)`, items, limitations: lim };
} };
