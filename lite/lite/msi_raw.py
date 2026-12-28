"""msi_dump: read a Windows Installer (.msi) database straight from the OLE2 compound-file bytes: no msitools, nothing executed. Decodes the MSI stream-name
encoding, the string pool, _Tables/_Columns, every table (column-major row storage), SummaryInformation, and the embedded cabinet's file list (headers only)."""
from __future__ import annotations
import struct
from pathlib import Path
from .common import ToolError, make_evidence
from .trackb_common import mask_kv

B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._"
KEY_TABLES = ("Property", "Directory", "Component", "File", "Registry", "Shortcut", "CustomAction", "ServiceInstall", "ServiceControl", "Feature", "FeatureComponents", "Condition", "LaunchCondition",
              "InstallExecuteSequence", "InstallUISequence", "Media", "Upgrade", "Environment", "RemoveFile", "CreateFolder", "IniFile", "Extension", "ProgId", "Class", "Binary", "Icon")
CA_TYPES = {1: "dll (binary stream)", 2: "exe (binary stream)", 5: "jscript (binary stream)", 6: "vbscript (binary stream)", 17: "dll (installed file)", 18: "exe (installed file)", 19: "error message",
            21: "jscript (installed file)", 22: "vbscript (installed file)", 34: "exe (working dir = Target directory)", 35: "set directory", 37: "jscript (inline text)", 38: "vbscript (inline text)",
            50: "exe (command from property)", 51: "set property", 53: "jscript (property)", 54: "vbscript (property)"}


def decode_name(s):
    out = []
    for c in s:
        o = ord(c)
        if 0x3800 <= o < 0x4800:
            o -= 0x3800
            out += [B64[o & 0x3F], B64[o >> 6]]
        elif 0x4800 <= o < 0x4840:
            out.append(B64[o - 0x4800])
        else:
            out.append(c)
    return "".join(out)


class OLE:
    def __init__(self, data):
        if data[:8] != bytes.fromhex("d0cf11e0a1b11ae1"):
            raise ToolError("wrong_input_type", "not an OLE2 compound file (an .msi database starts with D0CF11E0A1B11AE1)")
        self.d = data
        ss, ms = struct.unpack_from("<HH", data, 30)
        self.ss, self.ms = 1 << ss, 1 << ms
        nfat = struct.unpack_from("<I", data, 44)[0]
        fdir = struct.unpack_from("<I", data, 48)[0]
        cutoff = struct.unpack_from("<I", data, 56)[0]
        fmini, nmini, fdif, ndif = struct.unpack_from("<IIII", data, 60)
        difat = list(struct.unpack_from("<109I", data, 76))
        s = fdif
        for _ in range(min(ndif, 4096)):
            if s >= 0xFFFFFFF0:
                break
            v = struct.unpack_from(f"<{self.ss // 4}I", data, self.off(s))
            difat += v[:-1]
            s = v[-1]
        self.fat = []
        for s in difat[:nfat]:
            if s < 0xFFFFFFF0:
                self.fat += struct.unpack_from(f"<{self.ss // 4}I", data, self.off(s))
        self.cutoff = cutoff
        dirdata = self.chain(fdir)
        self.entries = []
        for i in range(0, len(dirdata) - 127, 128):
            e = dirdata[i:i + 128]
            nl = struct.unpack_from("<H", e, 64)[0]
            typ = e[66]
            if typ == 0:
                continue
            self.entries.append({"name": e[:max(nl - 2, 0)].decode("utf-16-le", "replace"), "type": typ, "start": struct.unpack_from("<I", e, 116)[0], "size": struct.unpack_from("<Q", e, 120)[0] & 0xFFFFFFFF})
        root = next((e for e in self.entries if e["type"] == 5), None)
        self.ministream = self.chain(root["start"], root["size"]) if root else b""
        self.minifat = []
        if nmini:
            md = self.chain(fmini)
            self.minifat = list(struct.unpack_from(f"<{len(md) // 4}I", md, 0))

    def off(self, s):
        return 512 + s * self.ss if self.ss == 512 else self.ss + s * self.ss

    def chain(self, s, size=None):
        out, seen = [], set()
        while s < 0xFFFFFFF0 and s not in seen and s < len(self.fat) and len(out) < 1 << 20:
            seen.add(s)
            o = self.off(s)
            out.append(self.d[o:o + self.ss])
            s = self.fat[s]
        b = b"".join(out)
        return b[:size] if size is not None else b

    def read(self, e):
        if e["size"] < self.cutoff and e["type"] == 2:
            out, s, seen = [], e["start"], set()
            while s < 0xFFFFFFF0 and s not in seen and s < len(self.minifat):
                seen.add(s)
                out.append(self.ministream[s * self.ms:(s + 1) * self.ms])
                s = self.minifat[s]
            return b"".join(out)[:e["size"]]
        return self.chain(e["start"], e["size"])


def _strings(pool, data):
    cp, flags = struct.unpack_from("<HH", pool, 0)
    long_refs = bool(flags & 0x8000)
    enc = {0: "cp1252", 65001: "utf-8"}.get(cp, f"cp{cp}")
    try:
        "".encode(enc)
    except LookupError:
        enc = "cp1252"
    strs, pos, i = [None], 0, 4
    while i + 4 <= len(pool):
        size, refs = struct.unpack_from("<HH", pool, i)
        i += 4
        if size == 0 and refs != 0 and i + 4 <= len(pool):      # long string: real length in the next entry
            size = (refs << 16) | struct.unpack_from("<H", pool, i)[0]
            i += 4
            refs = 1
        strs.append(data[pos:pos + size].decode(enc, "replace") if refs or size else "")
        pos += size
    return strs, 3 if long_refs else 2


def _sumprops(b):
    out = {}
    try:
        _, _, _, _, nsec = struct.unpack_from("<HHIHx", b, 0)[:0] or (0, 0, 0, 0, struct.unpack_from("<I", b, 24)[0])
        off = struct.unpack_from("<I", b, 44)[0]
        n = struct.unpack_from("<I", b, off + 4)[0]
        names = {1: "codepage", 2: "title", 3: "subject", 4: "author", 5: "keywords", 6: "comments", 7: "template", 8: "last_author", 9: "revision_number(package_code)", 12: "created", 13: "saved",
                 14: "page_count(installer_version)", 15: "word_count(source_flags)", 18: "creating_application", 19: "security"}
        for k in range(min(n, 40)):
            pid, po = struct.unpack_from("<II", b, off + 8 + k * 8)
            t = struct.unpack_from("<I", b, off + po)[0]
            if t == 30:
                ln = struct.unpack_from("<I", b, off + po + 4)[0]
                v = b[off + po + 8:off + po + 8 + ln].split(b"\0")[0].decode("cp1252", "replace")
            elif t in (2, 18):
                v = struct.unpack_from("<h", b, off + po + 4)[0]
            elif t in (3, 19):
                v = struct.unpack_from("<i", b, off + po + 4)[0]
            elif t == 64:
                ft = struct.unpack_from("<Q", b, off + po + 4)[0]
                v = None if ft == 0 else __import__("datetime").datetime(1601, 1, 1) + __import__("datetime").timedelta(microseconds=ft // 10)
                v = v.isoformat() if v else None
            else:
                continue
            if pid in names:
                out[names[pid]] = v
    except (struct.error, ValueError, OverflowError):
        out["_partial"] = True
    return out


def _cab_list(b):
    if b[:4] != b"MSCF":
        return None
    try:
        total, = struct.unpack_from("<I", b, 8)
        coff, = struct.unpack_from("<I", b, 16)
        nfold, nfiles, flags = struct.unpack_from("<HHH", b, 26)
        comp, rsv = [], (struct.unpack_from("<H", b, 36)[0], b[38]) if flags & 4 else (0, 0)
        p = 36 + (4 + rsv[0] if flags & 4 else 0)
        if flags & 3:
            return {"cabinet_bytes": total, "files": [], "note": "multi-cabinet chain (prev/next set): file list not read"}
        for k in range(nfold):
            comp.append(struct.unpack_from("<H", b, p + (8 + rsv[1]) * k + 6)[0] & 0xF)
        files, q = [], coff
        for _ in range(nfiles):
            sz, uoff, fi, _d, _t, at = struct.unpack_from("<IIHHHH", b, q)
            e = b.index(b"\0", q + 16)
            files.append({"name": b[q + 16:e].decode("cp437", "replace"), "size": sz, "folder": fi})
            q = e + 1
        return {"cabinet_bytes": total, "folders": nfold, "compression": [{0: "none", 1: "MSZIP", 2: "quantum", 3: "LZX"}.get(c, str(c)) for c in comp[:4]], "files": files}
    except (struct.error, ValueError):
        return {"error": "cabinet header unreadable", "files": []}


def msi_dump(path, tables="", include_empty=False, reveal=False, budget=8192):
    """Windows Installer database (.msi) read from raw OLE bytes (no msitools): SummaryInformation (package code, platform/languages, installer version), every table with typed columns and rows (all non-empty tables by default; tables=Property,File,... filters; include_empty=true lists empty ones with columns), File rows with their resolved install path (Component -> Directory chain), CustomAction rows with the decoded action type, and the embedded cabinet's file list (names/sizes) or the external cabinet name from Media. Credential-like Property values are masked unless reveal=true."""
    p = Path(path)
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file")
    ole = OLE(p.read_bytes())
    streams = {e["name"]: e for e in ole.entries if e["type"] == 2}
    byname = {decode_name(k[1:]) if k[:1] == "\u4840" else None: v for k, v in streams.items() if k[:1] == "\u4840"}
    raw_names = {decode_name(k): v for k, v in streams.items() if k[:1] != "\u4840"}
    if "_StringPool" not in byname or "_StringData" not in byname:
        raise ToolError("not_msi", "no _StringPool/_StringData streams: this OLE file is not an MSI database (it may be an MST/MSP or an Office document)")
    strs, sw = _strings(ole.read(byname["_StringPool"]), ole.read(byname["_StringData"]))
    s_ = lambda i: strs[i] if 0 < i < len(strs) else None

    def rows_of(name, cols):
        st = byname.get(name)
        if not st:
            return []
        b = ole.read(st)
        widths = []
        for c in cols:
            widths.append(sw if c["string"] or c["binary"] else (4 if c["size"] == 4 else 2))
        rw = sum(widths) or 1
        n = len(b) // rw
        data, off = [[None] * len(cols) for _ in range(n)], 0
        for ci, c in enumerate(cols):
            w = widths[ci]
            for r in range(n):
                raw = int.from_bytes(b[off:off + w], "little")
                off += w
                data[r][ci] = (s_(raw) if raw else None) if c["string"] else ((f"<binary stream {name}.{{key}}>" if raw else None) if c["binary"] else (None if raw == 0 else raw - (0x8000 if w == 2 else 0x80000000)))
        return data
    colmeta = [{"name": "Table", "string": True, "binary": False, "size": 0}, {"name": "Number", "string": False, "binary": False, "size": 2}, {"name": "Name", "string": True, "binary": False, "size": 0}, {"name": "Type", "string": False, "binary": False, "size": 2}]
    schema = {}
    for t, num, nm, ty in rows_of("_Columns", colmeta):
        schema.setdefault(t, []).append((num, {"name": nm, "string": bool(ty & 0x800 and ty & 0x400), "binary": bool(ty & 0x800 and not ty & 0x400), "size": ty & 0xFF, "key": bool(ty & 0x2000), "nullable": bool(ty & 0x1000), "localizable": bool(ty & 0x200)}))
    names = [r[0] for r in rows_of("_Tables", [{"name": "Name", "string": True, "binary": False, "size": 0}])]
    cols = {t: [c for _, c in sorted(v, key=lambda x: x[0])] for t, v in schema.items()}
    allrows = {}
    for t in names:
        cs = cols.get(t) or []
        allrows[t] = rows_of(t, cs) if cs else []
    want = {x.strip().lower() for x in tables.split(",") if x.strip()}
    items = [{"kind": "index", "file": p.name, "tables": [{"table": t, "rows": len(allrows[t]), "columns": len(cols.get(t, []))} for t in names], "empty_tables": [t for t in names if not allrows[t]],
              "string_pool": {"strings": len(strs) - 1, "ref_width": sw}}]
    ss = streams.get("\x05SummaryInformation")
    if ss:
        items.append({"kind": "summary_information", **_sumprops(ole.read(ss))})
    # directory / file paths
    drows = {r[0]: r for r in allrows.get("Directory", [])}

    def dpath(d, depth=0):
        r = drows.get(d)
        if not r or depth > 20:
            return d or ""
        nm = (r[2] or "").split(":")[0].split("|")[-1]
        return "\\".join(x for x in ((dpath(r[1], depth + 1) if r[1] and r[1] != d else ""), "" if nm == "." else nm) if x)
    comp = {r[0]: r for r in allrows.get("Component", [])}
    media_cab = [r for r in allrows.get("Media", [])]
    for t in names:
        if want and t.lower() not in want:
            continue
        if not allrows[t] and not (include_empty or want):
            continue
        cs = cols.get(t, [])
        rows = []
        for r in allrows[t]:
            d = {c["name"]: mask_kv(c["name"] + ("_" + str(r[0]) if t == "Property" else ""), v, reveal) if t != "Property" else v for c, v in zip(cs, r)}
            if t == "Property" and r[0] and isinstance(r[1], str):
                d["Value"] = mask_kv(r[0], r[1], reveal)
            if t == "File" and r[1] in comp:
                d["install_path"] = (dpath(comp[r[1]][2]) + "\\" + (r[2] or "").split("|")[-1]).strip("\\")
            if t == "CustomAction" and isinstance(r[1], int):
                d["action_type"] = CA_TYPES.get(r[1] & 0x3F, f"base {r[1] & 0x3F}")
                d["flags"] = [n for bit, n in ((0x40, "continue-on-error"), (0x80, "async"), (0x100, "first-sequence"), (0x200, "once-per-process"), (0x400, "deferred(in-script)"), (0x800, "rollback/no-impersonate-commit"), (0x2000, "no-impersonate")) if r[1] & bit]
            for k, v in list(d.items()):
                if isinstance(v, str) and v.startswith("<binary stream"):
                    d[k] = v.replace("{key}", str(r[0]))
            rows.append(d)
        meta = [{"name": c["name"], "type": "string" if c["string"] else "binary" if c["binary"] else f"int{8 * c['size']}", **({"key": True} if c["key"] else {}), **({"nullable": True} if c["nullable"] else {})} for c in cs]
        for i in range(0, max(len(rows), 1), 40):
            items.append({"kind": "table", "table": t, "total_rows": len(rows), "columns": meta if i == 0 else None, "first_row": i + 1, "rows": rows[i:i + 40]})
    if not want or "media" in want or "cabinet" in want:
        cabs = []
        for r in media_cab:
            cab = r[3] if len(r) > 3 else None
            if not cab:
                continue
            emb = cab.startswith("#")
            nm = cab[1:] if emb else cab
            ent = raw_names.get(nm) if emb else None
            cabs.append({"media_id": r[0], "last_sequence": r[1], "cabinet": cab, "embedded": emb, "stream_bytes": ent["size"] if ent else None,
                         **({"contents": _cab_list(ole.read(ent))} if ent else {"note": "external cabinet: shipped next to the .msi, not in this file"})})
        if cabs:
            items.append({"kind": "cabinets", "cabinets": cabs})
    binaries = {k: v["size"] for k, v in raw_names.items() if k.startswith(("Binary.", "Icon."))}
    if binaries:
        items.append({"kind": "binary_streams", "streams": binaries, "note": "bytes not extracted; use safe_extract / msiextract to unpack"})
    return make_evidence("msi_dump", engine={"name": "lite-msi-raw", "version": "1"}, input_path=path, command=["parse OLE2 + MSI string pool"], params={"tables": tables, "include_empty": include_empty, "reveal": reveal},
                         summary=f"{p.name}: {len(names)} tables ({sum(1 for t in names if allrows[t])} non-empty), {len(strs) - 1} pool strings",
                         items=items, limitations=["read from raw OLE2 bytes; transforms (.mst) and patches are not applied", "binary streams and cabinet file contents are not extracted (cabinet file list only)",
                                                   "Property values of credential-like names are masked" if not reveal else "reveal=true: no value masked"], partial=False, unknown=[], budget=int(budget))
