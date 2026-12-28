"""unpack: UPX (header read + `upx -d` when installed) and NSIS installers (header parse + file list). Nothing from the target is executed."""
from __future__ import annotations
import bz2, lzma, re, shutil, struct, zlib
from pathlib import Path
from .common import ToolError, cache_dir, make_evidence, run_supervised, sha256_file
from .identify import read_file

UPX_METHODS = {2: "NRV2B-LE32", 3: "NRV2B-8", 4: "NRV2B-LE16", 5: "NRV2D-LE32", 6: "NRV2D-8", 7: "NRV2D-LE16", 8: "NRV2E-LE32", 9: "NRV2E-8", 10: "NRV2E-LE16", 14: "LZMA", 15: "deflate"}


def upx_header(d: bytes):
    """Original size and layout from the UPX pack header ('UPX!' + 32 bytes) and the UPX0/UPX1 section table; None when not UPX."""
    best = None
    for m in re.finditer(rb"UPX!", d[:1 << 22]):
        o = m.start()
        if o + 32 > len(d):
            continue
        ver, fmt, meth, lvl, ua, ca, ulen, clen, ufs = struct.unpack_from("<BBBBIIIII", d, o + 4)
        if 0 < clen < ulen < (1 << 31) and meth in UPX_METHODS:
            best = {"header_offset": o, "format_id": fmt, "method": UPX_METHODS[meth], "level": lvl, "uncompressed_len": ulen, "compressed_len": clen, "original_file_size": ufs}
            break
    vm = re.search(rb"\$Id: UPX ([\w.]+)", d[:1 << 22]) or re.search(rb"UPX (\d\.\d+)", d[:1 << 22])
    secs = []
    try:
        from .pe import PE
        p = PE(d)
        secs = [{"name": s["name"], "virtual_size": s["vsize"], "raw_size": s["rsize"]} for s in p.secs if s["name"].upper().startswith(("UPX", ".UPX"))]
        image = max((s["va"] + s["vsize"] for s in p.secs), default=0)
    except Exception:  # noqa - not a PE or damaged: header-only answer
        image = 0
    if not best and not secs:
        return None
    return {"packer": "UPX", "version": vm.group(1).decode() if vm else None, **(best or {"header": "UPX sections present but pack header not found/validated (modified UPX?)"}),
            "upx_sections": secs, "image_virtual_size": image or None}


def _nsis(d: bytes):
    i = d.find(b"\xef\xbe\xad\xdeNullsoftInst")
    if i < 4:
        return None
    flags, _, _, hlen, total = struct.unpack_from("<I4s12sII", d, i - 4)
    p = i + 24
    def lz(blob):
        props = blob[0]
        lc, rem = props % 9, props // 9
        f = [{"id": lzma.FILTER_LZMA1, "dict_size": struct.unpack_from("<I", blob, 1)[0], "lc": lc, "lp": rem % 5, "pb": rem // 5}]
        return lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=f).decompress(blob[5:], max(hlen, 1))

    method, out = "none", None
    try:
        if d[p] == 0x5D and d[p + 1:p + 5] != b"\0\0\0\0":      # solid LZMA: the stream starts right after the first header (its props byte collides with the size/flag word)
            try:
                out, method = lz(d[p:p + (8 << 20)]), "lzma (solid)"
            except (lzma.LZMAError, ValueError, struct.error):
                out = None
        if out is None:
            raw = struct.unpack_from("<I", d, p)[0]
            comp, n = bool(raw & 0x80000000), raw & 0x7FFFFFFF
            blob = d[p + 4:p + 4 + (n if not comp else min(len(d) - p - 4, 8 << 20))]
            if not comp:
                out, method = blob, "none"
            elif blob[:1] == b"\x5d":
                out, method = lz(blob), "lzma"
            elif blob[:1] == b"1":
                out, method = bz2.BZ2Decompressor().decompress(b"BZh" + blob, 8 << 20), "bzip2"
            else:
                out, method = zlib.decompressobj(-15).decompress(blob, 8 << 20), "deflate"
    except (lzma.LZMAError, OSError, ValueError, zlib.error, struct.error, IndexError) as e:
        method = f"unknown (header decompression failed: {e})"
    out = out[:hlen] if out else out
    return {"flags": flags, "declared_header_size": hlen, "installer_data_size": total, "header_compression": method, "header": out}


def _strings(h: bytes, uni: bool):
    rx = re.compile(rb"(?:[\x20-\x7e]\x00){5,}" if uni else rb"[\x20-\x7e]{5,}")
    return [m.group().decode("utf-16-le" if uni else "ascii") for m in rx.finditer(h)]


def _nsis_report(d: bytes, path):
    n = _nsis(d)
    if not n:
        return None
    out = {"installer": "NSIS", **{k: v for k, v in n.items() if k != "header"}, "script_recovered": False}
    h = n["header"]
    if h:
        ss = list(dict.fromkeys(_strings(h, True) + _strings(h, False)))
        pick = lambda rx: [s for s in ss if re.search(rx, s)][:40]
        out["header_decompressed_bytes"] = len(h)
        out["recovered_strings"] = {"paths_and_variables": pick(r"\$[A-Z_]+|\\\w+\\|^[A-Za-z]:\\"), "registry": pick(r"^(HK[A-Z_]+|Software\\|SOFTWARE\\)"),
                                    "urls": pick(r"https?://"), "files_and_misc": [s for s in ss if re.search(r"\.\w{2,4}$", s)][:40], "total_strings": len(ss)}
    exe = shutil.which("7z") or shutil.which("7zz")
    if exe:
        r = run_supervised([exe, "l", "-slt", "-ba", "-sccUTF-8", str(path)], timeout=60, mem_mb=1024, no_net=False)
        out["files"] = [x.split("Path = ", 1)[1] for x in r.stdout.splitlines() if x.startswith("Path = ")][:200]
        out["files_listed_by"] = "7z (archive handler; file contents not extracted by this tool: use safe_extract)"
    return out


def unpack(path, out=None):
    """Unpack what can be unpacked safely, and say exactly what could not. UPX: `upx -d` into the cache dir when upx is installed (result path + sha256 returned;
    analyse that file instead of the stub), otherwise a header-only report (original size, method, sections) marked NOT unpacked. NSIS: the .nsi script is compiled
    away at build time and CANNOT be restored; reports header, file list (7z) and strings recovered from the decompressed script header. out=path to write the unpacked UPX file."""
    d = read_file(path)
    lim, data, unpacked = [], {}, None
    up = upx_header(d) if d[:2] == b"MZ" or d[:4] == b"\x7fELF" else None
    ns = _nsis_report(d, path) if d[:2] == b"MZ" else None
    if not up and not ns:
        raise ToolError("nothing_to_unpack", f"{path}: no UPX pack header/sections and no NSIS installer header found", "run `identify` / `pe_info` to see packer hints; other packers are detected, not unpacked")
    if up:
        data["upx"] = up
        exe = shutil.which("upx")
        if not exe:
            lim.append("NOT UNPACKED: `upx` is not installed; only the pack header was read (original size/method above). Install upx (e.g. apt install upx-ucl) and rerun")
        else:
            dst = Path(out) if out else cache_dir("unpack", sha256_file(path)) / (Path(path).name + ".unpacked")
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.unlink(missing_ok=True)
            r = run_supervised([exe, "-d", "-q", "-o", str(dst), str(path)], timeout=120, mem_mb=2048, no_net=False)
            if r.rc == 0 and dst.is_file():
                unpacked = {"path": str(dst), "size": dst.stat().st_size, "sha256": sha256_file(dst)}
                data["unpacked"] = unpacked
                if up.get("original_file_size") and up["original_file_size"] != unpacked["size"]:
                    lim.append(f"unpacked size {unpacked['size']} differs from the size in the UPX header ({up['original_file_size']})")
            else:
                lim.append(f"NOT UNPACKED: upx -d failed (rc={r.rc}): {(r.stderr or r.stdout).strip()[-200:]}; the file may be a modified/custom UPX build or damaged")
    if ns:
        data["nsis"] = ns
        lim.append("NSIS: the original .nsi script is not stored in the installer (compiled to bytecode); it cannot be reproduced. Recovered: header facts, file list, strings")
    parts = [("UPX unpacked to " + unpacked["path"]) if unpacked else "UPX NOT unpacked" if up else "", "NSIS installer (script not recoverable; strings+files reported)" if ns else ""]
    return make_evidence("unpack", engine={"name": "lite-packers", "version": "1", "upx": shutil.which("upx") or "not installed"}, input_path=path, command=["header parse"] + (["upx -d"] if unpacked else []),
                         params={"out": out}, summary="; ".join(x for x in parts if x), data=data, limitations=lim, partial=bool(up and not unpacked))
