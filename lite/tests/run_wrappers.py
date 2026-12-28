"""Run every wrapper on real samples; print compact evidence and save the full budgeted views as JSON."""
import json, os, sys, time, traceback
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import importlib
for m in "archive capa floss diec ghidriff yara_ oletools mdbtools jdeps".split(): importlib.import_module("lite.wrappers." + m)
from lite.wrapfw import REGISTRY, run
from lite.safeext import safe_extract
from lite.common import page
S, E = "/home/user/spikes-wr/samples/", "/home/user/eval/"
W = "/home/user/spikes-wr/"
OUT = os.environ.get("LITE_EVIDENCE_OUT") or os.path.join(os.environ.get("LITE_HOME", "/tmp"), "evidence-samples"); os.makedirs(OUT, exist_ok=True)
CASES = [  # (label, spec, sample, params)
    ("diec ELF", "diec", E + "native/loan_O0", {}), ("diec ELF stripped O2", "diec", E + "native/loan_O2_stripped", {}),
    ("diec PE (NSIS 7-Zip)", "diec", S + "7z2409-x64.exe", {}), ("diec PE (Notepad++ NSIS)", "diec", S + "npp.8.7.1.Installer.x64.exe", {}),
    ("capa ELF", "capa", E + "native/loan_O0", {"rules": W + "capa-rules-mini"}), ("capa PE", "capa", S + "7z2409-x64.exe", {"rules": W + "capa-rules-mini"}),
    ("floss PE", "floss", S + "7z2409-x64.exe", {}), ("floss PE Notepad++ installer", "floss", S + "npp.8.7.1.Installer.x64.exe", {}),
    ("ghidriff v1 vs v2", "ghidriff", W + "gd/p_v1", {"b": W + "gd/p_v2"}),
    ("yara ELF", "yara", E + "native/loan_O0", {"rules": W + "rules/bank-spike.yar"}), ("yara PE", "yara", S + "npp.8.7.1.Installer.x64.exe", {"rules": W + "rules/bank-spike.yar"}),
    ("olevba xlsm", "olevba", S + "macro.xlsm", {}), ("olevba vbaProject.bin", "olevba", S + "vbaProject.bin", {}), ("oledir .doc", "oledir", S + "h.doc", {}),
    ("oledir MSI (OLE)", "oledir", S + "7z2409-x64.msi", {}),
    ("mdb_tables", "mdb_tables", S + "ledger.mdb", {}), ("mdb_schema", "mdb_schema", S + "ledger.mdb", {}), ("mdb_export", "mdb_export", S + "ledger.mdb", {"table": "Accounts"}),
    ("jdeps jackcess jar", "jdeps", W + "dl/jc/jackcess-4.0.8.jar", {}), ("jdeps +classpath", "jdeps", W + "dl/jc/jackcess-4.0.8.jar", {"classpath": W + "dl/jc/commons-lang3-3.14.0.jar:" + W + "dl/jc/commons-logging-1.3.0.jar"}),
    ("jdeps eval j1 jar", "jdeps", E + "heldout/managed/j1/j1-v2.jar", {}),
    ("msi_tables", "msi_tables", S + "7z2409-x64.msi", {}), ("msi Property", "msi_table", S + "7z2409-x64.msi", {"table": "Property"}),
    ("msi CustomAction (wixl-built MSI)", "msi_table", S + "legacy.msi", {"table": "CustomAction"}),
    ("msi CustomAction (7-Zip has none)", "msi_table", S + "7z2409-x64.msi", {"table": "CustomAction"}),
]
only = sys.argv[1:]
for label, spec, sample, params in CASES:
    if only and not any(o in label for o in only): continue
    t = time.time()
    try:
        e = run(REGISTRY[spec], sample, **params)
        json.dump(e, open(os.path.join(OUT, label.replace(" ", "_").replace("/", "_") + ".json"), "w"), indent=1)
        print(f"[ok  {time.time()-t:5.1f}s] {label}: {e['engine']['name']} {e['engine']['version']} | {e['summary'][:200]} | partial={e['partial']} bytes={e['bytes_returned']} paged={e['next_cursor'] is not None}")
    except Exception as ex:
        print(f"[FAIL {time.time()-t:5.1f}s] {label}: {type(ex).__name__}: {str(ex)[:300]}")

FORMATS = [("MSI (real, 7-Zip)", "7z2409-x64.msi"), ("MSI (wixl-built, custom action)", "legacy.msi"), ("CAB (gcab-built)", "sample.cab"), ("RPM (CentOS Stream 9 which)", "which-2.21-30.el9.x86_64.rpm"),
           ("7z", "sample.7z"), ("zip", "sample.zip"), ("NSIS (Notepad++ 8.7.1)", "npp.8.7.1.Installer.x64.exe"), ("7-Zip SFX exe", "7z2409-x64.exe"),
           ("OLE xls (LibreOffice)", "t.xls"), ("OLE doc (LibreOffice)", "h.doc"), ("OLE vbaProject.bin", "vbaProject.bin"), ("OOXML xlsm (zip)", "macro.xlsm"),
           ("jar (jackcess)", W + "dl/jc/jackcess-4.0.8.jar")]
print("--- safe_extract on every installer/archive format")
for label, f in FORMATS:
    if only and "FORMATS" not in only: break
    t = time.time()
    try:
        e = safe_extract(f if f.startswith("/") else S + f)
        print(f"[ok {time.time()-t:5.1f}s] {label}: backend={e['engine']['name']} {e['engine']['version']} partial={e['partial']} | {e['summary'][:110]} | bytes={e['bytes_returned']} pages={e['page']['total']}items")
    except Exception as ex:
        print(f"[FAIL] {label}: {type(ex).__name__}: {str(ex)[:200]}")
