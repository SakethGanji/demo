// Electron/ASAR inspection: IPC channels, BrowserWindow webPreferences, preload/contextBridge, remote content.
import fs from 'node:fs';
import path from 'node:path';
import { walk, fold, render, line, keyName, calleeName } from '../lib/ast.js';
import { parseUnits, buildEnv } from '../lib/units.js';
import { read } from '../lib/core.js';

const PREF = ['nodeIntegration', 'contextIsolation', 'sandbox', 'webSecurity', 'enableRemoteModule', 'nodeIntegrationInWorker', 'nodeIntegrationInSubFrames', 'allowRunningInsecureContent', 'webviewTag', 'preload'];
export const electron = { run(ctx) {
  const { units, errs } = parseUnits(ctx), env = buildEnv(units), items = [], lim = [...ctx.limitations, ...errs];
  const lit = (n) => { if (!n) return null; if (n.type === 'Literal') return n.value; const f = fold(n, env); return f && f.every((x) => x.s !== undefined) ? render(f) : { runtime: true }; };
  for (const u of units) walk(u.ast, (n) => {
    if (n.type === 'CallExpression' && n.callee.type === 'MemberExpression' && !n.callee.computed) {
      const obj = n.callee.object.name || (n.callee.object.property && n.callee.object.property.name), nm = n.callee.property.name;
      if (/^ipcMain$/.test(obj) && /^(handle|handleOnce|on|once)$/.test(nm)) items.push({ kind: 'ipc-main', channel: lit(n.arguments[0]), api: 'ipcMain.' + nm, validates_sender: /senderFrame|sender\.|event\.sender/.test(u.src.slice(n.start, n.end)) || undefined, file: u.rel, loc: line(n) });
      else if (/^ipcRenderer$/.test(obj) && /^(invoke|send|sendSync|on|once|sendToHost)$/.test(nm)) items.push({ kind: 'ipc-renderer', channel: lit(n.arguments[0]), api: 'ipcRenderer.' + nm, file: u.rel, loc: line(n) });
      else if (nm === 'exposeInMainWorld') items.push({ kind: 'contextBridge', name: lit(n.arguments[0]), exposes: n.arguments[1] && n.arguments[1].type === 'ObjectExpression' ? n.arguments[1].properties.map(keyName).filter(Boolean) : 'non-literal', file: u.rel, loc: line(n) });
      else if (nm === 'openExternal') items.push({ kind: 'shell.openExternal', arg: lit(n.arguments[0]), note: 'verify URL scheme is allow-listed', file: u.rel, loc: line(n) });
      else if (nm === 'loadURL') { const v = lit(n.arguments[0]); items.push({ kind: 'window-loads', url: v, remote: typeof v === 'string' && /^https?:/.test(v), file: u.rel, loc: line(n) }); }
      else if (/^(loadFile)$/.test(nm)) items.push({ kind: 'window-loads', url: lit(n.arguments[0]), remote: false, file: u.rel, loc: line(n) });
    } else if (n.type === 'NewExpression' && /^(BrowserWindow|BrowserView)$/.test(n.callee.name || (n.callee.property && n.callee.property.name) || '')) {
      const o = n.arguments[0]; const wp = o && o.type === 'ObjectExpression' && o.properties.find((p) => keyName(p) === 'webPreferences');
      const prefs = {}; if (wp && wp.value.type === 'ObjectExpression') for (const p of wp.value.properties) if (p.type === 'Property' && PREF.includes(keyName(p))) prefs[keyName(p)] = lit(p.value);
      const flags = [];
      if (prefs.nodeIntegration === true) flags.push('HIGH: nodeIntegration=true (renderer XSS => code execution)');
      if (prefs.contextIsolation === false) flags.push('HIGH: contextIsolation=false');
      if (prefs.sandbox === false) flags.push('MEDIUM: sandbox=false');
      if (prefs.webSecurity === false) flags.push('HIGH: webSecurity=false');
      for (const k of ['nodeIntegration', 'contextIsolation', 'sandbox']) if (!(k in prefs)) flags.push(`${k} not set: effective value depends on Electron version (see electron_version)`);
      items.push({ kind: 'browser-window', webPreferences: wp ? prefs : 'none (defaults)', flags, file: u.rel, loc: line(n) });
    }
  });
  const meta = [];
  for (const f of ctx.files.filter((x) => path.basename(x.path) === 'package.json')) { try { const p = JSON.parse(read(f)); meta.push({ kind: 'package', main: p.main, electron_version: (p.devDependencies || {}).electron || (p.dependencies || {}).electron || 'not declared', name: p.name, file: f.rel }); } catch {} }
  for (const f of ctx.files.filter((x) => /\.html?$/.test(x.path))) { const t = read(f); items.push({ kind: 'html', file: f.rel, csp_meta: /Content-Security-Policy/i.test(t), webview_tag: /<webview/i.test(t), remote_scripts: [...t.matchAll(/<script[^>]+src=["'](https?:[^"']+)/gi)].map((m) => m[1]) }); }
  items.unshift(...meta);
  const ipcm = items.filter((i) => i.kind === 'ipc-main').length, win = items.filter((i) => i.kind === 'browser-window').length;
  lim.push('static only: Electron fuses need the Electron binary and were not inspected; no IPC argument flow or data-flow into fs/exec sinks is traced (a graph REA builds); channel names computed at runtime appear as {runtime:true}');
  return { summary: `${ipcm} ipcMain channels, ${items.filter((i) => i.kind === 'ipc-renderer').length} renderer IPC calls, ${win} BrowserWindow(s); ` + items.filter((i) => i.flags).flatMap((i) => i.flags.filter((x) => /^HIGH/.test(x))).join('; '), items, limitations: lim, partial: errs.length > 0 };
} };
