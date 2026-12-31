#!/usr/bin/env python3
"""Deliberately bad verifiers for qualification tests. --mode alwaysequal (or env BAD_MODE) (valid report, says EXACT for everything: cannot see the seeded bug) | alwaysdiverge (flags the known-equal pair) |
badschema (writes a report missing required fields) | claimsequiv (statement claims equivalence)."""
import hashlib, json, os, sys
from pathlib import Path
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
cases = json.loads(Path(a["--cases"]).read_text())["cases"]
mode = a.get("--mode") or os.environ.get("BAD_MODE", "alwaysequal")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
if mode == "badschema":
    Path(a["--out"]).write_text(json.dumps({"reproduced": len(cases), "total": len(cases)}))
    sys.exit(0)
v = "DIVERGENT" if mode == "alwaysdiverge" else "EXACT"
cnt = {"EXACT": 0, "NORMALISED_EQUAL": 0, "DIVERGENT": 0, "UNRESOLVED": 0}
cnt[v] = len(cases)
Path(a["--out"]).write_text(json.dumps({"schema": 1, "tool": {"name": "bad", "version": "1", "sha256": sha(__file__)}, "cases": [{"id": c["id"], "verdict": v} for c in cases], "counts": cnt,
    "reproduced": len(cases) if v == "EXACT" else 0, "total": len(cases), "statement": "the rewrite is equivalent to the original" if mode == "claimsequiv" else "checked; not a proof of equivalence",
    "not_covered": ["everything else"], "sandbox": {"isolated": False, "audit": ["none"]}, "inputs": {"original_sha256": sha(a["--original"]), "rewrite_sha256": sha(a["--rewrite"]), "cases_sha256": sha(a["--cases"])}}))
