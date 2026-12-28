// HTML/template analysis: framework directives and bindings, forms + fields with validation attributes, links, script includes, API URLs embedded in templates.
import { read } from '../lib/core.js';

const TPL = /\.(html?|tpl|tmpl|hbs|handlebars|mustache|ejs|jst|vue|cshtml|jsp|phtml|twig)$/i;
const DIRECTIVE = /^(?:data-)?(ng-[\w-]+|v-[\w:.-]+|@[\w.:-]+|:[\w-]+|x-[\w-]+|hx-[\w-]+|data-bind|data-role|data-controller|data-action|data-bs-[\w-]+|\*ng\w+|\(\w+\)|\[\w+\]|routerLink|ui-sref|ui-view|data-template)$/i;
const VALID = ['required', 'pattern', 'min', 'max', 'minlength', 'maxlength', 'step', 'type', 'ng-required', 'ng-pattern', 'ng-minlength', 'ng-maxlength', 'ng-min', 'ng-max', 'ng-disabled', 'ng-readonly', 'ng-model-options', 'v-model', 'autocomplete', 'inputmode', 'accept'];
const API = /(?:^|["'`(=\s])((?:https?:)?\/\/[\w.-]+(?::\d+)?\/[^\s"'`<>)]*|\/(?:[\w.-]+\/)*(?:api|rest|svc|service|services|v\d+|ratesvc|harbor|ajax|json|graphql|odata)\b[^\s"'`<>)]*)/gi;

const lineOf = (t, i) => t.slice(0, i).split('\n').length;
const unent = (v) => (typeof v === 'string' ? v.replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&') : v);
const attrs = (s) => { const o = {}; for (const m of s.matchAll(/([^\s"'<>\/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g)) o[m[1]] = unent(m[2] ?? m[3] ?? m[4] ?? true); return o; };

export const templates = { run(ctx) {
  const items = [], lim = [...ctx.limitations];
  let nfiles = 0;
  for (const f of ctx.files.filter((x) => TPL.test(x.path))) {
    const raw = read(f); nfiles++;
    const t = raw.replace(/<!--[\s\S]*?-->/g, (m) => m.replace(/[^\n]/g, ' '));
    const dir = new Map(), links = [], scripts = [], apis = new Map(), inline = [], ctrls = [];
    let form = null; const forms = [], loose = [];
    const addDir = (n, v, ln) => { const k = n.replace(/^data-(?=ng-)/i, '').toLowerCase(); const d = dir.get(k) || { directive: k, count: 0, lines: [], examples: [] }; d.count++; if (d.lines.length < 6) d.lines.push(ln); if (typeof v === 'string' && d.examples.length < 4 && !d.examples.includes(v)) d.examples.push(v); dir.set(k, d); };
    const addApi = (u, ln, via) => { u = u.replace(/[.,;]+$/, ''); if (!apis.has(u)) apis.set(u, { url: u, line: ln, via }); };
    for (const m of t.matchAll(/<(\/?)([A-Za-z][\w:-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/g)) {
      const [, close, tag0, rest] = m, tag = tag0.toLowerCase(), ln = lineOf(t, m.index);
      if (close) { if (tag === 'form' && form) { forms.push(form); form = null; } continue; }
      const a = attrs(rest);
      for (const [k, v] of Object.entries(a)) {
        if (DIRECTIVE.test(k)) addDir(k, v, ln);
        if (/^(?:data-)?ng-(controller)$/i.test(k) && typeof v === 'string') ctrls.push({ controller: v, line: ln });
        if (/^(action|data-url|data-api|data-endpoint|data-src|hx-(get|post|put|delete|patch)|ng-include|ng-src|data-href|formaction)$/i.test(k) && typeof v === 'string') addApi(v.replace(/^'|'$/g, ''), ln, k);
      }
      if (tag !== 'script' && tag !== 'link') for (const [k, v] of Object.entries(a)) if (typeof v === 'string') for (const u of v.matchAll(API)) addApi(u[1], ln, 'attribute ' + k);
      if (tag === 'a' || tag === 'area') { const h = a.href ?? a['ng-href'] ?? a['ui-sref'] ?? a.routerLink; if (typeof h === 'string') links.push({ href: h, line: ln, text_binding: a['ng-click'] }); }
      else if (tag === 'script') {
        if (typeof a.src === 'string') scripts.push({ src: a.src, line: ln }); else if (/text\/(template|x-)|x-handlebars|x-tmpl/i.test(a.type || '')) inline.push({ id: a.id, type: a.type, line: ln, engine: /handlebars/i.test(a.type) ? 'handlebars' : /underscore|tmpl|template/i.test(a.type) ? 'underscore/backbone' : 'unknown' });
      }
      else if (tag === 'form') form = { form: a.name || a.id || null, action: a.action || a['ng-action'] || null, method: (a.method || 'GET').toUpperCase(), submit: a['ng-submit'] || a.onsubmit || a['v-on:submit'] || a['@submit'] || null, novalidate: 'novalidate' in a || undefined, line: ln, fields: [] };
      else if (tag === 'input' || tag === 'select' || tag === 'textarea') {
        const fld = { tag, name: a.name || a.id || null, type: tag === 'input' ? (a.type || 'text') : tag, model: a['ng-model'] || a['data-ng-model'] || a['v-model'] || a['data-bind'] || a['[(ngModel)]'] || a['formcontrolname'] || undefined, line: ln };
        for (const k of VALID) if (k !== 'type' && k in a) fld[k] = a[k];
        if (tag === 'select') { const o = /<option\b[\s\S]*?(?=<\/select>)/i.exec(t.slice(m.index)); fld.options = o ? [...o[0].matchAll(/<option\b([^>]*)>([^<]*)/gi)].slice(0, 30).map((x) => (attrs(x[1]).value ?? x[2].trim())) : []; if (a['ng-options']) fld.ng_options = a['ng-options']; }
        (form || { fields: loose }).fields.push(fld);
      } else if (tag === 'button' && a.type !== undefined && /submit/i.test(a.type) && form) form.submit_button = true;
    }
    for (const m of t.matchAll(/\{\{\{?\s*([^}]{1,120}?)\s*\}?\}\}/g)) addDir('{{ }}', m[1], lineOf(t, m.index));
    for (const m of t.matchAll(/<%[=-]?\s*([\s\S]{1,120}?)\s*%>/g)) addDir('<% %> (underscore/ejs/jsp)', m[1].replace(/\s+/g, ' '), lineOf(t, m.index));
    for (const m of t.matchAll(/(?:\$http|fetch|axios\.\w+|\.ajax)\s*\(?\s*['"`]([^'"`]+)['"`]/g)) addApi(m[1], lineOf(t, m.index), 'inline call');
    if (form) forms.push(form);
    const frameworks = [...new Set([...dir.keys()].map((k) => /^ng-|\*ng|ui-/.test(k) ? 'AngularJS/Angular' : /^v-|^@|^:/.test(k) ? 'Vue' : k === 'data-bind' ? 'Knockout' : /^hx-/.test(k) ? 'htmx' : /<%|\{\{/.test(k) ? null : null).filter(Boolean)), ...(inline.some((i) => i.engine.startsWith('underscore')) ? ['Backbone/Underscore'] : [])];
    items.push({ kind: 'template', file: f.rel, bytes: f.size, frameworks, controllers: ctrls, directives: [...dir.values()].sort((x, y) => y.count - x.count), forms: forms.length, loose_fields: loose.length, links: links.length, scripts: scripts.length, api_urls: [...apis.keys()].length, inline_templates: inline.length });
    for (const fm of forms) items.push({ kind: 'form', file: f.rel, ...fm });
    if (loose.length) items.push({ kind: 'fields_outside_form', file: f.rel, fields: loose });
    if (links.length) items.push({ kind: 'links', file: f.rel, links });
    if (scripts.length) items.push({ kind: 'script_includes', file: f.rel, scripts });
    if (inline.length) items.push({ kind: 'inline_templates', file: f.rel, templates: inline });
    if (apis.size) items.push({ kind: 'api_urls', file: f.rel, urls: [...apis.values()] });
  }
  if (!nfiles) lim.push('no HTML/template files (.html .tpl .hbs .ejs .vue .jsp ...) found in the input');
  lim.push('regex tag scanner (no DOM): directives/fields written by JavaScript at run time, server-side includes and templates inside .js files are not seen; validation attributes are listed, not evaluated');
  return { summary: `${nfiles} template files: ${items.filter((i) => i.kind === 'form').length} forms, ${items.filter((i) => i.kind === 'template').reduce((s, i) => s + i.directives.length, 0)} directive kinds, frameworks: ${[...new Set(items.flatMap((i) => i.frameworks || []))].join(', ') || 'none detected'}`, items, limitations: lim, partial: false };
} };
