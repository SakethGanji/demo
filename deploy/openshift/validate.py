#!/usr/bin/env python3
"""YAML parse + Containerfile sanity only. Does not build or contact a cluster."""
import sys, re, pathlib, yaml
d = pathlib.Path(__file__).parent
bad = 0
for f in ("manifests.yaml", "job-verify.yaml"):
    try:
        docs = [x for x in yaml.safe_load_all((d / f).read_text()) if x]
        for x in docs:
            assert "kind" in x and "apiVersion" in x, "missing kind/apiVersion"
        print(f"ok  {f}: {len(docs)} docs: " + ",".join(x["kind"] for x in docs))
    except Exception as e:
        print(f"FAIL {f}: {e}"); bad += 1
c = (d / "Containerfile").read_text()
checks = {
    "multi-stage (>=3 FROM)": len(re.findall(r"^FROM ", c, re.M)) >= 3,
    "non-root final USER": bool(re.search(r"^USER (?!0\b)\S+", c.strip().split("\n")[-6:][0] if False else c, re.M)) and re.findall(r"^USER (\S+)", c, re.M)[-1] != "0",
    "checksum placeholders present": "TODO_FILL_ME" in c,
    "LITE_HOME set": "LITE_HOME=" in c,
    "group-0 writable": "chgrp -R 0" in c and "g=u" in c,
    "ENTRYPOINT": "ENTRYPOINT" in c,
    "no obvious secrets": not re.search(r"(password|token|secret)\s*=\s*\S+", c, re.I),
}
for k, v in checks.items():
    print(("ok  " if v else "FAIL ") + k); bad += (not v)
sys.exit(1 if bad else 0)
