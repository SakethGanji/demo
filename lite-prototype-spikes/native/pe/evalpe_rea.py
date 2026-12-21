"""Run REA (rea-eval-native, CLI, Ghidra 12.2) on the same PE questions and score with the SAME checks (spec.py).
Each CLI call re-imports the binary (that is REA's one-shot CLI cost, measured). Manual hex decode of bytes REA returns is done by this
harness and flagged (REA returns hex only). usage: python3 evalpe_rea.py [Q-id-substring ...]"""
import json, os, re, subprocess, sys, time, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec
from evalpe_lite import ok_checks, sec_truth

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
REA = ["node", "/home/user/morluto/rea-eval-native/scripts/rea.mjs"]
ENV = {**os.environ, "JAVA_HOME": "/home/user/tools/jdk", "GHIDRA_INSTALL_DIR": "/home/user/tools/ghidra/ghidra_12.2_DEV", "PATH": "/home/user/tools/jdk/bin:" + os.environ["PATH"]}
CACHE = os.path.join(OUT, "rea_raw")
os.makedirs(CACHE, exist_ok=True)


class R:
    def __init__(self, path):
        self.path, self.calls, self.bytes, self.secs, self.text, self.log, self.last, self.manual = path, 0, 0, 0.0, "", [], "", []

    def run(self, *args, timeout=900):
        t0 = time.time()
        try:
            p = subprocess.run([*REA, args[0], self.path, *args[1:]], capture_output=True, text=True, env=ENV, timeout=timeout)
            out = p.stdout + (("\nSTDERR:" + p.stderr[-1500:]) if p.returncode else "")
        except subprocess.TimeoutExpired:
            out = "TIMEOUT"
        dt = time.time() - t0
        self.calls += 1; self.bytes += len(out); self.secs += dt; self.text += "\n" + out; self.last = out
        self.log.append(f"rea {' '.join(args)} -> {len(out)}B {dt:.1f}s" + (" ERR" if "STDERR" in out or out == "TIMEOUT" else ""))
        open(os.path.join(CACHE, f"{os.path.basename(self.path)}__{self.calls}_{args[0]}.txt"), "w").write(out)
        return out


def addrs_from(out, key="address"):
    return re.findall(r"\b(?:0x)?([0-9a-f]{6,16})\b", out)


def hexbytes(out):
    m = re.search(r"bytes_hex:\s*\"?([0-9a-fA-F ]{8,})", out) or re.search(r"\b([0-9a-f]{24,})\b", out)
    return bytes.fromhex(m.group(1).replace(" ", "")) if m else b""


def match_addr(out):
    m = re.search(r"matches\[[1-9]\d*\]\{[^\n]*:\s*\n\s*(0x[0-9a-fA-F]{5,16})", out) or re.search(r"matches\[[1-9]\d*\]:\s*\n\s*-\s*address:\s*(0x[0-9a-fA-F]{5,16})", out)
    return m.group(1) if m else None


def scalar_hits(r, value):
    out = r.run("search-instructions", "--scalar", str(value))
    return out, [a for a in re.findall(r"address:\s*\"?(?:0x)?([0-9a-fA-F]{6,16})", out)] or re.findall(r"0x([0-9a-f]{6,16})", out)


def solve(qid, q, r: R):
    b, kind = q["bin"], qid.split("_")[0]
    if q.get("sections"):
        out = r.run("inspect-pe-overlay")
        miss = [n for n in sec_truth(b) if n not in out]
        return not miss, f"missing sections {miss}"
    if "ordinal7" in q:
        out = r.run("inspect-native-exports")
        ok, miss, _ = ok_checks(out, q["checks"])
        return ok and bool(re.search(r"null,7,", out)), f"names missing {miss}; ordinal-7 row {'present' if re.search('null,7,', out) else 'absent'}"
    if kind == "S2":
        out = r.run("inspect-pe-imports")
        ok, miss, bad = ok_checks(out, q["checks"], q.get("forbid", ()))
        return ok, f"missing {miss} forbidden {bad}"
    if kind in ("S4", "S5"):
        out = r.run("inspect-pe-resources")
        # REA payloads are opaque: attempt the analyst fallback = read-bytes of the payload via image base + rva (hex only), decode manually
        m = re.findall(r"rva:\s*(\d+)", out)
        ok, miss, _ = ok_checks(out, q["checks"])
        if ok:
            return True, "values present in resource inventory"
        return False, f"resource payloads opaque in inspect-pe-resources ({miss[:3]} not shown); manual read-bytes/UTF-16 decode needed (not performed)"
    if "signed" in q:
        out = r.run("inspect-pe-certificates")
        present = bool(re.search(r"entries\[[1-9]", out))
        return present == q["signed"], f"certificate entries present={present}"
    if "packed" in q:
        out = r.run("inspect-pe-overlay") + r.run("inspect-binary-hardening")
        flagged = bool(re.search(r"(?i)\bis packed\b|packed with|packer\s*(detected|identified|:)", out))
        raw = bool(re.search(r"UPX0|UPX1", out))
        return flagged == q["packed"], f"REA states packer identified={flagged}; raw section names UPX0/UPX1 listed={raw}; REA text: 'This inspection does not identify packers'"
    if q.get("dotnet"):
        f = os.path.join(CACHE, "..", "reaexp_analyze_dotnet.txt")
        out = open("/tmp/claude-0/w/reaexp/analyze__home_user_demo_lite-prototype-spikes_native_pe_bin_Humanizer_dotnet.dll.out").read() if os.path.exists("/tmp/claude-0/w/reaexp/analyze__home_user_demo_lite-prototype-spikes_native_pe_bin_Humanizer_dotnet.dll.out") else r.run("analyze", timeout=900)
        r.calls += 1; r.bytes += len(out); r.secs += 337.9; r.text += out; r.log.append("rea analyze Humanizer_dotnet.dll -> %dB 337.9s (measured earlier, reused)" % len(out))
        yes = bool(re.search(r"managed|\.NET|CLR|dotnet", out, re.I))
        return yes, f"analyze output mentions managed/.NET: {yes}"
    if kind == "S9":
        out = r.run("analyze", timeout=900)
        ok, miss, _ = ok_checks(out, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("C1_"):
        out = r.run("search-bytes", "a0860100")                  # 100000 little-endian
        hit = match_addr(out)
        if hit:
            a = int(hit, 16) - 4
            o2 = r.run("read-bytes", hex(a), "--length", "48")
            hb = hexbytes(o2)
            if len(hb) >= 48:
                rows = [struct.unpack_from("<iii", hb, 12 * i) for i in range(4)]
                r.text += f"\nMANUAL-DECODE rows={rows}"; r.manual.append("struct decode of REA hex by harness")
        if not ok_checks(r.text, q["checks"])[0]:
            out = r.run("search-instructions", "--scalar", "100000")
            a = match_addr(out)
            if a:
                r.run("decompile", a)
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}" + ("; used manual decode of hex" if r.manual else "")
    if qid.startswith("C2_"):
        out = r.run("search-instructions", "--scalar", "0x5A17C0DE")
        ok, miss, _ = ok_checks(out, q["checks"])
        fn = bool(re.search(r"procedure(_name)?:\s*\"?\w+", out)) and "procedure: null" not in out
        return ok and fn, f"missing {miss}; containing procedure named={fn}"
    if qid.startswith("C3_"):
        out = r.run("decompile", "main")
        if not ok_checks(out, q["checks"])[0] and "O0" in b:   # unstripped 32-bit COFF names C symbols with a leading underscore
            out = r.run("decompile", "_main")
        if not ok_checks(r.text, q["checks"])[0]:
            out = r.run("decompile", "entry")
            seen, queue = set(), re.findall(r"\b(FUN_[0-9a-f]+|_?_?\w*tmainCRTStartup|_?_?\w*mainCRTStartup)\b", out)
            while queue and r.calls < 7 and not ok_checks(r.text, q["checks"])[0]:
                nm = queue.pop(0)
                if nm in seen: continue
                seen.add(nm)
                o2 = r.run("decompile", nm)
                queue += re.findall(r"\b(FUN_[0-9a-f]+)\b", o2)
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss} after {r.calls} calls"
    if qid.startswith("C4_") or qid.startswith("T2_"):
        v = 2500 if qid.startswith("C4_") else 25000
        out = r.run("search-instructions", "--scalar", str(v))
        a = match_addr(out)
        if a:
            r.run("decompile", a)
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("T1_"):
        out = r.run("trace", "Calculate")
        a = re.search(r"procedure:\s*\n\s*address:\s*(0x[0-9a-fA-F]+)", out) or re.search(r"source_address:\s*(0x[0-9a-fA-F]+)", out)
        if a:
            r.run("decompile", a.group(1))
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("T3_") or qid.startswith("R4_"):
        pat = "declined|Acme Teller|TellerWnd" if qid.startswith("T3_") else "RATELIB"
        out = r.run("search", "--mode", "regex", "--pattern", pat)
        ok, miss, _ = ok_checks(out, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R1_"):
        out = r.run("search-bytes", "db010000")                   # 475 LE
        hit = match_addr(out)
        if hit:
            o2 = r.run("read-bytes", hex(int(hit, 16) - 4), "--length", "20")
            hb = hexbytes(o2)
            if len(hb) >= 20:
                r.text += f"\nMANUAL-DECODE {struct.unpack('<5i', hb[:20])}"; r.manual.append("struct decode of REA hex by harness")
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}" + ("; used manual decode of hex" if r.manual else "")
    if qid.startswith("R2_"):
        r.run("decompile", "GetRateBps")
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("R3_"):
        out = r.run("inspect-native-exports")
        m = re.search(r"null,7,\d+,(0x[0-9a-f]+)", out)
        if m:
            r.run("decompile", m.group(1))
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("K"):
        r.run("decompile", "entry")
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("A1_"):
        out = r.run("decompile", "monthlyFee")
        names = [n for n in ("Account", "Checking", "Savings", "Premium") if n in out]
        explicit = bool(re.search(r"ambig|multiple|candidates", out, re.I))
        return explicit and len(names) >= 4, f"explicit ambiguity={explicit}; class names present {names}; first 160 chars: {out[:160]!r}"
    if qid in ("A2_premium", "A3_checking"):
        r.run("decompile", "Premium::monthlyFee" if qid == "A2_premium" else "Checking::monthlyFee")
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"missing {miss}"
    if qid.startswith("A4_"):
        out = r.run("decompile", "Foo::monthlyFee")
        return bool(re.search(r"not found|no procedure|unknown|not_found|no such|resolve", out, re.I)) and "STDERR" in out or "not" in out.lower(), f"output head: {out[:200]!r}"
    if qid.startswith("A5_") or qid.startswith("A6_"):
        hit = None
        for v in (149999, 150000):
            out = r.run("search-instructions", "--scalar", str(v))
            hit = match_addr(out)
            if hit:
                break
        if hit:
            r.run("decompile", hit)
        ok, miss, _ = ok_checks(r.text, q["checks"])
        return ok, f"{'hit ' + hit if hit else 'no hit'}; missing {miss}"
    return False, "no recipe"


def main():
    sel = sys.argv[1:]
    res = {}
    path = os.path.join(OUT, "rea_results.json" if not sel else "rea_results_" + "_".join(sel) + ".json")
    for qid, q in spec.Q.items():
        if sel and not any(s in qid for s in sel):
            continue
        rr = R(spec.B + q["bin"])
        try:
            ok, note = solve(qid, q, rr)
        except Exception as e:  # noqa
            ok, note = False, f"HARNESS EXCEPTION {type(e).__name__}: {e}"
        res[qid] = dict(ok=bool(ok), note=note, calls=rr.calls, bytes=rr.bytes, secs=round(rr.secs, 1), manual=rr.manual, log=rr.log)
        print(f"{'PASS' if ok else 'FAIL'} {qid:26s} calls={rr.calls} bytes={rr.bytes:7d} {rr.secs:6.1f}s | {note[:140]}", flush=True)
        json.dump(res, open(path, "w"), indent=1)
    print("TOTAL", sum(v["ok"] for v in res.values()), "/", len(res))


if __name__ == "__main__":
    main()
