"""Test helper: a process that owns one supervised run. python owner.py '<json {cmd, kw, cancel_after}>'.
Prints READY <guard_pid> <run_id>, then the result JSON when the run ends."""
import json, os, sys, time, dataclasses
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lite import sup
a = json.loads(sys.argv[1])
r = sup.Run(a["cmd"], **a.get("kw", {}))
print("READY", r.guard.pid, r.id, flush=True)
if a.get("cancel_after"):
    time.sleep(a["cancel_after"]); r.cancel()
res = r.wait()
print(json.dumps(dataclasses.asdict(res)), flush=True)
