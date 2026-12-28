"""YARA: bank-authored signatures. Rules file/dir is user data and is hashed into the evidence."""
import re
from ..wrapfw import Spec, register, digest_dir

def _parse(r, ctx):
    items, cur = [], None
    for l in r.stdout.splitlines():
        m = re.match(r"^(\w+) (?:\[(.*?)\] )?(\S.*)$", l)
        if m and not l.startswith("0x"):
            cur = {"rule": m.group(1), "meta": m.group(2), "strings": []}; items.append(cur)
        elif l.startswith("0x") and cur and len(cur["strings"]) < 20:
            cur["strings"].append(l[:120])
    return {"summary": f"{len(items)} rule(s) matched: " + ", ".join(i["rule"] for i in items[:8]), "items": items,
            "limitations": ["a non-match proves only that THESE rules did not match"]}

register(Spec("yara", "yara", ["-s", "-m", "-g", "{rules}", "{input}"], _parse, license="BSD-3-Clause", version_argv=("--version",),
              timeout=120, mem_mb=1024, extra_version=lambda p: {"rules_sha256_16": digest_dir(p["rules"], "*.yar*")}, install_hint="apt install yara"))
