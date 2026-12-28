"""oletools: olevba (VBA macros + suspicious keywords in OLE/OOXML/MHT) and oledir (OLE stream directory)."""
import json, re
from ..wrapfw import Spec, register, lines
from . import VBIN

def _vba(r, ctx):
    recs = json.loads(r.stdout)
    f = next((x for x in recs if x.get("type") in ("OLE", "OpenXML", "Word2003_XML", "MHT", "Text")), None)
    if not f:
        return {"summary": "no VBA container found", "items": [], "unknown": ["container"]}
    macros = [{"stream": m["ole_stream"], "file": m["vba_filename"], "code_chars": len(m["code"]), "code_head": m["code"][:300]} for m in f.get("macros", [])]
    kw = [{"type": a["type"], "keyword": a["keyword"], "why": a["description"][:120]} for a in f.get("analysis", [])]
    return {"summary": f"{f['type']}: {len(macros)} VBA module(s), {len(kw)} flagged keyword(s)", "items": macros + kw,
            "limitations": ["VBA stomping / p-code mismatch cannot be detected in this mode", "XLM (Excel 4) macros need `--xlm`-style deep run"]}

def _dir(r, ctx):
    rows = [[c.strip() for c in l.split("|")] for l in lines(r.stdout) if re.match(r"^\d+\s*\|", l)]
    items = [{"id": x[0], "status": x[1].strip("<>"), "type": x[2], "name": x[3], "size": x[8]} for x in rows if len(x) >= 9]
    return {"summary": f"{len(items)} OLE directory entries", "items": items}

register(Spec("olevba", VBIN("olevba"), ["-j", "{input}"], _vba, kinds=("ole", "zip"), license="BSD-2-Clause", ok_rc=tuple(range(0, 64)),
              version_cmd=(VBIN("python"), "-c", "import importlib.metadata as m;print(m.version('oletools'))"), version_re=r"(\d+(?:\.\d+)+)", timeout=120, mem_mb=1024, install_hint="pip install oletools"))
register(Spec("oledir", VBIN("oledir"), ["{input}"], _dir, kinds=("ole",), license="BSD-2-Clause", version_cmd=(VBIN("python"), "-c", "import importlib.metadata as m;print(m.version('oletools'))"), version_re=r"(\d+(?:\.\d+)+)",
              timeout=60, mem_mb=512, install_hint="pip install oletools"))
