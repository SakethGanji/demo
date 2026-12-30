"""V1: record the 7 executable modern2 originals in the sandbox, replay every rewrite set (Lite-run K1-K4, baselines B1/B2) and print a table.
usage: python3 modern2.py record|replay|all [app ...]     (out dir: ./out; oracles are content-addressed, reports per rewrite set)"""
import json, struct, sys, time
from pathlib import Path
sys.path.insert(0, "/home/user/demo/lite")
from lite.difftest import runner, harvest

R = Path("/home/user/eval/modern2")
OUT = Path(__file__).parent / "out"
VENV = R / "build/a4/venv/bin"
NORM = ["crlf", "trim_ws"]          # trailing newline / CRLF only: the apps print JSON text whose formatting must match exactly


def cfg(name, adapter, **kw):
    return {"name": name, "adapter": adapter, "root": str(R / "delivered" / name), "normalise": NORM, "case_timeout": 40, **kw}


APPS = {
    "app1_servlet": cfg("app1_servlet", "http", orig={"argv": ["java", "-jar", "jetty-runner.jar", "--port", "18081", "wirehub.war"], "port": 18081, "ready_s": 60}, rewrite={"call": "request"}, golden="app1.md"),
    "app2_dotnet": cfg("app2_dotnet", "cli", rewrite={"call": "run", "strip": 2}, golden="app2.md"),
    "app3_node": cfg("app3_node", "http", orig={"argv": ["node", "server.cjs"], "cwd": "api", "port": 18083, "env": {"PORT": "18083"}, "ready_s": 30}, rewrite={"call": "request"}, golden="app3.md"),
    "app4_py": cfg("app4_py", "http", orig={"argv": [str(VENV / "gunicorn"), "-c", "gunicorn.conf.py", "-b", "127.0.0.1:18084", "wsgi:app"], "port": 18084, "ready_s": 30}, rewrite={"call": "request"}, golden="app4.md"),
    "app5_kotlin": cfg("app5_kotlin", "cli", rewrite={"call": "run", "strip": 3}, golden="app5.md"),
    "app6_native": cfg("app6_native", "bytes", orig={"argv": ["./fxd", "-c", "fxd.conf", "-p", "18086"], "port": 18086, "ready_s": 10}, rewrite={"call": "stream_conf", "port": 18086}),
    "app7_php": cfg("app7_php", "cli", rewrite={"call": "php_request", "strip": 2}, golden="app7.md"),
}
SETS = {"K": {"app1_servlet": "run1/K1", "app5_kotlin": "run1/K1", "app2_dotnet": "run1/K2", "app6_native": "run1/K2", "app3_node": "run1/K3", "app4_py": "run1/K3", "app7_php": "run1/K3"},
        "B1": {"app1_servlet": "baseline/B1/P1", "app5_kotlin": "baseline/B1/P1", "app2_dotnet": "baseline/B1/P2", "app6_native": "baseline/B1/P2", "app3_node": "baseline/B1/P3", "app4_py": "baseline/B1/P3", "app7_php": "baseline/B1/P3"},
        "B2": {"app1_servlet": "baseline/B2/Q1", "app5_kotlin": "baseline/B2/Q1", "app2_dotnet": "baseline/B2/Q2", "app6_native": "baseline/B2/Q2", "app3_node": "baseline/B2/Q3", "app4_py": "baseline/B2/Q3", "app7_php": "baseline/B2/Q3"}}


def crc16(b):
    c = 0xBEEF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x8005) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def frame(op, pl, magic=b"ZB", badcrc=False):
    h = magic + bytes([1, op]) + struct.pack(">H", len(pl)) + pl
    return h + struct.pack(">H", crc16(h) ^ (1 if badcrc else 0))


def app6_cases():
    q = lambda p, s, a: frame(1, struct.pack(">BBQ", p, s, a))
    hold = lambda acct, amt: frame(2, struct.pack(">IQ", acct, amt))
    A = [("q EURUSD NY 1000", q(1, 0, 100000)), ("q EURUSD NY 10000", q(1, 0, 1000000)), ("q EURUSD NY 10000.01", q(1, 0, 1000001)), ("q GBPUSD LDN", q(2, 1, 5000000)),
         ("q GBPUSD TKY", q(2, 2, 10000000)), ("q USDJPY NY", q(3, 0, 20000000)), ("pair4", q(4, 0, 100)), ("version", frame(3, b"")), ("op5", frame(5, b"")), ("badcrc", frame(3, b"", badcrc=True)),
         ("dbg", frame(0x7F, b"ZBDBG\xc0\xde")), ("dbg-wrongkey", frame(0x7F, b"ZBDBG\xc0\xdf")), ("hold1", hold(1001, 100)), ("hold2", hold(1001, 250000000)), ("hold3", hold(1001, 100)), ("hold4", hold(1001, 100))]
    cs = [{"id": f"app6-{i + 1:03d}", "adapter": "bytes", "send_hex": b"".join(f for _, f in A[:i + 1]).hex(), "provenance": f"golden:zbclient#{n}"} for i, (n, _) in enumerate(A)]
    cs.append({"id": "app6-017", "adapter": "bytes", "send_hex": hold(1001, 249999999).hex(), "provenance": "golden:zbclient#new-conn-hold"})
    cs.append({"id": "app6-018", "adapter": "bytes", "send_hex": frame(1, b"", magic=b"XX").hex(), "provenance": "golden:zbclient#badmagic"})
    return cs


def cases_for(name, generate=0):
    a = APPS[name]
    cs = app6_cases() if name == "app6_native" else harvest.harvest_golden(R / "truth/GOLDEN" / a["golden"], str(R), name)
    if generate:
        cs += harvest.mutate_cases(cs, max_per_seed=generate)
    return cs


def app6_generated():
    q = lambda p, s, a: frame(1, struct.pack(">BBQ", p, s, a))
    cs, i = [], 0
    def add(tag, *frames, idle=0.3):
        nonlocal i
        i += 1
        cs.append({"id": f"app6-g{i:03d}", "adapter": "bytes", "send_hex": b"".join(frames).hex(), "idle_s": idle, "provenance": f"gen:{tag}"})
    for p in (0, 1, 2, 3, 4):
        for s_ in (0, 1, 2, 3):
            for a in (0, 1, 99999, 100000, 100001, 999999, 1000000, 1000001, 4999999, 5000000, 5000001, 9999999, 10000000, 10000001, 20000000, 2 ** 32, 2 ** 63):
                if (p + s_ + a) % 3 == 0 or a in (100000, 1000000, 1000001, 10000000, 10000001):
                    add(f"quote p{p} s{s_} a{a}", q(p, s_, a))
    for op in range(0, 10):
        add(f"op{op}", frame(op, b""))
    for amt in (0, 1, 99, 100, 101, 249999999, 250000000, 250000001, 2 ** 32):
        add(f"hold amt{amt}", frame(2, struct.pack(">IQ", 1001, amt)), frame(2, struct.pack(">IQ", 1001, amt)), frame(2, struct.pack(">IQ", 1001, amt)))
    for n in range(0, 9):
        add(f"hold x{n}", *[frame(2, struct.pack(">IQ", 7, 100)) for _ in range(n)])
    add("short frame", frame(1, b"\x01")), add("long len", frame(1, b"A" * 600)), add("bad version", b"ZB\x02\x01\x00\x00\x00\x00"), add("truncated", frame(3, b"")[:-1], idle=0.3)
    add("dbg magic variants", frame(0x7F, b"ZBDBG\xc0\xde" + b"x"), frame(0x7F, b"ZBDBG\xc0"), frame(0x7F, b""))
    return cs


def full_cases(name, rewrite_set="K"):
    """golden + round-1 generator + round-2 structural generator (constants taken from the K rewrite source: white-box boundary seeds)."""
    cs = cases_for(name)
    if name == "app6_native":
        return cs + app6_generated()
    src = rewrite_path(rewrite_set, name).read_text()
    k = harvest.constants_from(src)
    if name == "app5_kotlin":
        k = k[:10]
    seeds = cs
    out = cs + harvest.mutate_cases(cs, max_per_seed=8)
    if name == "app7_php":
        h = [{"id": c["id"], "adapter": "http", "method": c["argv"][2], "target": c["argv"][3], "headers": dict(x.split(": ", 1) for x in c["argv"][4:])} for c in cs]
        for g in harvest.structural_cases(h, k):
            hd = [f"{a}: {b}" for a, b in g["headers"].items()]
            out.append({"id": g["id"], "adapter": "cli", "argv": ["php", "lendcore.phar", g["method"], g["target"], *hd], "cwd": ".", "provenance": g["provenance"]})
    else:
        out += harvest.structural_cases(seeds, k, sweep_dates=(name != "app5_kotlin"))
    return out


def record_full(name):
    OUT.mkdir(exist_ok=True)
    return runner.record(APPS[name], full_cases(name), OUT / "oracles", audit=str(OUT / "audit.jsonl"))


def record(name, generate=0):
    OUT.mkdir(exist_ok=True)
    return runner.record(APPS[name], cases_for(name, generate), OUT / "oracles", audit=str(OUT / "audit.jsonl"))


def rewrite_path(setname, name):
    return R / SETS[setname][name] / "python" / name / "main.py"


def main():
    mode = sys.argv[1]
    names = sys.argv[2:] or list(APPS)
    table = {}
    for n in names:
        t = time.time()
        orc, p = record(n)
        if "golden" in APPS[n]:
            gold = harvest.golden_output(R / "truth/GOLDEN" / APPS[n]["golden"])
            outs = [e["run1"]["out"] for e in orc["cases"]]
            if APPS[n]["adapter"] == "http":
                ok = [b["body"].strip() for b in outs] == [l.strip() for l in gold.splitlines() if l.strip()]
                agree = f"http bodies == golden non-empty lines: {ok}"
            else:
                agree = f"cli stdout found in golden text: {sum(o['stdout'].strip() in gold for o in outs)}/{len(outs)}"
            print("  golden cross-check:", agree)
        print(f"recorded {n}: {len(orc['cases'])} cases in {time.time() - t:.0f}s -> {p}", flush=True)
        for s in SETS:
            rep = runner.replay(APPS[n], orc, rewrite_path(s, n), audit=str(OUT / "audit.jsonl"))
            (OUT / f"report-{s}-{n}.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
            (OUT / f"report-{s}-{n}.md").write_text(runner.to_markdown(rep))
            table[(s, n)] = rep
            print(s, n, rep["statement"], flush=True)
    for s in SETS:
        r = sum(table[(s, n)]["reproduced"] for n in names)
        t = sum(table[(s, n)]["total"] for n in names)
        print(f"TOTAL {s}: {r}/{t}")


main()
