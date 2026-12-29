"""go_pack: Go binary comprehension from bytes only (ELF/PE; Mach-O limited), never executed. Build info (version, module path, deps, build flags) from the buildinfo blob,
function names + file:line from gopclntab (Go 1.16-1.24 headers, works on -s -w stripped binaries), user vs std/runtime/dependency split, string literals split out of the
concatenated string table via (ptr,len) pairs in data and lea+len immediates in x86-64 code, struct field tags and type names (best effort, heuristic)."""
from __future__ import annotations
import re, struct
from .common import ToolError, make_evidence
from .identify import read_file
from .masking import mask_text, set_reveal_keys
from .binstr import Image, code_refs, data_pairs, residual_runs

MAGICS = {0xFFFFFFFB: "1.2", 0xFFFFFFFA: "1.16", 0xFFFFFFF0: "1.18", 0xFFFFFFF1: "1.20"}
BI_MAGIC = b"\xff Go buildinf:"
_PCL = re.compile(rb"(?:\xfb\xff\xff\xff|\xfa\xff\xff\xff|\xf0\xff\xff\xff|\xf1\xff\xff\xff)\x00\x00[\x01\x02\x04][\x04\x08]")


def _uv(d, o):
    r = s = 0
    while o < len(d):
        b = d[o]; o += 1
        r |= (b & 0x7F) << s
        if b < 0x80:
            return r, o
        s += 7
        if s > 63:
            break
    raise ValueError("varint")


def buildinfo(img: Image, reasons):
    """-> dict(version, path, mod, deps[], build{}) or None. Inline format (Go 1.18+, flags&2) or pointer format (older, needs address mapping)."""
    d = img.d
    i = d.find(BI_MAGIC)
    while i >= 0 and i % 16:
        i = d.find(BI_MAGIC, i + 1)
    if i < 0:
        return None
    ptr, flags = d[i + 14], d[i + 15]
    try:
        if flags & 2:
            n, o = _uv(d, i + 32); ver = d[o:o + n].decode("utf-8", "replace"); o += n
            n, o = _uv(d, o); mod = d[o:o + n].decode("utf-8", "replace")
        else:
            rd = lambda va: (lambda b: struct.unpack_from("<I" if ptr == 4 else "<Q", b)[0])(img.read(va, ptr))
            def gostr(va):
                p, n = rd(va), rd(va + ptr)
                return img.read(p, n).decode("utf-8", "replace")
            ver, mod = gostr(rd(i + 16)), gostr(rd(i + 16 + ptr))
    except (ValueError, struct.error, IndexError):
        reasons.append("go.buildinfo.unreadable: build info header found but strings could not be decoded")
        return {"version": None, "path": None, "mod": None, "deps": [], "build": {}}
    if len(mod) >= 32:
        mod = mod[16:-16]
    r = {"version": ver, "path": None, "mod": None, "deps": [], "build": {}}
    for ln in mod.split("\n"):
        f = ln.split("\t")
        if f[0] == "path" and len(f) > 1: r["path"] = f[1]
        elif f[0] == "mod" and len(f) > 1: r["mod"] = {"path": f[1], "version": f[2] if len(f) > 2 else ""}
        elif f[0] in ("dep", "=>") and len(f) > 1: r["deps"].append({"path": f[1], "version": f[2] if len(f) > 2 else "", **({"replaced": True} if f[0] == "=>" else {})})
        elif f[0] == "build" and len(f) > 1:
            k, _, v = f[1].partition("=")
            r["build"][k] = v
    return r


class Pcln:
    def __init__(self, d, o, reasons):
        self.d, self.o = d, o
        magic = struct.unpack_from("<I", d, o)[0]
        self.ver = MAGICS[magic]
        self.minlc, self.ps = d[o + 6], d[o + 7]
        fmt = "<I" if self.ps == 4 else "<Q"
        rd = lambda k: struct.unpack_from(fmt, d, o + 8 + k * self.ps)[0]
        if magic == 0xFFFFFFFB:
            raise ValueError("Go 1.2-1.15 pclntab layout (magic 0xfffffffb) is not supported")
        self.nfunc, self.nfiles = rd(0), rd(1)
        k = 2
        self.textstart = 0
        if magic in (0xFFFFFFF0, 0xFFFFFFF1):
            self.textstart = rd(k); k += 1
        self.nameoff, self.cuoff, self.fileoff, self.pcoff, self.pclnoff = (rd(k + j) for j in range(5))
        if not (0 < self.nfunc < 2_000_000) or self.pclnoff >= len(d):
            raise ValueError("implausible pclntab header")
        self.modern = magic in (0xFFFFFFF0, 0xFFFFFFF1)

    def cstr(self, off):
        a = self.o + off
        e = self.d.find(b"\0", a)
        return self.d[a:e].decode("utf-8", "replace")

    def pcval(self, off, target_pc_delta=0):
        """first value of a pc-value table (value at function entry)"""
        a, v, pc = self.o + self.pcoff + off, -1, 0
        d = self.d
        try:
            dv, a = _uv(d, a)
            v += (dv >> 1) ^ -(dv & 1)
            return v
        except ValueError:
            return None

    def funcs(self, reasons, cap=400000):
        d, o, ps, out = self.d, self.o, self.ps, []
        ft = o + self.pclnoff
        n = min(self.nfunc, cap)
        if self.nfunc > cap:
            reasons.append(f"go.pclntab.capped: {self.nfunc} functions, first {cap} read")
        base = 4 if self.modern else ps
        for i in range(n):
            if self.modern:
                eo, fo = struct.unpack_from("<II", d, ft + 8 * i)
                entry = self.textstart + eo
            else:
                entry, fo = struct.unpack_from("<QQ" if ps == 8 else "<II", d, ft + 2 * ps * i)
            fa = ft + fo
            if fa + base + 32 > len(d):
                reasons.append(f"go.pclntab.truncated: function {i} entry beyond file")
                break
            nameoff, = struct.unpack_from("<i", d, fa + base)
            pcfile, pcln = struct.unpack_from("<II", d, fa + base + 16)
            cu, = struct.unpack_from("<I", d, fa + base + 28)
            name = self.cstr(self.nameoff + nameoff)
            rec = {"entry": entry, "name": name}
            try:
                fno, ln = self.pcval(pcfile), self.pcval(pcln)
                if fno is not None and fno >= 0:
                    fo2, = struct.unpack_from("<I", d, o + self.cuoff + 4 * (cu + fno))
                    if fo2 != 0xFFFFFFFF:
                        rec["file"], rec["line"] = self.cstr(self.fileoff + fo2), ln
            except (struct.error, IndexError):
                pass
            out.append(rec)
        return out


def classify(name, modpath):
    """-> user | std | dependency. Package = text before the first '.' after the last '/'."""
    name = name.split("[")[0]
    pkg = name[:name.find(".", name.rfind("/") + 1)] if "." in name[name.rfind("/") + 1:] else name
    if pkg == "main" or pkg.startswith("main_") or (modpath and (pkg == modpath or pkg.startswith(modpath + "/"))):
        return "user", pkg
    first = pkg.split("/")[0]
    if first == "vendor":
        return "std", pkg
    if "." in first:
        return "dependency", pkg
    return "std", pkg


_TAG = re.compile(rb'((?:[A-Za-z_][\w-]*:"[^"\x00]*"[ ]?)+)')


def _types(d, strings):
    """best effort: struct tags with their field names from rtype name encodings (flag,len,name,len,tag) and 'main.' type names (length-prefixed) -- heuristic, flagged partial"""
    tags, seen = [], set()
    for m in _TAG.finditer(d):
        tag = m.group(1).rstrip(b" ")
        p = m.start()
        if p < 4 or d[p - 1] != len(tag) or len(tag) > 127:
            continue
        nm = None
        for ln in range(1, 40):
            q = p - 2 - ln       # q = name length byte, q-1 = flag byte (bit 2 = has tag), name between q+1 and p-1
            if q >= 1 and d[q] == ln and d[q - 1] & 2 and re.fullmatch(rb"[A-Za-z_]\w*", d[q + 1:p - 1]):
                nm = d[q + 1:p - 1].decode()
                break
        key = (nm, tag)
        if key not in seen:
            seen.add(key)
            tags.append({"kind": "struct_tag", "field": nm, "tag": mask_text(tag.decode("latin1")), "offset": p})
    types, seen2 = [], set()
    for m in re.finditer(rb"[\x01-\x7f]\*?(?:main|[a-z][\w./-]*)\.[A-Z_a-z]\w*(?:\[[^\]\x00]*\])?", d):
        b = m.group()
        t = b[1:]
        if b[0] == len(t) and t.startswith((b"main.", b"*main.")) and t not in seen2:
            seen2.add(t)
            types.append({"kind": "type_name", "name": t.decode(), "offset": m.start()})
    return tags, types


def go_pack(path, section="all", user_only=False, pattern="", min_len=3, with_strings=True, reveal=False, reveal_keys=None):
    """Go binary (ELF/PE; stripped OK): build info (Go version, module path, deps, -ldflags/GOOS/GOARCH/CGO flags), every function from gopclntab with file:line
    (user = main/module packages vs std vs dependency), string literals split out of the concatenated string table (data (ptr,len) tables + x86-64 lea/len code refs;
    concatenated leftovers listed as unsplit runs), struct field tags and type names (heuristic, partial). section=all|build|functions|strings|types; user_only limits
    functions to user packages; pattern is a regex on item text. Paged. Static analysis only; nothing is executed."""
    set_reveal_keys(reveal_keys)
    if section not in ("all", "build", "functions", "strings", "types"):
        raise ToolError("bad_param", "section must be all, build, functions, strings or types")
    d = read_file(path)
    img = Image(d)
    reasons, lim = list(img.notes), ["static analysis of bytes; nothing executed", "code-ref string lengths come from mov immediates: comparison widths can yield short fragments of a longer literal (via=code)", "string recovery is x86-64 code refs + data tables; other architectures only get data-table strings"]
    bi = buildinfo(img, reasons)
    pcl, funcs = None, []
    for m in _PCL.finditer(d):
        try:
            pcl = Pcln(d, m.start(), reasons)
            funcs = pcl.funcs(reasons)
            if funcs and sum(1 for f in funcs[:50] if f["name"].isprintable() and f["name"]) > 40:
                break
            pcl = None
        except (ValueError, struct.error, KeyError, IndexError):
            pcl = None
    if bi is None and pcl is None:
        raise ToolError("not_go", "no Go build info blob and no gopclntab header found", "use strings_scan / native_info; other toolchains: rust_pack")
    if pcl is None:
        reasons.append("go.pclntab.not_found: function names unavailable (header not found or unsupported layout)")
    elif not funcs:
        reasons.append("go.pclntab.empty")
    modpath = (bi or {}).get("path") or ((bi or {}).get("mod") or {}).get("path") or ""
    mp = ((bi or {}).get("mod") or {}).get("path") or modpath
    items = []
    if bi:
        items.append({"kind": "build", "key": "go_version", "value": bi["version"]})
        for k in ("path",):
            if bi.get(k): items.append({"kind": "build", "key": "main_package_path", "value": bi[k]})
        if bi["mod"]: items.append({"kind": "build", "key": "module", **bi["mod"]})
        items += [{"kind": "dep", **x} for x in bi["deps"]]
        items += [{"kind": "build_flag", "key": k, "value": mask_text(v)} for k, v in bi["build"].items()]
    ucount = {"user": 0, "std": 0, "dependency": 0}
    fitems = []
    for f in funcs:
        cls, pkg = classify(f["name"], mp)
        ucount[cls] += 1
        if user_only and cls != "user":
            continue
        fitems.append({"kind": "function", "class": cls, "package": pkg, "address": hex(f["entry"]), "name": f["name"], **({"file": f["file"], "line": f["line"]} if "file" in f else {})})
    items_f = fitems
    sitems, tags, types = [], [], []
    if with_strings and section in ("all", "strings", "types"):
        pairs, refs = data_pairs(img), code_refs(img)
        if img.arch not in ("amd64",):
            reasons.append(f"go.strings.code_refs_unsupported: architecture {img.arch}; only data-table strings")
        merged = {}
        for src, tab in (("data", pairs), ("code", refs)):
            for k, v in tab.items():
                merged.setdefault(k, set()).add(src)
        import bisect
        ents = sorted(funcs, key=lambda f: f["entry"])
        keys = [f["entry"] for f in ents]
        for (p, n) in sorted(merged):
            t = img.read(p, n).decode("utf-8", "replace")
            it = {"kind": "string", "address": hex(p), "len": n, "via": "+".join(sorted(merged[(p, n)])), "text": mask_text(t[:2000], reveal)}
            users = sorted({ents[i]["name"] for c in refs.get((p, n), [])[:50] for i in [bisect.bisect_right(keys, c) - 1] if i >= 0 and classify(ents[i]["name"], mp)[0] == "user"})
            if users:
                it["user_functions"] = users[:6]
            sitems.append(it)
        for off, b in residual_runs(img, merged.keys(), 12, 300)[:300]:
            sitems.append({"kind": "unsplit_run", "offset": off, "text": mask_text(b.decode("latin1")[:2000], reveal)})
        if len(sitems) >= 300:
            lim.append("unsplit runs capped at 300")
        if section in ("all", "types"):
            tags, types = _types(d, sitems)
            reasons.append("go.types.heuristic: type names/tags found by descriptor-shaped byte patterns, rtype graph not walked; fields of unexported-tagless structs are not listed")
    rx = re.compile(pattern, re.I) if pattern else None
    groups = {"build": [i for i in items], "functions": items_f, "strings": sorted([s for s in sitems if len(s.get("text", "")) >= int(min_len)], key=lambda s: (not s.get("user_functions"), s["kind"], s.get("address", ""), s.get("offset", 0))), "types": tags + types}
    out = [i for k, v in groups.items() if section in ("all", k) for i in v]
    if rx:
        out = [i for i in out if rx.search(" ".join(str(x) for x in i.values()))]
    data = {"go_version": (bi or {}).get("version"), "module": mp or None, "pclntab_version": pcl.ver if pcl else None, "functions": len(funcs), "by_class": ucount,
            "strings": len([s for s in sitems if s["kind"] == "string"]), "format": img.fmt, "arch": img.arch,
            "user_functions_sample": [f["name"] for f in fitems if f["class"] == "user"][:40], "user_strings": [s["text"] for s in sitems if s.get("user_functions")][:60]}
    return make_evidence("go_pack", engine={"name": "lite-go-pack", "version": "1"}, input_path=path, command=["parse buildinfo + gopclntab + string slices"],
                         params={"section": section, "user_only": user_only, "pattern": pattern, "min_len": min_len, "with_strings": with_strings},
                         summary=f"Go {data['go_version'] or '?'} module {mp or '?'}: {len(funcs)} functions ({ucount['user']} user, {ucount['dependency']} dep, {ucount['std']} std), {data['strings']} string literals", data=data, items=out,
                         partial_reasons=reasons if any(not r.startswith("image.") or True for r in reasons) and (reasons) else [], limitations=lim + reasons)


def PCL_FIND(d):
    """functions of the first valid gopclntab in raw bytes (used by native_disasm to resolve names in stripped Go binaries)"""
    for m in _PCL.finditer(d):
        try:
            fs = Pcln(d, m.start(), []).funcs([])
            if fs:
                return fs
        except (ValueError, struct.error, KeyError, IndexError):
            continue
    return []
