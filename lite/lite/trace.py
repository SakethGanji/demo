"""Value-flow tracing on decompiler P-code (SSA def-use): a constant/global/argument inside one function and across call levels."""
from __future__ import annotations
import re
from .common import ToolError
from .dossier import ready, relations, _target
from .native import _J, _ev, get_session


NO_PROPAGATE = {"CALL", "CALLIND", "CALLOTHER", "STORE", "LOAD", "CBRANCH", "BRANCH", "BRANCHIND", "RETURN", "NEW", "SEGMENTOP", "CPOOLREF"}   # every other op with an output carries the value

def _high(s, f):
    c = s.__dict__.setdefault("_hf", {})
    k = str(f.getEntryPoint())
    if k not in c:
        r = s.dec.decompileFunction(f, 30, _J["Monitor"]())
        c[k] = (r, r.getHighFunction() if r.decompileCompleted() else None)
    return c[k][1]

def _vn(v):
    if v is None:
        return "?"
    if v.isConstant():
        o = v.getOffset() & ((1 << (8 * v.getSize())) - 1)
        return hex(o if o < 0x8000000000000000 else o - (1 << 64)) if o > 9 else str(o)
    h = v.getHigh()
    nm = h.getName() if h is not None and h.getName() not in (None, "UNNAMED") else None
    return nm or ("u_" + hex(v.getOffset()) if v.isUnique() else str(v.getAddress()))

def _op_text(op):
    ins = ", ".join(_vn(x) for x in op.getInputs())
    return (f"{_vn(op.getOutput())} = " if op.getOutput() is not None else "") + f"{op.getMnemonic()} {ins}"

class Tracer:
    def __init__(self, s, max_nodes, max_functions):
        self.s, self.steps, self.seen, self.max_nodes, self.max_fn, self.nfn, self.trunc = s, [], set(), max_nodes, max_functions, 0, []

    def add(self, fn, op, kind, note=""):
        if len(self.steps) >= self.max_nodes:
            self.trunc.append("max_nodes")
            return False
        self.steps.append({"fn": fn.getName(), "at": str(op.getSeqnum().getTarget()), "kind": kind, "op": _op_text(op), **({"note": note} if note else {})})
        return True

    def flow(self, f, vns, depth, up):
        """Propagate taint from varnodes `vns` through f's P-code. Returns True if a tainted value reaches RETURN."""
        s, returned, work = self.s, False, list(vns)
        while work:
            v = work.pop()
            key = (str(f.getEntryPoint()), v.hashCode())
            if key in self.seen:
                continue
            self.seen.add(key)
            for op in v.getDescendants():
                m, slot = op.getMnemonic(), op.getSlot(v)
                if m in ("CALL", "CALLIND"):
                    tgt = s.fm.getFunctionAt(op.getInput(0).getAddress()) if m == "CALL" else None
                    name = (_target(s, tgt).getName() if tgt else "indirect")
                    self.add(f, op, "call_arg", f"{name} arg{slot - 1}")
                    callee = _target(s, tgt) if tgt else None
                    if callee is not None and not callee.isExternal() and not callee.isThunk() and depth > 0 and slot >= 1:
                        if self.nfn >= self.max_fn:
                            self.trunc.append("max_functions")
                            continue
                        hf = _high(s, callee); self.nfn += 1
                        sym = hf.getLocalSymbolMap().getParam(slot - 1) if hf is not None else None
                        if sym is not None and self.flow(callee, [sym.getRepresentative()], depth - 1, False) and op.getOutput() is not None:
                            work.append(op.getOutput())   # the callee returns a value derived from this argument
                    elif callee is not None and (callee.isExternal() or callee.isThunk()):
                        self.steps[-1]["note"] += " (import: result not tracked)"
                elif m == "RETURN":
                    self.add(f, op, "return"); returned = True
                elif m == "STORE":
                    self.add(f, op, "store", "value written to memory" if slot == 2 else "used as store address")
                elif m == "CBRANCH":
                    self.add(f, op, "branch", "controls a conditional branch")
                elif m == "LOAD" and slot == 1:
                    self.add(f, op, "load", "tainted address: value read from memory (table lookup)")
                    work.append(op.getOutput())
                elif m not in NO_PROPAGATE and op.getOutput() is not None and not (m == "INDIRECT" and slot == 1):
                    if m not in ("COPY", "CAST", "INT_ZEXT", "INT_SEXT", "SUBPIECE", "MULTIEQUAL", "INDIRECT") or (m == "COPY" and op.getOutput().getHigh() is not None):
                        self.add(f, op, "derive")
                    work.append(op.getOutput())
        if returned and up:
            _, callers, _ = relations(s, f)
            for c in callers[:3]:
                if self.nfn >= self.max_fn:
                    self.trunc.append("max_functions"); break
                cf = s.fm.getFunctionAt(s.addr("0x" + c["addr"]))
                hf = _high(s, cf); self.nfn += 1
                if hf is None:
                    continue
                outs = [op.getOutput() for op in hf.getPcodeOps() if op.getMnemonic() == "CALL" and op.getInput(0).getAddress() == f.getEntryPoint() and op.getOutput() is not None]
                self.steps.append({"fn": cf.getName(), "at": c["addr"], "kind": "returned_to_caller", "op": f"{f.getName()}() result used in {cf.getName()}"})
                self.flow(cf, outs, 0, False)
        return returned

def seed_varnodes(s, f, hf, seed):
    kind, _, val = seed.partition(":")
    if kind == "arg":
        sym = hf.getLocalSymbolMap().getParam(int(val))
        if sym is None:
            raise ToolError("no_such_param", f"{f.getName()} has no parameter {val} in the decompiler's prototype")
        return [sym.getRepresentative()]
    out, mask = [], lambda x: x.getOffset() & ((1 << (8 * x.getSize())) - 1)
    for op in hf.getPcodeOps():
        for x in list(op.getInputs()) + ([op.getOutput()] if op.getOutput() is not None else []):
            if kind == "const" and x.isConstant() and mask(x) == int(val, 0) & ((1 << (8 * x.getSize())) - 1):
                out.append(x)
            elif kind == "global" and (x.isConstant() and x.getOffset() == s.resolve(val)[0].getOffset() or (x.getAddress() is not None and x.getAddress().equals(s.resolve(val)[0]))):
                out.append(x)
    if kind in ("const", "global"):
        return out
    raise ToolError("bad_seed", f"seed {seed!r} must look like const:0x12c | arg:0 | global:NAME_OR_0xADDR")

def native_trace(path, function, seed, depth=1, max_nodes=80, max_functions=8, up=True):
    """Trace a value through P-code def-use. seed = const:VALUE | arg:INDEX | global:NAME. Follows arguments into callees (depth levels)
    and, if the value is returned, into the callers' use of the result."""
    s = ready(get_session(path))
    a, f = s.resolve(function)
    if f is None:
        raise ToolError("not_in_function", f"{function} is not inside a function")
    hf = _high(s, f)
    if hf is None:
        raise ToolError("decompile_failed", f"decompiler failed for {f.getName()}")
    seeds = seed_varnodes(s, f, hf, seed)
    t = Tracer(s, int(max_nodes), int(max_functions))
    t.nfn = 1
    returned = t.flow(f, seeds, int(depth), bool(up))
    lim = ["tracing is forward def-use over decompiler P-code: values stored to memory and re-read, flows through imports/indirect calls and "
           "control dependence are NOT followed", "decompiler variable recovery can merge or split values at -O2"]
    if not seeds:
        lim.append(f"seed {seed} does not occur as an operand in the decompiled P-code of {f.getName()} (constant folded, in another function, or compiled into a table)")
    lim += [f"budget hit: {x}" for x in sorted(set(t.trunc))]
    kinds = {}
    for st in t.steps:
        kinds.setdefault(st["kind"], []).append(f"{st['fn']}:{st.get('note') or st['op']}" if st["kind"] != "derive" else st["op"])
    reach = {k: v[:8] for k, v in kinds.items() if k != "derive"}
    return _ev(s, "native_trace", f"P-code def-use from {seed} in {f.getName()}", {"function": function, "seed": seed, "depth": depth},
               summary=f"{len(seeds)} seed use(s); {len(t.steps)} steps; reaches: " + ", ".join(f"{k}x{len(v)}" for k, v in kinds.items()),
               items=t.steps, data={"reaches": reach, "returned": returned}, limitations=lim, partial=bool(t.trunc))
