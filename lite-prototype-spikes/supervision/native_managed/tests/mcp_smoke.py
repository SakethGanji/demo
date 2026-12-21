"""MCP smoke test: list tools, call identify + native_decompile + net_diff through the stdio server, report ms and bytes."""
import asyncio, json, os, sys, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


async def main():
    p = StdioServerParameters(command=sys.executable, args=["-m", "lite.mcp_server"], cwd=ROOT, env={**os.environ, "PYTHONPATH": ROOT})
    async with stdio_client(p) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            print(len(tools), "tools;", "schema bytes:", len(json.dumps([t.model_dump() for t in tools])))
            for name, args in [("identify", {"path": "/home/user/eval/native/loan_O0"}),
                               ("native_decompile", {"path": "/home/user/eval/native/loan_O0", "target": "monthly_interest"}),
                               ("native_decompile", {"path": "/home/user/eval/native/loan_O0", "target": "monthly_interest"}),
                               ("net_diff", {"a": "/home/user/eval/managed/cs/out-v1/Acme.Bank.dll", "b": "/home/user/eval/managed/cs/out-v2/Acme.Bank.dll"}),
                               ("native_decompile", {"path": "/nonexistent", "target": "x"})]:
                t = time.time()
                res = await s.call_tool(name, args)
                txt = res.content[0].text
                d = json.loads(txt)
                print(f"{name}: {(time.time() - t) * 1000:.0f} ms, {len(txt)} bytes, " + (d.get("summary") or str(d.get("error")))[:90])

asyncio.run(main())
