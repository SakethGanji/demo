"""unpack: UPX (header read + `upx -d` when installed) and NSIS installers (header parse + file list). Nothing from the target is executed."""
from __future__ import annotations
import re, shutil, struct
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
    """Header facts + decompressed header (None when not NSIS). Decompression lives in nsis.py (stored/deflate/bzip2/LZMA, solid or not)."""
    from .nsis import decompress_header
    r = decompress_header(d)
    if not r:
        return None
    method, solid, header, p, hlen = r
    i = d.find(b"\xef\xbe\xad\xdeNullsoftInst")
    flags, _, _, _, total = struct.unpack_from("<I4s12sII", d, i - 4)
    return {"flags": flags, "declared_header_size": hlen, "installer_data_size": total, "header_compression": method, "solid": solid, "header": header}


def _nsis_report(d: bytes, path):
    """-> (summary dict, list of install-script records). Records: sections, then every decoded operation in script order, then the full string table."""
    from .nsis import decode
    n = _nsis(d)
    if not n:
        return None
    out = {"installer": "NSIS", **{k: v for k, v in n.items() if k != "header"}, "script_recovered": False}
    recs, h = [], n["header"]
    if h:
        out["header_decompressed_bytes"] = len(h)
        try:
            dec = decode(h)
            out.update({k: v for k, v in dec["info"].items()}, op_counts=dec["op_counts"], decoded_operations=len(dec["ops"]), operations_note="install operations are decoded as structured records (items); the original .nsi source (comments, macros, labels) is not recoverable")
            recs = [{"kind": "section", **s} for s in dec["sections"]] + dec["ops"]
            ss = dec["strings"]
            recs += [{"kind": "strings", "first_index": k, "strings": ss[k:k + 25]} for k in range(0, len(ss), 25)]
            pick = lambda rx: [x for x in ss if re.search(rx, x)][:15]
            out["recovered_strings"] = {"paths_and_variables": pick(r"\$[A-Z_]+|\\\w+\\|^[A-Za-z]:\\"), "registry": pick(r"^(HK[A-Z_]+|Software\\|SOFTWARE\\)"), "other": [x for x in ss if len(x) > 6][:15],
                                        "note": f"{len(ss)} strings in total: all are in the items (kind=strings)"}
        except (ValueError, struct.error, IndexError) as e:
            out["decode_error"] = f"{type(e).__name__}: {e}; falling back to raw string scan"
            ss = list(dict.fromkeys(_strings(h, True) + _strings(h, False)))
            recs = [{"kind": "strings", "first_index": k, "strings": ss[k:k + 25]} for k in range(0, len(ss), 25)]
    exe = shutil.which("7z") or shutil.which("7zz")
    if exe:
        r = run_supervised([exe, "l", "-slt", "-ba", "-sccUTF-8", str(path)], timeout=60, mem_mb=1024, no_net=False)
        fl = [x.split("Path = ", 1)[1] for x in r.stdout.splitlines() if x.startswith("Path = ")]
        out["files"], out["files_total"] = fl[:200], len(fl)      # the data summary shows 200; the records below carry every file
        recs += [{"kind": "archive_files", "listed_by": "7z (contents not extracted here: use safe_extract)", "files": fl[k:k + 25]} for k in range(0, len(fl), 25)]
    return out, recs


def _strings(h: bytes, uni: bool):
    rx = re.compile(rb"(?:[\x20-\x7e]\x00){5,}" if uni else rb"[\x20-\x7e]{5,}")
    return [m.group().decode("utf-16-le" if uni else "ascii") for m in rx.finditer(h)]


def unpack(path, out=None, reveal=False, reveal_keys=None):
    """Unpack what can be unpacked safely, and say exactly what could not. UPX: `upx -d` into the cache dir when upx is installed (result path + sha256 returned;
    analyse that file instead of the stub), otherwise a header-only report (original size, method, sections) marked NOT unpacked. NSIS: the .nsi script is compiled
    away at build time and CANNOT be restored; reports header, file list (7z) and strings recovered from the decompressed script header. out=path to write the unpacked UPX file."""
    from .masking import mask_deep, set_reveal_keys, with_masked
    set_reveal_keys(reveal_keys)
    d = read_file(path)
    lim, data, unpacked = [], {}, None
    up = upx_header(d) if d[:2] == b"MZ" or d[:4] == b"\x7fELF" else None
    ns, recs = _nsis_report(d, path) or (None, []) if d[:2] == b"MZ" else (None, [])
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
        lim.append("NSIS: the original .nsi script is not stored in the installer (compiled to bytecode); it cannot be reproduced. Reported are the decoded install operations (files, registry, exec, shortcuts, uninstaller), sections and the full header string table. "
                   "Uninstall-section code lives in the generated uninstaller, not in this header; file CONTENTS are not extracted (safe_extract); `out` only applies to UPX")
    parts = [("UPX unpacked to " + unpacked["path"]) if unpacked else "UPX NOT unpacked" if up else "", f"NSIS installer ({ns.get('header_compression')}): {ns.get('decoded_operations', 0)} install operations decoded" if ns else ""]
    return make_evidence("unpack", engine={"name": "lite-packers", "version": "1", "upx": shutil.which("upx") or "not installed"}, input_path=path, command=["header parse"] + (["upx -d"] if unpacked else []),
                         params={"out": out}, summary="; ".join(x for x in parts if x), data=with_masked(mask_deep(data, reveal, skip=("path", "sha256"))), items=mask_deep(recs, reveal, skip=("path", "sha256", "kind", "root", "key", "type")) or None, limitations=lim, partial=bool(up and not unpacked))
