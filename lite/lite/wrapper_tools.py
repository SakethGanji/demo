"""MCP/CLI tool functions over the wrapper framework (wrapfw.py) and safe extraction (safeext.py).
The wrappers spike left these as a library; each function here has an explicit signature so the registry can list it."""
from __future__ import annotations
import importlib
from .wrapfw import REGISTRY, run
from .safeext import safe_extract as _safe_extract

for _m in "archive capa floss diec ghidriff yara_ oletools mdbtools jdeps".split():
    importlib.import_module("." + _m, __package__ + ".wrappers")


def diec(path):
    """Detect It Easy: compiler / packer / protector / library identification (signature-based)."""
    return run(REGISTRY["diec"], path)


def capa(path, rules):
    """FLARE capa: capabilities (ATT&CK/MBC) of a PE/ELF/.NET file. rules = capa-rules directory (pinned)."""
    return run(REGISTRY["capa"], path, rules=rules)


def floss(path):
    """FLARE FLOSS: decoded, stack and tight strings from a PE by bounded emulation."""
    return run(REGISTRY["floss"], path)


def yara(path, rules):
    """YARA: scan a file with bank-authored rules (file or directory, hashed into the evidence)."""
    return run(REGISTRY["yara"], path, rules=rules)


def ghidriff(a, b):
    """ghidriff: release-to-release function diff of two binaries a (old) and b (new) via headless Ghidra."""
    return run(REGISTRY["ghidriff"], a, b=b)


def olevba(path):
    """oletools olevba: VBA macros and suspicious keywords in OLE/OOXML documents."""
    return run(REGISTRY["olevba"], path)


def oledir(path):
    """oletools oledir: OLE stream directory of a legacy Office/MSI file."""
    return run(REGISTRY["oledir"], path)


def mdb_tables(path):
    """mdbtools: user tables of an Access .mdb/.accdb."""
    return run(REGISTRY["mdb_tables"], path)


def mdb_schema(path):
    """mdbtools: DDL schema of an Access .mdb/.accdb."""
    return run(REGISTRY["mdb_schema"], path)


def mdb_export(path, table, limit=50):
    """mdbtools: bounded row export (limit rows, default 50) of one table; rows may contain PII."""
    return run(REGISTRY["mdb_export"], path, table=table, limit=int(limit))


def jdeps(path, classpath=""):
    """JDK jdeps: class-level dependency edges of a jar/war/class grouped by providing archive; classpath= resolves 'not found'."""
    return run(REGISTRY["jdeps"], path, classpath=classpath)


def msi_tables(path):
    """MSI: list the Windows Installer database tables (msiinfo)."""
    return run(REGISTRY["msi_tables"], path)


def msi_table(path, table):
    """MSI: rows of one installer table, e.g. CustomAction, Property, File (msiinfo export)."""
    return run(REGISTRY["msi_table"], path, table=table)


def safe_extract(path, list_only=False):
    """Safely extract MSI/NSIS/CAB/RPM/7z/OLE/zip/tar (zip-slip, symlink, bomb, nesting limits; no network, no execution). list_only=true lists only."""
    return _safe_extract(path, list_only=bool(list_only))


WRAPPER_NAMES = ["diec", "capa", "floss", "yara", "ghidriff", "olevba", "oledir", "mdb_tables", "mdb_schema", "mdb_export", "jdeps",
                 "msi_tables", "msi_table", "safe_extract"]
WRAPPERS = {n: globals()[n] for n in WRAPPER_NAMES}
