"""Same failure scenarios against REA's CLI (/home/user/morluto/rea-eval-native). Markers: env LT_MARK on everything REA spawns."""
import glob, json, os, signal, subprocess, sys, time, uuid
from pathlib import Path
sys.argv = [sys.argv[0]]
from supervision_matrix import *   # noqa
REA = "/home/user/morluto/rea-eval-native/scripts/rea.mjs"
ENVX = {"JAVA_HOME": "/home/user/tools/jdk", "GHIDRA_INSTALL_DIR": "/home/user/tools/ghidra-release/ghidra_12.2_PUBLIC", "PATH": "/home/user/tools/jdk/bin:" + os.environ["PATH"], "REA_VINEFLOWER_COMMAND": "/tmp/lt-bin/vineflower"}
R = []


def rea(mark, *args):
    d = OUT / f"rea-{mark}"; d.mkdir(exist_ok=True)
    return subprocess.Popen(["node", REA, *args], env={**os.environ, **ENVX, "LT_MARK": mark}, start_new_session=True,
                            stdout=open(d / "o", "wb"), stderr=open(d / "e", "wb"))


def tmpdirs():
    return set(glob.glob("/tmp/rea-ghidra-*"))


def out(name, observed, left, secs, ok=None):
    R.append({"scenario": name, "observed": observed, "orphans": len(left), "orphan_detail": [l[1:] for l in left][:6], "seconds": secs})
    print(name, "|", observed, "| orphans", len(left), "|", secs, flush=True)


def kill_all(mark):
    for x in mine(mark=mark):
        try: os.kill(x[0], signal.SIGKILL)
        except OSError: pass


def jvm_up(mark): return [x for x in mine(mark=mark) if "GhidraClassLoader" in x[3] or x[1] == "java"]


def run(which):
    if "R1" in which or "R2" in which:
        for sig, nm in ((signal.SIGTERM, "R1"), (signal.SIGKILL, "R2")):
            m = f"rea-{nm}-{uuid.uuid4().hex[:6]}"; before = tmpdirs()
            p = rea(m, "analyze", MANY, "--provider", "ghidra", "--json")
            wait_for(lambda: jvm_up(m), 120); time.sleep(8); n = len(mine(mark=m))
            p.send_signal(sig); secs, left = wait_clean(mark=m, limit=15)
            out(f"{nm} {sig.name} to REA CLI mid-analysis (many-functions-20000)", f"{n} procs before; after {secs}s leftovers={[(l[0],l[1],l[2]) for l in left]}; new tmp dirs={sorted(tmpdirs()-before)}", left, secs)
            if nm == "R2":
                # R4: second REA instance: does it reap the leaked JVM?
                m2 = f"rea-R4-{uuid.uuid4().hex[:6]}"
                still_before = [x for x in mine(mark=m)]
                q = rea(m2, "analyze", LOAN, "--provider", "ghidra", "--json"); rc = q.wait(timeout=300)
                time.sleep(1); still_after = [x for x in mine(mark=m)]
                out("R4 second REA instance (analyze loan_O0) after the R2 SIGKILL", f"leaked procs before={len(still_before)} after={len(still_after)} (second run rc={rc}); reaped by REA={len(still_after) < len(still_before)}", still_after, None)
            kill_all(m)
    if "R3" in which:
        m = f"rea-R3-{uuid.uuid4().hex[:6]}"; t = time.time()
        ps = [rea(m, "analyze", LOAN, "--provider", "ghidra", "--json") for _ in range(3)]
        rcs = [p.wait(timeout=600) for p in ps]; secs, left = wait_clean(mark=m, limit=15)
        out("R3 3 concurrent `rea analyze loan_O0`", f"exit codes {rcs} in {time.time()-t:.0f}s", left, secs)
    if "R5" in which:
        for sig, nm in ((signal.SIGKILL, "R5a"), (signal.SIGTERM, "R5b")):
            m = f"rea-{nm}-{uuid.uuid4().hex[:6]}"; od = OUT / f"jvm-{m}"; od.mkdir()
            p = rea(m, "decompile-jvm-artifact", BIGJAR, str(od / "out"), "--json")
            wait_for(lambda: [x for x in mine(mark=m) if x[1] == "java"], 90); time.sleep(4); n = len(mine(mark=m))
            p.send_signal(sig); secs, left = wait_clean(mark=m, limit=15)
            out(f"{nm} {sig.name} to REA CLI mid Vineflower decompile (Base.jar)", f"{n} procs before; after {secs}s leftovers={[(l[0],l[1],l[2]) for l in left]}", left, secs)
            kill_all(m)


if __name__ == "__main__":
    run(sys.argv[1:] or ["R1", "R2", "R3", "R5"])
