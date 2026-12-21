"""jdeps (JDK, GPLv2+CPE): class-level dependency edges of a jar/war/class, grouped by providing archive/module; flags 'not found'."""
import os, re
from collections import defaultdict
from ..wrapfw import Spec, register

def _parse(r, ctx):
    by, missing = defaultdict(lambda: {"edges": 0, "examples": []}), set()
    for l in r.stdout.splitlines():
        m = re.match(r"^\s{3}(\S+)\s+->\s+(\S+)\s+(.+)$", l)
        if m:
            g = by[m.group(3).strip()]; g["edges"] += 1
            if len(g["examples"]) < 3: g["examples"].append(f"{m.group(1)} -> {m.group(2)}")
            if m.group(3).strip() == "not found": missing.add(m.group(2).rsplit(".", 1)[0])
    items = [{"provided_by": k, **v} for k, v in sorted(by.items(), key=lambda kv: -kv[1]["edges"])]
    return {"summary": f"{len(items)} dependency providers; {len(missing)} unresolved package(s) (put their jars on --class-path to resolve)", "items": items,
            "limitations": ["static references only: reflection / ServiceLoader / Class.forName targets are invisible"],
            "unknown": sorted(missing)[:40]}

register(Spec("jdeps", os.environ.get("LITE_JDEPS", "jdeps"), ["-verbose:class", "--multi-release", "base", ("classpath", "--class-path"), ("classpath", "{classpath}"), "{input}"],
              _parse, kinds=("jar", "class", "zip"), license="GPL-2.0 with Classpath Exception (OpenJDK)", license_note="JDK tool, subprocess only", version_argv=("--version",),
              version_re=r"(\d+(?:\.\d+)+)", timeout=120, mem_mb=2048, install_hint="JDK 17+ bin/jdeps"))
