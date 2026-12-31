"""verifier_check: qualify ANY verifier (including an owner's custom UI/E2E tester) before the gate accepts its reports.
    python -m lite.verifier_check --cmd '["/path/to/my-verifier","--flag"]' [--kinds cli,http] [--name NAME]      one-off check, prints the probe table, exit 0 = qualified
    python -m lite.verifier_check --registry REPO/conversion/verifiers.json --name NAME [--write]                  check a registered verifier; --write stores the qualification (tool name+version+hash) in the registry
Probes (per declared kind): (1) the report must follow the schema (docs/VERIFIER-CONTRACT.md); (2) a known-EQUAL pair must not DIVERGE; (3) a seeded-WRONG pair must DIVERGE. The qualification is bound to the verifier's reported tool name+version+sha256: change the tool, re-qualify."""
import argparse, json, sys
from pathlib import Path
from .verifiers import qualify, default_registry


def check_registry_file(path, name, write=False):
    p = Path(path)
    reg = json.loads(p.read_text()) if p.exists() else default_registry()
    if name not in reg["verifiers"]:
        raise SystemExit(f"{name!r} is not in {path}")
    q = qualify(reg["verifiers"][name], name)
    if write:
        reg.setdefault("qualified", {})[name] = q
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(reg, indent=1, sort_keys=True))
    return q


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m lite.verifier_check")
    ap.add_argument("--cmd", help="JSON argv list of the verifier (flags --original/--rewrite/--cases/--out are appended)")
    ap.add_argument("--kinds", default="cli")
    ap.add_argument("--registry")
    ap.add_argument("--name", default="verifier")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.registry:
        q = check_registry_file(a.registry, a.name, a.write)
    elif a.cmd:
        q = qualify({"cmd": json.loads(a.cmd), "kinds": a.kinds.split(",")}, a.name)
    else:
        ap.error("give --cmd or --registry")
    for p in q["probes"]:
        print(("PASS " if p["ok"] else "FAIL ") + f"[{p['kind']}] {p['probe']}: {p['detail']}")
    print(("QUALIFIED " if q["passed"] else "NOT QUALIFIED ") + (f"{q['tool']['name']} {q['tool']['version']} sha256:{q['tool']['sha256'][:12]}" if q["tool"] else a.name))
    return 0 if q["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
