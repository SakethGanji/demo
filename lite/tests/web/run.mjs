// Small regression tests (not counted in the code budget). usage: node tests/run.mjs
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawnSync } from 'node:child_process';
const cli = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../../web/cli.js'); let bad = 0;
function run(tool, files) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'lw-')); for (const [n, t] of Object.entries(files)) fs.writeFileSync(path.join(d, n), t);
  const r = spawnSync('node', [cli, tool, d, '--store', path.join(d, '.st'), '--budget', '1000000'], { encoding: 'utf8' }); const j = JSON.parse(r.stdout); return { head: j, items: j.items };
}
const eq = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); if (!ok) { bad++; console.log('FAIL', name, 'got', JSON.stringify(got), 'want', JSON.stringify(want)); } else console.log('ok  ', name); };
const eps = (files) => run('endpoints', files).items.filter((i) => i.kind === 'endpoint').map((i) => i.method + ' ' + i.url).sort();
// partial flag: true for every unhandled class, false for a clean file
for (const [n, code] of Object.entries({ eval: 'eval(x)', newFunction: 'new Function("return 1")', dynamicImport: 'import(name)', computedCall: 'api[k](1)', runtimeUrl: 'function f(u){ return fetch(u); }' })) eq('partial true: ' + n, run('endpoints', { 'a.js': code }).head.partial, true);
eq('partial false: clean', run('endpoints', { 'a.js': 'fetch("/api/x")' }).head.partial, false);
eq('partial false: literal import of a present chunk', run('endpoints', { 'a.js': 'import("./b.js")', 'b.js': 'fetch("/api/x")' }).head.partial, false);
// endpoint forms
eq('fetch + method', eps({ 'a.js': 'fetch("/api/a",{method:"PUT"}); fetch("/api/b")' }), ['GET /api/b', 'PUT /api/a']);
eq('xhr', eps({ 'a.js': 'var x=new XMLHttpRequest(); x.open("DELETE","/api/x/"+id)' }), ['DELETE /api/x/{id}']);
eq('axios instance baseURL', eps({ 'a.js': 'const c=axios.create({baseURL:"https://h.example/v1"}); c.get("/a"); c.post("/b",{})' }), ['GET https://h.example/v1/a', 'POST https://h.example/v1/b']);
eq('wrapper path+method', eps({ 'a.js': 'const B="https://h.example";function call(m,p){return fetch(B+p,{method:m})} call("POST","/w"); call("GET","/z")' }), ['GET https://h.example/z', 'POST https://h.example/w']);
eq('jquery', eps({ 'a.js': '$.ajax({url:"/api/q",type:"POST"}); $.get("/api/g"); $.post("/api/p")' }), ['GET /api/g', 'POST /api/p', 'POST /api/q']);
eq('angular HttpClient', eps({ 'a.js': 'class S{constructor(h){this.http=h} f(){return this.http.get("/api/v/x")}}' }), ['GET /api/v/x']);
eq('config chain + env default', eps({ 'a.js': 'const C={api:{host:"https://h.example"}}; const B=process.env.API||C.api.host; fetch(B+"/e")' }), ['GET https://h.example/e']);
eq('env constant without default is flagged', run('endpoints', { 'a.js': 'fetch(process.env.API+"/e")' }).items.find((i) => i.kind === 'endpoint').base_resolution, 'unresolved');
eq('websocket + eventsource', eps({ 'a.js': 'new WebSocket("wss://h.example/ws"); new EventSource("/api/sse")' }), ['SSE /api/sse', 'WS wss://h.example/ws']);
eq('graphql ops', run('endpoints', { 'a.js': 'const q=`query Foo($a:Int){ x }`; const m="mutation Bar { y }"' }).items.filter((i) => i.kind === 'graphql_operation').map((i) => i.type + ':' + i.name).sort(), ['mutation:Bar', 'query:Foo']);
eq('html form + inline script', eps({ 'a.html': '<form action="/save" method="post"></form><script>fetch("/api/i")</script>' }), ['GET /api/i', 'POST /save']);
// secrets by value, not by name
const sec = (t) => run('secrets', { 'a.js': t }).items.map((i) => i.kind);
eq('whsec by value', sec('var q="whsec_9d41e07b3c58aa216f0d77be";').includes('signing_or_webhook_secret_whsec'), true);
eq('no secret in ordinary code', run('secrets', { 'a.js': 'var a="hello world"; var b=1;' }).items.filter((i) => /high|medium/.test(i.confidence)).length, 0);
// rules and tables
const rl = run('rules', { 'a.js': 'const MAX=500; function v(a,e){ if(a<1||a>MAX) e.push("Amount must be between 1 and 500"); if(!/^\\d{9}$/.test(a.r)) e.push("Invalid routing number"); if(["A","B"].indexOf(a.t)===-1) e.push("Unknown type"); }' }).items;
eq('rules: range via constant, regex, enum', rl.map((i) => i.kind).sort(), ['enum', 'numeric', 'regex']);
eq('tables: object + array', run('constants', { 'a.js': 'const FEES={ach:1,wire:20,rtp:3}; const TIERS=[[0,10,0.1],[10,20,0.2],[20,30,0.3]]' }).items.map((i) => i.kind).sort(), ['table', 'table_map']);
process.exit(bad ? 1 : 0);
