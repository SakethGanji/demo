"""Session 2: write path for native analysis. All edits go to the Lite-managed Ghidra project copy (HOME/ghidra/<sha>/), never to the
input file. Every successful mutation is saved and appended to an append-only ledger HOME/ledger/<sha>.jsonl.
Runs inside the worker (tools listed in tools.NATIVE_NAMES); native_changes only reads the ledger (no Ghidra)."""
from __future__ import annotations
import json, re, time
from .common import HOME, ToolError, canon, make_evidence, sha256_bytes, sha256_file

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_$.@:~<>]*\Z")
_CMT = {"pre": "PRE_COMMENT", "eol": "EOL_COMMENT", "post": "POST_COMMENT", "plate": "PLATE_COMMENT", "repeatable": "REPEATABLE_COMMENT"}


def ledger_path(sha):
    d = HOME / "ledger"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{sha}.jsonl"


def ledger_read(sha):
    p, out = ledger_path(sha), []
    if p.exists():
        for l in p.read_text().splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass      # torn last line of a killed writer
    return out


def ledger_count(sha):
    return len(ledger_read(sha))


def _addr(s, target):
    a, _ = s.resolve(target)
    if not s.prog.getMemory().contains(a):
        raise ToolError("address_outside_program", f"{a} is not mapped in this program", "use native_info for the memory blocks; no change was made")
    return a


def _mutate(path, tool, params, fn):
    from .native import get_session, _ev, _J
    from .dossier import ready
    s = ready(get_session(path))      # pyghidra leaves a "Batch Processing" transaction open; it would block save()
    tx = s.prog.startTransaction("lite-" + tool)
    ok = False
    try:
        a, old, new, extra = fn(s)
        ok = True
    except ToolError:
        raise
    except Exception as e:  # noqa - Java exceptions (duplicate name, bad syntax) become clear tool errors; the transaction is rolled back
        raise ToolError("write_failed", f"{tool}: {str(e)[:300]}", "no change was made")
    finally:
        s.prog.endTransaction(tx, ok)
    s.prog.getDomainFile().save(_J["Monitor"]())
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "tool": tool, "address": str(a) if a is not None else None, "old": old, "new": new,
           "input_hash": sha256_bytes(canon({k: v for k, v in params.items() if k != "path"}).encode())}
    with open(ledger_path(s.sha), "a") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
    return _ev(s, tool, f"{tool} {a}", params, summary=f"{tool}{' at ' + str(a) if a is not None else ''}: {old!r} -> {new!r}", data={**rec, **extra},
               limitations=["change lives in the Lite-managed Ghidra project copy only; the input file is untouched",
                            "earlier bulk exports (native_decompile_all) are re-exported on the next run"])


def native_rename(path, target, new_name):
    if not _NAME.match(new_name or ""):
        raise ToolError("bad_name", f"{new_name!r} is not a valid symbol name", "letters, digits, _ $ . @ : ~ < >; must not start with a digit")

    def fn(s):
        from ghidra.program.model.symbol import SourceType
        a = _addr(s, target)
        f = s.fm.getFunctionAt(a)
        if f is not None:
            old = f.getName(); f.setName(new_name, SourceType.USER_DEFINED); return a, old, new_name, {"kind": "function"}
        sym = s.prog.getSymbolTable().getPrimarySymbol(a)
        if sym is not None and not sym.isExternal():
            old = sym.getName(); sym.setName(new_name, SourceType.USER_DEFINED)
            return a, old, new_name, {"kind": "global" if s.listing.getDataAt(a) is not None else "label"}
        s.prog.getSymbolTable().createLabel(a, new_name, SourceType.USER_DEFINED)
        return a, None, new_name, {"kind": "label (new)"}
    return _mutate(path, "native_rename", {"path": path, "target": target, "new_name": new_name}, fn)


def native_set_comment(path, target, text, kind="auto"):
    if kind not in (*_CMT, "auto"):
        raise ToolError("bad_params", f"kind must be one of {sorted(_CMT)}")

    def fn(s):
        from ghidra.program.model.listing import CodeUnit
        a = _addr(s, target)
        ck = kind    # the decompiler shows a function's header comment from the plate comment; pre/eol need an instruction inside the body
        if ck == "auto":
            ck = "plate" if s.fm.getFunctionAt(a) is not None else "pre"
        t = getattr(CodeUnit, _CMT[ck])
        old = s.listing.getComment(t, a)
        if s.listing.getCodeUnitContaining(a) is None:
            raise ToolError("no_code_unit", f"nothing is defined at {a} to attach a comment to")
        s.listing.setComment(a, t, text or None)
        return a, old, text, {"kind": ck}
    return _mutate(path, "native_set_comment", {"path": path, "target": target, "text": text, "kind": kind}, fn)


def native_define_type(path, declaration, apply_to=None):
    def fn(s):
        from ghidra.app.util.cparser.C import CParser
        from ghidra.program.model.data import DataTypeConflictHandler, DataUtilities
        dtm = s.prog.getDataTypeManager()
        try:
            dt = CParser(dtm).parse(declaration)
        except Exception as e:
            raise ToolError("bad_declaration", f"cannot parse C declaration: {str(e)[:250]}", "give a complete declaration, e.g. 'struct pt { int x; int y; };' or 'enum col { RED=1, GREEN };'")
        if dt is None:
            raise ToolError("bad_declaration", "declaration defines no type")
        old = dtm.getDataType(dt.getCategoryPath(), dt.getName())
        old = None if old is None else str(old.getDisplayName()) + f" ({old.getLength()} bytes)"
        dt = dtm.resolve(dt, DataTypeConflictHandler.REPLACE_HANDLER)
        a = None
        if apply_to is not None:
            a = _addr(s, apply_to)
            DataUtilities.createData(s.prog, a, dt, -1, False, DataUtilities.ClearDataMode.CLEAR_ALL_CONFLICT_DATA)
        new = f"{dt.getName()} ({dt.getLength()} bytes)"
        extra = {"type": dt.getName(), "size": int(dt.getLength()), "applied_to": str(a) if a else None}
        if hasattr(dt, "getComponents"):
            extra["fields"] = [f"{c.getDataType().getName()} {c.getFieldName()}@{c.getOffset()}" for c in dt.getComponents()][:30]
        return a, old, new, extra
    return _mutate(path, "native_define_type", {"path": path, "declaration": declaration, "apply_to": apply_to}, fn)


def native_set_signature(path, target, signature):
    def fn(s):
        from ghidra.app.util.parser import FunctionSignatureParser
        from ghidra.app.cmd.function import ApplyFunctionSignatureCmd
        from ghidra.program.model.symbol import SourceType
        a = _addr(s, target)
        f = s.fm.getFunctionAt(a)
        if f is None:
            raise ToolError("not_a_function", f"no function starts at {a}", "use the entry address from native_functions")
        old = f.getPrototypeString(False, False)
        sg = re.sub(r"\b(struct|union|enum)\s+", "", signature)   # Ghidra resolves types by plain name
        try:
            sig = FunctionSignatureParser(s.prog.getDataTypeManager(), None).parse(f.getSignature(), sg)
        except Exception as e:
            raise ToolError("bad_signature", f"cannot parse signature: {str(e)[:250]}", "e.g. 'int check(struct pt *p, int n)'; define structs first with native_define_type")
        cmd = ApplyFunctionSignatureCmd(a, sig, SourceType.USER_DEFINED)
        if not cmd.applyTo(s.prog):
            raise ToolError("write_failed", "Ghidra rejected the signature: " + str(cmd.getStatusMsg()))
        f = s.fm.getFunctionAt(a)
        return a, old, f.getPrototypeString(False, False), {"kind": "signature"}
    return _mutate(path, "native_set_signature", {"path": path, "target": target, "signature": signature}, fn)


def native_changes(path, limit=50, offset=0):
    """List the append-only change ledger of the Lite-managed project copy for this file (time, tool, address, old, new, input hash)."""
    sha = sha256_file(path)
    items = ledger_read(sha)
    return make_evidence("native_changes", engine={"name": "lite-ledger", "version": "1"}, input_path=path, command=[str(ledger_path(sha))],
                         params={"limit": limit, "offset": offset}, summary=f"{len(items)} recorded change(s) (showing {offset}..{min(len(items), offset + limit)})",
                         items=items[offset:offset + limit],
                         limitations=["ledger covers writes made through Lite tools only", "the input file itself is never modified"])
