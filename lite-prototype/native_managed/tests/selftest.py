"""Self-test on the SEEN samples (/home/user/eval/native, /home/user/eval/managed). Run: python tests/selftest.py [native|managed|robust]
Prints a table: question, calls, bytes returned, wall seconds, correct?"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lite.tools import dispatch

N, M = "/home/user/eval/native", "/home/user/eval/managed"
ROWS = []


class Q:
    def __init__(self, name):
        self.name, self.calls, self.bytes, self.t0, self.last = name, 0, 0, time.time(), None

    def __call__(self, tool, **params):
        r = dispatch(tool, params)
        self.calls += 1
        self.bytes += r.get("bytes_returned", len(json.dumps(r)))
        if "error" in r:
            print("   ERROR", tool, r["error"])
        self.last = r
        return r

    def done(self, ok, note=""):
        ROWS.append((self.name, self.calls, self.bytes, round(time.time() - self.t0, 2), "YES" if ok else "NO", note))
        print(f"{'PASS' if ok else 'FAIL'} {self.name}: calls={self.calls} bytes={self.bytes} t={ROWS[-1][3]}s {note}")


def txt(r):
    return r.get("text", "") + json.dumps(r.get("items", r.get("data", "")))


def native():
    q = Q("N1 list functions loan_O0")
    r = q("native_functions", path=f"{N}/loan_O0")
    names = {i["name"] for i in r["items"]}
    q.done({"lookup_rate_bp", "round_half_even_div", "monthly_interest", "main"} <= names)

    q = Q("N2 rate table values loan_O0")
    q("native_decompile", path=f"{N}/loan_O0", target="lookup_rate_bp")
    r = q("native_read_bytes", path=f"{N}/loan_O0", target="RATE_TABLE", fmt="<qqiI", count=4)
    rows = [tuple(x["values"][:3]) for x in r.get("items", [])]
    q.done(rows == [(0, 500000, 1250), (500001, 2500000, 975), (2500001, 10000000, 725), (10000001, 99999999, 549)], str(rows))

    q = Q("N3 rounding rule loan_O0")
    r = q("native_decompile", path=f"{N}/loan_O0", target="round_half_even_div")
    t = r["text"]
    q.done("& 1" in t and "* 2" in t or "<< 1" in t or "2" in t and "% " in t, "text returned; interpretation (half-even) is the reader's")

    q = Q("N4 late penalty + divisor loan_O0")
    r = q("native_decompile", path=f"{N}/loan_O0", target="monthly_interest")
    q.done("300" in r["text"] and "120000" in r["text"])

    q = Q("N5 stripped -O2 loan: thresholds/rates")
    r = q("native_strings", path=f"{N}/loan_O2_stripped", pattern="Monthly")
    ref = r["items"][0]["refs"][0]["from"]
    r = q("native_decompile", path=f"{N}/loan_O2_stripped", target=ref)       # main (recovered)
    callee = re.findall(r"(FUN_[0-9a-f]+)\(", r["text"])
    r = q("native_decompile", path=f"{N}/loan_O2_stripped", target=callee[0])
    t = r["text"]
    q.done(all(x in t for x in ("500001", "2500001", "10000001", "99999999", "1250", "975", "725", "549", "300", "120000")) or
           all(x in t.lower() for x in ("0x7a121", "0x2625a1", "0x989681", "0x4e2", "0x3cf", "0x2d5", "0x225", "300", "120000")), f"callee {callee[0]}")

    q = Q("N6 record layout recparse_O0")
    r = q("native_decompile", path=f"{N}/recparse_O0", target="parse_record")
    t = r["text"]
    q.done(all(x in t for x in ("0x50", "0x3c", "0x3d", "0xfffffffa", "0xfffffffb", "0x28", "0x30")), "offsets/codes in pseudo-C")

    q = Q("N7 recparse_O2_stripped")
    r = q("native_strings", path=f"{N}/recparse_O2_stripped", pattern="bad record")
    ref = r["items"][0]["refs"][0]["from"] if r["items"] and r["items"][0]["refs"] else None
    r = q("native_functions", path=f"{N}/recparse_O2_stripped", sort="size", min_size=100)
    big = r["items"][0]["address"]
    r = q("native_decompile", path=f"{N}/recparse_O2_stripped", target=big)
    q.done("-6" in r["text"] or "0xfffffffa" in r["text"], f"parser {big}; xref of error string -> {ref}")

    q = Q("N8 license_O0 compare value")
    r1 = q("native_decompile", path=f"{N}/license_O0", target="check_license")
    r2 = q("native_decompile", path=f"{N}/license_O0", target="mix")
    q.done("0x6799eb4f" in (r1["text"] + r2["text"]).lower() or "5a17c0de" in (r1["text"] + r2["text"]).lower(), "")

    q = Q("N9 license_O2_stripped scalar search")
    r = q("native_find_constant", path=f"{N}/license_O2_stripped", value="0x6799eb4f")
    hits = [i for i in r["items"] if i["kind"] == "instruction"]
    q.done(bool(hits) and hits[0]["function"] is not None, str(hits[:1]))

    q = Q("N10 callers + callgraph loan_O0")
    r = q("native_xrefs", path=f"{N}/loan_O0", target="lookup_rate_bp", kind="calls")
    ok1 = any(i["function"] == "monthly_interest" for i in r["items"])
    r = q("native_callgraph", path=f"{N}/loan_O0", target="main", depth=3)
    ok2 = ["monthly_interest", "round_half_even_div"] == [e[1] for e in r["data"]["edges"] if e[0] == "monthly_interest"][:2] or \
        any(e == ["monthly_interest", "round_half_even_div"] for e in r["data"]["edges"])
    q.done(ok1 and ok2, f"edges={r['data']['edges']}")

    q = Q("N11 stripped caller recovery (REA returned [] here)")
    r = q("native_xrefs", path=f"{N}/loan_O2_stripped", target="0x101280", kind="calls")
    q.done(any(i["function"] == "main" for i in r["items"]), "REA: empty list + partial flag")


def managed():
    D1, D2, J1, J2, W1 = f"{M}/cs/out-v1/Acme.Bank.dll", f"{M}/cs/out-v2/Acme.Bank.dll", f"{M}/out/bank-v1.jar", f"{M}/out/bank-v2.jar", f"{M}/out/bank-v1.war"
    q = Q("M1 identify .NET"); r = q("identify", path=D1)
    d = r["data"]; q.done(d["runtime"] == ".NET" and "8.0" in d["dotnet"].get("target_framework", ""), d["dotnet"]["target_framework"])
    q = Q("M2 API surface .NET"); r = q("net_members", path=D1)
    q.done(any(i["name"] == "AnnualInterest" for i in r["items"]) and any(i["name"] == "GetPostSql" for i in r["items"]), r["summary"][:80])
    q = Q("M3 rounding rule .NET"); r = q("net_decompile", path=D1, type="InterestCalculator", member="AnnualInterest")
    q.done("MidpointRounding.ToEven" in r["text"])
    q = Q("M4 tier rates .NET"); r = q("net_decompile", path=D1, type="InterestCalculator", member="AnnualInterest")
    q.done(all(x in r["text"] for x in ("0.0150m", "0.0275m", "0.0425m")))
    q = Q("M5 what changed v1->v2 .NET"); r = q("net_diff", a=D1, b=D2)
    s = r["summary"]; q.done("0.0275m -> 0.0300m" in s and "ToEven -> MidpointRounding.AwayFromZero" in s and '"v1" -> "v2"' in s, s[:120])
    q = Q("M6 SQL/conn strings .NET"); r = q("net_strings", path=D1, sql_only=True)
    v = " ".join(i["value"] for i in r["items"]); q.done("ACCT_MASTER" in v and "TXN_LEDGER" in v and "Server=corebank-db01" in v and "-- reversal" in v)
    q = Q("M7 full strings .NET"); r = q("net_strings", path=D1)
    q.done(any("reversal" in i["value"] for i in r["items"]), r["summary"])
    if os.path.exists(f"{M}/tools/humanizer.nupkg"):
        q = Q("M8 scale: Humanizer 308KB"); hz = "/home/user/eval/managed/nuget/lib/netstandard2.0/Humanizer.dll"
        r = q("net_members", path=hz); q.done(r.get("bytes_returned", 0) <= 8192 and "error" not in r, r.get("summary", "")[:100])
    q = Q("M9 Java rounding"); r = q("java_decompile", path=J1, cls="com.acme.bank.InterestCalculator", member="annualInterest")
    q.done("RoundingMode.HALF_EVEN" in r["text"])
    q = Q("M10 Java what changed"); r = q("java_diff", a=J1, b=J2); s = r["summary"]
    q.done("HALF_EVEN -> RoundingMode.HALF_UP" in s and '"v1" -> "v2"' in s and '"0.0275" -> "0.0300"' in s, s[:140])
    q = Q("M11 Java SQL/JDBC"); r = q("java_strings", path=J1, sql_only=True); v = " ".join(i["value"] for i in r["items"])
    q.done("ACCT_MASTER" in v and "jdbc:oracle" in v and "UPDATE" in v and len(r["items"]) == 4)
    q = Q("M12 Java fixed-width parser schema"); r = q("java_decompile", path=J1, cls="com.acme.bank.RecordParser")
    q.done("RV" in r["text"] and "XX" in r["text"])
    q = Q("M13 WAR"); r = q("java_decompile", path=W1, cls="com.acme.bank.InterestCalculator", member="annualInterest")
    q.done("HALF_EVEN" in r["text"], "REA decompile rejected .war")
    q = Q("M13b WAR diff"); r = q("java_diff", a=W1, b=f"{M}/out/bank-v2.war"); q.done("HALF_UP" in r["summary"], r["summary"][:100])


def robust():
    import tempfile, signal
    tmp = tempfile.mkdtemp()
    def mk(name, data):
        p = os.path.join(tmp, name); open(p, "wb").write(data); return p
    good = open(f"{N}/loan_O0", "rb").read()
    cases = [("empty file", "identify", mk("e.bin", b"")), ("truncated ELF 100B", "identify", mk("t.elf", good[:100])),
             ("truncated ELF 9KB native_info", "native_info", mk("t2.elf", good[:9000])),
             ("garbage as .dll net_members", "net_members", mk("g.dll", os.urandom(5000))),
             ("truncated dll net_members", "net_members", mk("t.dll", open(f"{M}/cs/out-v1/Acme.Bank.dll", "rb").read()[:3000])),
             ("garbage as jar java_classes", "java_classes", mk("g.jar", b"PK\x03\x04" + os.urandom(3000))),
             ("truncated jar java_members", "java_members", mk("t.jar", open(f"{M}/out/bank-v1.jar", "rb").read()[:2500])),
             ("jar passed to net_members", "net_members", f"{M}/out/bank-v1.jar"),
             ("native_info on a jar", "native_info", f"{M}/out/bank-v1.jar"),
             ("nonexistent path", "identify", "/nonexistent/x")]
    for name, tool, p in cases:
        t = time.time(); r = dispatch(tool, {"path": p}); dt = time.time() - t
        err = r.get("error")
        print(f"{'OK  ' if dt < 60 else 'SLOW'} {name}: {dt:.1f}s -> " + (f"error {err['code']}: {err['message'][:90]}" if err else f"result: {r['summary'][:80]} limitations={r['limitations'][:1]}"))
    # unbounded child: supervised timeout + group kill
    from lite.common import run_supervised
    t = time.time(); r = run_supervised(["sh", "-c", "sleep 300 & sleep 300"], timeout=2); alive = subprocess.run(["pgrep", "-f", "sleep 300"], capture_output=True).stdout
    print(f"timeout kill: killed={r.killed} after {time.time() - t:.1f}s, leftover sleep procs={len(alive.split())}")
    r = run_supervised(["python3", "-c", "x=bytearray(3*1024**3);import time;time.sleep(30)"], timeout=30, mem_mb=500)
    print(f"memory limit: killed={r.killed} after {r.elapsed:.1f}s")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("native", native), ("managed", managed), ("robust", robust)):
        if which in ("all", name):
            fn()
    if ROWS:
        print("\n| Question | Calls | Bytes | Wall s | Correct | Note |\n|---|---|---|---|---|---|")
        for r in ROWS:
            print("| " + " | ".join(map(str, r)) + " |")
