"""Installer / archive formats via the safe-extraction layer: MSI, CAB, OLE, NSIS, InstallShield, RPM, 7z, zip, tar."""
import re
from ..safeext import extractor, parse_7z, parse_tar, parse_cab, parse_names
from ..wrapfw import Spec, register
from . import VBIN

_7Z = ["-y", "-bd", "-snl", "-aou", "-o{out}", "{input}"]
extractor("7z", "7z", ["l", "-slt", "-ba", "-sccUTF-8", "{input}"], parse_7z, ["x", *_7Z], ("zip", "7z", "ole", "nsis", "rar", "jar", "pe"),
          "LGPL-2.1 + unRAR restriction", "subprocess only; the unRAR licence forbids using the RAR code to re-create RAR compression",
          version_argv=("i",), version_re=r"7-Zip[^\d]*(\d+\.\d+)")
extractor("bsdtar", "bsdtar", ["-tvf", "{input}"], parse_tar, ["-xf", "{input}", "-C", "{out}", "--no-same-owner", "--no-same-permissions", "--no-xattrs"],
          ("rpm", "tar", "gz"), "BSD-2-Clause (libarchive)", "permissive; handles RPM payloads (cpio+gz/xz/zstd) and strips leading / and '..' itself",
          version_re=r"bsdtar (\d+\.\d+\.\d+)")
extractor("cabextract", "cabextract", ["-l", "{input}"], parse_cab, ["-q", "-d", "{out}", "{input}"], ("cab",),
          "GPL-2.0", "GPL: run as subprocess only, never link", version_re=r"cabextract version (\d+\.\d+)")
extractor("msiextract", "msiextract", ["-l", "{input}"], parse_names, ["-C", "{out}", "{input}"], ("msi",),
          "GPL-2.0+ / LGPL-2.1+ (msitools)", "GPL utilities: subprocess only; libmsi is LGPL", version_re=r"(\d+\.\d+)")
extractor("unshield", "unshield", ["l", "{input}"], parse_names, ["-d", "{out}", "x", "{input}"], ("ishield",),
          "MIT", "permissive", version_argv=("-V",), version_re=r"(\d+\.\d+\.\d+)")

def _msi_tables(r, ctx):
    names = r.stdout.split()
    return {"summary": f"{len(names)} MSI tables", "items": [{"table": n, "custom_action_table": n == "CustomAction"} for n in names]}
register(Spec("msi_tables", "msiinfo", ["tables", "{input}"], _msi_tables, kinds=("msi",), license="GPL-2.0+ (msitools)",
              license_note="subprocess only", version_argv=("--version",), version_re=r"(\d+\.\d+)"))

def _msi_table(r, ctx):
    rows = [l.split("\t") for l in r.stdout.splitlines()]
    if len(rows) < 3:   # msiinfo exits 1 when the table does not exist in this MSI (e.g. no CustomAction table)
        return {"summary": f"table {ctx['table']!r} missing or empty", "items": [], "unknown": [ctx["table"]]}
    cols = rows[0]
    items = [dict(zip(cols, row)) for row in rows[3:]]   # rows 0-2 = column names, types, table+key
    return {"summary": f"{ctx['table']}: {len(items)} rows ({', '.join(cols)})", "items": items}
register(Spec("msi_table", "msiinfo", ["export", "{input}", "{table}"], _msi_table, kinds=("msi",), license="GPL-2.0+ (msitools)", ok_rc=(0, 1),
              license_note="subprocess only", version_argv=("--version",), version_re=r"(\d+\.\d+)"))
