"""Native analysis on PyGhidra. Runs inside the daemon (persistent JVM) or the supervised import child.
Analysis is done once per input SHA-256 and cached as a Ghidra project; later calls are in-memory (ms)."""
from __future__ import annotations
import json, os, re, struct, sys, time
from pathlib import Path
from .common import CFG, HOME, ToolError, cache_dir, make_evidence, require_ok, run_supervised, sha256_file
from .identify import identify_file
from .masking import mask_literal, mask_source, set_reveal_keys, with_masked

def _ghidra_version():
    try:
        p = dict(l.split("=", 1) for l in (Path(CFG["ghidra_dir"]) / "Ghidra/application.properties").read_text().splitlines() if "=" in l)
        return f"{p['application.version']} built {p.get('application.build.date.short', '?')} rev {p.get('application.revision.ghidra-src', '?')[:8]}"
    except OSError:
        return "unknown"


GHIDRA_ENGINE = {"name": "ghidra+pyghidra", "version": _ghidra_version(), "pyghidra": "3.2.0"}
NOISE_BLOCKS = re.compile(r"eh_frame|gcc_except|\.dynamic|\.rela|\.dynsym|\.init_array|\.fini_array|\.got", re.I)
_J: dict = {}   # lazily imported Java classes


def start_jvm(xmx="3g"):
    from pyghidra.launcher import HeadlessPyGhidraLauncher
    import jpype
    if not jpype.isJVMStarted():
        l = HeadlessPyGhidraLauncher(install_dir=CFG["ghidra_dir"])
        l.add_vmargs(f"-Xmx{xmx}")
        l.start()
    from ghidra.app.decompiler import DecompInterface
    from ghidra.util.task import ConsoleTaskMonitor
    from ghidra.program.model.address import AddressSet
    _J.update(DecompInterface=DecompInterface, Monitor=ConsoleTaskMonitor, AddressSet=AddressSet, jpype=jpype)


# ------------------------------------------------------------------ import (child process) + recovery
def import_main(binary: str, projdir: str):
    """Entry for the supervised child: import + auto-analyze + recover obviously missing functions."""
    import pyghidra
    start_jvm()
    t0 = time.time()
    with pyghidra.open_program(binary, project_location=projdir, project_name="p", program_name="bin", analyze=True) as api:
        prog = api.getCurrentProgram()
        recovered = recover_functions(api, prog, symtab_functions(binary))
        tx = prog.startTransaction("lite-varargs")
        try:
            varargs = mark_varargs(prog)
        except Exception as e:  # noqa - heuristic only; never fail the import
            varargs = [{"error": f"{type(e).__name__}: {e}"}]
        finally:
            prog.endTransaction(tx, True)
        meta = {"varargs": varargs, "language": str(prog.getLanguageID()), "compiler": str(prog.getCompilerSpec().getCompilerSpecID()),
                "analysis_seconds": round(time.time() - t0, 1), "recovered": recovered}
    Path(projdir, "meta.json").write_text(json.dumps(meta))


_FMT = re.compile(r"%[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|h|ll|l|z|j|t|I64|I32)?[diouxXeEfgGcsp]")


def mark_varargs(prog):
    """x86-64 only. Ghidra cannot know that an internal wrapper (statically linked MinGW/MSVC printf, a logger) is variadic, so a call like printf(fmt, a, b, c, d, e) is shown
    with the register arguments only (Win64: the 5th+ argument lives on the stack and is dropped). A function that receives a constant printf-style format string in its FIRST
    argument register (RCX Win64 / RDI SysV) at a call site is marked variadic; the decompiler then recovers the stack arguments. Recorded in meta['varargs'], never silent."""
    if not str(prog.getLanguageID()).startswith("x86:LE:64"):
        return []
    reg = "RCX" if "windows" in str(prog.getCompilerSpec().getCompilerSpecID()).lower() else "RDI"
    fm, listing, rm, hits = prog.getFunctionManager(), prog.getListing(), prog.getReferenceManager(), {}
    for d in listing.getDefinedData(True):
        v = d.getValue() if d.hasStringValue() else None
        if not isinstance(v, str) and v is not None:
            v = str(v)
        if not v or not _FMT.search(v):
            continue
        for ref in rm.getReferencesTo(d.getAddress()):
            ins = listing.getInstructionAt(ref.getFromAddress())
            r0 = ins.getRegister(0) if ins is not None and ins.getNumOperands() else None
            if r0 is None or r0.getBaseRegister().getName() != reg:
                continue
            for _ in range(12):      # the next call: the format string is its first argument
                ins = ins.getNext()
                if ins is None or ins.getFlowType().isJump() or ins.getFlowType().isTerminal():
                    break
                if ins.getFlowType().isCall():
                    t = fm.getFunctionAt(ins.getFlows()[0]) if ins.getFlows() else None
                    t = t.getThunkedFunction(True) if t is not None and t.isThunk() else t
                    if t is not None and not t.isExternal() and not t.hasVarArgs():
                        hits.setdefault(t, []).append(str(ref.getFromAddress()))
                    break
    out = []
    for f, sites in hits.items():
        f.setVarArgs(True)
        out.append({"address": str(f.getEntryPoint()), "name": f.getName(), "call_sites_with_format_string": sites[:3], "count": len(sites)})
    return out


def symtab_functions(binary):
    """ELF .symtab FUNC symbols -> (sorted [(start, end)], is_pie). Authoritative function extents of an unstripped binary (Go, C): used to REJECT heuristic function starts that fall
    strictly inside a known function body. [] for stripped files and non-ELF input."""
    try:
        from .elfinfo import Elf
        d = Path(binary).read_bytes()
        el = Elf(d)
        st = next((x for x in el.sections if x["type"] == "SYMTAB"), None)
        if st is None or st["link"] >= len(el.sections):
            return [], False
        ent = 24 if el.b64 else 16
        out = []
        for o in range(st["offset"], min(st["offset"] + st["size"], len(d) - ent + 1), ent):
            nm, info, oth, shn, val, sz = (struct.unpack_from(el.e + "IBBHQQ", d, o) if el.b64 else
                                           (lambda r: (r[0], r[3], r[4], r[5], r[1], r[2]))(struct.unpack_from(el.e + "IIIBBH", d, o)))
            if info & 15 == 2 and shn and sz:
                out.append((val, val + sz))
        return sorted(out), el.type == 3
    except Exception:  # noqa - a helper for a heuristic filter: never fail the import
        return [], False


_EPILOGUE = re.compile(r"^(ADD|SUB|LEA|MOV|POP|LEAVE|RET|RETN|RETF|NOP|XOR|MOVZX|MOVSX|ADDS|SUBS)$", re.I)


def return_stub_reason(prev_call_target, ops):
    """Pure filter for heuristic (orphan-run) function starts. ops = [(mnemonic, operand text)] of the run. Returns why the run is NOT a function start, or None.
    1) the run directly follows a CALL to deferreturn (Go `deferreturn` resume point: the epilogue after the call, interior of a function);
    2) the run is only a return stub: stack adjust / pops / leave / ret, at most 6 instructions, ending in a return, touching only the stack/frame registers."""
    if prev_call_target and "deferreturn" in prev_call_target.lower():
        return "follows a call to deferreturn (Go deferreturn resume point inside a function)"
    ms = [m for m, _ in ops if m.upper() not in ("NOP", "INT3", "ENDBR64", "ENDBR32")]
    if ms and len(ms) <= 6 and ms[-1].upper().startswith("RET") and all(_EPILOGUE.match(m) for m in ms):
        if all(m.upper() in ("POP", "LEAVE", "NOP") or m.upper().startswith("RET") or re.search(r"\b(RSP|ESP|SP|RBP|EBP|BP|X29|X30)\b", o, re.I) for m, o in ops):
            return "return stub (stack adjust/pop/ret only): the tail of a function, not an entry"
    return None


def recover_functions(api, prog, known=None):
    """Ghidra sometimes leaves reachable code without a function (e.g. `main` of stripped PIE -O2, which REA reported as a
    silent hole). 1) turn disassembled runs that lie outside every function into functions; 2) infer main (see infer_main: any ISA / libc / PE CRT). Everything recovered is recorded and reported, never silent."""
    fm, listing, rec = prog.getFunctionManager(), prog.getListing(), []
    ranges, pie = known or ([], False)
    base = prog.getImageBase().getOffset() if pie else 0

    def inside_symbol(a):
        v, i = a.getOffset() - base, 0
        import bisect
        i = bisect.bisect_right(ranges, (v, float("inf"))) - 1
        return i >= 0 and ranges[i][0] < v < ranges[i][1]
    tx = prog.startTransaction("lite-recover")
    try:
        body = _J["AddressSet"]()
        for f in fm.getFunctions(True):
            body.add(f.getBody())
        for blk in prog.getMemory().getBlocks():
            if blk.isExecute() and blk.isInitialized() and not blk.getName().startswith(".plt"):
                orphan = _J["AddressSet"](blk.getStart(), blk.getEnd()).subtract(body)
                run_start, n, prev, ops, pcall = None, 0, None, [], None

                def flush():
                    if run_start is not None and n >= 3:
                        why = return_stub_reason(pcall, ops)
                        _mk(api, fm, run_start, rec, lambda x: why or inside_symbol(x))
                for ins in listing.getInstructions(orphan, True):
                    a = ins.getAddress()
                    if prev is None or not prev.getMaxAddress().next() == a:
                        flush()
                        run_start, n, ops, pcall = a, 0, [], None
                        b = listing.getInstructionBefore(a)
                        if b is not None and b.getFlowType().isCall():
                            fl = b.getFlows()
                            f0 = fm.getFunctionAt(fl[0]) if fl else None
                            pcall = f0.getName() if f0 is not None else None
                    ops.append((ins.getMnemonicString(), str(ins)[len(ins.getMnemonicString()):]))
                    if ins.getMnemonicString() not in ("NOP", "INT3", "ENDBR64", "ENDBR32"):
                        n += 1
                    prev = ins
                flush()
        try:   # after orphan promotion: a one-jump `main` stub then already has its thunk target
            infer_main(api, prog, fm, listing, rec)
        except Exception as e:  # noqa - heuristic only; never fail the import
            rec.append({"address": None, "name": None, "how": f"main inference failed: {type(e).__name__}: {e}"})
    finally:
        prog.endTransaction(tx, True)
    return rec


_FIRST_ARG_REGS = {"RDI", "X0", "R0"}          # SysV x86-64, AArch64, ARM32: arg0 of __libc_start_main is main
_EXIT_NAMES = {"exit", "_exit", "ExitProcess", "_cexit", "doexit", "_amsg_exit"}


def infer_main(api, prog, fm, listing, rec):
    """Find the program's `main` from the startup code, not from symbols (works on stripped static binaries).
    A (ELF, any ISA): the first CALL in entry (or <=2 callees deep) preceded by a code pointer in the first-argument register
       (x86-64 RDI, AArch64 X0, ARM R0) or the last PUSHed code pointer (x86-32 cdecl) -> __libc_start_main(main, ...).
    B (PE, MinGW/MSVC CRT): in a startup function other than the entry itself, the last internal call before the call to
       exit/ExitProcess -> `exit(main(argc, argv))`. Named WinMain for GUI-subsystem images."""
    if any(f.getName() in ("main", "WinMain", "wmain", "wWinMain") for f in fm.getFunctions(True)):
        return
    mem, st = prog.getMemory(), prog.getSymbolTable()
    syms = list(st.getSymbols("entry")) or [x for x in st.getExternalEntryPointIterator()]
    ef = fm.getFunctionContaining(syms[0].getAddress() if hasattr(syms[0], "getAddress") else syms[0]) if syms else None
    if ef is None:
        return
    psz = prog.getDefaultPointerSize()

    sp = prog.getAddressFactory().getDefaultAddressSpace()

    def as_code(v):
        """integer -> exec Address (Thumb bit stripped; second value = was Thumb) or None"""
        thumb = bool(v & 1) and "ARM" in str(prog.getLanguageID())
        c = sp.getAddress(v & ~1 if thumb else v)
        b = mem.getBlock(c)
        return (c, thumb) if b is not None and b.isExecute() else None

    def code_ptrs(ins):
        """code addresses this instruction materialises: refs to exec memory, pointers stored in referenced data (literal pools, GOT slots), immediates"""
        out = []
        for r in ins.getReferencesFrom():
            t = r.getToAddress()
            b = mem.getBlock(t)
            if b is None or r.getReferenceType().isFlow():
                continue
            if b.isExecute():
                out.append((t, False))
            else:
                try:
                    c = as_code((mem.getInt(t) & 0xFFFFFFFF) if psz == 4 else mem.getLong(t) & 0xFFFFFFFFFFFFFFFF)
                except Exception:
                    c = None
                if c:
                    out.append(c)
        for k in range(ins.getNumOperands()):
            sc = ins.getScalar(k)
            if sc is not None and sc.getUnsignedValue() > 0xFFF and (c := as_code(sc.getUnsignedValue())):
                out.append(c)
        return out

    def walk(depth=3):
        seen, q = {ef.getEntryPoint()}, [(ef, 0)]
        while q:
            f, d = q.pop(0)
            yield f, d
            if d < depth:
                for g in sorted(f.getCalledFunctions(_J["Monitor"]()), key=lambda x: str(x.getEntryPoint())):
                    if g.getEntryPoint() not in seen and not g.isExternal() and not g.isThunk() and g.getBody().getNumAddresses() < 2500:
                        seen.add(g.getEntryPoint()); q.append((g, d + 1))

    cand, how, thumb = None, "", False
    for f, d in walk(2):                                   # A
        pend = None
        for ins in listing.getInstructions(f.getBody(), True):
            ft = ins.getFlowType()
            if ft.isCall() or (ft.isJump() and ft.isUnConditional() and any(not f.getBody().contains(x) for x in ins.getFlows())):   # call or tail jump
                if pend is not None:
                    (cand, thumb), how = pend, f"code pointer passed as first argument before the first call in startup function {f.getName()}@{f.getEntryPoint()} (__libc_start_main(main, ...))"
                    break
                continue
            ptrs = code_ptrs(ins)
            if ptrs and (ins.getMnemonicString().upper() == "PUSH" or (ins.getNumOperands() and str(ins.getRegister(0)).upper() in _FIRST_ARG_REGS)):
                pend = ptrs[0]
        if cand is not None:
            break
    if cand is None and "Portable Executable" in str(prog.getExecutableFormat()):   # B
        for f, d in walk(3):
            if d == 0:
                continue
            last = None
            for ins in listing.getInstructions(f.getBody(), True):
                if ins.getMnemonicString().upper().startswith("CALL"):
                    tgt = [r.getToAddress() for r in ins.getReferencesFrom() if r.getReferenceType().isCall()]
                    g = fm.getFunctionAt(tgt[0]) if tgt else None
                    if g is not None and g.getName() in _EXIT_NAMES or (g is not None and g.isThunk() and g.getThunkedFunction(True) is not None and g.getThunkedFunction(True).getName() in _EXIT_NAMES):
                        if last is not None:
                            cand, thumb, how = last, False, f"last internal call before exit/ExitProcess in CRT startup {f.getName()}@{f.getEntryPoint()}"
                        break
                    if g is not None and not g.isExternal() and not g.isThunk() and g.getName() not in ("__main", "_cexit"):
                        last = tgt[0]
            if cand is not None:
                break
    if cand is None:
        return
    gui = False
    try:
        from .pe import PE
        gui = PE(Path(prog.getExecutablePath()).read_bytes()).subsystem == 2
    except Exception:
        pass
    name = "WinMain" if gui and "Portable" in str(prog.getExecutableFormat()) else "main"
    from ghidra.program.model.symbol import SourceType
    f, kind = fm.getFunctionAt(cand), "renamed (was auto-named)"
    if f is None:
        g = fm.getFunctionContaining(cand)
        if g is not None:   # Ghidra attached main's code as a detached chunk of an unrelated function (seen on ARM Thumb): give the chunk back
            chunk = next(r for r in g.getBody().getAddressRanges() if r.contains(cand))
            if not chunk.contains(g.getEntryPoint()):
                g.setBody(g.getBody().subtract(_J["AddressSet"](chunk)))
                how += f" (code was a detached chunk {chunk.getMinAddress()}-{chunk.getMaxAddress()} of {g.getName()}; detached)"
        if listing.getInstructionAt(cand) is None:
            if thumb:
                from java.math import BigInteger
                prog.getProgramContext().setValue(prog.getRegister("TMode"), cand, cand, BigInteger.ONE)
            api.disassemble(cand)
        f = api.createFunction(cand, name) if listing.getInstructionAt(cand) is not None else None
        kind = "created" if f else "failed"
        if f is None:
            rec.append({"address": str(cand), "name": None, "how": how + " -- found but not disassemblable", "kind": kind})
            return
    f = fm.getFunctionAt(cand) or f
    if f.isThunk() and f.getThunkedFunction(True) is not None:   # `main` is a one-jump stub: name the real body (the stub stays a thunk)
        f, how = f.getThunkedFunction(True), how + f" (address {cand} is a jump stub; named its target)"
    if re.match(r"(FUN|UndefinedFunction|thunk)_", f.getName()) or kind == "created":
        f.setName(name, SourceType.ANALYSIS)
        rec.append({"address": str(f.getEntryPoint()), "name": name, "how": how, "kind": kind})


def _mk(api, fm, addr, rec, reject=None):
    why = reject(addr) if reject is not None else None
    if why:     # the symbol table says this address is the MIDDLE of a known function (or the run is a return stub / deferreturn point): not a function start
        rec.append({"address": None, "name": None, "how": "rejected", "rejected_address": str(addr), "reason": why if isinstance(why, str) else "inside a function of the symbol table"})
        return
    if fm.getFunctionAt(addr) is None:
        try:
            if api.createFunction(addr, None):
                rec.append({"address": str(addr), "name": None, "how": "disassembled code outside any function"})
        except Exception:
            pass


# ------------------------------------------------------------------ sessions (daemon)
class Session:
    def __init__(self, path):
        import pyghidra
        self.path, self.sha = str(path), sha256_file(path)
        d = cache_dir("ghidra", self.sha)
        if not (d / "meta.json").exists():
            self._import(path, d)
        self.meta = json.loads((d / "meta.json").read_text())
        for lk in d.rglob("p.lock*"):   # stale lock from a killed daemon (the daemon lock guarantees we are the only user)
            lk.unlink(missing_ok=True)
        self.ctx = pyghidra.open_program(path, project_location=str(d), project_name="p", program_name="bin", analyze=False)
        self.api = self.ctx.__enter__()
        self.prog = self.api.getCurrentProgram()
        self.fm, self.listing, self.refs = self.prog.getFunctionManager(), self.prog.getListing(), self.prog.getReferenceManager()
        self.dec = _J["DecompInterface"]()
        self.dec.openProgram(self.prog)
        _, self.hints, self.ident_lim = identify_file(path)
        self.recovered = {r["address"] for r in self.meta["recovered"] if r.get("address")}
        self.heuristic = {r["address"] for r in self.meta["recovered"] if r.get("address") and str(r.get("how", "")).startswith("disassembled code outside")}   # orphan-run promotion
        self.orphans = self._orphans()
        self.created = set()      # functions created on demand by function_at_any (not persisted)

    def _import(self, path, d):
        info, _, lim = identify_file(path)
        if info.get("runtime") != "native" or info.get("format") not in ("ELF", "PE", "Mach-O", "Mach-O universal"):
            raise ToolError("not_native", f"{path} identified as {info.get('format')}/{info.get('runtime')}; native analysis needs ELF/PE/Mach-O",
                            "use net_* / java_* tools for managed code")
        for x in d.iterdir():   # a half-finished import from a killed child
            if x.is_dir():
                import shutil; shutil.rmtree(x)
        cmd = [CFG["pyg_python"], "-m", "lite.native_import", str(path), str(d)]
        env = {"JAVA_HOME": CFG["ghidra_java"], "GHIDRA_INSTALL_DIR": CFG["ghidra_dir"], "PYTHONPATH": str(Path(__file__).parent.parent)}
        r = run_supervised(cmd, timeout=900, mem_mb=6000, env=env)
        require_ok(r, "ghidra_import", 900)
        if not (d / "meta.json").exists():
            raise ToolError("import_failed", "Ghidra could not import the file (corrupt, truncated or unsupported)", (r.stderr or r.stdout)[-400:])
        m = json.loads((d / "meta.json").read_text())
        m["import_cmd"] = " ".join(r.command)
        (d / "meta.json").write_text(json.dumps(m))

    def _orphans(self):
        """Disassembled code that no function owns: callers/call graphs may be incomplete around it."""
        body = _J["AddressSet"]()
        for f in self.fm.getFunctions(True):
            body.add(f.getBody())
        out = []
        for blk in self.prog.getMemory().getBlocks():
            if blk.isExecute() and blk.isInitialized() and not blk.getName().startswith(".plt"):
                for ins in self.listing.getInstructions(_J["AddressSet"](blk.getStart(), blk.getEnd()).subtract(body), True):
                    if ins.getMnemonicString() not in ("NOP", "INT3", "ENDBR64", "ENDBR32", "XCHG"):
                        out.append(str(ins.getAddress()))
                        if len(out) >= 50:
                            return out
        return out

    def close(self):
        try:
            self.dec.dispose()
            self.ctx.__exit__(None, None, None)
        except Exception:
            pass

    # ---- helpers
    def addr(self, s):
        return self.prog.getAddressFactory().getAddress(s if isinstance(s, str) else hex(s))

    def resolve(self, target):
        """name | 0xADDR | int -> (Address, Function|None)"""
        if isinstance(target, int) or str(target).lower().startswith("0x"):
            a = self.addr(target if isinstance(target, int) else str(target))
            if a is None:
                raise ToolError("bad_address", f"cannot parse address {target!r}")
            return a, self.fm.getFunctionContaining(a)
        t = str(target).strip()
        st = self.prog.getSymbolTable()
        syms = list(st.getSymbols(t))                       # exact (also finds raw mangled names)
        if not syms:                                        # `Class::method`, `method(sig)`, ns-qualified: match by short name + full namespace path
            q = re.sub(r"\(.*$", "", t)
            syms = [x for x in st.getSymbols(q.split("::")[-1]) if x.getName(True) == q or x.getName(True).endswith("::" + q)]
        if not syms:                                        # x86-32 PE/COFF C decoration: _name and stdcall _name@N
            q = re.sub(r"\(.*$", "", t)
            syms = list(st.getSymbols("_" + q)) or list(st.getSymbolIterator("_" + q + "@*", True))
        if not syms and re.fullmatch(r"[0-9a-f]{5,}", t):
            return self.resolve("0x" + t)
        if not syms:
            raise ToolError("symbol_not_found", f"no symbol named {target!r}", "use native_functions (filter=...) / native_strings to find names or addresses; C++ names can be qualified: Class::method")
        by_addr = {}
        for x in syms:
            if not x.isExternal() or str(x.getAddress()) not in by_addr:
                by_addr.setdefault(str(x.getAddress()), x)
        cands = list(by_addr.values())
        if any(c.getSymbolType().toString() == "Function" for c in cands):
            cands = [c for c in cands if c.getSymbolType().toString() == "Function"]
        if len(cands) > 1:
            def info(c):
                f = self.fm.getFunctionAt(c.getAddress())
                return {"qualified": c.getName(True), "address": str(c.getAddress()), "kind": c.getSymbolType().toString(),
                        "signature": f.getPrototypeString(False, False) if f else None}
            cl = sorted((info(c) for c in cands), key=lambda i: i["address"])[:25]
            raise ToolError("ambiguous_name", f"{t!r} matches {len(cands)} symbols: " + "; ".join(f"{c['qualified']} @ {c['address']} [{c['signature'] or c['kind']}]" for c in cl),
                            "retry with a qualified name (Class::method) or one of these addresses")
        a = cands[0].getAddress()
        return a, self.fm.getFunctionContaining(a)

    def function_at_any(self, a):
        """Function containing a; if none exists, create one from the code flow at `a` (inferred boundary). -> (Function, inferred_note|None)"""
        f = self.fm.getFunctionContaining(a)
        if f is not None:
            return f, None
        from ghidra.app.cmd.disassemble import DisassembleCommand
        blk = self.prog.getMemory().getBlock(a)
        if blk is None or not blk.isExecute():
            raise ToolError("not_code", f"{a} is in {'unmapped memory' if blk is None else 'non-executable block ' + blk.getName()}", "use native_read_bytes / native_strings for data")
        tx = self.prog.startTransaction("lite-create-function")
        try:
            ins = self.listing.getInstructionContaining(a)
            if ins is not None and ins.getAddress() != a:
                raise ToolError("misaligned_address", f"{a} is inside the instruction at {ins.getAddress()}", f"use {ins.getAddress()}")
            if ins is None:
                DisassembleCommand(a, None, True).applyTo(self.prog, _J["Monitor"]())
            if self.listing.getInstructionAt(a) is None:
                raw = self.read(a, 16)
                raise ToolError("not_code", f"bytes at {a} do not disassemble as {self.meta['language']} code", f"first bytes: {raw.hex()} (data, or other ISA mode)")
            f = self.api.createFunction(a, None)
            if f is None:
                raise ToolError("function_creation_failed", f"Ghidra could not create a function at {a}")
        finally:
            self.prog.endTransaction(tx, True)
        self.created.add(str(f.getEntryPoint()))
        return f, (f"NO function existed at {a}: Lite created {f.getName()} from the code flow starting there. The function START and END are INFERRED "
                   "(not from symbols, unwind data or Ghidra analysis); code reachable only through jumps from elsewhere, or shared tails, may be missing or over-included")

    def read(self, a, n):
        jp = _J["jpype"]
        buf = jp.JArray(jp.JByte)(n)
        k = self.prog.getMemory().getBytes(a, buf)
        return bytes(buf)[:k]

    def fn_name_at(self, a):
        f = self.fm.getFunctionContaining(a)
        return (f.getName(), str(f.getEntryPoint())) if f else (None, None)

    def blocks_bytes(self, only_init=True):
        mem = self.prog.getMemory()
        jp = _J["jpype"]
        for blk in mem.getBlocks():
            if blk.isInitialized() and blk.getSize() < (256 << 20) and not blk.getName().startswith(("EXTERNAL",)):
                buf = jp.JArray(jp.JByte)(int(blk.getSize()))
                blk.getBytes(blk.getStart(), buf)
                yield blk, bytes(buf)

    def fn_source(self, f):
        """-> (source, confidence). symbol: has a real name (symbol table / debug info / import); ghidra_analysed: found by Ghidra's analysers (auto-named FUN_);
        inferred_main: Lite's startup-code inference (checked against __libc_start_main / CRT call shape); heuristic_recovered: Lite promoted orphan disassembly to a function."""
        a = str(f.getEntryPoint())
        if a in self.heuristic:
            return "heuristic_recovered", "low"
        if a in self.recovered:
            return "inferred_main", "medium"
        return ("ghidra_analysed", "medium") if re.match(r"(FUN|UndefinedFunction)_", f.getName()) else ("symbol", "high")

    def common_limits(self):
        lim = [f"input problem: {x}" for x in self.ident_lim]
        va = [x for x in self.meta.get("varargs", []) if x.get("address")]
        if va:
            lim.append(f"{len(va)} internal function(s) were marked variadic because a printf-style format string is passed to them (so stack arguments beyond the 4 register arguments show in calls): {[x['address'] for x in va[:6]]}")
        if self.orphans:
            lim.append(f"{len(self.orphans)}+ disassembled instructions lie outside any function (first {self.orphans[:3]}): "
                       "caller / callee / call-graph results may be PARTIAL around them")
        if any(h.startswith("PACKED") for h in self.hints):
            lim.append("file is PACKED/compressed: Ghidra analysed the unpacker stub; function/string/decompile results describe the stub, not the program (unpack first)")
        if self.created:
            lim.append(f"{len(self.created)} function(s) were created on demand by Lite with INFERRED boundaries: {sorted(self.created)[:6]}")
        if self.recovered:
            lim.append(f"{len(self.recovered)} functions were recovered by Lite heuristics (not by Ghidra analysis; {len(self.heuristic)} of them low-confidence orphan-code promotions, NOT counted in headline function counts): {sorted(self.recovered)[:6]}")
        return lim


_sessions: dict = {}


def get_session(path) -> Session:
    sha = sha256_file(path)
    if sha not in _sessions:
        while len(_sessions) >= 3:
            _sessions.pop(next(iter(_sessions))).close()
        _sessions[sha] = Session(path)
    return _sessions[sha]


def _ev(s: Session, tool, op, params, **kw):
    cmds = [s.meta.get("import_cmd", "ghidra import (cached)"), f"ghidra-session: {op}"]
    lim = kw.pop("limitations", [])
    return make_evidence(tool, engine={**GHIDRA_ENGINE, "language": s.meta["language"], "compiler": s.meta["compiler"]},
                         input_path=s.path, command=cmds, params=params, limitations=lim + s.common_limits(),
                         partial=kw.pop("partial", False) or bool(s.orphans), **kw)


def _int(v):
    return int(v, 0) if isinstance(v, str) else int(v)


# ------------------------------------------------------------------ tools
def native_info(path):
    s = get_session(path)
    fs = list(s.fm.getFunctions(True))
    ext = [f for f in fs if f.isExternal() or f.isThunk()]
    fun = [f for f in fs if re.match(r"(FUN|UndefinedFunction)_", f.getName())]
    prog = s.prog
    src = {}
    for f in fs:
        k = "thunk_or_external" if f.isExternal() or f.isThunk() else s.fn_source(f)[0]
        src[k] = src.get(k, 0) + 1
    heur = src.get("heuristic_recovered", 0)
    fs_n, fun_n = len(fs) - heur, len([f for f in fun if str(f.getEntryPoint()) not in s.heuristic])
    data = {"language": s.meta["language"], "compiler": s.meta["compiler"], "image_base": str(prog.getImageBase()),
            "functions": fs_n, "functions_including_heuristic": len(fs), "functions_by_source": src,
            "functions_note": "headline `functions` = symbol-backed + Ghidra-analysed (+ inferred main) + thunks/externals; heuristic_recovered (low confidence) are counted separately",
            "thunk_or_external": len(ext), "auto_named_FUN_": fun_n,
            "blocks": [{"name": b.getName(), "start": str(b.getStart()), "size": int(b.getSize()),
                        "perm": ("r" if b.isRead() else "-") + ("w" if b.isWrite() else "-") + ("x" if b.isExecute() else "-")}
                       for b in prog.getMemory().getBlocks()],
            "analysis_seconds": s.meta["analysis_seconds"], "recovered_functions": s.meta["recovered"],
            "orphan_code_instructions": len(s.orphans)}
    lim = []
    if heur:
        lim.append(f"{heur} functions were promoted by a Lite heuristic from orphan disassembly (low confidence; on Go binaries most such starts fall inside real functions); not in `functions`, listed in native_functions with confidence=low")
    if len(fun) > 0.8 * max(1, len(fs) - len(ext)):
        lim.append("binary appears stripped: most function names are synthetic FUN_<addr>")
    return _ev(s, "native_info", "Program metadata", {}, summary=f"{data['language']}, {fs_n} functions ({fun_n} auto-named)" + (f" + {heur} low-confidence heuristic-recovered (not counted)" if heur else ""), data=data, limitations=lim)


def native_functions(path, filter=None, min_size=0, include_library=False, sort="address"):
    s = get_session(path)
    items, skipped = [], 0
    for f in s.fm.getFunctions(True):
        if (f.isExternal() or f.isThunk()) and not include_library:
            skipped += 1
            continue
        nm, size = f.getName(), int(f.getBody().getNumAddresses())
        if (filter and filter.lower() not in f.getName(True).lower()) or size < min_size:
            continue
        q = f.getName(True)
        items.append({"name": nm, **({"qualified": q} if q != nm else {}), "address": str(f.getEntryPoint()), "size": size, "named": not re.match(r"(FUN|UndefinedFunction)_", nm),
                      "source": s.fn_source(f)[0], "confidence": s.fn_source(f)[1],
                      "recovered": str(f.getEntryPoint()) in s.recovered or None})
    if sort == "size":
        items.sort(key=lambda x: -x["size"])
    items = [{k: v for k, v in i.items() if v is not None} for i in items]
    heur = sum(i["source"] == "heuristic_recovered" for i in items)
    return _ev(s, "native_functions", "FunctionManager.getFunctions", {"filter": filter, "min_size": min_size, "include_library": include_library, "sort": sort},
               summary=f"{len(items) - heur} functions ({skipped} thunk/external hidden); {sum(i['named'] for i in items)} user-named"
               + (f"; plus {heur} low-confidence heuristic-recovered (source=heuristic_recovered, not counted)" if heur else ""), items=items,
               limitations=["each item has source (symbol | ghidra_analysed | inferred_main | heuristic_recovered) and confidence (high | medium | low)"])


def native_decompile(path, target, timeout=30, reveal=False, reveal_keys=None):
    set_reveal_keys(reveal_keys)
    s = get_session(path)
    a, f = s.resolve(target)
    f, note = s.function_at_any(a)
    r = s.dec.decompileFunction(f, int(timeout), _J["Monitor"]())
    if not r.decompileCompleted():
        raise ToolError("decompile_failed", f"decompiler did not complete for {f.getName()}: {r.getErrorMessage()}")
    c = mask_source(r.getDecompiledFunction().getC(), reveal)
    lim = ["pseudo-C is decompiler inference; string literals matching credential rules are masked unless reveal=true; types and variable names are synthetic", "stack/register recovery can be wrong in optimised or obfuscated code"]
    if note:
        lim.insert(0, note)
    if "halt_baddata" in c or "WARNING: Bad instruction" in c:
        lim.append("decompiler hit undecodable bytes in this function: output is incomplete")
    return _ev(s, "native_decompile", f"DecompInterface.decompileFunction({f.getName()}@{f.getEntryPoint()}, timeout={timeout})",
               {"target": target, "timeout": timeout}, summary=f"{f.getName(True)} @ {f.getEntryPoint()}, {len(c.splitlines())} lines of pseudo-C" + (" [function boundary INFERRED]" if note else ""),
               text=c, limitations=lim, data=with_masked(None))


def native_xrefs(path, target, direction="to", kind="all", limit=500):
    s = get_session(path)
    a, f = s.resolve(target)
    items, noise = [], 0
    if direction == "to":
        a = f.getEntryPoint() if f is not None and f.getBody().contains(a) and str(target)[:2] != "0x" else a
        for r in s.refs.getReferencesTo(a):
            t = r.getReferenceType()
            blk = s.prog.getMemory().getBlock(r.getFromAddress())
            if r.isExternalReference() or (blk and NOISE_BLOCKS.search(blk.getName())):
                noise += 1
                continue
            fn, fa = s.fn_name_at(r.getFromAddress())
            items.append({"from": str(r.getFromAddress()), "type": t.getName(), "call": bool(t.isCall()), "function": fn, "function_addr": fa})
    else:
        if f is None:
            raise ToolError("not_in_function", f"{a} is not inside a function; direction=from needs a function")
        seen = set()
        for ad in f.getBody().getAddresses(True):
            for r in s.refs.getReferencesFrom(ad):
                t = r.getReferenceType()
                if t.isFlow() and not t.isCall() and not t.isIndirect():
                    continue  # intra-function jumps are not interesting
                key = (str(r.getToAddress()), t.getName())
                if key in seen or f.getBody().contains(r.getToAddress()):
                    continue
                seen.add(key)
                tf = s.fm.getFunctionContaining(r.getToAddress())
                sym = s.prog.getSymbolTable().getPrimarySymbol(r.getToAddress())
                items.append({"from": str(r.getFromAddress()), "to": str(r.getToAddress()), "type": t.getName(), "call": bool(t.isCall()),
                              "to_name": tf.getName() if tf else (sym.getName() if sym else None)})
    if kind == "calls":
        items = [i for i in items if i["call"]]
    elif kind == "data":
        items = [i for i in items if not i["call"]]
    lim = [f"{noise} references from unwind/dynamic-linking tables or externals were hidden"] if noise else []
    part = direction == "to" and any(i["function"] is None for i in items)
    if part:
        lim.append("some referencing instructions are not inside any function: the caller list is PARTIAL (function boundaries unresolved)")
    return _ev(s, "native_xrefs", f"ReferenceManager.getReferences{'To' if direction == 'to' else 'From'}({a})",
               {"target": target, "direction": direction, "kind": kind}, summary=f"{len(items)} references {direction} {target} ({a})",
               items=items[:limit], limitations=lim, partial=part)


def native_strings(path, pattern=None, min_len=5, include_utf16=True, limit=2000, offset=0, reveal=False, reveal_keys=None):
    set_reveal_keys(reveal_keys)
    s = get_session(path)
    rx = re.compile(rf"[\x20-\x7e\t]{{{min_len},}}".encode())
    rx16 = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len)
    items, lim = [], ["strings found by scanning initialized memory for printable runs, independent of Ghidra's data typing; may include non-strings"]
    for blk, b in s.blocks_bytes():
        if blk.isExecute() and blk.getName().startswith(".text"):
            continue
        for rxx, enc in ((rx, "ascii"), (rx16, "utf16le")) if include_utf16 else ((rx, "ascii"),):
            for m in rxx.finditer(b):
                v = m.group().decode("utf-16-le" if enc == "utf16le" else "ascii")
                if pattern and not re.search(pattern, v, re.I):
                    continue
                ad = blk.getStart().add(m.start())
                refs = [r for r in s.refs.getReferencesTo(ad)]
                items.append({"address": str(ad), "value": mask_literal(v[:300], reveal), "encoding": enc, "block": blk.getName(),
                              "refs": [{"from": str(r.getFromAddress()), "function": s.fn_name_at(r.getFromAddress())[0]} for r in refs][:6]})
    offset, limit, total = max(int(offset), 0), max(int(limit), 1), len(items)
    more = total > offset + limit
    if more:
        lim.append(f"PAGED: {total} matches in total, returning {offset}..{offset + limit - 1}; call again with offset={offset + limit} for the next page (nothing is dropped)")
    return _ev(s, "native_strings", "memory scan", {"pattern": pattern, "min_len": min_len, "limit": limit, "offset": offset},
               summary=f"{total} strings" + (f" matching /{pattern}/" if pattern else "") + (f"; returning {offset}..{min(total, offset + limit) - 1}, next offset={offset + limit}" if more else ""),
               items=items[offset:offset + limit], limitations=lim, partial=more, data=with_masked(None))


def native_find_constant(path, value, max_seconds=30):
    s = get_session(path)
    v = _int(value)
    items, t0, partial = [], time.time(), False
    seen_ins = set()
    for i, ins in enumerate(s.listing.getInstructions(True)):
        if i % 2000 == 0 and time.time() - t0 > max_seconds:
            partial = True
            break
        for k in range(ins.getNumOperands()):
            for o in ins.getOpObjects(k):
                if hasattr(o, "getUnsignedValue") and hasattr(o, "bitLength"):
                    bl = o.bitLength() or 64
                    if o.getUnsignedValue() == (v & ((1 << bl) - 1)) or o.getValue() == v:
                        fn, fa = s.fn_name_at(ins.getAddress())
                        seen_ins.add(str(ins.getAddress()))
                        items.append({"address": str(ins.getAddress()), "kind": "instruction", "text": str(ins), "function": fn, "function_addr": fa})
                        break
    for n in ([n for n in (4, 8) if 0 <= v < (1 << (8 * n))] if v > 0xFF else []):
        pat = re.escape(v.to_bytes(n, "little"))
        for blk, b in s.blocks_bytes():
            for m in re.finditer(pat, b):
                ad = blk.getStart().add(m.start())
                if s.listing.getInstructionContaining(ad) is None:
                    items.append({"address": str(ad), "kind": f"data{n * 8}le", "block": blk.getName(), "function": None,
                                  "refs": [str(r.getFromAddress()) for r in s.refs.getReferencesTo(ad)][:5]})
    lim = ["instruction scan covers disassembled code only; constants built arithmetically or split across instructions are not found"]
    if partial:
        lim.append(f"instruction scan stopped after {max_seconds}s")
    return _ev(s, "native_find_constant", f"Instruction.getOpObjects scan for {hex(v)}", {"value": hex(v), "max_seconds": max_seconds},
               summary=f"{len(items)} hits for {hex(v)}: " + ", ".join(f"{i['address']} in {i['function']}" for i in items[:5]),
               items=items, limitations=lim, partial=partial)


def native_callgraph(path, target, direction="callees", depth=2, max_nodes=100, include_library=False):
    s = get_session(path)
    _, f = s.resolve(target)
    if f is None:
        raise ToolError("not_in_function", f"{target} is not a function")
    depth, nodes, edges, frontier, trunc = min(int(depth), 5), {f.getName(): str(f.getEntryPoint())}, [], [(f, 0)], False
    mon = _J["Monitor"]()
    while frontier:
        cur, d = frontier.pop(0)
        if d >= depth:
            continue
        nxt = cur.getCalledFunctions(mon) if direction == "callees" else cur.getCallingFunctions(mon)
        for g in sorted(nxt, key=lambda x: str(x.getEntryPoint())):
            if (g.isExternal() or g.isThunk()) and not include_library:
                continue
            edges.append([cur.getName(), g.getName()] if direction == "callees" else [g.getName(), cur.getName()])
            if g.getName() not in nodes:
                if len(nodes) >= max_nodes:
                    trunc = True
                    continue
                nodes[g.getName()] = str(g.getEntryPoint())
                frontier.append((g, d + 1))
    lim = ["library/thunk functions hidden (include_library=true to show)"] if not include_library else []
    if trunc:
        lim.append(f"graph truncated at max_nodes={max_nodes}")
    return _ev(s, "native_callgraph", f"Function.get{'Called' if direction == 'callees' else 'Calling'}Functions BFS depth {depth}",
               {"target": target, "direction": direction, "depth": depth, "max_nodes": max_nodes}, summary=f"{len(nodes)} nodes, {len(edges)} edges "
               f"({direction} of {f.getName()}, depth {depth})", data={"nodes": nodes, "edges": edges}, limitations=lim, partial=trunc)


def native_read_bytes(path, target, length=64, fmt=None, count=None):
    s = get_session(path)
    a, _ = s.resolve(target)
    length = min(int(length), 4096)
    if fmt and count:
        length = min(struct.calcsize(fmt) * int(count), 4096)
    jp = _J["jpype"]
    buf = jp.JArray(jp.JByte)(length)
    try:
        n = s.prog.getMemory().getBytes(a, buf)
    except Exception as e:
        raise ToolError("unreadable_memory", f"cannot read {length} bytes at {a}: {e}")
    raw = bytes(buf)[:n]
    data = {"address": str(a), "length": len(raw), "hex": raw.hex(), "ascii": "".join(chr(c) if 32 <= c < 127 else "." for c in raw)}
    items = None
    if fmt:
        sz = struct.calcsize(fmt)
        items = [dict(row=i, values=list(struct.unpack_from(fmt, raw, i * sz))) for i in range(len(raw) // sz)]
    return _ev(s, "native_read_bytes", f"Memory.getBytes({a}, {length})", {"target": target, "length": length, "fmt": fmt, "count": count},
               summary=f"{len(raw)} bytes at {a}" + (f" decoded as struct {fmt!r}: {len(items)} rows" if items else ""),
               **({"items": items} if items else {"data": data}), limitations=["raw bytes are as stored in the file image; relocations/runtime patching not applied"])
