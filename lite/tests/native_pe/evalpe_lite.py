"""Run Lite on the PE question set and score with spec.py checks. Run with the pyghidra venv python (daemon is started by Lite itself).
usage: LITE_HOME=... python evalpe_lite.py [Q-id-substring ...]"""
import json, os, re, sys, time
sys.path.insert(0, os.environ.get("LITE_CODE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lite.tools import dispatch
import spec

OUT = os.path.join(os.environ.get("LITE_HOME", "/tmp"), "pe-results")
os.makedirs(OUT, exist_ok=True)


class Run:
    def __init__(self, path):
        self.path, self.calls, self.bytes, self.secs, self.text, self.log, self.last = path, 0, 0, 0.0, "", [], None

    def call(self, tool, **kw):
        t0 = time.time()
        r = dispatch(tool, {"path": self.path, **kw} if tool not in ("page",) else kw)
        dt = time.time() - t0
        s = json.dumps(r, default=str)
        self.calls += 1; self.bytes += len(s); self.secs += dt; self.text += "\n" + s
        self.log.append(f"{tool}({', '.join(f'{k}={v}' for k, v in kw.items())}) -> {len(s)}B {dt:.1f}s" + (f" ERROR {r['error']['code']}" if "error" in r else ""))
        self.last = r
        return r


def items(r):
    if "error" in r:
        return []
    if r.get("items") is not None:
        full = r.get("items") or []
        if r.get("next_cursor") and os.path.exists(r.get("raw_output", "")):
            try:
                return json.load(open(r["raw_output"]))["items"] or full
            except Exception:
                pass
        return full
    return []


def sec_truth(name):
    names = []
    for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "truth", name + ".sections.txt")):
        m = re.match(r"\s+\d+\s+(\S+)\s+[0-9a-f]{8}", l)
        if m:
            names.append(m.group(1))
    return names


def ok_checks(text, checks, forbid=()):
    low = text.lower()
    miss = [alts[0] for alts in checks if not any(a.lower() in low for a in spec.expand(alts))]
    bad = [f for f in forbid if f.lower() in low]
    return (not miss and not bad), miss, bad


def data_of(r):
    if "error" in r:
        return {}
    if r.get("data"):
        return r["data"]
    try:
        return json.load(open(r["raw_output"]))["data"]
    except Exception:
        return {}


def solve(qid, q, R: Run):
    b, kind = q["bin"], qid.split("_")[0]
    if q.get("sections"):
        r = R.call("pe_info", section="sections")
        names = sec_truth(b)
        miss = [n for n in names if n not in R.text]
        return not miss, f"missing sections {miss}" if miss else f"all {len(names)} section names present"
    if kind in ("S2", "S4", "S5") or "ordinal7" in q:
        sect = {"S2": "imports", "S4": "version_info", "S5": "resources"}.get(kind, "exports")
        if "ordinal7" in q:
            R.call("pe_info", section="exports")
            ents = (data_of(R.last).get("exports") or {}).get("entries", [])
            has7 = any(e["ordinal"] == 7 and "name" not in e for e in ents)
            ok, miss, _ = ok_checks(R.text, q["checks"])
            return ok and has7, f"names missing {miss}; ordinal-7 unnamed entry {'present' if has7 else 'ABSENT'}"
        R.call("pe_info", section=sect)
        if kind == "S5":
            R.call("pe_info", section="string_table")
        ok, miss, bad = ok_checks(R.text, q["checks"], q.get("forbid", ()))
        return ok, f"missing {miss} forbidden-present {bad}"
    if "signed" in q:
        d = data_of(R.call("pe_info", section="sections"))
        got = d.get("authenticode", {}).get("present")
        return got == q["signed"], f"authenticode.present={got} {d.get('authenticode')}"
    if "packed" in q:
        d = data_of(R.call("pe_info", section="sections"))
        got = bool(d.get("packed"))
        return got == q["packed"], f"packed={d.get('packed')}"
    if q.get("dotnet"):
        i = R.call("identify")
        n = R.call("native_info")
        isnet = (data_of(i).get("runtime") == ".NET" or ".NET" in json.dumps(i))
        routed = "error" in n and n["error"]["code"] == "not_native" and "net_" in (n["error"].get("hint", "") + n["error"].get("message", ""))
        return isnet and routed, f"identify .NET={isnet}; native_info routed to net_*: {routed} ({n.get('error', {}).get('code')})"
    if kind == "S9":
        R.call("identify")
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    # ---------------- code questions
    if qid.startswith("C1_"):
        r = R.call("native_find_constant", value=100000)
        hit = next((i for i in items(r) if i["kind"].startswith("data32")), None)
        if hit:
            a = int(hit["address"], 16) - 4
            R.call("native_read_bytes", target=f"0x{a:x}", fmt="<iii", count=4)
        if not ok_checks(R.text, q["checks"])[0]:   # data hit absent or not a table (code bytes / immediates): decompile the function holding the instruction hit
            ih = next((i for i in items(r) if i.get("function_addr")), None)
            if ih:
                R.call("native_decompile", target="0x" + ih["function_addr"])
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("C2_"):
        r = R.call("native_find_constant", value=0x5A17C0DE)
        ok, miss, _ = ok_checks(R.text, q["checks"])
        fn = next((i["function"] for i in items(r) if i.get("function")), None)
        return ok and fn is not None, f"missing {miss}; containing function={fn}"
    if qid.startswith("C3_"):
        R.call("native_decompile", target="main")
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("C4_"):
        r = R.call("native_find_constant", value=2500)
        ih = next((i for i in items(r) if i["kind"] == "instruction"), None)
        if ih:
            R.call("native_decompile", target="0x" + (ih.get("function_addr") or ih["address"]))
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("T1_") or qid.startswith("T3_"):
        pat = "Calculate" if qid.startswith("T1_") else "declined|Acme Teller|TellerWnd"
        r = R.call("native_strings", pattern=pat)
        if qid.startswith("T1_"):
            refs = [x for i in items(r) for x in i.get("refs", [])]
            tgt = next((("0x" + x["from"]) for x in refs), None)
            if tgt:
                R.call("native_decompile", target=tgt)
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("T2_"):
        r = R.call("native_find_constant", value=25000)
        ih = next((i for i in items(r) if i["kind"] == "instruction"), None)
        if ih:
            R.call("native_decompile", target="0x" + (ih.get("function_addr") or ih["address"]))
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R1_"):
        r = R.call("native_find_constant", value=475)
        hit = next((i for i in items(r) if i["kind"].startswith("data32")), None)
        if hit:
            R.call("native_read_bytes", target=f"0x{int(hit['address'], 16) - 4:x}", fmt="<5i", count=1)
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R2_"):
        R.call("native_decompile", target="GetRateBps")
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R3_"):
        R.call("pe_info", section="exports")
        d = data_of(R.last)
        e7 = next(e for e in d["exports"]["entries"] if e["ordinal"] == 7)
        R.call("native_decompile", target=hex(int(d["image_base"], 16) + int(e7["rva"], 16)))
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R4_"):
        R.call("native_strings", pattern="RATELIB")
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("K"):
        r = R.call("native_decompile", target="entry")
        for _ in range(2):   # an analyst pages when the 8 KB budget cut the answer
            if r.get("next_cursor") and not ok_checks(R.text, q["checks"])[0]:
                r = R.call("page", cursor=r["next_cursor"])
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("A1_"):
        r = R.call("native_decompile", target="monthlyFee")
        e = r.get("error", {})
        names = [n for n in ("Account", "Checking", "Savings", "Premium") if n in e.get("message", "")]
        return e.get("code") == "ambiguous_name" and len(names) == 4, f"code={e.get('code')} candidates named {names}"
    if qid in ("A2_premium", "A3_checking"):
        R.call("native_decompile", target="Premium::monthlyFee" if qid == "A2_premium" else "Checking::monthlyFee")
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("A4_"):
        r = R.call("native_decompile", target="Foo::monthlyFee")
        return r.get("error", {}).get("code") == "symbol_not_found", f"code={r.get('error', {}).get('code')}"
    if qid.startswith("A5_") or qid.startswith("A6_"):
        hit = None
        for v in (149999, 150000):
            r = R.call("native_find_constant", value=v)
            hit = next((i for i in items(r) if i["kind"] == "instruction"), None)
            if hit:
                break
        if hit:
            R.call("native_decompile", target="0x" + hit["address"])
        info = f"constant hit at {hit['address']} function={hit.get('function')}" if hit else "no instruction hit"
        ok, miss, _ = ok_checks(R.text, q["checks"])
        return ok, f"{info}; missing {miss}"
    return False, "no recipe"


def main():
    sel = sys.argv[1:]
    res = {}
    for qid, q in spec.Q.items():
        if sel and not any(s in qid for s in sel):
            continue
        R = Run(spec.B + q["bin"])
        try:
            ok, note = solve(qid, q, R)
        except Exception as e:  # noqa
            ok, note = False, f"HARNESS/TOOL EXCEPTION {type(e).__name__}: {e}"
        res[qid] = dict(ok=bool(ok), note=note, calls=R.calls, bytes=R.bytes, secs=round(R.secs, 1), log=R.log)
        print(f"{'PASS' if ok else 'FAIL'} {qid:26s} calls={R.calls} bytes={R.bytes:6d} {R.secs:5.1f}s | {note[:150]}", flush=True)
        json.dump(res, open(os.path.join(OUT, (os.environ.get("OUTNAME", "lite_results") + ".json") if not sel else "lite_results_partial.json"), "w"), indent=1)
    print("TOTAL", sum(v["ok"] for v in res.values()), "/", len(res))


if __name__ == "__main__":
    main()
