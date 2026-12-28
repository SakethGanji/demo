"""NSIS installer decoder: decompressed header -> readable install script records (files, registry, exec, shortcuts, uninstaller, sections).
Format knowledge: NSIS 2.x/3.x exehead/fileform.h (28-byte entries = opcode + 6 params; string table with NS_*_CODE escapes). Pure parsing, nothing executed."""
from __future__ import annotations
import bz2, lzma, re, struct, zlib

OPS = ("INVALID RET JUMP ABORT QUIT CALL UPDATETEXT SLEEP BRINGTOFRONT CHDETAILSVIEW SETFILEATTRIBUTES CREATEDIR IFFILEEXISTS SETFLAG IFFLAG GETFLAG RENAME "
       "GETFULLPATHNAME SEARCHPATH GETTEMPFILENAME EXTRACTFILE DELETEFILE MESSAGEBOX RMDIR STRLEN ASSIGNVAR STRCMP READENVSTR INTCMP INTOP INTFMT PUSHPOP FINDWINDOW "
       "SENDMESSAGE ISWINDOW GETDLGITEM SETCTLCOLORS SETBRANDINGIMAGE CREATEFONT SHOWWINDOW SHELLEXEC EXECUTE GETFILETIME GETDLLVERSION REGISTERDLL CREATESHORTCUT "
       "COPYFILES REBOOT WRITEINI READINISTR DELREG WRITEREG READREGSTR REGENUM FCLOSE FOPEN FPUTS FGETS FSEEK FINDCLOSE FINDNEXT FINDFIRST WRITEUNINSTALLER LOG "
       "SECTIONSET INSTTYPESET GETLABELADDR GETFUNCTIONADDR LOCKWINDOW").split()
ROOTS = {0x80000000: "HKCR", 0x80000001: "HKCU", 0x80000002: "HKLM", 0x80000003: "HKU", 0x80000004: "HKPD", 0x80000005: "HKCC", 0x80000006: "HKDD", 0: "SHCTX"}
REGT = {1: "REG_SZ", 2: "REG_EXPAND_SZ", 3: "REG_BINARY", 4: "REG_DWORD"}
VARS = ["$%d" % i for i in range(10)] + ["$R%d" % i for i in range(10)] + ["$CMDLINE", "$INSTDIR", "$OUTDIR", "$EXEDIR", "$LANGUAGE", "$TEMP", "$PLUGINSDIR", "$EXEPATH", "$EXEFILE", "$HWNDPARENT", "$_CLICK", "$_OUTDIR"]
SHELL = {(0x81, 0x20): "$PROGRAMFILES", (0x91, 0x35): "$COMMONFILES", (0x91, 0x34): "$COMMONFILES", (0xc1, 0x31): "$PROGRAMFILES64", (0xd1, 0x46): "$COMMONFILES64", (0x10, 0x19): "$DESKTOP", (0x24, 0x24): "$WINDIR",
         (0x25, 0x25): "$SYSDIR", (0x0b, 0x16): "$STARTMENU", (0x02, 0x17): "$SMPROGRAMS", (0x07, 0x18): "$SMSTARTUP", (0x1a, 0x1a): "$QUICKLAUNCH", (0x05, 0x2e): "$DOCUMENTS",
         (0x09, 0x09): "$SENDTO", (0x08, 0x08): "$RECENT", (0x06, 0x1f): "$FAVORITES", (0x0d, 0x35): "$MUSIC", (0x27, 0x36): "$PICTURES", (0x0e, 0x37): "$VIDEOS",
         (0x13, 0x13): "$NETHOOD", (0x14, 0x14): "$FONTS", (0x15, 0x2d): "$TEMPLATES", (0x1a, 0x23): "$APPDATA", (0x1b, 0x1b): "$PRINTHOOD", (0x20, 0x20): "$INTERNET_CACHE",
         (0x21, 0x21): "$COOKIES", (0x22, 0x22): "$HISTORY", (0x28, 0x28): "$PROFILE", (0x30, 0x2f): "$ADMINTOOLS", (0x38, 0x38): "$RESOURCES", (0x39, 0x39): "$RESOURCES_LOCALIZED",
         (0x3b, 0x3b): "$CDBURN_AREA", (0x1c, 0x23): "$LOCALAPPDATA"}


def decompress_header(d: bytes):
    """-> (method, solid, header bytes or None, offset of the first header, declared header size). Handles stored, deflate, bzip2 (NSIS variant) and LZMA, solid or not."""
    i = d.find(b"\xef\xbe\xad\xdeNullsoftInst")
    if i < 4:
        return None
    flags, _, _, hlen, total = struct.unpack_from("<I4s12sII", d, i - 4)
    p = i + 24

    def lz(blob, n):
        lc, rem = blob[0] % 9, blob[0] // 9
        f = [{"id": lzma.FILTER_LZMA1, "dict_size": struct.unpack_from("<I", blob, 1)[0], "lc": lc, "lp": rem % 5, "pb": rem // 5}]
        return lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=f).decompress(blob[5:], n)

    def bz(blob, n):    # NSIS bzip2: no 'BZh9' header, one flag byte (0x31) in place of block magic+CRC, no 'randomised' bit, no CRC -> rebuild a standard stream
        bits = "0" + "".join(f"{b:08b}" for b in blob[1:])
        bits += "0" * (-len(bits) % 8)
        std = b"BZh9\x31\x41\x59\x26\x53\x59\0\0\0\0" + int(bits, 2).to_bytes(len(bits) // 8, "big")
        for k in (n, n - 1):    # the dummy block CRC fails at the very end of a block: ask for 1 byte less when the header fills the whole block
            try:
                return bz2.BZ2Decompressor().decompress(std, k)
            except (OSError, ValueError):
                continue
        raise ValueError("bzip2 stream not decodable")

    def pick(blob, n):
        if blob[:1] == b"\x5d":
            return "lzma", lz(blob, n)
        if blob[:1] == b"\x31":
            return "bzip2", bz(blob, n)
        return "deflate", zlib.decompressobj(-15).decompress(blob, n)

    want = hlen + 4
    errs = []
    raw = struct.unpack_from("<I", d, p)[0]
    cands = []
    if raw & 0x80000000 and (raw & 0x7FFFFFFF) < len(d):    # non-solid: length word with 'compressed' flag, then the header stream
        cands.append((False, d[p + 4:p + 4 + (raw & 0x7FFFFFFF)]))
    elif raw == hlen:                                       # stored header
        return "none", False, d[p + 4:p + 4 + hlen], p, hlen
    cands.append((True, d[p:p + (16 << 20)]))              # solid: one stream for header + files; its first dword is the header length
    for solid, blob in cands:
        try:
            m, out = pick(blob, want if solid else hlen)
        except (lzma.LZMAError, OSError, ValueError, zlib.error, struct.error, IndexError) as e:
            errs.append(str(e))
            continue
        if solid:
            if len(out) < 4 or struct.unpack_from("<I", out)[0] != hlen:
                errs.append("solid stream does not start with the header length")
                continue
            out = out[4:]
        return m + (" (solid)" if solid else ""), solid, out[:hlen], p, hlen
    return "unknown (header decompression failed: " + "; ".join(errs) + ")", False, None, p, hlen


def _strtab(h, so, end, uni):
    """-> (get(offset) -> decoded string with $VAR/$SHELL escapes expanded, [(offset, string)] for the whole table). Offsets count characters."""
    cw = 2 if uni else 1
    blk = h[so:end]

    def parse(off):
        i, out = off * cw, []
        while i + cw <= len(blk):
            c = int.from_bytes(blk[i:i + cw], "little")
            i += cw
            if c == 0:
                break
            if 1 <= c <= 4 and i + 2 <= len(blk):      # NS_*_CODE + two operand bytes (7-bit packed)
                b1, b2 = blk[i], blk[i + 1]
                i += 2
                n = (b1 & 0x7F) | ((b2 & 0x7F) << 7)
                out.append({3: lambda: VARS[n] if n < len(VARS) else f"$_{n - len(VARS)}_", 2: lambda: SHELL.get((b1, b2), f"$SHELL({b1:#x},{b2:#x})"),
                            1: lambda: f"<lang {n}>", 4: lambda: chr(n)}[c]())
            else:
                out.append(chr(c) if uni else bytes([c]).decode("cp1252", "replace"))
        return "".join(out), i // cw

    get = lambda off: f"<lang string {-off - 1}>" if off < 0 else parse(off)[0]
    allstr, off = [], 0
    while off < len(blk) // cw:
        s, off2 = parse(off)
        if s:
            allstr.append((off, s))
        off = off2
    return get, allstr


def decode(h: bytes, max_strings=400):
    """Decoded header -> {'info':..., 'sections': [...], 'ops': [records], 'strings': [...], 'op_counts': {...}}. Raises ValueError when the header is not NSIS-shaped."""
    if len(h) < 68:
        raise ValueError("header too short")
    v = struct.unpack_from("<17I", h, 0)
    (so, _), (eo, ne), (sto, _), (lto, _) = (v[3], v[4]), (v[5], v[6]), (v[7], v[8]), (v[9], v[10])
    sec_o, n_sec = v[3], v[4]
    if not (68 <= sec_o <= eo <= sto <= lto <= len(h)) or ne > 100000:
        raise ValueError("block offsets inconsistent")
    z = sum(1 for k in range(1, min(64, lto - sto), 2) if h[sto + k] == 0)
    uni = z > 24
    get, allstr = _strtab(h, sto, lto, uni)
    sec_sz = (eo - sec_o) // n_sec if n_sec else 0
    secs = []
    for k in range(n_sec):
        nm, _, fl, code, csz = struct.unpack_from("<iiiii", h, sec_o + k * sec_sz)
        secs.append({"name": get(nm) or "(unnamed)", "first_entry": code, "entries": csz, "flags": fl})
    E = [struct.unpack_from("<7i", h, eo + 28 * k) for k in range(ne)]
    ops, counts, stack, outdir = [], {}, [], "$INSTDIR"
    u = lambda x: x & 0xFFFFFFFF
    for idx, (op, *p) in enumerate(E):
        name = OPS[op] if op < len(OPS) else f"OP{op}"
        sec = next((s["name"] for s in secs if s["first_entry"] <= idx < s["first_entry"] + s["entries"]), None)
        r = None
        if op == 31:                                            # PUSHPOP: p0 value/var, p1 pop flag, p2 exchange
            if not p[1] and not p[2]:
                stack.append(get(p[0]))
            elif p[1] and stack:
                stack.pop()
            continue
        if op == 11:
            if p[1] == 1:
                outdir = get(p[0])
                r = {"kind": "set_outpath", "path": outdir}
            else:
                r = {"kind": "create_dir", "path": get(p[0])}
        elif op == 20:
            nm = get(p[1])
            r = {"kind": "extract_file", "dest": nm if nm[:1] == "$" else outdir.rstrip("\\") + "\\" + nm, "name": nm, "overwrite": ["on", "off", "try", "ifnewer", "ifdiff", "lastused"][p[0] & 7] if (p[0] & 7) < 6 else p[0] & 7, "data_offset": p[2]}
            if nm.upper().startswith("$PLUGINSDIR"):
                r["kind"] = "plugin_extract"
        elif op == 51:
            t = REGT.get(p[5], f"type{p[5]}")
            data = f"<binary, data block +{p[3]}>" if p[5] == 3 else get(p[3])
            r = {"kind": "reg_write", "root": ROOTS.get(u(p[0]), hex(u(p[0]))), "key": get(p[1]), "value": get(p[2]), "type": t, "data": data}
            if re.search(r"\\Uninstall\\", r["key"], re.I):
                r["uninstall_registration"] = True
        elif op == 50:
            r = {"kind": "reg_delete", "root": ROOTS.get(u(p[1]), hex(u(p[1]))), "key": get(p[2]), "value": get(p[3]) if p[3] else None, "scope": "value" if p[3] else "key"}
        elif op == 41:
            r = {"kind": "exec", "command": get(p[0]), "wait": bool(p[2])}
        elif op == 40:
            r = {"kind": "shell_exec", "verb": get(p[0]), "file": get(p[1]), "params": get(p[2]) or None}
        elif op == 44:
            dll, fn = get(p[0]), get(p[1])
            if dll.upper().startswith("$PLUGINSDIR"):
                r = {"kind": "plugin_call", "call": re.sub(r"\.dll$", "", dll.split("\\")[-1], flags=re.I) + "::" + fn, "args": list(reversed(stack))}
            else:
                r = {"kind": "dll_call", "dll": dll, "function": fn}
        elif op == 45:
            r = {"kind": "shortcut", "link": get(p[0]), "target": get(p[1]), "params": get(p[2]) or None, "icon": get(p[3]) or None, "description": get(p[5]) or None}
        elif op == 48:
            r = {"kind": "ini_write", "file": get(p[3]), "ini_section": get(p[0]), "key": get(p[1]), "value": get(p[2])}
        elif op == 62:
            r = {"kind": "write_uninstaller", "path": get(p[0])}
        elif op == 21:
            r = {"kind": "delete_file", "path": get(p[0]), "reboot_ok": bool(p[1] & 1)}
        elif op == 23:
            r = {"kind": "rmdir", "path": get(p[0]), "recursive": bool(p[1] & 1)}
        elif op == 16:
            r = {"kind": "rename", "from": get(p[0]), "to": get(p[1])}
        elif op == 46:
            r = {"kind": "copy_files", "from": get(p[0]), "to": get(p[1])}
        if op == 44:
            stack = []
        counts[name] = counts.get(name, 0) + 1
        if r and sec is None and re.fullmatch(r"\$\w+", str(next(iter(v for k, v in r.items() if k in ("path", "dest", "from")), ""))):
            r = None        # generated retry/cleanup code outside sections (e.g. DeleteFile "$0")
        if r:
            r["section"] = sec
            r["entry"] = idx
            ops.append(r)
    return {"info": {"unicode": uni, "sections": len(secs), "entries": ne, "strings": len(allstr)}, "sections": secs, "ops": ops, "op_counts": counts,
            "strings": [s for _, s in allstr[:max_strings]]}
