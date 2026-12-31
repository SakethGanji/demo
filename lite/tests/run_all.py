#!/usr/bin/env python3
"""One command for every Lite test suite:   /home/user/tools/pyg-venv/bin/python tests/run_all.py [--list] [--json FILE] [suite ...]

Each suite is a script that ran in its spike; it is executed as a subprocess and its PASS/FAIL (or ok/FAIL, "N / M passed") lines are counted.
Suites whose input data is not on this machine are SKIPPED with a message, never silently passed. Exit code 1 if any suite has a failure.
--json FILE is rewritten after every suite (FILE.state: running|complete|killed by SIGNAL); --resume keeps suites already passed in that file. A signal that ends the runner is logged with the suite and context.
Config: LITE_HOME (caches; default a fresh temp dir so runs do not share state), LITE_GHIDRA_DIR (the Ghidra install; the ONE variable to
change to point at another Ghidra (default: the official ghidra-release/ghidra_12.2_PUBLIC)), LITE_PYG_PYTHON, LITE_PE_BIN (built PE test binaries), LITE_WRAP_HOME (installed wrapper tools).
Suites marked slow need Ghidra (minutes). Use `--fast` to skip them."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "tests"
PY = os.environ.get("LITE_PYG_PYTHON", "/home/user/tools/pyg-venv/bin/python")
EVAL = Path("/home/user/eval")
SPIKES = Path(os.environ.get("LITE_SPIKES", "/home/user/demo/lite-prototype-spikes"))
SCRATCH = Path(tempfile.mkdtemp(prefix="lite-tests-"))


def need(*paths):
    miss = [str(p) for p in paths if not Path(p).exists()]
    return f"input not present: {', '.join(miss)}" if miss else None


def need_module(mod):
    r = subprocess.run([PY, "-c", f"import {mod}"], capture_output=True)
    return None if r.returncode == 0 else f"python module {mod!r} not installed in {PY}"


def hostile_dir():
    d = SCRATCH / "hostile"
    subprocess.run([PY, str(T / "make_hostile.py"), str(d)], capture_output=True, timeout=300)
    return str(d)


def descriptor_archives():
    return [str(p) for p in sorted((EVAL / "heldout/managed").rglob("*")) if p.suffix in (".war", ".ear")][:6]


# name, argv(list or callable), timeout s, slow?, skip-reason callable, counting mode
SUITES = [
    ("registry", lambda: [PY, T / "test_registry.py"], 120, False, lambda: None),
    ("conv_workflow", lambda: [PY, T / "test_conv.py"], 600, False, lambda: None),
    ("convert_end_to_end", lambda: [PY, T / "test_convert.py"], 900, False, lambda: None),
    ("baseline_selftest", lambda: [PY, T / "selftest.py"], 900, True, lambda: need(EVAL / "native", EVAL / "managed")),
    ("mcp_smoke", lambda: [PY, T / "mcp_smoke.py"], 300, True, lambda: need(EVAL / "native/loan_O0", EVAL / "managed/cs/out-v1/Acme.Bank.dll")),
    ("supervision_matrix", lambda: [PY, T / "supervision_matrix.py"], 1800, True, lambda: need(EVAL / "heldout/hostile", EVAL / "native/loan_O0")),
    ("descriptors_hostile", lambda: [PY, T / "hostile.py"], 600, False, lambda: need(EVAL / "heldout/managed/pkg/obfuscated") or need_module("defusedxml")),
    ("descriptors_verify_counts", lambda: [PY, T / "verify_counts.py", *descriptor_archives()], 300, False,
     lambda: None if descriptor_archives() else "no .war/.ear under /home/user/eval/heldout/managed"),
    ("descriptors_crosscheck_net", lambda: [PY, T / "crosscheck_net.py", *map(str, sorted((EVAL / "heldout/managed").rglob("*.dll"))[:6])], 300, False,
     lambda: need_module("dnfile") or need(EVAL / "heldout/managed")),
    ("native_pe_eval", lambda: [PY, T / "native_pe/evalpe_lite.py"], 3600, True,
     lambda: need(os.environ.get("LITE_PE_BIN", SPIKES / "native/pe/bin"))),
    ("dossier_match_diff_trace", lambda: [PY, T / "test_dossier.py"], 1800, True, lambda: need(SPIKES / "dossier/builds/bin/loan_v1_O0")),
    ("wrappers_hostile", lambda: [PY, T / "test_hostile.py", hostile_dir()], 600, False, lambda: need("/usr/bin/7z") if False else None),
    ("wrappers_real_samples", lambda: [PY, T / "run_wrappers.py"], 1800, True, lambda: need(os.environ.get("LITE_WRAP_HOME", "/home/user/spikes-wr") + "/samples")),
    ("web_regression", lambda: ["node", T / "web/run.mjs"], 600, False, lambda: need(ROOT / "web/node_modules/acorn") and "run `npm ci` in lite/web"),
    ("web_eval_scores", lambda: [PY, T / "web_eval/check.py"], 900, True, lambda: need(SPIKES / "fresh")),
    ("s1a_regression", lambda: [PY, T / "test_s1.py"], 900, False, lambda: need_module("defusedxml")),
    ("s1a_native_strings_paging", lambda: [PY, T / "test_s1_native.py"], 900, True, lambda: None),
    ("web_selftest", lambda: ["sh", ROOT / "web/selftest.sh", str(SCRATCH / "web-store")], 600, False, lambda: need(EVAL / "web/app")),
    ("s2_bulk_write", lambda: [PY, T / "s2_bulk_write.py"], 900, False, lambda: None if shutil.which("gcc") else "gcc not installed"),
    ("s2_resume_kill", lambda: [PY, T / "s2_resume_kill.py"], 900, False, lambda: None if shutil.which("gcc") else "gcc not installed"),
    ("fix2_regression", lambda: [PY, T / "test_fix2.py"], 600, False, lambda: need_module("defusedxml") or need_module("yaml") or need_module("sqlglot") or need(ROOT / "web/node_modules/acorn")),
    ("fix3_regression", lambda: [PY, T / "test_fix3.py"], 600, False, lambda: need_module("defusedxml") or need_module("yaml") or need_module("sqlglot") or need(ROOT / "web/node_modules/acorn")),
    ("fix4_regression", lambda: [PY, T / "test_fix4.py"], 900, False, lambda: need_module("defusedxml") or need_module("sqlglot")),
    ("fix5_regression", lambda: [PY, T / "test_fix5.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix6_regression", lambda: [PY, T / "test_fix6.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix8_literals", lambda: [PY, T / "test_fix8.py"], 900, False, lambda: need_module("defusedxml")),
    ("fix9_leak_matrix", lambda: [PY, T / "test_fix9.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix10_strict_policy", lambda: [PY, T / "test_fix10.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix11_secrets_strict_keys", lambda: [PY, T / "test_fix11.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix12_ordinary_strings", lambda: [PY, T / "test_fix12.py"], 300, False, lambda: None),
    ("deploy_pack", lambda: [PY, T / "test_deploy_pack.py"], 600, False, lambda: need_module("yaml")),
    ("py_disasm", lambda: [PY, T / "test_py_disasm.py"], 300, False, lambda: None),
    ("go_rust_pack", lambda: [PY, T / "test_go_rust_pack.py"], 900, False, lambda: None),
    ("fix13_masking_values_only", lambda: [PY, T / "test_fix13.py"], 300, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("small_fixes", lambda: [PY, T / "test_small_fixes.py"], 600, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("planner_p2", lambda: [PY, T / "test_planner.py"], 300, False, lambda: None),
    ("difftest_p1", lambda: [PY, T / "test_difftest.py"], 600, False, lambda: None),
    ("difftest_jsonl", lambda: [PY, T / "test_difftest_jsonl.py"], 600, False, lambda: None),
    ("difftest_gen2", lambda: [PY, T / "test_difftest_gen2.py"], 600, False, lambda: None),
    ("fix7_regression", lambda: [PY, T / "test_fix7.py"], 900, False, lambda: need_module("defusedxml") or need_module("yaml")),
    ("fix5_native", lambda: [PY, T / "test_fix5.py", "--native"], 1800, True, lambda: None if shutil.which("gcc") else "gcc not installed"),
    ("fix2_native_varargs", lambda: [PY, T / "test_fix2.py", "--native"], 900, True, lambda: None),
    ("s4_trackb", lambda: [PY, T / "s4_trackb.py"], 600, False, lambda: need_module("sqlglot") or need_module("yaml") or need_module("defusedxml")),
]


# Failures that failed IDENTICALLY in the spike/baseline before the merge. They are reported as "known" and do not fail the run;
# anything else failing does. suite -> substrings of the failing line.
KNOWN = {
    "baseline_selftest": ["M10 Java what changed"],     # baseline prototype itself fails this row (before merge: 24 PASS / 1 FAIL)
    "native_pe_eval": ["K2_crtfree_clang"],            # validation/22 sec 4: clang folded the seed term; ground truth flaw, FAIL for REA as well
}


def count(name, out, rc):
    lines = out.splitlines()
    ok = fail = 0
    for l in lines:
        if re.match(r"(PASS|OK  |ok  |\[ok )", l):
            ok += 1
        elif re.match(r"(FAIL|SLOW|\[FAIL)", l):
            fail += 1
    if name.startswith("descriptors_hostile"):    # table rows: "<case> <tool> <result> <time> PASS|FAIL  detail"
        ok = sum(bool(re.search(r"\s\d+\.\d+s\s+PASS\s", l)) for l in lines)
        fail = sum(bool(re.search(r"\s\d+\.\d+s\s+FAIL\s", l)) for l in lines)
    if name == "descriptors_verify_counts":
        m = re.search(r"(\d+) descriptors compared, (\d+) differences", out)
        ok, fail = (int(m.group(1)) - int(m.group(2)), int(m.group(2))) if m else (0, 1)
    if name == "descriptors_crosscheck_net":
        ok, fail = sum(l.startswith("OK ") for l in lines), sum(l.startswith("BAD") or l.startswith("ERR") for l in lines)
    if name == "wrappers_hostile":     # no assertions in the spike script: the checks are the canary + limit lines; honest minimal scoring below
        canary = [l for l in lines if l.startswith("--- canaries after run:")]
        ok = sum("none written" in l for l in canary) + sum(("killed='output_limit'" in l or "killed='disk_limit'" in l or "rc=153" in l) for l in lines)
        refused = sum("REFUSED" in l for l in lines)
        ok += refused
        fail = sum(("Traceback" in l) for l in lines) + sum(bool(canary) and "none written" not in l for l in canary)
    if name == "mcp_smoke":
        ok = sum(bool(re.match(r"\w+: \d+ ms, \d+ bytes", l)) for l in lines) + sum(bool(re.match(r"\d+ tools;", l)) for l in lines)
        fail = sum("Traceback" in l for l in lines)
    if name == "web_selftest":
        fail = sum(" ERR " in l for l in lines)
        ok = sum(bool(re.match(r"\S+ \S+ ", l)) for l in lines) - fail
    known = sum(any(k in l for k in KNOWN.get(name, ())) for l in lines if re.match(r"(FAIL|SLOW|\[FAIL)", l))
    if rc != 0 and fail == 0:
        fail = 1      # a non-zero exit with no FAIL line is still a failure
    return ok, fail - known, known


def write_json(path, rows, state):
    if path:
        Path(path).write_text(json.dumps([dict(zip(("suite", "pass", "fail", "skipped", "note"), r)) for r in rows], indent=1))
        Path(str(path) + ".state").write_text(state + "\n")


def trace_death(rows, out_json, cur):
    """A runner that dies must never die silently: SIGTERM/SIGINT/SIGHUP/SIGQUIT are logged with the suite that was running and the process context, the --json file is written with state=killed.
    (SIGKILL cannot be caught: the json written after every suite then still says state=running, which names the last suite that finished.)"""
    def h(sig, _frm):
        print(f"\n!!! run_all received {signal.Signals(sig).name} (pid {os.getpid()}, ppid {os.getppid()}, pgid {os.getpgrp()}, sid {os.getsid(0)}) while running suite {cur[0]!r}; "
              f"cgroup: {Path('/proc/self/cgroup').read_text().splitlines()[-3:]}", flush=True)
        write_json(out_json, rows, f"killed by {signal.Signals(sig).name} during {cur[0]}")
        os._exit(128 + sig)
    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGQUIT):
        signal.signal(sg, h)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fast, out_json = "--fast" in sys.argv, None
    if "--json" in sys.argv:
        out_json = sys.argv[sys.argv.index("--json") + 1]
        args = [a for a in args if a != out_json]
    if "--list" in sys.argv:
        for s in SUITES:
            print(s[0], "(slow)" if s[3] else "")
        return 0
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(ROOT)}
    env.setdefault("LITE_HOME", str(SCRATCH / "home"))
    Path(env["LITE_HOME"]).mkdir(parents=True, exist_ok=True)
    rows, cur = [], [None]
    trace_death(rows, out_json, cur)
    print(f"run_all pid {os.getpid()} ppid {os.getppid()} sid {os.getsid(0)} scratch {SCRATCH}", flush=True)
    resume = {}
    if "--resume" in sys.argv and out_json and Path(out_json).exists():      # keep the suites a previous (killed) invocation already finished with 0 failures
        resume = {r["suite"]: r for r in json.loads(Path(out_json).read_text()) if r["pass"] and not r["fail"] and not r["skipped"]}
    for name, argv, tmo, slow, skip in SUITES:
        if args and name not in args:
            continue
        if fast and slow and not args:
            rows.append((name, 0, 0, 1, "skipped by --fast"))
            continue
        if name in resume:
            r = resume[name]
            rows.append((name, r["pass"], 0, 0, r["note"] + " [resumed]"))
            print(f"[res ] {name}: kept from the previous invocation", flush=True)
            continue
        cur[0] = name
        why = skip()
        if why:
            rows.append((name, 0, 0, 1, "SKIPPED: " + why))
            print(f"[skip] {name}: {why}", flush=True)
            continue
        t0 = time.time()
        try:
            r = subprocess.run([str(a) for a in argv()], cwd=ROOT, env=env, capture_output=True, text=True, timeout=tmo, start_new_session=True)
            out, rc = r.stdout + "\n" + r.stderr, r.returncode
        except subprocess.TimeoutExpired as e:
            out, rc = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), 124
        ok, fail, known = count(name, out, rc)
        (SCRATCH / f"{name}.log").write_text(out)
        rows.append((name, ok, fail, 0, f"{time.time() - t0:.0f}s, rc={rc}" + (f", {known} known failure(s) (same before merge)" if known else "") + f", log {SCRATCH / (name + '.log')}"))
        print(f"[{'FAIL' if fail else 'ok  '}] {name}: pass={ok} fail={fail} ({rows[-1][4]})", flush=True)
        write_json(out_json, rows, f"running (last finished: {name})")
    subprocess.run([PY, "-m", "lite", "daemon-stop"], cwd=ROOT, env=env, capture_output=True)
    print("\n| suite | pass | fail | skipped | note |\n|---|---|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2] if not r[3] else 0} | {r[3]} | {r[4]} |")
    write_json(out_json, rows, "complete")
    return 1 if any(r[2] and not r[3] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
