"""Thin MCP stdio server over the same registry. Run: python -m lite.mcp_server  (official `mcp` SDK, tested with 2.4.0)."""
import asyncio, json
import mcp_types as T
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from .tools import dispatch, spec

SPEC = {n: (d, ps, req) for n, d, ps, req in spec()}


def _schema(ps, req):
    typ = lambda d: ({"type": "integer"} if isinstance(d, int) and not isinstance(d, bool)
                     else {"type": "boolean"} if isinstance(d, bool) else {"type": "string"})
    props = {p: {**typ(d), **({} if d is None else {"default": d})} for p, d in ps}
    props.update({"mask_policy": {"type": "string", "enum": ["standard", "strict"], "description": "standard (default, or LITE_MASK_POLICY) | strict: hide every value unless it is clearly benign. Best effort, never a guarantee."},
                  "reveal_leaf": {"type": "boolean", "description": "reveal_keys also match the last path segment (default: full path only)"},
                  "mask_allow": {"type": "string", "description": "comma list of key-name patterns (fnmatch, full path or last segment) whose VALUES are shown: thresholds, limits, rates (or LITE_MASK_ALLOW)"},
                  "brief": {"type": "boolean", "description": "data-only response: no byte-count/boilerplate/echoed params, repeated limitations dropped (or LITE_BRIEF=1)"}})
    return {"type": "object", "properties": props,
            "required": req, "additionalProperties": False}


async def on_list_tools(ctx, params):
    return T.ListToolsResult(tools=[T.Tool(name=n, description=d, input_schema=_schema(ps, req)) for n, (d, ps, req) in SPEC.items()])


async def on_call_tool(ctx, params):
    res = await asyncio.get_running_loop().run_in_executor(None, dispatch, params.name, params.arguments or {})
    # one compact JSON copy only (REA duplicates the payload in content and structuredContent)
    return T.CallToolResult(content=[T.TextContent(type="text", text=json.dumps(res, ensure_ascii=False, separators=(",", ":")))],
                            is_error="error" in res)


app = Server("rea-lite-native-managed", on_list_tools=on_list_tools, on_call_tool=on_call_tool)


async def main():
    async with stdio_server() as (r, w):
        await app.run(r, w, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
