"""FLARE capa: capability detection (ATT&CK/MBC) for PE/ELF/.NET. Needs a rules directory (pin it: capa-rules repo)."""
import json, os
from ..wrapfw import Spec, register, digest_dir
from . import SPIKE

def _parse(r, ctx):
    d = json.loads(r.stdout)
    items = []
    for name, rule in sorted(d["rules"].items()):
        m = rule["meta"]
        if m.get("lib"):
            continue
        items.append({"capability": name, "namespace": m.get("namespace"), "scope": m.get("scopes", {}).get("static"),
                      "attack": [f"{a['id']} {a['technique']}" for a in m.get("attack", [])], "mbc": [f"{b['id']} {b['behavior']}" for b in m.get("mbc", [])],
                      "matches": len(rule.get("matches", []))})
    a = d["meta"]["analysis"]
    return {"summary": f"{a['format']}/{a['arch']}/{a['os']}: {len(items)} capabilities matched (rules: {len(d['rules'])} hit)", "items": items,
            "limitations": [] if ctx.get("rules_complete") else ["rule set is a pinned subset; absence of a capability is NOT evidence of absence"],
            "unknown": [] if a["format"] in ("pe", "elf", "dotnet") else [a["format"]]}

register(Spec("capa", os.environ.get("LITE_CAPA", str(SPIKE / "bin/capa")), ["-j", "-q", "-r", "{rules}", "{input}"], _parse, kinds=("binary",),
              license="Apache-2.0", license_note="rules repo (capa-rules) is separate; pin its commit", timeout=300, mem_mb=4096,
              extra_version=lambda p: {"rules_sha256_16": digest_dir(p["rules"], "*.yml")}, install_hint="release zip capa-vX-linux.zip from GitHub releases"))
