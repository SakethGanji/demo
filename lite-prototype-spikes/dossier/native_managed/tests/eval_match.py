"""Evaluate lite.matching against symbol-name ground truth (unstripped siblings). Run inside a pyghidra process:
   PY -c "from tests.eval_match import *; ..."  (see run_eval below). Not counted as product code."""
import subprocess, json, sys, collections
CRT = {"_init", "_start", "_fini", "deregister_tm_clones", "register_tm_clones", "frame_dummy", "__do_global_dtors_aux", "__do_global_ctors_aux", "main.cold"}


def user_names(path):
    out = subprocess.run(["nm", "-C", "--defined-only", path], capture_output=True, text=True).stdout
    names = {l.split(None, 2)[2] for l in out.splitlines() if len(l.split(None, 2)) == 3 and l.split()[1] in "Tt"}
    return {n for n in names if n not in CRT and not n.startswith(("_", "std::", "operator", "__")) and "." not in n}


def gt(native, path):
    s = native.get_session(path)
    return {str(f.getEntryPoint()): f.getName(True) for f in s.fm.getFunctions(True) if not (f.isExternal() or f.isThunk())}


def user_names_ghidra(native, path):
    """C++ ground truth: namespaced non-library functions plus main/make (nm demangling differs from Ghidra's names)."""
    s = native.get_session(path)
    return {f.getName(True) for f in s.fm.getFunctions(True) if not (f.isExternal() or f.isThunk()) and
            ((str(f.getParentNamespace()) not in ("Global", "") and not f.getName(True).startswith(("std", "__"))) or f.getName() in ("main", "make"))}


def evaluate(native, M, a, b, a_gt, b_gt, users, use_symbols=False):
    sa, sb = M.ready(native.get_session(a)), M.ready(native.get_session(b))
    import time; t0 = time.time()
    found = M.match(sa, sb, use_symbols)
    dt = time.time() - t0
    ga, gb = gt(native, a_gt), gt(native, b_gt)
    ok = {x: (v[0], v[1]) for x, v in found.items() if ga.get(x) and ga.get(x) == gb.get(v[0])}
    bad = {x: (v[0], v[1]) for x, v in found.items() if x not in ok}
    present = {n for n in users if n in ga.values() and n in gb.values()}
    u_ok = [x for x in ok if ga[x] in users]
    u_bad = [x for x in bad if ga.get(x) in users or gb.get(bad[x][0]) in users]
    hi = {x for x, v in found.items() if not v[1].endswith("weak")}
    hi_ok, hi_bad = len([x for x in ok if x in hi]), len([x for x in bad if x in hi])
    res = dict(hi_correct=hi_ok, hi_wrong=hi_bad, a=a.split("/")[-1], b=b.split("/")[-1], n_a=len(ga), n_b=len(gb), matched=len(found), correct=len(ok), wrong=len(bad),
               user_present_both=len(present), user_in_a=len(users & set(ga.values())), user_correct=len(u_ok), user_wrong=len(u_bad),
               all_precision=round(len(ok) / max(1, len(found)), 3), seconds=round(dt, 2),
               methods=dict(collections.Counter(found[x][1] for x in ok)),
               missed_user=sorted(present - {ga[x] for x in u_ok}),
               wrong_pairs=[(ga.get(x), gb.get(bad[x][0]), bad[x][1]) for x in bad][:6])
    return res
