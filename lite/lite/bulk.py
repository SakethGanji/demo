"""Session 2: bulk pseudocode export + batch fetch. Runs in the supervised Ghidra worker (tools.NATIVE_NAMES), so killing the worker
(SIGKILL, deadline, client disconnect) abandons the work cleanly; the next call resumes from the on-disk index.
Layout: HOME/bulk/<input sha>/src/<address>_<name>.c  and  index.jsonl (one entry per function, last line for an address wins)."""
from __future__ import annotations
import json, os, re, time
from pathlib import Path
from .common import ToolError, cache_dir, make_evidence, sha256_bytes
from .nativewrite import ledger_count

CRT_NAMES = re.compile(r"(_start|_init|_fini|_dl_relocate_static_pie|deregister_tm_clones|register_tm_clones|__do_global_\w+|frame_dummy|"
                       r"__libc_\w+|__gmon_start__|_ITM_\w+|__cxa_\w+|__x86\.get_pc_thunk\.\w+|__tmainCRTStartup|\.?_?_?mingw\w*|_pei386\w*|__main|"
                       r"mainCRTStartup|WinMainCRTStartup|_gnu_exception_handler|__security_\w+|__report_gsfailure|_?atexit|_cexit|_fpreset|"
                       r"__dyn_tls\w*|__tlregdtor|__gcc_\w+|_matherr|__p__\w+|_?_?(w?main|WinMain)CRTStartup|entry|__do_global\w*)\Z")
_NOT_CODE_BLOCKS = re.compile(r"^\.(plt|plt\.got|plt\.sec|init|fini)$")


def _safe(n):
    return re.sub(r"[^A-Za-z0-9_.$@-]", "_", n)[:80]


def _fname(f):
    return f"{f.getEntryPoint()}_{_safe(f.getName())}.c"


def _ranges(spec, s):
    out = []
    for part in (spec or "").split(","):
        if part.strip():
            lo, _, hi = part.strip().partition("-")
            try:
                out.append((s.addr(lo.strip()), s.addr((hi or lo).strip())))
            except Exception:
                raise ToolError("bad_params", f"bad address range {part!r}", "use '0x401000-0x4012ff,0x402000-0x402100'")
            if out[-1][0] is None or out[-1][1] is None:
                raise ToolError("bad_params", f"bad address range {part!r}")
    return out


def _graph(s):
    """callees (call or jump flow to another function entry) by entry address string; callers is the inverse."""
    callees, callers = {}, {}
    for f in s.fm.getFunctions(True):
        e = str(f.getEntryPoint())
        out = set()
        if not f.isExternal():
            for ins in s.listing.getInstructions(f.getBody(), True):
                for r in ins.getReferencesFrom():
                    if r.getReferenceType().isFlow():
                        g = s.fm.getFunctionAt(r.getToAddress())
                        if g is not None and g.getEntryPoint() != f.getEntryPoint():
                            out.add(str(g.getEntryPoint()))
        callees[e] = out
        for t in out:
            callers.setdefault(t, set()).add(e)
    return callees, callers


def _crt_set(s, callees):
    """Startup/CRT code = everything reachable from the entry point, from init/fini arrays and .init/.fini blocks that `main` does not reach."""
    main = next((f for f in s.fm.getFunctions(True) if f.getName() in ("main", "WinMain", "wmain", "wWinMain")), None)
    if main is None:
        return set(), False
    roots = set()
    for f in s.fm.getFunctions(True):
        blk = s.prog.getMemory().getBlock(f.getEntryPoint())
        if f.getName() in ("_start", "entry", "mainCRTStartup", "WinMainCRTStartup") or (blk is not None and _NOT_CODE_BLOCKS.match(blk.getName())):
            roots.add(str(f.getEntryPoint()))
    for blk in s.prog.getMemory().getBlocks():     # constructor/destructor arrays: pointers to CRT functions
        if re.search(r"init_array|fini_array|\.ctors|\.dtors", blk.getName()):
            for r in s.refs.getReferenceIterator(blk.getStart()):
                if r.getFromAddress() > blk.getEnd():
                    break
                g = s.fm.getFunctionAt(r.getToAddress())
                if g is not None:
                    roots.add(str(g.getEntryPoint()))

    def reach(starts):
        seen, q = set(starts), list(starts)
        while q:
            for t in callees.get(q.pop(), ()):
                if t not in seen:
                    seen.add(t); q.append(t)
        return seen
    m = str(main.getEntryPoint())
    return reach(roots) - reach([m]), True


def _select(s, names, ranges, user_only, include_library):
    rx = re.compile(names) if names else None
    rng = _ranges(ranges, s)
    callees, callers = _graph(s)
    crt, have_main = _crt_set(s, callees) if user_only else (set(), True)
    sel, skipped = [], []
    for f in s.fm.getFunctions(True):
        nm, e = f.getName(), str(f.getEntryPoint())
        if rx and not rx.search(nm) and not rx.search(f.getName(True)):
            continue
        if rng and not any(lo.compareTo(f.getEntryPoint()) <= 0 and hi.compareTo(f.getEntryPoint()) >= 0 for lo, hi in rng):
            continue
        why = None
        if f.isExternal() or f.isThunk():
            why = None if include_library and not f.isExternal() else "thunk/external"
        if why is None and user_only:
            blk = s.prog.getMemory().getBlock(f.getEntryPoint())
            if CRT_NAMES.match(nm) or e in crt or (blk is not None and _NOT_CODE_BLOCKS.match(blk.getName())):
                why = "crt/startup"
        (skipped if why else sel).append((f, why))
    return sel, skipped, callees, callers, have_main


def _read_index(p):
    d = {}
    if p.exists():
        for l in p.read_text().splitlines():
            try:
                e = json.loads(l)
                d[e["address"]] = e
            except (ValueError, KeyError):
                pass      # torn last line from a killed run
    return d


def _fresh(e, f, src, rev):
    return (e and e.get("status") == "ok" and e.get("rev") == rev and e.get("name") == f.getName()
            and (src / e["file"]).exists() and sha256_bytes((src / e["file"]).read_bytes()) == e["sha256"])


def native_decompile_all(path, names=None, ranges=None, user_only=False, include_library=False, retry_failed=True,
                         max_seconds=900, timeout=30, limit=10, offset=0):
    """Export pseudo-C of many functions to a resumable directory under the Lite cache (src/<addr>_<name>.c + index.jsonl: address, name,
    size, status ok/failed/skipped, sha256, callers, callees). Filters: names=regex, ranges='0xA-0xB,...', user_only=true drops CRT/PLT/startup
    code. Re-run after an interruption: finished functions are not redone. Returns counts, paths and the first `limit` index entries only."""
    from .native import get_session, _ev, _J
    s = get_session(path)
    out = cache_dir("bulk", s.sha)
    src = out / "src"; src.mkdir(exist_ok=True)
    idx = out / "index.jsonl"
    rev = ledger_count(s.sha)
    sel, skipped, callees, callers, have_main = _select(s, names, ranges, user_only, include_library)
    state = _read_index(idx)
    t0, done_now, resumed, retried, delay = time.time(), 0, 0, 0, (float(os.environ.get("LITE_TEST_BULK_DELAY", 0)) if os.environ.get("LITE_TEST") else 0)
    pending = 0
    with open(idx, "a") as log:
        for f, _ in sel:
            e0, a = state.get(str(f.getEntryPoint())), str(f.getEntryPoint())
            if _fresh(e0, f, src, rev):
                resumed += 1
                continue
            if e0 and e0.get("status") == "failed" and e0.get("rev") == rev and not retry_failed:
                continue
            if time.time() - t0 > max_seconds:
                pending += 1
                continue
            retried += bool(e0 and e0.get("status") == "failed")
            ent = {"address": a, "name": f.getName(), "size": int(f.getBody().getNumAddresses()), "callers": len(callers.get(a, ())),
                   "callees": len(callees.get(a, ())), "rev": rev}
            try:
                r = s.dec.decompileFunction(f, int(timeout), _J["Monitor"]())
                if not r.decompileCompleted():
                    raise RuntimeError(str(r.getErrorMessage())[:200] or "decompiler did not complete")
                code = r.getDecompiledFunction().getC().encode()
                fn = _fname(f)
                tmp = src / (fn + ".tmp")
                tmp.write_bytes(code); os.replace(tmp, src / fn)          # atomic: a file is complete or absent
                for old in src.glob(f"{a}_*.c"):                          # renamed function: drop the stale file
                    if old.name != fn:
                        old.unlink()
                ent.update(status="ok", file=fn, sha256=sha256_bytes(code))
            except Exception as ex:  # noqa - one bad function never stops the export
                ent.update(status="failed", error=f"{type(ex).__name__}: {str(ex)[:200]}")
            log.write(json.dumps(ent) + "\n"); log.flush(); os.fsync(log.fileno())   # index line only after the file is in place
            state[a] = ent
            done_now += 1
            if delay:
                time.sleep(delay)
    for f, why in skipped:
        state[str(f.getEntryPoint())] = {"address": str(f.getEntryPoint()), "name": f.getName(), "size": int(f.getBody().getNumAddresses()), "status": "skipped", "reason": why}
    entries = sorted(state.values(), key=lambda e: e["address"])
    tmp = out / "index.jsonl.tmp"
    tmp.write_text("".join(json.dumps(e) + "\n" for e in entries)); os.replace(tmp, idx)    # compact: one line per address
    mine = {str(f.getEntryPoint()) for f, _ in sel}
    st = [state[a]["status"] for a in sorted(mine) if a in state and (state[a].get("rev") == rev)]
    counts = {"selected": len(sel), "ok": st.count("ok"), "failed": st.count("failed"), "skipped": len(skipped),
              "pending": pending, "done_this_run": done_now, "resumed_not_redone": resumed, "retried_failed": retried}
    lim = ["pseudo-C is decompiler inference", "exports are tied to the ledger revision: any native_rename/comment/type write re-exports everything on the next run"]
    if pending:
        lim.append(f"time budget reached: {pending} function(s) still pending; call again to continue (finished ones are kept)")
    if user_only and not have_main:
        lim.append("user_only: no main/WinMain found, so only name/section based CRT filtering was applied (startup code reached only through the entry point is NOT removed)")
    if user_only:
        lim.append("user_only is heuristic: CRT = names + code reachable only from entry/init arrays; statically linked library code reachable from main is kept")
    shown = [state[a] for a in sorted(mine) if a in state]
    return _ev(s, "native_decompile_all", "bulk export", {"names": names, "ranges": ranges, "user_only": user_only, "include_library": include_library},
               summary=f"{counts['ok']}/{counts['selected']} ok, {counts['failed']} failed, {counts['skipped']} skipped, {pending} pending; "
                       f"this run {done_now} done, {resumed} resumed; dir {out}", items=shown[offset:offset + limit],
               data={**counts, "directory": str(out / "src"), "index": str(idx), "index_entries_total": len(shown)}, partial=bool(pending), limitations=lim)


def native_decompile_batch(path, targets, timeout=30, reveal=False, reveal_keys=None):
    """Pseudo-C text of specific functions (comma-separated names/0xADDRESSES, <=200) from the bulk export when fresh, else decompiled live.
    Long text is paged through next_cursor / `page`."""
    from .native import get_session, _ev, _J
    from .masking import mask_source, set_reveal_keys, with_masked
    set_reveal_keys(reveal_keys)
    s = get_session(path)
    src, rev = cache_dir("bulk", s.sha) / "src", ledger_count(s.sha)
    idx = _read_index(cache_dir("bulk", s.sha) / "index.jsonl")
    parts, live, cached, errs = [], 0, 0, []
    ts = [t.strip() for t in str(targets).split(",") if t.strip()]
    if not ts or len(ts) > 200:
        raise ToolError("bad_params", "targets must hold 1..200 comma-separated names/addresses")
    for t in ts:
        try:
            a, _ = s.resolve(t)
            f = s.fm.getFunctionContaining(a)
            if f is None:
                raise ToolError("not_a_function", f"no function contains {a}", "native_decompile can create one at an address")
            e = idx.get(str(f.getEntryPoint()))
            if _fresh(e, f, src, rev):
                code, cached = (src / e["file"]).read_text(), cached + 1
            else:
                r = s.dec.decompileFunction(f, int(timeout), _J["Monitor"]())
                if not r.decompileCompleted():
                    raise ToolError("decompile_failed", str(r.getErrorMessage())[:200])
                code, live = r.getDecompiledFunction().getC(), live + 1
            parts.append(f"/* ==== {f.getName()} @ {f.getEntryPoint()} ==== */\n{mask_source(code, reveal)}")
        except ToolError as ex:
            errs.append({"target": t, "error": ex.message})
            parts.append(f"/* ==== {t}: ERROR {ex.message} ==== */\n")
    return _ev(s, "native_decompile_batch", "batch fetch", {"targets": targets}, summary=f"{len(ts) - len(errs)}/{len(ts)} functions ({cached} from export, {live} live); {len(errs)} error(s)",
               text="\n".join(parts), data=with_masked({"errors": errs}), limitations=["pseudo-C is decompiler inference", "string literals matching credential rules are masked unless reveal=true"])
