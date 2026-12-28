"""Detect It Easy (diec): compiler / packer / protector / library identification, JSON output."""
import json, re
from ..wrapfw import Spec, register

def _parse(r, ctx):
    i = re.search(r"^\{", r.stdout, re.M).start()   # -u prints [HEUR] log lines before the JSON; keep them as findings
    head, d = r.stdout[:i], json.loads(r.stdout[i:])
    items = [{"filetype": "heuristic", "type": "Heuristic", "name": h.strip()[:160]} for h in head.splitlines() if h.startswith("[HEUR]") and "Scan" not in h] + [{"filetype": det.get("filetype"), "type": v.get("type"), "name": v.get("name"), "version": v.get("version"), "info": v.get("info")}
             for det in d.get("detects", []) for v in det.get("values", [])]
    if not any(i["type"] not in (None, "Unknown", "Heuristic") for i in items):   # diec found nothing: fall back to compiler strings so a MinGW build is not left as "Unknown"
        from ..identify import compiler_from_strings
        cs = compiler_from_strings(open(ctx["input"], "rb").read(16 << 20))
        if cs:
            items = [i for i in items if i["type"] != "Unknown"] + [{"filetype": "PE", "type": "Compiler", "name": cs, "info": "from embedded strings (lite heuristic; diec had no signature)"}]
    packers = [i["name"] for i in items if any(t in (i["type"] or "") for t in ("Packer", "Protector", "Cryptor", "Obfuscator"))]
    return {"summary": f"{len(items)} detections: " + "; ".join(f"{i['type']}:{i['name']} {i.get('version') or ''}".strip() for i in items[:6]),
            "items": items, "limitations": ["signature-based: unknown packers/compilers are simply not reported"] + (["PACKED/PROTECTED: " + ", ".join(packers)] if packers else []),
            "unknown": [] if items else ["no signature matched"]}

register(Spec("diec", "diec", ["-j", "-u", "{input}"], _parse, license="MIT", version_argv=("--version",), version_re=r"die (\d+\.\d+)",
              timeout=120, mem_mb=1024, install_hint="release .deb from GitHub releases (horsicq/DIE-engine)"))
