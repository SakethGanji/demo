"""Shared helpers for the Session 2 tests (bulk export + write path)."""
import hashlib, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent / "s2_fixtures"))
HOME = Path(tempfile.mkdtemp(prefix="lite-s2-home-"))      # always a private LITE_HOME: own daemon, own caches, exact orphan check
os.environ["LITE_HOME"] = str(HOME)
import build
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}".replace("\n", " ")[:300], flush=True)


def finish():
    print("TOTAL", "ok" if not bad else f"{bad} failed")
    sys.exit(1 if bad else 0)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def procs_of_home():
    """pids of every process that carries our LITE_HOME (daemon, worker, JVM children): used for the orphan check."""
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit() and int(d) != os.getpid():
            try:
                env = Path(f"/proc/{d}/environ").read_bytes().split(b"\0")
                if f"LITE_HOME={HOME}".encode() in env and Path(f"/proc/{d}/stat").read_text().split(")")[1].split()[0] not in "ZX":
                    out.append((int(d), Path(f"/proc/{d}/cmdline").read_bytes().replace(b"\0", b" ").decode()[:80]))
            except OSError:
                pass
    return out


def orphan_check(label):
    from lite.daemon import stop
    stop()
    for _ in range(40):
        left = procs_of_home()
        if not left:
            break
        time.sleep(0.5)
    check(f"{label}: no stray daemon/worker/JVM after daemon-stop", not left, str(left))
