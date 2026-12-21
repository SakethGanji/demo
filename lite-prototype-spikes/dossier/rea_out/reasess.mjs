// Drives one REA MCP session: [{name, tool, args}] with "$ev:<name>" in args replaced by that call's evidence_id. Output: out/<name>.json + log line.
import { Client } from "/home/user/morluto/rea-eval-native/node_modules/@modelcontextprotocol/client/dist/index.mjs";
import { StdioClientTransport } from "/home/user/morluto/rea-eval-native/node_modules/@modelcontextprotocol/client/dist/stdio.mjs";
import fs from "node:fs";
const calls = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const outdir = process.argv[3]; fs.mkdirSync(outdir, { recursive: true });
const t = new StdioClientTransport({ command: "node", args: ["/home/user/morluto/rea-eval-native/scripts/rea.mjs", "--mcp"], env: process.env });
const c = new Client({ name: "spike", version: "0" });
await c.connect(t);
const ev = {};
const sub = (v) => typeof v === "string" && v.startsWith("$ev:") ? ev[v.slice(4)] : (v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, sub(x)])) : v);
for (const k of calls) {
  const s = Date.now(); let res;
  try { res = await c.callTool({ name: k.tool, arguments: sub(k.args) }, undefined, { timeout: 600000 }); } catch (e) { res = { error: String(e) }; }
  const txt = JSON.stringify(res); fs.writeFileSync(`${outdir}/${k.name}.json`, JSON.stringify(res, null, 1));
  const m = /"evidence_id\\?":\\?"(ev_[0-9a-f]+)/.exec(txt); if (m) ev[k.name] = m[1];
  console.log(`${k.name} tool=${k.tool} ms=${Date.now() - s} bytes=${txt.length} isError=${res.isError || false} ev=${ev[k.name] || "-"}`);
}
await c.close();
