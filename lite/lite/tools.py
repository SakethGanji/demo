"""Tool registry + dispatch. Native tools run in the persistent daemon; managed tools run in-process (they cache on disk)."""
from __future__ import annotations
import ast, inspect, os, pathlib
from . import managed
from .common import ToolError, make_evidence, page as _page
from .identify import identify_file
from .descriptors import java_descriptors
from .dotnet_meta import net_assembly, net_config
from .pe import pe_info
from .packers import unpack
from .wrapper_tools import WRAPPERS
from .web_tools import WEB
from .archive_resources import archive_resources
from .msi_raw import msi_dump
from .netmeta import net_metadata
from .elfinfo import elf_info, strings_scan
from .archive import archive_list


def identify(path):
    """Format, runtime, compiler/packer/obfuscator hints for any file (ELF/PE/.NET/JAR/WAR/class). Parses bytes only."""
    info, hints, lim = identify_file(path)
    return make_evidence("identify", engine={"name": "lite-identify", "version": "1"}, input_path=path, command=["parse headers"],
                         params={}, summary=f"{info['format']} / {info.get('runtime', '?')} {info.get('machine', '')} "
                         f"{'stripped' if info.get('stripped') else ''}".strip(), data={**info, "hints": hints},
                         limitations=lim + ["hints are heuristics from headers/strings, not proof of compiler or packer"],
                         unknown=[] if info["format"] != "unknown" else ["format"])


def page(cursor, budget=8192):
    """Fetch the next page of a previous result using its next_cursor (the full output is on disk at raw_output)."""
    return _page(cursor, int(budget))


NATIVE_NAMES = ["native_info", "native_functions", "native_decompile", "native_xrefs", "native_strings", "native_find_constant",
                "native_callgraph", "native_read_bytes", "native_dossier", "native_match", "native_diff", "native_trace",
                "native_decompile_all", "native_decompile_batch", "native_rename", "native_set_comment", "native_define_type", "native_set_signature"]
SPIKE_MODULES = {"native_dossier": "dossier", "native_match": "matching", "native_diff": "nativediff", "native_trace": "trace",
                 **{n: "bulk" for n in ("native_decompile_all", "native_decompile_batch")},
                 **{n: "nativewrite" for n in ("native_rename", "native_set_comment", "native_define_type", "native_set_signature")}}


def _lazy_native(n):
    def f(**kw):
        import importlib   # imports pyghidra: only inside the daemon
        return getattr(importlib.import_module("." + SPIKE_MODULES.get(n, "native"), __package__), n)(**kw)
    return f


NATIVE_TOOLS = {n: _lazy_native(n) for n in NATIVE_NAMES}   # used by the daemon
LOCAL = {"identify": identify, "page": page, "pe_info": pe_info, "unpack": unpack, **{n: getattr(managed, n) for n in
         ("net_members", "net_decompile", "net_strings", "net_diff", "java_classes", "java_members", "java_decompile",
          "java_strings", "java_diff")}, "java_descriptors": java_descriptors, "archive_resources": archive_resources, "msi_dump": msi_dump, "net_assembly": net_assembly, "net_config": net_config, "net_metadata": net_metadata, "elf_info": elf_info, "strings_scan": strings_scan, "archive_list": archive_list, **WRAPPERS, **WEB}
from .nativewrite import native_changes   # Session 2: ledger reader (no Ghidra)
LOCAL["native_changes"] = native_changes
from .cachepurge import cache_purge   # fix round 10: delete LITE_HOME caches + evidence
LOCAL["cache_purge"] = cache_purge
from .trackb_tools import TRACKB   # Session 4 / Track B: text-artifact comprehension (SQL, scripts, schedulers, configs, bundle map)
LOCAL.update(TRACKB)
from .deploy_tools import DEPLOY; LOCAL.update(DEPLOY)   # deploy pack: dockerfile_read, helm_read, hcl_read, ci_read, deploy_graph
from .pydisasm import py_disasm; LOCAL["py_disasm"] = py_disasm   # py_disasm: static Python bytecode analysis
from .gopack import go_pack; from .rustpack import rust_pack; from .disasm import native_disasm; LOCAL.update(go_pack=go_pack, rust_pack=rust_pack, native_disasm=native_disasm)   # static Go/Rust/objdump packs
from .difftest.tool import difftest; from .ledger import ledger; LOCAL.update(difftest=difftest, ledger=ledger)   # P1: differential verification (sandbox) + conversion ledger
from .planner import unit_planner; LOCAL["unit_planner"] = unit_planner   # P2: conversion-unit planner
from .convrepo import conv_init, conv_advance, conv_claim, conv_release, conv_next, conv_rebuild; LOCAL.update(conv_init=conv_init, conv_advance=conv_advance, conv_claim=conv_claim, conv_release=conv_release, conv_next=conv_next, conv_rebuild=conv_rebuild)   # git-primary conversion workflow
from .convgate import conv_gate, conv_pr, conv_brief; from .convdriver import conv_driver; LOCAL.update(conv_gate=conv_gate, conv_pr=conv_pr, conv_brief=conv_brief, conv_driver=conv_driver)
DOC = {
    "native_decompile_all": "Export pseudo-C for many functions to a resumable directory (src/<addr>_<name>.c + index.jsonl with status/sha256/callers/callees); filters names=regex, ranges, user_only (drops CRT/PLT/startup). Re-run after a kill: finished functions are not redone. Returns counts + paths + first entries only.",
    "native_decompile_batch": "Pseudo-C text of specific comma-separated functions (names/0xADDR), from the bulk export when fresh; paged.",
    "native_rename": "Rename a function/label/global at a name or 0xADDRESS (in the Lite-managed Ghidra project copy only; shows in later decompile/dossier). Recorded in the change ledger.",
    "native_set_comment": "Set (or clear with empty text) a pre/eol/post/plate/repeatable comment at an address in the Lite project copy; the decompiler shows pre/eol comments. Ledgered.",
    "native_define_type": "Define a struct/enum from a C declaration ('struct pt { int x; int y; };') in the Lite project copy; apply_to=0xADDR of a global creates data of that type. Ledgered. For function signatures use native_set_signature.",
    "native_set_signature": "Set a function's prototype from C text ('int check(struct pt *p, int n)') at a name/0xADDRESS in the Lite project copy. Ledgered.",
    "native_changes": "List the append-only ledger of writes (time, tool, address, old, new, input hash) made to this file's Lite project copy.",
    "java_descriptors": "Java: deployment descriptors from EAR/WAR/JAR incl. nested modules: web.xml (servlets+URL maps, filters, security constraints, resource refs), ejb-jar.xml (bean types, tx), application.xml (modules, context roots), vendor bindings, persistence.xml, Spring/Hibernate/log4j/Struts. kind= and member= filter.",
    "unpack": "Unpack UPX (upx -d when installed, else header-only: original size/method/sections, clearly marked NOT unpacked) and decode NSIS installers into readable install-script records: sections, file extractions (destination), registry writes/deletes (root/key/value/type/data), Exec/ExecShell/plugin (nsExec) commands, directories, shortcuts, INI writes, uninstaller registration, compression method, and every header string (paged). The original .nsi is not recoverable; file contents are extracted with safe_extract. Returns the unpacked UPX file path+sha256 to feed to native_* tools.",
    "net_assembly": ".NET: assembly name/version/public key token/target framework, referenced assemblies with versions, P/Invoke modules, resources, obfuscation indicators (metadata tables only).",
    "net_config": ".NET: app.config/web.config (or the .config next to a .dll/.exe): appSettings, connectionStrings (masked), WCF endpoints/bindings/behaviors/contracts, system.web, binding redirects.",
    "pe_info": "PE (EXE/DLL) structure from bytes, no Ghidra needed: sections+flags+entropy, imports per DLL, exports (names/ordinals), resources (version info, string table, RCDATA), Authenticode presence, hardening, packer/.NET/Delphi/VB/MFC hints. section=all|sections|imports|exports|version_info|resources.",
    "native_info": "Language/compiler, function counts (flags stripped binaries), memory blocks, recovered/orphan code. Triggers import+analysis once per file SHA-256.",
    "native_functions": "List functions (filter by name substring, min_size; sort=address|size). Hides thunks/externals unless include_library.",
    "native_decompile": "Decompile to pseudo-C. target = name, C++ Class::method (ambiguous names return the candidate list) or 0xADDRESS ANYWHERE: if no function exists there one is created from the code flow and the result says the boundary is INFERRED.",
    "native_xrefs": "References to (direction=to) or from (direction=from) a name/address; kind=all|calls|data. Flags partial caller lists.",
    "native_strings": "Scan memory for ASCII/UTF-16 strings (optional regex pattern) with referencing functions.",
    "native_find_constant": "Find instructions (and data) containing a scalar constant, e.g. 0x6799eb4f; returns instruction text and containing function.",
    "native_callgraph": "Bounded call graph (direction=callees|callers, depth<=5, max_nodes).",
    "native_read_bytes": "Read bytes at a name/address (<=4096). Optional fmt (struct, e.g. '<qqiI') and count decode a table into typed rows.",
    "native_dossier": "One-call function dossier: control flow, callees/callers with coverage flags (partial/uncertain + reasons), constants, strings, data tables, imports, role guess with evidence, paged decompile text.",
    "native_match": "Match functions between two builds (O0 vs O2, stripped vs not, v1 vs v2) with Ghidra Version Tracking correlators + a feature matcher; reports method/score/confidence and likely-inlined functions.",
    "native_diff": "What changed between two builds: per matched function the changed constants, strings, calls, branch conditions, tables and decompiled lines; plus added/removed functions.",
    "native_trace": "P-code value-flow: seed=const:V|arg:N|global:NAME in a function; follows it through arithmetic, into callees (depth) and back to callers when returned.",
    "net_metadata": ".NET: types, methods, fields and assembly refs read from the ECMA-335 metadata tables (no decompiler): kind=types|methods|fields|assembly_refs|all, type=/name= filters, declared vs listed counts, decoded signatures, tokens, paged with next_cursor (no cap).",
    "elf_info": "ELF from bytes, no Ghidra: header, ALL sections (incl. NOBITS), program headers, dynamic NEEDED/SONAME/RPATH/RUNPATH from the dynamic section, exported and imported dynamic symbols (bind/type), hardening. section=all|sections|segments|needed|exports|imports; truncated tables give partial=true + partial_reasons.",
    "strings_scan": "ASCII + UTF-16LE strings of ANY file without Ghidra: offsets, encoding, containing ELF/PE section, regex pattern, byte range, min_len; paged with next_cursor; a result over max_items is partial with found-vs-stored counts.",
    "net_members": ".NET: list types and members (signatures, line ranges) from decompiled C#. Filters: type, name, kind=method|field|property|enum.",
    "net_decompile": ".NET: decompile a type (or one member of it) to C# via ilspycmd (cached per file SHA-256).",
    "net_strings": ".NET: user strings (#US heap). sql_only=true extracts SQL and connection strings (passwords masked) and the members containing them.",
    "net_diff": ".NET: member-level diff of two assemblies (decompile both); per changed member a unified diff plus WHAT changed (constants, strings, conditions, identifiers).",
    "java_classes": "Java: list classes in a JAR/WAR/EAR/.class with size and class-file version.",
    "java_members": "Java: list classes and members (signatures) from Vineflower/CFR output. WAR/EAR WEB-INF/classes supported.",
    "java_decompile": "Java: decompile a class (or one member) via Vineflower (engine=cfr alternative).",
    "java_strings": "Java: constant-pool string constants (numbers=true adds numerics); sql_only=true extracts SQL/JDBC strings with the members holding them. Nested archives are walked with archive_list's guards (depth/size/ratio/entry limits, each cut is a partial reason); classes in lib/ or WEB-INF/lib jars are counted and reported as partial unless include_libs=true; a base64 user:password constant (Basic credential) is masked even when split from its 'Basic ' prefix.",
    "java_diff": "Java: member-level diff of two JAR/WAR files with WHAT changed (constants, strings, conditions).",
}
REQUIRED = {"path", "cursor", "a", "b", "type", "cls", "target", "value", "function", "seed", "rules", "table", "har", "evidence_id", "new_name", "declaration", "signature", "targets"}


def _native_sig(n):
    """Signature of a native tool read from source, so listing tools never imports Ghidra."""
    src = (pathlib.Path(__file__).parent / (SPIKE_MODULES.get(n, "native") + ".py")).read_text()
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name == n:
            a = node.args
            names = [x.arg for x in a.args]
            defs = [None] * (len(names) - len(a.defaults)) + [ast.literal_eval(d) for d in a.defaults]
            return list(zip(names, defs))
    raise KeyError(n)


def spec():
    """[(name, doc, [(param, default)], required)] for the CLI and MCP server."""
    out = []
    for n in [*NATIVE_NAMES, *LOCAL]:
        ps = _native_sig(n) if n in NATIVE_NAMES else [(p.name, None if p.default is inspect._empty else p.default)
                                                       for p in inspect.signature(LOCAL[n]).parameters.values()]
        out.append((n, DOC.get(n) or inspect.getdoc(LOCAL[n]) or "", ps, [p for p, d in ps if d is None and p in REQUIRED]))
    return out


def dispatch(name, params):
    from .textdecode import take_log
    take_log()      # drop stale decode events from a failed earlier call
    from .textdecode import take_np
    take_np()
    from .masking import take_masked, clear_secrets, POLICIES
    take_masked()
    clear_secrets(params)
    try:
        return _brief(_label(_dispatch(name, params)), params)
    finally:
        clear_secrets()


_SEEN_LIM: set = set()
_BRIEF_DROP = ("bytes_returned", "untrusted_content", "untrusted_note", "command", "params", "engine", "input", "tool", "unknown")


def brief_on(params=None) -> bool:
    v = (params or {}).get("brief")
    v = os.environ.get("LITE_BRIEF", "") if v is None else v
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def _brief(res, params):
    """brief=true / LITE_BRIEF=1: data-only response. Dropped: the byte-count field, untrusted/masking boilerplate, echoed command/params/engine/input, limitations already sent in this process and the generic paging note.
    Kept: summary, items/text/data, page, next_cursor, partial, partial_reasons, unknown (when non-empty), masked_summary/values/equal, id, raw_output."""
    if not isinstance(res, dict) or "error" in res or not brief_on(params):
        return res
    out = {k: v for k, v in res.items() if k not in _BRIEF_DROP and k != "masking" and k != "limitations"}
    if res.get("unknown"):
        out["unknown"] = res["unknown"]
    out["masking"] = (res.get("masking") or {}).get("policy")
    lim = [l for l in res.get("limitations") or [] if isinstance(l, str) and not l.startswith("output truncated to budget") and hash(l) not in _SEEN_LIM]
    _SEEN_LIM.update(hash(l) for l in lim)
    if lim:
        out["limitations"] = lim
    return out


def _label(res):
    """standing fields on every response (also errors and paged views): honest masking label + untrusted-content marking"""
    if isinstance(res, dict):
        from .common import labels
        for k, v in labels().items():
            res.setdefault(k, v)
    return res


def _dispatch(name, params):
    from .masking import POLICIES, CROSS_PARAMS
    try:
        mp = str(params.get("mask_policy") or "").strip().lower()
        if mp and mp not in POLICIES:
            raise ToolError("bad_params", f"mask_policy must be one of {', '.join(POLICIES)}")
        from .common import check_params
        check_params(params)
        if name in NATIVE_NAMES:
            from .daemon import call
            return call(name, params)         # the worker reads mask_policy / reveal_leaf itself
        if name not in LOCAL:
            raise ToolError("unknown_tool", f"unknown tool {name!r}")
        if name in ("java_decompile", "net_decompile"):
            params = {("cls" if name == "java_decompile" else "type") if k == "class" else k: v for k, v in params.items()}      # class=... is the documented spelling
        return LOCAL[name](**{k: v for k, v in params.items() if k not in CROSS_PARAMS})
    except TypeError as e:
        return ToolError("bad_params", str(e)).to_dict()
    except ToolError as e:
        return e.to_dict()
    except Exception as e:  # noqa - malformed input must produce a clear error, never a traceback or hang
        return {"error": {"code": "internal_error", "message": f"{type(e).__name__}: {e}", "hint": "input may be malformed or the file damaged; the tool failed soft (no traceback)"},
                "tool": name, "partial": True, "partial_reasons": [f"{name}.internal_error: {type(e).__name__}: {str(e)[:120]}"]}
