"""go_pack / rust_pack / native_disasm on fixtures built at run time (go build -ldflags '-s -w', cargo build --release strip=true). Skips a half when its toolchain is absent.
Run: python tests/test_go_rust_pack.py"""
import json, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from lite.tools import dispatch

bad = 0
def check(name, ok, note=""):
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name} {note}")

def full(r):
    return json.load(open(r["raw_output"]))

GO = next((p for p in (shutil.which("go"), "/usr/local/go/bin/go") if p and os.path.exists(p)), None)
CARGO = next((p for p in (shutil.which("cargo"), "/root/.cargo/bin/cargo") if p and os.path.exists(p)), None)
W = tempfile.mkdtemp(prefix="lite-gorust-")
GOSRC = '''package main
import ("fmt";"net/http";"regexp";"encoding/json")
type Config struct {
	Region string `json:"region_code"`
	Rate   float64 `json:"fx_rate"`
}
var re = regexp.MustCompile(`^ACCT-[0-9]{8}$`)
//go:noinline
func quote(c Config) string { b, _ := json.Marshal(c); return fmt.Sprintf("surcharge-tier-gamma:%s", string(b)) }
func main() {
	http.HandleFunc("/v2/ledger/settle", func(w http.ResponseWriter, r *http.Request) { fmt.Fprintln(w, quote(Config{"EU", 0.0375}), re.MatchString("x")) })
	http.ListenAndServe(":8099", nil)
}
'''
RSSRC = '''fn main() {
    let args: Vec<String> = std::env::args().collect();
    let v: Vec<u32> = vec![1, 2, 3];
    println!("settlement-batch started for desk {} with fee {}", "EMEA-77", args.len());
    println!("rate {} code {}", 0.0425, v[args.len() + 5]);
}
'''
if GO:
    d = os.path.join(W, "gofx"); os.makedirs(d)
    open(os.path.join(d, "go.mod"), "w").write("module example.com/ratesvc\ngo 1.21\n")
    open(os.path.join(d, "main.go"), "w").write(GOSRC)
    exe = os.path.join(W, "go_fx")
    r = subprocess.run([GO, "build", "-ldflags", "-s -w", "-o", exe, "."], cwd=d, capture_output=True, text=True, env={**os.environ, "GOFLAGS": "-mod=mod", "CGO_ENABLED": "0"})
    check("go fixture builds", r.returncode == 0, r.stderr[:200])
    if r.returncode == 0:
        res = dispatch("go_pack", {"path": exe})
        data = res.get("data", {})
        f = full(res)
        names = {i["name"]: i for i in f["items"] if i["kind"] == "function"}
        check("go: version + module path from buildinfo", str(data.get("go_version", "")).startswith("go1.") and data.get("module") == "example.com/ratesvc", str(data.get("go_version")))
        check("go: stripped binary still yields user function names", {"main.quote", "main.main"} <= set(names), str(sorted(n for n in names if n.startswith("main."))))
        check("go: file:line recovered from pclntab", names.get("main.quote", {}).get("file", "").endswith("main.go") and names["main.quote"].get("line") == 9, str(names.get("main.quote")))
        check("go: user vs std classes", names["main.main"]["class"] == "user" and any(i["class"] == "std" for i in names.values()))
        strs = {i["text"] for i in f["items"] if i["kind"] == "string"}
        for want in ("surcharge-tier-gamma:%s", "/v2/ledger/settle", "^ACCT-[0-9]{8}$"):
            check(f"go: string literal recovered {want!r}", want in strs)
        check("go: user strings attributed to user functions", "/v2/ledger/settle" in data.get("user_strings", []), str(data.get("user_strings")))
        tags = [i for i in f["items"] if i["kind"] == "struct_tag"]
        check("go: struct tags with field names", any(t["field"] == "Region" and t["tag"] == 'json:"region_code"' for t in tags), str(tags[:4]))
        check("go: type name main.Config", any(i["kind"] == "type_name" and i["name"].endswith("main.Config") for i in f["items"]))
        check("go: heuristics flagged partial", res.get("partial") is True and res.get("untrusted_content") is True)
        check("go: user_only filter", all(i["class"] == "user" for i in full(dispatch("go_pack", {"path": exe, "section": "functions", "user_only": True}))["items"]))
        check("go: bad section rejected", "error" in dispatch("go_pack", {"path": exe, "section": "x"}))
        nd = dispatch("native_disasm", {"path": exe, "target": "main.quote", "length": 64})
        check("disasm: resolves a stripped Go function by name and decodes", nd.get("items") and "push" in " ".join(i["text"] for i in nd["items"]) , str(nd.get("error") or nd.get("summary")))
        check("disasm: range cap", dispatch("native_disasm", {"path": exe, "target": "0x401000", "length": 10**7}).get("error", {}).get("code") == "range_too_large")
        check("disasm: unknown symbol", dispatch("native_disasm", {"path": exe, "target": "no.such"}).get("error", {}).get("code") == "symbol_not_found")
        check("go_pack rejects non-Go", dispatch("go_pack", {"path": sys.executable}).get("error", {}).get("code") in ("not_go", "unsupported_format"))
else:
    print("SKIP go (no go toolchain)")

if CARGO:
    d = os.path.join(W, "rsfx"); os.makedirs(os.path.join(d, "src"))
    open(os.path.join(d, "Cargo.toml"), "w").write('[package]\nname = "ledgerjob"\nversion = "0.1.0"\nedition = "2021"\n[profile.release]\nstrip = true\n')
    open(os.path.join(d, "src/main.rs"), "w").write(RSSRC)
    r = subprocess.run([CARGO, "build", "--release", "--offline"], cwd=d, capture_output=True, text=True)
    exe = os.path.join(d, "target/release/ledgerjob")
    check("rust fixture builds", r.returncode == 0 and os.path.exists(exe), r.stderr[-200:])
    if os.path.exists(exe):
        res = dispatch("rust_pack", {"path": exe})
        data, f = res.get("data", {}), full(res)
        check("rust: rustc version + commit", bool((data.get("rustc") or {}).get("version")) and bool(data.get("rustc_commits")), str(data.get("rustc")))
        check("rust: std crates + user file path", {"core", "std"} <= set(data.get("std_crates", [])) and "src/main.rs" in data.get("user_files", []), str(data.get("user_files")))
        check("rust: panic location in user file with line", any(i["kind"] == "panic_location" and i["file"] == "src/main.rs" and i["line"] == 5 for i in f["items"]), str([i for i in f["items"] if i["kind"] == "panic_location" and i["file"] == "src/main.rs"]))
        tm = [i for i in f["items"] if i["kind"] == "fmt_template"]
        check("rust: fmt template pieces decoded", any("settlement-batch started for desk" in t["template"] and "{}" in t["template"] for t in tm), str([t["template"] for t in tm if t["class"] == "user"]))
        check("rust: user template classed user, std templates not", any(t["class"] == "user" and "settlement-batch" in t["template"] for t in tm) and any(t["class"] != "user" for t in tm))
        check("rust: inlined-main hint + partial flags", data["hints"]["inlined_main_hint"] is True and res.get("partial") is True)
        check("rust_pack rejects non-Rust", dispatch("rust_pack", {"path": sys.executable}).get("error", {}).get("code") in ("not_rust", "unsupported_format"))
        nd = dispatch("native_disasm", {"path": exe, "target": "0x1" + "5050", "length": 32})
        check("disasm: Rust stripped address range", bool(nd.get("items")), str(nd.get("error") or nd.get("summary")))
else:
    print("SKIP rust (no cargo)")
shutil.rmtree(W, ignore_errors=True)
print("TOTAL", "ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
