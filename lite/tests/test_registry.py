"""Merge-level test: the ONE registry feeds the CLI and the MCP server and contains every tool of every spike.
Run: python tests/test_registry.py   (prints PASS/FAIL lines; exit 1 on any FAIL)"""
import asyncio, json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from lite.tools import spec, NATIVE_NAMES, LOCAL

EXPECT = {
    "baseline(19)": "identify page native_info native_functions native_decompile native_xrefs native_strings native_find_constant native_callgraph native_read_bytes "
                    "net_members net_decompile net_strings net_diff java_classes java_members java_decompile java_strings java_diff",
    "descriptors(3)": "java_descriptors net_assembly net_config",
    "native(1)": "pe_info",
    "packers(1)": "unpack",
    "dossier(4)": "native_dossier native_match native_diff native_trace",
    "wrappers(14)": "diec capa floss yara ghidriff olevba oledir mdb_tables mdb_schema mdb_export jdeps msi_tables msi_table safe_extract",
    "session2_bulk_write(7)": "native_decompile_all native_decompile_batch native_rename native_set_comment native_define_type native_set_signature native_changes cache_purge",
    "session4_trackb(7)": "sql_outline sql_deps sql_rules script_outline sched_jobs config_read bundle_map",
    "fix3(3)": "sql_seed archive_resources msi_dump",
    "fix4(3)": "net_metadata elf_info strings_scan",
    "fix5(1)": "archive_list",
    "fix11(1)": "script_secrets",
    "deploy(5)": "dockerfile_read helm_read hcl_read ci_read deploy_graph",
    "py_disasm(1)": "py_disasm",
    "gorust(3)": "go_pack rust_pack native_disasm",
    "p1(2)": "difftest ledger",
    "p2(1)": "unit_planner",
    "conv(10)": "conv_init conv_advance conv_claim conv_release conv_next conv_rebuild conv_gate conv_pr conv_brief conv_driver",
    "web(14)": "web_identify web_templates web_unpack web_sourcemap web_endpoints web_secrets web_rules web_constants web_libs web_routes web_electron web_har web_harlist web_page",
}
bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")

S = {n: (d, ps, req) for n, d, ps, req in spec()}
check("registry has no duplicate names", len(S) == len(spec()), f"({len(S)} tools)")
for grp, names in EXPECT.items():
    missing = [n for n in names.split() if n not in S]
    check(f"registry: {grp}", not missing, f"missing={missing}")
check("registry: total", len(S) == sum(len(v.split()) for v in EXPECT.values()), f"{len(S)} == {sum(len(v.split()) for v in EXPECT.values())}")
check("every tool has a description", all(d for d, _, _ in S.values()))
check("required params are real params", all(set(req) <= {p for p, _ in ps} for _, ps, req in S.values()))
cli = subprocess.run([sys.executable, "-m", "lite", "--list"], cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": ROOT}).stdout
cli_names = {l.split()[0] for l in cli.splitlines() if l and not l.startswith(" ")}
check("CLI --list shows exactly the registry", cli_names == set(S), f"diff={sorted(cli_names ^ set(S))}")
check("native tools never import Ghidra in the client process", "pyghidra" not in sys.modules and "jpype" not in sys.modules)


async def mcp_list():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    p = StdioServerParameters(command=sys.executable, args=["-m", "lite.mcp_server"], cwd=ROOT, env={**os.environ, "PYTHONPATH": ROOT})
    async with stdio_client(p) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return {t.name: t.input_schema if hasattr(t, "input_schema") else t.inputSchema for t in (await s.list_tools()).tools}
try:
    tools = asyncio.run(mcp_list())
    check("MCP server lists exactly the registry", set(tools) == set(S), f"({len(tools)} tools; diff={sorted(set(tools) ^ set(S))})")
    check("MCP schemas carry required lists", all(set(tools[n].get("required", [])) == set(S[n][2]) for n in S if n in tools))
except Exception as e:  # noqa
    check("MCP server stdio session", False, f"{type(e).__name__}: {e}")
r = subprocess.run([sys.executable, "-m", "lite", "page", "nonexistent"], cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": ROOT})
check("CLI dispatch returns structured error for bad cursor", '"error"' in r.stdout, r.stdout[:80].replace("\n", " "))
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
