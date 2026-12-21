"""ghidriff: release-to-release function diff over headless Ghidra (needs GHIDRA_INSTALL_DIR + JDK 21+)."""
import json, os
from pathlib import Path
from ..wrapfw import Spec, register
from . import VBIN

def _parse(r, ctx):
    js = next(Path(ctx["out"]).rglob("*.ghidriff.json"), None)
    if not js:
        return {"summary": "ghidriff produced no JSON", "partial": True, "text": r.stderr[-1500:]}
    d = json.loads(js.read_text()); f = d["functions"]; st = d["stats"]
    items = [{"change": "modified", "name": m["new"]["name"], "old_name": m["old"]["name"], "diff_kind": m.get("diff_type"), "similarity": m.get("ratio"),
              "diff": m["diff"][:1500]} for m in f["modified"]]
    items += [{"change": "added", "name": a["name"]} for a in f["added"]] + [{"change": "deleted", "name": a["name"]} for a in f["deleted"]]
    return {"summary": f"{st['modified_funcs_len']} modified, {st['added_funcs_len']} added, {st['deleted_funcs_len']} deleted functions "
            f"({st['diff_time']:.1f}s)", "items": items, "limitations": ["decompiler-text diff: compiler/optimiser changes show up as modifications"]}

register(Spec("ghidriff", VBIN("ghidriff"), ["-o", "{out}/o", "-p", "{out}/proj", "--no-symbols", "{input}", "{b}"], _parse, kinds=("binary",),
              license="GPL-3.0 (PyPI metadata; doc 11 said Apache-2.0)", license_note="GPLv3: subprocess only, never import; drives Ghidra (Apache-2.0)", outdir=True, inputs2=("b",), timeout=900, mem_mb=8192,
              version_cmd=(VBIN("python"), "-c", "import importlib.metadata as m;print(m.version('ghidriff'))"), version_re=r"(\d+(?:\.\d+)+)", env={"GHIDRA_INSTALL_DIR": os.environ.get("LITE_GHIDRA_DIR", "/home/user/tools/ghidra/ghidra_12.2_DEV"),
              "JAVA_HOME": os.environ.get("LITE_GHIDRA_JAVA", "/home/user/tools/jdk")}, install_hint="pip install ghidriff"))
