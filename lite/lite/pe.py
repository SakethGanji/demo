"""PE structure reader (bytes only, never executes or loads the target): sections, imports, exports, resources/version info,
Authenticode presence, packer and compiler hints. Independent of Ghidra, so it is instant and works on packed or odd files."""
from __future__ import annotations
import datetime, re, struct
from .common import ToolError, make_evidence
from .identify import decode_machine, entropy, read_file

SUBSYS = {1: "native", 2: "windows-gui", 3: "windows-console", 5: "os2-console", 7: "posix-console", 9: "windows-ce-gui", 10: "efi-app"}
RT = {1: "CURSOR", 2: "BITMAP", 3: "ICON", 4: "MENU", 5: "DIALOG", 6: "STRING", 9: "ACCELERATOR", 10: "RCDATA", 11: "MESSAGETABLE", 12: "GROUP_CURSOR",
      14: "GROUP_ICON", 16: "VERSION", 24: "MANIFEST"}
DLLCH = {0x20: "high_entropy_va", 0x40: "aslr", 0x80: "force_integrity", 0x100: "dep_nx", 0x400: "no_seh", 0x4000: "cfg", 0x8000: "terminal_server_aware"}


class PE:
    def __init__(self, d: bytes):
        self.d = d
        if d[:2] != b"MZ" or len(d) < 0x40:
            raise ToolError("not_pe", "no MZ header")
        self.pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[self.pe:self.pe + 4] != b"PE\0\0":
            raise ToolError("not_pe", "no PE signature (DOS/NE/LE executable or corrupt)")
        self.machine, nsec, self.stamp, _, _, optsz, self.chars = struct.unpack_from("<HHIIIHH", d, self.pe + 4)
        o = self.opt = self.pe + 24
        self.plus = struct.unpack_from("<H", d, o)[0] == 0x20B
        self.entry_rva = struct.unpack_from("<I", d, o + 16)[0]
        self.image_base = struct.unpack_from("<Q" if self.plus else "<I", d, o + (24 if self.plus else 28))[0]
        self.subsystem, self.dllch = struct.unpack_from("<HH", d, o + 68)
        nd = struct.unpack_from("<I", d, o + (108 if self.plus else 92))[0]
        dd = o + (112 if self.plus else 96)
        self.dirs = [struct.unpack_from("<II", d, dd + 8 * i) if i < nd and dd + 8 * i + 8 <= len(d) else (0, 0) for i in range(16)]
        self.secs, st, self.issues = [], o + optsz, []   # issues: machine-readable damage/cap notes -> partial_reasons
        for i in range(nsec):
            if st + 40 * i + 40 > len(d):
                self.issues.append(f"pe.section_table.truncated: declared {nsec} sections, readable {i}")
                break
            nm, vs, va, rs, raw, _, _, _, _, ch = struct.unpack_from("<8sIIIIIIHHI", d, st + 40 * i)
            self.secs.append(dict(name=nm.rstrip(b"\0").decode("latin1"), va=va, vsize=vs, raw=raw, rsize=rs, ch=ch))

    def dir_check(self, name, i):
        """None when data directory i is absent or fully inside the file; else a reason with declared vs readable bytes."""
        rva, size = self.dirs[i]
        if not rva:
            return None
        raw = next((rva - s["va"] + s["raw"] for s in self.secs if s["va"] <= rva < s["va"] + max(s["vsize"], s["rsize"])), None)
        if raw is None:
            return f"pe.{name}.unreadable: directory RVA 0x{rva:x} (declared {size} bytes) maps to no section"
        have = max(0, min(size, len(self.d) - raw))
        if have < size or raw >= len(self.d):
            return f"pe.{name}.unreadable: directory declared {size} bytes at file offset {raw}, readable {have} (file is {len(self.d)} bytes)"
        return None

    def off(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["rsize"]):
                o = rva - s["va"] + s["raw"]
                return o if o < len(self.d) else None
        return None

    def cstr(self, rva):
        o = self.off(rva)
        return None if o is None else self.d[o:self.d.index(b"\0", o)].decode("latin1")

    def imports(self, directory=1, delay=False):
        out, (rva, _) = [], self.dirs[directory]
        o, step, w = self.off(rva) if rva else None, (32 if delay else 20), (8 if self.plus else 4)
        while o is not None and len(out) < 500:
            if o + step > len(self.d):
                self.issues.append(f"pe.{'delay_imports' if delay else 'imports'}.truncated: table runs past end of file: declared ~{max(0, self.dirs[directory][1] // step - 1)} DLLs, read {len(out)}")
                break
            f = struct.unpack_from("<8I" if delay else "<5I", self.d, o)
            name_rva, thunk = (f[1], f[4]) if delay else (f[3], f[0] or f[4])
            if not name_rva:
                break
            t, fns = self.off(thunk), []
            while t is not None and len(fns) < 4000:
                if t + w > len(self.d):
                    self.issues.append(f"pe.imports.truncated: thunk table of {self.cstr(name_rva) or '?'} runs past end of file after {len(fns)} functions")
                    break
                v = struct.unpack_from("<Q" if self.plus else "<I", self.d, t)[0]
                if v == 0:
                    break
                if v >> (w * 8 - 1):
                    fns.append(f"#{v & 0xFFFF}")
                else:
                    fns.append(self.cstr(v + 2) or "?")
                t += w
            out.append({"dll": self.cstr(name_rva), "functions": fns, **({"delay_load": True} if delay else {})})
            o += step
        if len(out) >= 500 or any(len(x["functions"]) >= 4000 for x in out):
            self.issues.append("pe.imports.capped: at most 500 DLLs / 4000 functions per DLL are read")
        return out

    def exports(self):
        rva, size = self.dirs[0]
        o = self.off(rva) if rva else None
        if o is None:
            return None
        name, base, nfun, nnames, afun, anames, aords = struct.unpack_from("<IIIIIII", self.d, o + 12)
        if nfun > 20000 or nnames > 20000:
            self.issues.append(f"pe.exports.capped: declared {nfun} functions / {nnames} names, at most 20000 each are read")
        ents = {}
        for i in range(min(nfun, 20000)):
            r = struct.unpack_from("<I", self.d, self.off(afun) + 4 * i)[0]
            if r:
                fwd = self.cstr(r) if rva <= r < rva + size else None
                ents[i] = {"ordinal": base + i, "rva": f"0x{r:x}", **({"forwarder": fwd} if fwd else {})}
        for i in range(min(nnames, 20000)):
            idx = struct.unpack_from("<H", self.d, self.off(aords) + 2 * i)[0]
            if idx in ents:
                ents[idx]["name"] = self.cstr(struct.unpack_from("<I", self.d, self.off(anames) + 4 * i)[0])
        return {"dll_name": self.cstr(name), "entries": sorted(ents.values(), key=lambda e: e["ordinal"])}

    def resources(self):
        rva, _ = self.dirs[2]
        base = self.off(rva) if rva else None
        if base is None:
            return None
        res, d = [], self.d

        def walk(off, level, path):
            if len(res) > 400 or level > 3:
                return
            n_named, n_id = struct.unpack_from("<HH", d, off + 12)
            for i in range(n_named + n_id):
                nm, tgt = struct.unpack_from("<II", d, off + 16 + 8 * i)
                if nm & 0x80000000:
                    p = base + (nm & 0x7FFFFFFF)
                    ident = d[p + 2:p + 2 + 2 * struct.unpack_from("<H", d, p)[0]].decode("utf-16-le", "replace")
                else:
                    ident = nm
                if tgt & 0x80000000:
                    walk(base + (tgt & 0x7FFFFFFF), level + 1, path + [ident])
                else:
                    dr, ds, cp, _ = struct.unpack_from("<IIII", d, base + tgt)
                    o = self.off(dr)
                    res.append({"type": path[0] if path else "?", "id": path[1] if len(path) > 1 else ident, "lang": ident, "size": ds,
                                "data": d[o:o + ds] if o is not None else b""})
        walk(base, 0, [])
        if len(res) > 400:
            self.issues.append("pe.resources.capped: resource walk stops after 400 entries")
        return res


def _ver_strings(b: bytes):
    """Parse VS_VERSIONINFO (wLength/wValueLength/szKey blocks, 4-byte aligned) into the fixed file version + {string: value}.
    wValueLength is honoured, so an empty string value is '' and never the bytes of the next field."""
    out, fixed = {}, None

    def blk(o):
        ln, vl, _ = struct.unpack_from("<HHH", b, o)
        e = o + 6
        while e + 2 <= len(b) and b[e:e + 2] != b"\0\0":
            e += 2
        return ln, vl, b[o + 6:e].decode("utf-16-le", "replace"), (e + 2 + 3) & ~3

    def kids(o, end, depth):
        while o + 6 <= min(end, len(b)):
            ln, vl, key, p = blk(o)
            if ln < 6:
                break
            if depth == 2:      # a String block: value is vl UTF-16 code units (0 = empty)
                out[key] = b[p:p + 2 * vl].decode("utf-16-le", "replace").split("\0")[0]
            elif depth < 2:
                kids(p, o + ln, depth + 1)
            o = (o + ln + 3) & ~3
    ln, vl, key, p = blk(0)
    if key == "VS_VERSION_INFO":
        if vl >= 52 and struct.unpack_from("<I", b, p)[0] == 0xFEEF04BD:
            ms, ls, pms, pls = struct.unpack_from("<4I", b, p + 8)
            fixed = {"file_version": f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}", "product_version": f"{pms >> 16}.{pms & 0xFFFF}.{pls >> 16}.{pls & 0xFFFF}"}
        kids((p + vl + 3) & ~3, ln, 0)
    return fixed, out


def parse(path=None, d=None):
    d = d if d is not None else read_file(path)
    p = PE(d)
    info = {**decode_machine(p.machine, {0x14c: "x86", 0x8664: "x86-64", 0x1c4: "ARMv7", 0xaa64: "ARM64", 0x1c0: "ARMv7", 0x1c2: "ARMv7 (Thumb)", 0x5064: "RISC-V64", 0x6264: "LoongArch64"}), "bits": 64 if p.plus else 32,
            "dll": bool(p.chars & 0x2000), "subsystem": SUBSYS.get(p.subsystem, str(p.subsystem)), "entry_rva": f"0x{p.entry_rva:x}",
            "image_base": hex(p.image_base), "timestamp": p.stamp,
            "timestamp_utc": (datetime.datetime.fromtimestamp(p.stamp, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if p.stamp else None), "hardening": [v for k, v in DLLCH.items() if p.dllch & k]}
    secs = [{"name": s["name"], "va": f"0x{s['va']:x}", "vsize": s["vsize"], "raw_size": s["rsize"],
             "flags": ("r" if s["ch"] & 0x40000000 else "-") + ("w" if s["ch"] & 0x80000000 else "-") + ("x" if s["ch"] & 0x20000000 else "-"),
             "entropy": round(entropy(d[s["raw"]:s["raw"] + s["rsize"]]), 2)} for s in p.secs]
    info["sections"] = secs
    hints, lim = [], []
    reasons = list(p.issues)
    for nm, di in (("exports", 0), ("imports", 1), ("resources", 2), ("delay_imports", 13)):
        r = p.dir_check(nm, di)
        if r:
            reasons.append(r)
    for s_ in p.secs:
        if s_["raw"] + s_["rsize"] > len(d):
            reasons.append(f"pe.section.truncated: {s_['name']} declares {s_['rsize']} raw bytes, readable {max(0, len(d) - s_['raw'])}")
    # --- imports / exports / resources, each isolated so a corrupt table degrades to a limitation instead of failing the tool
    imps = exps = res = None
    for nm, fn in (("imports", lambda: p.imports() + p.imports(13, True)), ("exports", p.exports), ("resources", p.resources)):
        try:
            r = fn()
            if nm == "imports": imps = r
            elif nm == "exports": exps = r
            else: res = r
        except Exception as e:  # noqa
            lim.append(f"{nm} table unreadable ({type(e).__name__}: {e}); likely corrupt or packed")
            reasons.append(f"pe.{nm}.unreadable: {type(e).__name__}")
    reasons += [x for x in p.issues if x not in reasons]
    info["partial_reasons"] = reasons
    lim += [x for x in reasons if x not in lim]    # reasons are readable as-is: "pe.imports.unreadable: directory declared N bytes ..., readable M"
    if exps:
        info["exports"] = exps
    if res is not None:
        rs = []
        for r in res:
            ty = RT.get(r["type"], r["type"]) if isinstance(r["type"], int) else r["type"]
            e = {"type": ty, "id": r["id"], "size": r["size"]}
            if ty == "VERSION":
                try:
                    fixed, strs = _ver_strings(r["data"])
                except (struct.error, IndexError):
                    fixed, strs = None, {}
                    reasons.append("pe.version_info.unreadable: VS_VERSIONINFO block truncated")
                    info["partial_reasons"] = reasons
                info["version_info"] = {"fixed": fixed, "strings": strs}
            elif ty == "STRING" and isinstance(r["id"], int):
                b, o, st = r["data"], 0, {}
                for k in range(16):
                    if o + 2 > len(b): break
                    n = struct.unpack_from("<H", b, o)[0]
                    if n: st[(r["id"] - 1) * 16 + k] = b[o + 2:o + 2 + 2 * n].decode("utf-16-le", "replace")
                    o += 2 + 2 * n
                info.setdefault("string_table", {}).update(st)
            elif ty in ("RCDATA", "MANIFEST"):
                e["preview"] = "".join(chr(c) if 32 <= c < 127 else "." for c in r["data"][:100])
            rs.append(e)
        info["resources"] = rs
    # --- Authenticode (presence only: signature validity/chain is NOT verified)
    sec_off, sec_len = p.dirs[4]
    info["authenticode"] = {"present": bool(sec_off and sec_len), "size": sec_len, "verified": False}
    if sec_off and sec_len and sec_off + 8 <= len(d):
        _, rev, ctype = struct.unpack_from("<IHH", d, sec_off)
        info["authenticode"].update(revision=hex(rev), cert_type={2: "PKCS#7 SignedData"}.get(ctype, hex(ctype)))
        m = re.search(rb"\x06\x03\x55\x04\x03[\x0c\x13]([\x00-\x7f])([\x20-\x7e]+)", d[sec_off:sec_off + sec_len])
        if m and m.group(1)[0] == len(m.group(2)):
            info["authenticode"]["first_common_name"] = m.group(2).decode()
    # --- .NET, debug info, TLS, overlay
    if p.dirs[14][0]:
        info["runtime"] = ".NET"
        hints.append(".NET assembly (CLR header present): use net_members / net_decompile / net_strings, not native_* tools")
    if p.dirs[6][0] and p.off(p.dirs[6][0]):
        o = p.off(p.dirs[6][0])
        for k in range(p.dirs[6][1] // 28):
            ty, ptr = struct.unpack_from("<I", d, o + 28 * k + 12)[0], struct.unpack_from("<I", d, o + 28 * k + 24)[0]
            if ty == 2 and ptr + 24 < len(d) and d[ptr:ptr + 4] == b"RSDS":
                info["pdb_path"] = d[ptr + 24:d.index(b"\0", ptr + 24)].decode("utf-8", "replace")
    if p.dirs[9][0]:
        info["tls_directory"] = True
        hints.append("TLS directory present: TLS callbacks run before the entry point (anti-debug/packers use this)")
    end = max((s["raw"] + s["rsize"] for s in p.secs), default=0)
    if len(d) > end + 64:
        info["overlay_bytes"] = len(d) - end
    # --- packer / compiler heuristics (hints only)
    names = [s["name"] for s in p.secs]
    packed = []
    if any(n.upper().startswith(("UPX", ".UPX")) for n in names) or b"UPX!" in d[:4096]:
        packed.append("UPX")
    for sig, nm in ((".aspack", "ASPack"), (".themida", "Themida"), (".vmp", "VMProtect"), (".mpress", "MPRESS"), ("PEC2", "PECompact"), (".enigma", "Enigma")):
        if any(n.lower().startswith(sig.lower()) for n in names):
            packed.append(nm)
    ep_sec = next((s for s in p.secs if s["va"] <= p.entry_rva < s["va"] + max(s["vsize"], s["rsize"])), None)
    nimp = sum(len(i["functions"]) for i in imps or [])
    if not packed and ((nimp and nimp <= 6 and any(f in ("LoadLibraryA", "GetProcAddress", "VirtualProtect", "LoadLibraryW") for i in imps for f in i["functions"]))
                       or (ep_sec and (ep_sec["ch"] & 0x80000000) and entropy(d[ep_sec["raw"]:ep_sec["raw"] + ep_sec["rsize"]]) > 7.2)):
        packed.append("unknown (few imports / writable-executable high-entropy entry section)")
    if packed:
        info["packed"] = packed
        hints.append("PACKED/COMPRESSED (" + ", ".join(packed) + "): Ghidra sees only the unpacker stub; unpack first (e.g. `upx -d`) or the native_* results describe the stub, not the program")
    if not packed and any(s["raw_size"] == 0 and s["vsize"] > 0x1000 and s["flags"].startswith("-w") for s in secs):
        hints.append("section with zero raw size but large virtual size: possible self-unpacking layout")
    if b"Rich" in d[:0x400]:
        hints.append("Rich header: Microsoft linker (MSVC/VB6/MASM)")
    from .identify import compiler_from_strings
    cs = compiler_from_strings(d)
    if cs:
        info["compiler_from_strings"] = cs
        hints.append("compiler (from strings): " + cs)
    if re.search(rb"GCC: \(|__mingw|mingw-w64", d[:4 << 20]):
        hints.append("MinGW-w64 (GCC) CRT markers")
    if any(n in ("CODE", "DATA", "BSS") for n in names) or re.search(rb"Embarcadero Delphi|Borland (Delphi|C\+\+)|\x07TObject|Software\\Borland\\Delphi", d[:8 << 20]):
        hints.append("Delphi / C++Builder (Borland/Embarcadero) markers: VCL runtime; names come from RTTI, not symbols")
    if re.search(rb"MSVBVM(60|50)\.DLL", d[:8 << 20], re.I):
        hints.append("Visual Basic 5/6 runtime (MSVBVM): P-code or native VB; Ghidra decompiles only native-compiled VB")
    if re.search(rb"MFC\d+u?d?\.dll", d[:8 << 20], re.I):
        hints.append("MFC runtime linked (C++ message-map style)")
    return info, imps, hints, lim


def pe_info(path, section="all"):
    """PE structure: sections (flags, entropy), imports (per DLL), exports (names/ordinals), resources (version info, string table, RCDATA),
    Authenticode PRESENCE, hardening flags, entry point RVA, subsystem, build timestamp (COFF TimeDateStamp: can be forged or zeroed by reproducible builds), packer/compiler/.NET hints.
    Reads bytes only; works without Ghidra and on packed files. section=all|sections|imports|exports|version_info|resources, or the NAME of one PE section (e.g. .text) to return only that section."""
    info, imps, hints, lim = parse(path)
    lim = lim + ["hints are heuristics from headers/strings, not proof", "Authenticode: presence/size only; signature and certificate chain are NOT verified"]
    kinds = ("all", "sections", "imports", "exports", "version_info", "resources", "string_table")
    one = None
    if section not in kinds:
        one = [s for s in info["sections"] if s["name"].lower() == section.lower()]
        if not one:
            raise ToolError("bad_param", f"section {section!r} is neither a kind ({', '.join(kinds)}) nor a section of this file", "sections: " + ", ".join(s["name"] for s in info["sections"]))
    cat = {k: v for k, v in info.items() if k in ("machine", "machine_raw", "machine_os", "machine_note", "bits", "dll", "subsystem", "entry_rva", "image_base", "timestamp", "timestamp_utc", "hardening", "packed", "runtime", "pdb_path",
                                                    "overlay_bytes", "authenticode", "compiler_from_strings")}
    if one:
        data = {"section": one[0], "entry_rva": cat["entry_rva"], "image_base": cat["image_base"]}
        return make_evidence("pe_info", engine={"name": "lite-pe-reader", "version": "1"}, input_path=path, command=["parse PE headers/tables"], params={"section": section},
                             summary=f"PE section {one[0]['name']}: va {one[0]['va']}, vsize {one[0]['vsize']}, raw {one[0]['raw_size']}, flags {one[0]['flags']}, entropy {one[0]['entropy']}",
                             data=data, limitations=lim, partial_reasons=info["partial_reasons"])
    data = {**cat, "hints": hints}
    for k in ("sections", "exports", "version_info", "string_table", "resources"):
        if k in info and section in ("all", k):
            data[k] = info[k]
    if section in ("all", "imports"):
        data["imports"] = imps
    pr = info["partial_reasons"]
    bad = lambda k: any(x.startswith(f"pe.{k}.unreadable") for x in pr)
    inc = lambda k: " (INCOMPLETE: file truncated)" if any(x.startswith(f"pe.{k}.") for x in pr) else ""
    summary = (f"PE {info['machine']} {info['subsystem']}{' DLL' if info['dll'] else ''}; "
               f"{'imports UNREADABLE' if bad('imports') else str(len(imps or [])) + ' imported DLLs' + inc('imports')}, "
               f"{'exports UNREADABLE' if bad('exports') else str(len((info.get('exports') or {}).get('entries', []))) + ' exports'}, "
               f"{'resources UNREADABLE' if bad('resources') else str(len(info.get('resources', []))) + ' resources'}; "
               f"{'SIGNED' if info['authenticode']['present'] else 'unsigned'}; {'PACKED ' + ','.join(info['packed']) if info.get('packed') else 'not packed'}"
               f"{'; .NET' if info.get('runtime') == '.NET' else ''}")
    return make_evidence("pe_info", engine={"name": "lite-pe-reader", "version": "1"}, input_path=path, command=["parse PE headers/tables"],
                         params={"section": section}, summary=summary, data=data, limitations=lim, partial_reasons=pr)
