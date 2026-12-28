"""net_metadata: types, methods, fields and assembly references straight from the ECMA-335 metadata tables (pure Python, no decompiler, no loading).
Recall therefore does not depend on ilspycmd text, member caps or heuristic outlines; accurate declared counts; items are paged with next_cursor."""
from __future__ import annotations
import struct
from .common import ToolError, make_evidence
from .dotnet_meta import _blob, _name, _pkt, read_tables
from .identify import dotnet_streams, read_file

PRIM = {1: "void", 2: "bool", 3: "char", 4: "sbyte", 5: "byte", 6: "short", 7: "ushort", 8: "int", 9: "uint", 10: "long", 11: "ulong", 12: "float", 13: "double", 14: "string",
        0x16: "typedref", 0x18: "nint", 0x19: "nuint", 0x1C: "object"}
VIS = {0: "private", 1: "public", 2: "nested-public", 3: "nested-private", 4: "nested-family", 5: "nested-assembly", 6: "nested-famandassem", 7: "nested-famorassem"}
MACC = {0: "compilercontrolled", 1: "private", 2: "famandassem", 3: "assembly", 4: "family", 5: "famorassem", 6: "public"}


class Meta:
    def __init__(self, path):
        self.d = d = read_file(path)
        try:
            ds = dotnet_streams(d)
        except Exception as e:  # noqa
            raise ToolError("bad_metadata", f"CLR header present but metadata is damaged: {type(e).__name__}: {e}")
        if not ds:
            raise ToolError("wrong_input_type", f"{path} has no CLR header: not a .NET assembly")
        self.streams, self.damage = ds[1], list(ds[0].get("header_issues", []))
        if "#~" not in self.streams or "#Strings" not in self.streams:
            raise ToolError("bad_metadata", "no #~ table stream or #Strings heap (heavily protected, ENC-only or corrupt)")
        try:
            self.T, self.rows = read_tables(d, self.streams, {1, 2, 4, 6, 0x23, 0x29, 0xA}, self.damage)
        except (IndexError, struct.error, ValueError, OverflowError, MemoryError) as e:
            raise ToolError("bad_metadata", f"metadata tables truncated or inconsistent ({type(e).__name__}: {e})")
        so, ss = self.streams["#Strings"]
        if so + ss > len(d):
            self.damage.append(f"net.strings_heap.truncated: declared {ss} bytes, readable {max(0, len(d) - so)}")
        self.types, self.methods, self.fields = self.T.get(2, []), self.T.get(6, []), self.T.get(4, [])
        self.nested = {n: e for n, e in self.T.get(0x29, [])}
        self._tn: dict = {}

    def S(self, i):
        try:
            return _name(self.d, self.streams, i) if i < self.streams["#Strings"][1] else ""
        except (IndexError, ValueError):
            return ""

    def tname(self, row):
        """Full name of TypeDef row (1-based): Namespace.Outer+Inner (nested types joined with '+' as in reflection)."""
        if row in self._tn:
            return self._tn[row]
        t = self.types[row - 1]
        nm, out = self.S(t[1]), self.S(t[2])
        enc, seen = self.nested.get(row), {row}
        if enc and enc not in seen and 0 < enc <= len(self.types):
            full = self.tname(enc) + "+" + nm
        else:
            full = (out + "." if out else "") + nm
        self._tn[row] = full
        return full

    def coded(self, v):   # TypeDefOrRef
        tag, i = v & 3, v >> 2
        if tag == 0 and 0 < i <= len(self.types):
            return self.tname(i)
        if tag == 1 and 0 < i <= len(self.T.get(1, [])):
            r = self.T[1][i - 1]
            return (self.S(r[2]) + "." if self.S(r[2]) else "") + self.S(r[1])
        return "?" if tag == 2 else ""

    def sig(self, off, field=False, name=""):
        """Decoded signature text from a #Blob offset ('ret name(p1, p2)' or field type). '?' when the blob is unreadable."""
        try:
            b, p = _blob(self.d, self.streams, off), 0

            def u():
                nonlocal p
                v = b[p]
                if v < 0x80:
                    p += 1
                    return v
                if v < 0xC0:
                    p += 2
                    return ((v & 0x3F) << 8) | b[p - 1]
                p += 4
                return int.from_bytes(b[p - 4:p], "big") & 0x1FFFFFFF

            def ty():
                nonlocal p
                et = b[p]
                p += 1
                if et in PRIM:
                    return PRIM[et]
                if et in (0x0F, 0x10, 0x1D):
                    return ty() + {0x0F: "*", 0x10: "&", 0x1D: "[]"}[et]
                if et in (0x11, 0x12):
                    return self.coded(u())
                if et in (0x13, 0x1E):
                    return ("!!" if et == 0x1E else "!") + str(u())
                if et == 0x15:
                    ty_ = ty()
                    return f"{ty_}<{', '.join(ty() for _ in range(u()))}>"
                if et == 0x14:
                    t_, rank = ty(), u()
                    for _ in range(u()):
                        u()
                    for _ in range(u()):
                        u()
                    return f"{t_}[{',' * (rank - 1)}]"
                if et in (0x1F, 0x20, 0x45):
                    if et != 0x45:
                        u()
                    return ty()
                if et == 0x1B:
                    return "fnptr"
                return f"?0x{et:02x}"
            cc = b[p]
            p += 1
            if field:
                return ty()
            if cc & 0x10:
                u()
            n = u()
            ret = ty()
            return f"{ret} {name}({', '.join(ty() for _ in range(n))})"
        except (IndexError, struct.error, ValueError, RecursionError):
            return "?"


def _ranges(lst, col, total):
    """[(first, last_exclusive)] 1-based list ranges of the owner table's field/method list column."""
    starts = [r[col] for r in lst]
    return [(s, (starts[i + 1] if i + 1 < len(starts) else total + 1)) for i, s in enumerate(starts)]


def net_metadata(path, kind="types", type="", name=""):
    """.NET types, methods, fields and assembly references read from the metadata tables (no decompiler): kind=types|methods|fields|assembly_refs|all.
    Declared counts come from the table headers; items (token, full name, flags, decoded signature, RVA, owner type) are paged with next_cursor, nothing is capped.
    type= / name= are case-insensitive substring filters. Compiler-generated entries (names containing '<' or '>') are flagged generated=true, not dropped."""
    kinds = ("types", "methods", "fields", "assembly_refs")
    if kind != "all" and kind not in kinds:
        raise ToolError("bad_param", f"kind must be all or one of {', '.join(kinds)}")
    m = Meta(path)
    mr, fr = _ranges(m.types, 5, len(m.methods)), _ranges(m.types, 4, len(m.fields))
    owner_m, owner_f = {}, {}
    for t, (lo, hi) in enumerate(mr, 1):
        for i in range(lo, min(hi, len(m.methods) + 1)):
            owner_m[i] = t
    for t, (lo, hi) in enumerate(fr, 1):
        for i in range(lo, min(hi, len(m.fields) + 1)):
            owner_f[i] = t
    items = []
    q = lambda s, v: not v or v.lower() in s.lower()
    gen = lambda *ns: any("<" in n or ">" in n for n in ns)
    for t, r in enumerate(m.types, 1):
        full = m.tname(t)
        if kind in ("types", "all") and q(full, type) and q(full, name if kind == "types" else None):
            base = m.coded(r[3]) if r[3] else ""
            tk = "interface" if r[0] & 0x20 else {"System.Enum": "enum", "System.ValueType": "struct", "System.MulticastDelegate": "delegate"}.get(base, "class")
            items.append({"kind": "type", "token": f"0x{0x02000000 | t:08x}", "name": full, "namespace": m.S(r[2]), "type_kind": tk, "visibility": VIS.get(r[0] & 7),
                          "abstract": bool(r[0] & 0x80), "sealed": bool(r[0] & 0x100), "base": base or None, "methods": mr[t - 1][1] - mr[t - 1][0] if t - 1 < len(mr) else 0,
                          "fields": fr[t - 1][1] - fr[t - 1][0] if t - 1 < len(fr) else 0, "generated": gen(full)})
    if kind in ("methods", "all"):
        for i, r in enumerate(m.methods, 1):
            t, nm = owner_m.get(i), m.S(r[3])
            tn = m.tname(t) if t else "?"
            if q(tn, type) and q(nm, name):
                items.append({"kind": "method", "token": f"0x{0x06000000 | i:08x}", "type": tn, "name": nm, "signature": m.sig(r[4], name=nm), "visibility": MACC.get(r[2] & 7),
                              "static": bool(r[2] & 0x10), "virtual": bool(r[2] & 0x40), "abstract": bool(r[2] & 0x400), "rva": hex(r[0]) if r[0] else None, "generated": gen(nm, tn)})
    if kind in ("fields", "all"):
        for i, r in enumerate(m.fields, 1):
            t, nm = owner_f.get(i), m.S(r[1])
            tn = m.tname(t) if t else "?"
            if q(tn, type) and q(nm, name):
                items.append({"kind": "field", "token": f"0x{0x04000000 | i:08x}", "type": tn, "name": nm, "field_type": m.sig(r[2], True), "visibility": MACC.get(r[0] & 7),
                              "static": bool(r[0] & 0x10), "literal": bool(r[0] & 0x40), "generated": gen(nm, tn)})
    if kind in ("assembly_refs", "all"):
        for i, r in enumerate(m.T.get(0x23, []), 1):
            if q(m.S(r[6]), name):
                items.append({"kind": "assembly_ref", "token": f"0x{0x23000000 | i:08x}", "name": m.S(r[6]), "version": f"{r[0]}.{r[1]}.{r[2]}.{r[3]}",
                              "public_key_token": _pkt(_blob(m.d, m.streams, r[5]), r[4]) if r[5] else None})
    rw = m.rows
    counts = {"types": rw.get(2, 0), "methods": rw.get(6, 0), "fields": rw.get(4, 0), "assembly_refs": rw.get(0x23, 0), "type_refs": rw.get(1, 0), "member_refs": rw.get(0xA, 0)}
    listed = {"types": len(m.types), "methods": len(m.methods), "fields": len(m.fields), "assembly_refs": len(m.T.get(0x23, []))}
    reasons = list(m.damage) + [f"net.{k}.truncated: declared {counts[k]}, read {listed[k]}" for k in listed if listed[k] < counts[k] and not any(k[:4] in x for x in m.damage)]
    shown = {k: sum(1 for i in items if i["kind"] == k) for k in ("type", "method", "field", "assembly_ref")}
    return make_evidence("net_metadata", engine={"name": "lite-metadata-reader", "version": "1"}, input_path=path, command=["parse ECMA-335 tables"], params={"kind": kind, "type": type, "name": name},
                         summary=f"declared {counts['types']} types, {counts['methods']} methods, {counts['fields']} fields, {counts['assembly_refs']} assembly refs; "
                                 f"{len(items)} listed" + (f" (filter type={type!r} name={name!r})" if type or name else ""),
                         data={"declared": counts, "readable": listed, "listed": shown}, items=items, partial_reasons=reasons,
                         limitations=["read from metadata tables only: method bodies, custom attributes and property/event semantics are out of scope",
                                      "nested types are named Outer+Inner; generic types keep their metadata arity suffix (List`1)"] + reasons)
