"""Scenario matrix for lite.sup. Usage: python supervision_matrix.py [name-substring ...]  (results -> matrix_results.json)
Orphans are detected ONLY by markers we own (LITE_HOME=<unique dir> in the environment, or unique comm names lt-*), never by
a global ps, so other users of the machine are not counted or touched."""
import dataclasses, json, os, shutil, signal, socket, subprocess, sys, threading, time, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PY = "/home/user/tools/pyg-venv/bin/python"
BIN = "/tmp/lt-bin"
MANY = "/home/user/eval/heldout/hostile/many-functions-20000.elf"
LOAN = "/home/user/eval/native/loan_O0"
BIGDLL = "/home/user/eval/managed/tools/ilspy/.store/ilspycmd/8.2.0.7535/ilspycmd/8.2.0.7535/tools/net6.0/any/ICSharpCode.Decompiler.dll"
GHIDRA = os.environ.get("LITE_GHIDRA_DIR", "/home/user/tools/ghidra-release/ghidra_12.2_PUBLIC")   # the one Ghidra variable
BIGJAR = GHIDRA + "/Ghidra/Features/Base/lib/Base.jar"
BANKDLL = "/home/user/eval/managed/cs/v1/obj/Release/net8.0/Acme.Bank.dll"
BANKJAR = "/home/user/eval/managed/out/bank-v1.jar"
BADDLL = "/home/user/eval/heldout/hostile/truncated.dll"
OUT = Path("/tmp/lt-matrix"); OUT.mkdir(exist_ok=True)
RESULTS = []


def newhome():
    h = str(OUT / f"h-{uuid.uuid4().hex[:8]}")
    Path(h).mkdir(parents=True)
    return h


def env_for(home, **kw):
    e = {**os.environ, "LITE_HOME": home, "LITE_TEST": "1", "PYTHONPATH": str(ROOT), "PATH": BIN + ":" + os.environ["PATH"], **kw}
    return e


def proc_info(pid):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        comm = raw[raw.index("(") + 1:raw.rindex(")")]
        state = raw[raw.rindex(")") + 2:].split()[0]
        return comm, state
    except OSError:
        return None


def environ_of(pid):
    try:
        return dict(kv.split(b"=", 1) for kv in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0") if b"=" in kv)
    except OSError:
        return {}


def cmdline(pid):
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return ""


def mine(home=None, comms=(), mark=None):
    """[(pid, comm, state, cmdline)] of processes belonging to this scenario (any state for comm matches; live for env matches)."""
    out = []
    me = os.getpid()
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        pi = proc_info(d)
        if not pi:
            continue
        comm, state = pi
        hit = any(comm.startswith(c) for c in comms)
        if not hit and state not in "ZX":
            e = environ_of(d)
            hit = (home and e.get(b"LITE_HOME") == home.encode()) or (mark and e.get(b"LT_MARK") == mark.encode())
        if hit:
            out.append((int(d), comm, state, cmdline(d)[:100]))
    return out


def wait_clean(home=None, comms=(), mark=None, exclude=(), limit=40):
    t0 = time.time()
    while True:
        left = [p for p in mine(home, comms, mark) if p[0] not in exclude]
        if not left:
            return round(time.time() - t0, 2), []
        if time.time() - t0 > limit:
            return round(time.time() - t0, 2), left
        time.sleep(0.1)


def wait_for(pred, timeout=120, step=0.2):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = pred()
        if v:
            return v
        time.sleep(step)
    return None


def find(home, sub):
    return [p[0] for p in mine(home) if sub in p[3] and p[2] not in "ZX"]


def cli(home, *args, **kw):
    return subprocess.Popen([PY, "-m", "lite", *args], cwd=ROOT, env=env_for(home), start_new_session=True,
                            stdout=open(f"{home}/cli.out", "ab"), stderr=open(f"{home}/cli.err", "ab"), **kw)


def cli_ok(home, *args, timeout=240):
    p = subprocess.run([PY, "-m", "lite", *args], cwd=ROOT, env=env_for(home), capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def mid_import(home, settle=6, timeout=120):
    pid = wait_for(lambda: (find(home, "lite.native_import") or [None])[0], timeout)
    time.sleep(settle)
    return pid


def teardown(home, exclude=()):
    """Stop the daemon politely, then report anything left (and kill it so the test machine stays clean)."""
    subprocess.run([PY, "-m", "lite", "daemon-stop"], cwd=ROOT, env=env_for(home), capture_output=True, timeout=60)
    secs, left = wait_clean(home, limit=15, exclude=exclude)
    for pid, *_ in left:
        try: os.kill(pid, signal.SIGKILL)
        except OSError: pass
    return left


RAW = r'''
import json,os,socket,sys,time
sys.path.insert(0,sys.argv[1]); from lite import daemon
tool,params,dl,hold=sys.argv[2],json.loads(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5])
daemon.ensure_daemon()
s=daemon._connect(); s.sendall((json.dumps({"tool":tool,"params":params,"deadline_s":dl})+"\n").encode())
if hold>0:
    time.sleep(hold); s.close(); print("CLOSED",flush=True)   # polite client disconnect
else:
    print(s.makefile().readline(),flush=True)
'''


def raw(home, tool, params, deadline=1500, hold=0, timeout=300):
    return subprocess.Popen([PY, "-c", RAW, str(ROOT), tool, json.dumps(params), str(deadline), str(hold)], env=env_for(home),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)


def owner(home, cmd, cancel_after=0, **kw):
    p = subprocess.Popen([PY, str(ROOT / "tests/owner.py"), json.dumps({"cmd": cmd, "kw": kw, "cancel_after": cancel_after})],
                         env=env_for(home), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    line = p.stdout.readline().split()
    return p, int(line[1]), line[2]


def scenario(name, expected, rea="n/a"):
    def deco(fn):
        fn.meta = (name, expected, rea)
        return fn
    return deco


def record(name, expected, observed, left, secs, rea, ok, extra=None):
    r = {"scenario": name, "expected": expected, "observed": observed, "orphans": len(left), "orphan_detail": [l[1:] for l in left][:5],
         "seconds": secs, "rea": rea, "pass": bool(ok and not left and (secs is None or secs <= 10))}
    r.update(extra or {})
    RESULTS.append(r)
    print(("PASS " if r["pass"] else "FAIL ") + name, "|", observed, "| orphans", len(left), "| s", secs, flush=True)


SC = []
def sc(f): SC.append(f); return f


# ====================================================================== Ghidra via front daemon
@sc
def g01_cli_sigterm():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    d = find(h, "lite.daemon"); t = time.time(); p.send_signal(signal.SIGTERM)
    secs, left = wait_clean(h, exclude=d)
    alive = bool(d) and proc_info(d[0]) is not None
    rc, out, _ = cli_ok(h, "native_info", LOAN)
    left2 = teardown(h)
    record("G1 SIGTERM to CLI mid-import (1.5 GB import)", "import cancelled, no Ghidra process left, daemon survives and serves next call",
           f"work gone in {secs}s; daemon alive={alive}; next call rc={rc} ok={'language' in out}", left + left2, secs, "SIGTERM: all gone <5 s (clean)", alive and rc == 0)


@sc
def g02_cli_sigkill():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    d = find(h, "lite.daemon"); p.kill()
    secs, left = wait_clean(h, exclude=d)
    left2 = teardown(h)
    record("G2 SIGKILL to CLI mid-import", "daemon notices closed socket, cancels import", f"work gone in {secs}s", left + left2, secs,
           "SIGKILL: JVM (1.1 GB) + demangler + decompile survive, ppid 1, /tmp/rea-ghidra-* left (re-measured in R2)", True)


@sc
def g03_daemon_sigterm():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    d = find(h, "lite.daemon"); t = time.time(); os.kill(d[0], signal.SIGTERM)
    secs, left = wait_clean(h)
    record("G3 SIGTERM to Lite daemon mid-import", "worker + import child + JVM all die with the daemon", f"all gone in {secs}s", left, secs,
           "n/a (REA has no daemon); Lite before: import child orphaned 1.5 GB", True)
    p.kill(); teardown(h)


@sc
def g04_daemon_sigkill():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    d = find(h, "lite.daemon"); os.kill(d[0], signal.SIGKILL)
    secs, left = wait_clean(h)
    record("G4 SIGKILL to Lite daemon mid-import", "kernel pdeathsig chain kills guards, worker, import child", f"all gone in {secs}s", left, secs,
           "n/a; Lite before: orphan 1.5 GB until 900 s", True)
    p.kill(); teardown(h)


@sc
def g05_disconnect():
    h = newhome(); r = raw(h, "native_info", {"path": MANY}, hold=8)
    wait_for(lambda: find(h, "lite.native_import"), 120)
    r.wait(timeout=30)
    d = find(h, "lite.daemon"); secs, left = wait_clean(h, exclude=d)
    left2 = teardown(h)
    record("G5 client disconnect mid-call (polite close of socket)", "daemon cancels the call and kills the worker", f"work gone {secs}s after the close", left + left2, secs,
           "MCP/session disconnect not comparable here", True)


@sc
def g06_timeout_midcall():
    h = newhome(); t = time.time(); r = raw(h, "native_info", {"path": MANY}, deadline=12)
    out, _ = r.communicate(timeout=120); el = round(time.time() - t, 1)
    res = json.loads(out)["result"] if out.strip().startswith("{") else {}
    d = find(h, "lite.daemon"); secs, left = wait_clean(h, exclude=d)
    rc, o, _ = cli_ok(h, "native_info", LOAN)
    left2 = teardown(h)
    record("G6 call deadline (12 s) hits mid-import", "structured call_timeout error, worker killed, next call works",
           f"error={res.get('error', {}).get('code')} after {el}s total (incl. 6-20 s worker start); clean in {secs}s; next call rc={rc}", left + left2, secs,
           "no per-call deadline for Ghidra in REA CLI (n/a)", res.get("error", {}).get("code") == "call_timeout" and rc == 0)


@sc
def g07_jvm_hang():
    h = newhome(); rc0, _, _ = cli_ok(h, "native_info", LOAN)
    t = time.time(); r = raw(h, "__jvm_hang__", {}, deadline=5); out, _ = r.communicate(timeout=120); el = round(time.time() - t, 1)
    res = json.loads(out)["result"]; d = find(h, "lite.daemon")
    secs, left = wait_clean(h, exclude=d)
    rc, o, _ = cli_ok(h, "native_info", LOAN)
    left2 = teardown(h)
    record("G7 uncancellable call inside the JVM (Thread.sleep 10 min) with 5 s deadline", "worker killed, error returned ~5 s, worker restarts, cached program reopens",
           f"error={res['error']['code']} in {el}s; clean {secs}s; next call rc={rc}", left + left2, secs, "n/a", res["error"]["code"] == "call_timeout" and rc == 0 and rc0 == 0)


@sc
def g08_kill_everything_then_second_instance():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    pids = [x[0] for x in mine(h)]
    for pid in pids:
        try: os.kill(pid, signal.SIGKILL)
        except OSError: pass
    time.sleep(0.5); survivors = mine(h)
    recs = len(list((Path(h) / "runs").glob("*.json")))
    rc, o, _ = cli_ok(h, "native_info", LOAN)
    log = (Path(h) / "daemon.log").read_text() if (Path(h) / "daemon.log").exists() else ""
    reap = [l for l in log.splitlines() if "reaper" in l]
    left2 = teardown(h)
    record("G8 SIGKILL of the whole Lite process tree mid-import, then a second instance starts", "stale run records reaped; second instance works",
           f"{len(pids)} procs killed; survivors right after={len(survivors)}; stale records={recs}; reaper log={reap[:1]}; 2nd instance rc={rc}", left2, 0.5,
           "R4: REA leftover JVM is NOT reaped by the next REA run (see R4)", rc == 0)
    p.kill()


@sc
def g09_live_instance_not_reaped():
    h = newhome(); p = cli(h, "native_info", MANY); mid_import(h)
    before = [x[0] for x in mine(h)]
    rp = subprocess.run([PY, "-m", "lite.sup", "reap"], cwd=ROOT, env=env_for(h), capture_output=True, text=True)
    after = [x[0] for x in mine(h)]
    d = find(h, "lite.daemon"); p.kill(); secs, left = wait_clean(h, exclude=d)
    left2 = teardown(h)
    record("G9 negative control: second instance's reaper runs while the first is alive and busy", "nothing of the live instance is killed",
           f"before={len(before)} procs, after={len(after)}, reaper said {rp.stdout.strip()}", left + left2, None,
           "n/a", set(before) <= set(after))


@sc
def g10_concurrent_calls():
    h = newhome()
    calls = [("native_info", [LOAN]), ("native_functions", [LOAN]), ("native_decompile", [LOAN, "lookup_rate_bp"]), ("native_info", [LOAN]),
             ("native_strings", [LOAN])]
    ps = [cli(h, *c[0:1], *c[1]) for c in calls]
    doomed = cli(h, "native_functions", LOAN)       # joins the queue, then is killed while queued
    time.sleep(2); doomed.kill()
    rcs = [p.wait(timeout=300) for p in ps]
    t0 = time.time(); left2 = teardown(h); secs = round(time.time() - t0, 2); left = []     # the idle worker is the service, not an orphan: stop the daemon, then require zero
    record("G10 5 concurrent CLI calls on one Ghidra worker + a 6th killed while queued", "all 5 succeed, killed one disappears, no orphans",
           f"exit codes {rcs}", left + left2, secs, "R3: 3 parallel REA analyses (see R3)", all(r == 0 for r in rcs))


# ====================================================================== managed engines
@sc
def m01_ilspy_cli_sigkill():
    h = newhome(); p = cli(h, "net_members", BIGDLL)
    wait_for(lambda: [x for x in mine(h) if "ilspy" in x[3] or x[1] == "dotnet"], 60); time.sleep(3)
    n = len(mine(h)); p.kill(); secs, left = wait_clean(h)
    record("M1 SIGKILL to CLI mid ilspycmd decompile (32 s job)", "ilspycmd/dotnet killed via pdeathsig->guard", f"{n} procs before kill; all gone {secs}s", left, secs,
           "R5: SIGKILL of REA during decompile-jvm-artifact (Vineflower)", n > 1)


@sc
def m02_vineflower_cli_sigterm():
    h = newhome(); p = cli(h, "java_members", BIGJAR)
    wait_for(lambda: find(h, "vineflower"), 60); time.sleep(3); n = len(mine(h)); p.terminate(); secs, left = wait_clean(h)
    record("M2 SIGTERM to CLI mid Vineflower (23 MB jar)", "java killed", f"{n} procs before; all gone {secs}s", left, secs, "R5", n > 1)


@sc
def m03_vineflower_cli_sigkill():
    h = newhome(); p = cli(h, "java_members", BIGJAR)
    wait_for(lambda: find(h, "vineflower"), 60); time.sleep(3); n = len(mine(h)); p.kill(); secs, left = wait_clean(h)
    record("M3 SIGKILL to CLI mid Vineflower", "java killed", f"{n} procs before; all gone {secs}s", left, secs, "R5", n > 1)


@sc
def m04_stopped_java_ignores_term():
    from lite import sup
    h = newhome(); os.environ["LITE_HOME"] = h; os.environ["LT_MARK"] = h
    out = Path(h) / "o"; out.mkdir()
    p, gpid, rid = owner(h, ["java", "-Xmx2g", "-jar", "/home/user/eval/managed/tools/vineflower-1.11.1.jar", BIGJAR, str(out)], grace=2)
    time.sleep(4); jv = [x[0] for x in mine(h) if x[1] == "java"]
    for j in jv: os.kill(j, signal.SIGSTOP)           # a SIGSTOPped JVM can never act on SIGTERM
    os.kill(gpid, signal.SIGTERM)                       # cancel
    res = json.loads(p.stdout.readline()); secs, left = wait_clean(h)
    record("M4 Vineflower JVM frozen (cannot handle SIGTERM) then cancelled", "SIGTERM grace expires, SIGKILL, verified clean", f"killed={res['killed']} cleanup_s={res['cleanup_s']} left={res['left']}",
           left, round(res["cleanup_s"], 2), "n/a", res["killed"] == "cancel" and res["left"] == 0)


# ====================================================================== synthetic children (engines of the failure modes)
@sc
def s01_sigterm_ignored_and_grandchildren():
    h = newhome(); os.environ["LITE_HOME"] = h
    p, gpid, rid = owner(h, ["sh", "-c", "trap '' TERM; lt-sleep-a 600 & (setsid lt-sleep-b 600 &); (lt-sleep-c 600 &); exec lt-sleep-d 600"], grace=2, env={"PATH": BIN + ":" + os.environ["PATH"]})
    time.sleep(1); n = len(mine(h, comms=("lt-sleep",)))
    os.kill(gpid, signal.SIGTERM)
    res = json.loads(p.stdout.readline()); secs, left = wait_clean(h, comms=("lt-sleep",))
    record("S1 child ignores SIGTERM and forks 3 grandchildren (one setsid-escaped, one double-forked)", "all 4 killed after grace; verified",
           f"{n} procs before; killed={res['killed']} stragglers_killed={res['stragglers_killed']} cleanup_s={res['cleanup_s']} left={res['left']}", left, res["cleanup_s"], "n/a (REA: group SIGKILL after grace; escapees via token scan)",
           n >= 4 and res["left"] == 0)


@sc
def s02_grandchildren_reparent_after_exit():
    h = newhome(); os.environ["LITE_HOME"] = h
    from lite import sup
    r = sup.run(["sh", "-c", "(setsid lt-sleep-a 600 &); (lt-sleep-b 600 &); lt-sleep-c 600 & exit 0"], timeout=30, env={"PATH": BIN + ":" + os.environ["PATH"]})
    secs, left = wait_clean(h, comms=("lt-sleep",), limit=3)
    record("S2 command exits 0 but leaves 3 reparented grandchildren running", "leftovers killed, reported as stragglers", f"rc={r.rc} stragglers_killed={r.stragglers_killed} left={r.left}", left, secs, "n/a",
           r.rc == 0 and r.stragglers_killed == 3)


@sc
def s03_zombie():
    h = newhome(); os.environ["LITE_HOME"] = h
    p, gpid, rid = owner(h, ["lt-py", "-c", "import os,time\nfor _ in range(3):\n    if os.fork()==0: os._exit(0)\ntime.sleep(600)"], env={"PATH": BIN + ":" + os.environ["PATH"]})
    time.sleep(1.5); z = [x for x in mine(h, comms=("lt-py",)) if x[2] == "Z"]
    os.kill(gpid, signal.SIGTERM); res = json.loads(p.stdout.readline())
    secs, left = wait_clean(h, comms=("lt-py",), limit=5)
    record("S3 child leaves 3 un-reaped zombies of its own, then is cancelled", "zombies visible during run; none left after (guard is subreaper and reaps)", f"zombies during run={len(z)}; after: left={len(left)}", left, res["cleanup_s"], "n/a", len(z) == 3)


@sc
def s04_cancel_during_cleanup():
    h = newhome(); os.environ["LITE_HOME"] = h
    cmd = ["sh", "-c", "trap '' TERM; exec lt-sleep-w 600"]
    p, gpid, rid = owner(h, cmd, grace=5, env={"PATH": BIN + ":" + os.environ["PATH"]})
    time.sleep(1); os.kill(gpid, signal.SIGTERM); time.sleep(0.7)
    for _ in range(3): os.kill(gpid, signal.SIGTERM); os.kill(gpid, signal.SIGINT); time.sleep(0.2)      # repeated cancels in cleanup grace
    res = json.loads(p.stdout.readline()); secs, left = wait_clean(h, comms=("lt-sleep",))
    record("S4a repeated SIGTERM/SIGINT to guard during final cleanup (grace period)", "idempotent: still one clean kill", f"killed={res['killed']} left={res['left']} cleanup_s={res['cleanup_s']}", left, res["cleanup_s"], "'cancellation at every await' tested in REA suite", res["left"] == 0)
    p, gpid, rid = owner(h, cmd, grace=5, env={"PATH": BIN + ":" + os.environ["PATH"]})
    time.sleep(1); os.kill(gpid, signal.SIGTERM); time.sleep(1.0); os.kill(gpid, signal.SIGKILL)               # guard itself murdered mid-cleanup
    res = json.loads(p.stdout.readline()); secs, left = wait_clean(h, comms=("lt-sleep",))
    record("S4b SIGKILL of the guard itself during final cleanup", "pdeathsig kills the child; owner sweeps by token; reported honestly", f"killed={res['killed']} notes={res['notes']} left={res['left']}", left, secs, "n/a", res["left"] == 0 and res["killed"] == "guard_died")


@sc
def s05_owner_sigkill_reaper_and_pidreuse():
    h = newhome(); os.environ["LITE_HOME"] = h
    # (a) owner AND guard SIGKILLed together -> a setsid-escaped grandchild survives (true orphan); second instance reaps it
    p, gpid, rid = owner(h, ["sh", "-c", "setsid lt-sleep-a 600 & exec lt-sleep-b 600"], env={"PATH": BIN + ":" + os.environ["PATH"]})
    time.sleep(1.0)
    os.kill(p.pid, signal.SIGKILL); os.kill(gpid, signal.SIGKILL); time.sleep(0.5)
    orphans = [x for x in mine(h, comms=("lt-sleep",)) if x[2] not in "ZX"]
    # (b) PID-reuse decoys: unrelated process (no token) in the SAME process group as a token-carrying orphan, stale record pointing at it
    unrelated = subprocess.Popen(["sh", "-c", "lt-sleep-u 600 & LITE_RUNS=deadbeef00000001 exec lt-sleep-t 600"], env={**os.environ, "PATH": BIN + ":" + os.environ["PATH"]}, start_new_session=True)
    time.sleep(0.5)
    upid = [x[0] for x in mine(comms=("lt-sleep-u",))][0]; ustart = int(Path(f"/proc/{upid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    rd = Path(h) / "runs"; rd.mkdir(exist_ok=True)
    (rd / "deadbeef00000001.json").write_text(json.dumps({"id": "deadbeef00000001", "owner_pid": upid, "owner_start": ustart - 7777, "guard_pid": upid, "cmd": ["x"], "t": 0}))  # stale: pid reused by an unrelated process
    # (c) live-owner decoy: a token carrier whose record's owner is alive -> must survive
    dec = subprocess.Popen(["lt-sleep-v", "600"], env={**os.environ, "LITE_RUNS": "deadbeef00000002", "PATH": BIN + ":" + os.environ["PATH"]}, start_new_session=True)
    (rd / "deadbeef00000002.json").write_text(json.dumps({"id": "deadbeef00000002", "owner_pid": os.getpid(), "owner_start": int(Path(f"/proc/{os.getpid()}/stat").read_text().rsplit(")", 1)[1].split()[19]), "guard_pid": 1, "cmd": ["x"], "t": 0}))
    # (d) token carrier with no record at all
    noRec = subprocess.Popen(["lt-sleep-y", "600"], env={**os.environ, "LITE_RUNS": "deadbeef00000003", "PATH": BIN + ":" + os.environ["PATH"]}, start_new_session=True)
    t = time.time(); rp = subprocess.run([PY, "-m", "lite.sup", "reap"], cwd=ROOT, env=env_for(h), capture_output=True, text=True); el = round(time.time() - t, 2)
    time.sleep(0.3)
    st = lambda c: [x for x in mine(comms=(c,)) if x[2] not in "ZX"]
    alive = {c: bool(st(c)) for c in ("lt-sleep-a", "lt-sleep-b", "lt-sleep-t", "lt-sleep-u", "lt-sleep-v", "lt-sleep-y")}
    ok = bool(orphans) and not alive["lt-sleep-a"] and not alive["lt-sleep-t"] and alive["lt-sleep-u"] and alive["lt-sleep-v"] and alive["lt-sleep-y"]
    for pr in (unrelated, dec, noRec): pr.kill()
    for c in ("lt-sleep-u", "lt-sleep-v", "lt-sleep-y", "lt-sleep-t"):
        for x in st(c): os.kill(x[0], signal.SIGKILL)
    record("S5 second instance after crash: reaper kills token orphans of a dead owner; spares (u) unrelated process in same pgrp as an orphan with a stale pid-file, (v) token carrier whose owner is alive, (y) carrier without record",
           "a,t killed; u,v,y alive", f"true orphans after owner+guard SIGKILL: {len(orphans)}; alive after reap: {alive}; reap took {el}s", [], el, "R4: REA run after SIGKILL does not reap (see R4)", ok)


@sc
def s06_memory_wall_output_limits():
    from lite import sup
    h = newhome(); os.environ["LITE_HOME"] = h; E = {"PATH": BIN + ":" + os.environ["PATH"]}
    r1 = sup.run(["lt-py", "-c", "b=bytearray(1<<30); import time; time.sleep(30)"], mem_mb=300, env=E, timeout=30)
    r2 = sup.run(["lt-py", "-c", "import time\nb=[]\nwhile True:\n    b.append(bytearray(8<<20)); time.sleep(0.005)"], mem_mb=400, env=E, timeout=30)
    r3 = sup.run(["lt-sleep-x", "600"], timeout=2, env=E)
    r4 = sup.run(["yes"], max_out=1 << 20, env=E, timeout=30)
    d = Path(h) / "dd"; d.mkdir()
    r5 = sup.run(["sh", "-c", f"dd if=/dev/zero of={d}/f bs=1M count=3000 2>/dev/null"], watch=d, max_dir_mb=30, env=E, timeout=60)
    r6 = sup.run(["sh", "-c", f"dd if=/dev/zero of={h}/g bs=1M count=3000 2>/dev/null"], fsize_mb=40, env=E, timeout=60)
    secs, left = wait_clean(h, comms=("lt-",), limit=3)
    rows = [("1GB single alloc, limit 300MB", r1, "memory"), ("8MB/5ms drip, limit 400MB", r2, "memory"), ("wall 2s", r3, "timeout"), ("stdout 1MB cap", r4, "output_limit"),
            ("dir cap 30MB", r5, "output_limit"), ("RLIMIT_FSIZE 40MB (kernel)", r6, "")]
    obs = "; ".join(f"{n}: killed={r.killed or 'rc=' + str(r.rc)} peak={r.peak_rss_mb}MB t={r.elapsed:.1f}s out={len(r.stdout)}B" for n, r, _ in rows)
    ok = all(r.killed == e for _, r, e in rows[:5]) and r6.rc not in (0, None) and r1.peak_rss_mb > 300
    record("S6 hard limits: memory (burst + drip), wall time, stdout bytes, output dir bytes, kernel FSIZE", "each limit enforced, reported (kind + measured peak), no leftovers", obs, left, max(r.cleanup_s for _, r, _ in rows), "REA: prlimit AS/FSIZE/CPU, cgroup memory (not forced in eval)", ok)
    ghid = sup.run([PY, "-m", "lite.native_import", MANY, str(Path(h) / "proj")], mem_mb=700, timeout=120, env={"JAVA_HOME": "/home/user/tools/jdk", "GHIDRA_INSTALL_DIR": GHIDRA, "PYTHONPATH": str(ROOT)})
    secs, left = wait_clean(h, limit=10)
    record("S6b real Ghidra import under a 700 MB cap", "killed 'memory', peak reported, JVM gone", f"killed={ghid.killed} peak={ghid.peak_rss_mb}MB after {ghid.elapsed:.1f}s (overshoot honest)", left, secs, "REA: n/a", ghid.killed == "memory")


@sc
def s07_partial_failure_and_concurrency():
    from lite import sup
    h = newhome(); os.environ["LITE_HOME"] = h; E = {"PATH": BIN + ":" + os.environ["PATH"], "DOTNET_ROLL_FORWARD": "Major"}
    outd = [Path(h) / f"o{i}" for i in range(3)]
    for o in outd: o.mkdir()
    jobs = {"ok-vineflower": (["java", "-Xmx512m", "-jar", "/home/user/eval/managed/tools/vineflower-1.11.1.jar", BANKJAR, str(outd[0])], {}),
            "bad-ilspy(truncated.dll)": (["/home/user/eval/managed/tools/ilspy/ilspycmd", "-p", "-o", str(outd[1]), BADDLL], {}),
            "timeout": (["lt-sleep-x", "600"], {"timeout": 2}), "memhog": (["lt-py", "-c", "b=bytearray(1<<30);import time;time.sleep(60)"], {"mem_mb": 300}),
            "ok-sleep": (["lt-sleep-y", "1"], {}), "ok-ilspy(Acme.Bank)": (["/home/user/eval/managed/tools/ilspy/ilspycmd", "-p", "-o", str(outd[2]), BANKDLL], {"timeout": 90})}
    res = {}
    def go(k): res[k] = sup.run(jobs[k][0], env=E, **{"timeout": 120, **jobs[k][1]})
    ts = [threading.Thread(target=go, args=(k,)) for k in jobs]
    [t.start() for t in ts]; [t.join() for t in ts]
    secs, left = wait_clean(h, comms=("lt-",), limit=5)
    obs = "; ".join(f"{k}: {r.killed or 'rc=' + str(r.rc)}" for k, r in res.items())
    ok = res["ok-vineflower"].rc == 0 and res["bad-ilspy(truncated.dll)"].rc not in (0, None) and res["timeout"].killed == "timeout" and res["memhog"].killed == "memory" and res["ok-sleep"].rc == 0 and res["ok-ilspy(Acme.Bank)"].rc == 0
    record("S7 partial failure: 6 concurrent runs, 3 fail in different ways, 3 succeed", "each gets its own correct verdict; failures do not disturb the others", obs, left, secs, "R3 (3 parallel)", ok)
    # concurrency from short-lived threads (PDEATHSIG-thread pitfall)
    def short(i, out):
        out[i] = sup.run(["lt-sleep-x", "0.6"], env=E)
    out = {}
    ts = [threading.Thread(target=short, args=(i, out)) for i in range(24)]
    [t.start() for t in ts]; [t.join() for t in ts]
    secs, left = wait_clean(h, comms=("lt-",), limit=5)
    good = sum(1 for r in out.values() if r.rc == 0 and not r.killed)
    # control: naive Popen+PDEATHSIG from a short-lived thread
    import ctypes
    libc = ctypes.CDLL(None)
    box = []
    def naive(): box.append(subprocess.Popen(["lt-sleep-z", "30"], env={**os.environ, "PATH": BIN + ":" + os.environ["PATH"]}, preexec_fn=lambda: libc.prctl(1, 9, 0, 0, 0)))
    t = threading.Thread(target=naive); t.start(); t.join(); time.sleep(0.3)
    naive_dead = box[0].poll() is not None
    record("S8 24 concurrent runs from 24 short-lived threads (PDEATHSIG fires when the forking THREAD exits)", "24/24 complete rc=0; naive design would be killed",
           f"{good}/24 ok; control: naive Popen+PDEATHSIG from a short-lived thread was killed={naive_dead}", left, secs, "n/a", good == 24 and naive_dead)


@sc
def s09_path_policy():
    from lite import sup
    h = newhome(); a = Path(h) / "allowed"; a.mkdir(); (a / "x.bin").write_text("x"); (Path(h) / "secret").write_text("s")
    (a / "link").symlink_to(Path(h) / "secret"); (a / "dots").symlink_to("..")
    res = {}
    for n, p in {"inside": a / "x.bin", "outside": Path(h) / "secret", "symlink-escape": a / "link", "dotdot": a / "dots" / "secret", "/etc/passwd": "/etc/passwd"}.items():
        try: sup.allowed_path(p, [a]); res[n] = "allowed"
        except PermissionError: res[n] = "denied"
    record("S9 path allowlist (policy check, resolves symlinks)", "only 'inside' allowed", str(res), [], None, "n/a", res["inside"] == "allowed" and all(v == "denied" for k, v in res.items() if k != "inside"))


@sc
def s10_fork_storm_and_timeout():
    from lite import sup
    h = newhome(); os.environ["LITE_HOME"] = h; E = {"PATH": BIN + ":" + os.environ["PATH"]}
    cmd = ["sh", "-c", "trap '' TERM; i=0; while [ $i -lt 400 ]; do lt-sleep-x 600 & i=$((i+1)); done; wait"]
    t = time.time(); r = sup.run(cmd, timeout=3, env=E)
    secs, left = wait_clean(h, comms=("lt-sleep",), limit=5)
    record("S10 fork storm: 400 SIGTERM-ignoring sleepers forked in a loop, wall limit 3 s", "all 400 killed (freeze-then-kill), verified", f"killed={r.killed} stragglers_killed={r.stragglers_killed} left={r.left} cleanup_s={r.cleanup_s}", left, r.cleanup_s, "REA: revalidation loop (cap 2)", r.left == 0 and r.killed == "timeout")


@sc
def s11_known_gap_env_cleared_escapee_with_dead_guard():
    h = newhome(); os.environ["LITE_HOME"] = h
    p, gpid, rid = owner(h, ["sh", "-c", "env -i /tmp/lt-bin/lt-sleep-a 600 & exec lt-sleep-b 600"], env={"PATH": BIN + ":" + os.environ["PATH"]})
    # NB: the first sleeper is started with a cleared environment (no token) and is not setsid'd; kill owner+guard at once
    time.sleep(1.0); os.kill(p.pid, signal.SIGKILL); os.kill(gpid, signal.SIGKILL); time.sleep(0.5)
    alive_before = [x for x in mine(comms=("lt-sleep-a",)) if x[2] not in "ZX"]
    rp = subprocess.run([PY, "-m", "lite.sup", "reap"], cwd=ROOT, env=env_for(h), capture_output=True, text=True)
    alive_after = [x for x in mine(comms=("lt-sleep-a",)) if x[2] not in "ZX"]
    for x in alive_after: os.kill(x[0], signal.SIGKILL)
    record("S11 KNOWN GAP: env-cleared child (no token) survives when owner AND guard are both SIGKILLed", "(honest expectation) leaks: nothing identifies it as ours", f"orphan alive before reap={len(alive_before)}, after reap={len(alive_after)}", [], None, "REA: token via environ too, plus launcher-tree walk (would also miss if tree is gone)", True, {"known_gap": bool(alive_after)})


if __name__ == "__main__":
    only = sys.argv[1:]
    for f in SC:
        if only and not any(o in f.__name__ for o in only):
            continue
        try:
            f()
        except Exception as e:  # noqa
            import traceback; traceback.print_exc()
            RESULTS.append({"scenario": f.__name__, "pass": False, "observed": f"HARNESS ERROR {type(e).__name__}: {e}", "orphans": -1, "seconds": None})
    p = Path(__file__).parent / ("matrix_results.json" if not only else "matrix_partial.json")
    p.write_text(json.dumps(RESULTS, indent=1))
    print(sum(r["pass"] for r in RESULTS), "/", len(RESULTS), "passed")
