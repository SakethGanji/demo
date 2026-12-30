"""Case sources. (1) GOLDEN markdown ('## Commands' fenced block + '## Output'): the command block is run under bash with SHIM executables for the
program names (curl, java, dotnet, php ...) that only log their argv/cwd as JSON and do nothing: loops, variables and quoting are expanded by the real
shell and NOTHING from the application executes. `kill`/`sleep` are neutralised. The expected output blocks are not used as the oracle (the oracle is recorded
from the ORIGINAL in the sandbox); golden_output() returns them for a cross-check. (2) JSON case files. (3) mutate_cases(): boundary/empty/long variants of seed cases."""
from __future__ import annotations
import datetime as dt, json, os, re, shlex, subprocess, sys, tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

SHIM = "#!%s\nimport json,os,sys\nopen(os.environ['DT_LOG'],'a').write(json.dumps({'prog':os.path.basename(sys.argv[0]),'argv':sys.argv[1:],'cwd':os.getcwd()})+'\\n')\n"
PRELUDE = r"""kill(){ :; }; sleep(){ :; }; wait(){ :; }
__dt(){ local -a a; local w t p n c="$BASH_COMMAND"; local rx='^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=("[^"]*"|'"'"'[^'"'"']*'"'"'|[^[:space:]]*)[[:space:]]*'
  while [[ "$c" =~ $rx ]]; do c=${c:${#BASH_REMATCH[0]}}; done
  read -ra a <<<"$c"; set -- "${a[@]}"
  w=$1; [ -z "$w" ] && return 0
  if [[ "$w" == \$* ]]; then n=${w#\$}; n=${n#\{}; n=${n%\}}; w=${!n%% *}; [ -z "$w" ] && return 0; fi
  case "$w" in */*) return 1;; esac
  t=$(type -t "$w" 2>/dev/null)
  case "$t" in file) p=$(type -P "$w"); case "$p" in "$DT_SHIM"/*) return 0;; esac; return 1;; esac
  return 0; }
shopt -s extdebug; trap __dt DEBUG
"""   # DEBUG trap + extdebug: a simple command whose program is a file outside the shim dir, or has a slash, is SKIPPED (never executed)


def _blocks(md):
    return re.findall(r"```\n(.*?)```", md, re.S)


def golden_commands(md_path):
    b = _blocks(Path(md_path).read_text())
    return b[0] if b else ""


def golden_output(md_path):
    b = _blocks(Path(md_path).read_text())
    return b[1] if len(b) > 1 else ""


def _curl_case(argv):
    m, hd, body, url = "GET", {}, None, None
    it = iter(argv)
    for a in it:
        if a == "-X":
            m = next(it)
        elif a == "-H":
            k, _, v = next(it).partition(":")
            hd[k.strip()] = v.strip()
        elif a in ("-d", "--data"):
            body = next(it)
            m = "POST" if m == "GET" else m
        elif a.startswith("-"):
            continue
        else:
            url = a
    from urllib.parse import urlsplit
    u = urlsplit(url)
    return {"adapter": "http", "method": m, "target": u.path + (("?" + u.query) if u.query else ""), "headers": hd, **({"body": body} if body is not None else {})}


def harvest_golden(md_path, root, app, programs=("java", "dotnet", "php", "python3"), curl=True, max_cases=1000):
    """-> list of cases. root: directory the golden commands are relative to (the corpus dir that contains delivered/); app: delivered subdir used to relativise cwd."""
    cmds = golden_commands(md_path)
    with tempfile.TemporaryDirectory(prefix="dt-harvest-") as td:
        shim = Path(td, "bin")
        shim.mkdir()
        log = Path(td, "log")
        log.touch()
        for p in (*programs, *(("curl",) if curl else ()), "node", "gunicorn", "python", "head"):
            f = shim / p
            f.write_text(SHIM % sys.executable)
            f.chmod(0o755)
        script = PRELUDE + cmds.replace("/tmp/", td + "/")
        subprocess.run(["bash", "-c", script], cwd=root, env={"PATH": f"{shim}:/usr/bin:/bin", "DT_LOG": str(log), "DT_SHIM": str(shim), "HOME": td}, capture_output=True, timeout=60)
        recs = [json.loads(l) for l in log.read_text().splitlines()]
    cases, base = [], os.path.join(root, "delivered", app)
    for r in recs:
        if r["prog"] in ("node", "gunicorn", "head", "python"):
            continue
        if r["prog"] == "curl":
            c = _curl_case(r["argv"])
        else:
            c = {"adapter": "cli", "argv": [r["prog"], *r["argv"]], "cwd": os.path.relpath(r["cwd"], base) if r["cwd"].startswith(base) else "."}
        c["id"] = f"{app}-{len(cases) + 1:03d}"
        c["provenance"] = f"golden:{Path(md_path).name}#{len(cases) + 1}"
        cases.append(c)
        if len(cases) >= max_cases:
            break
    return cases


def load_jsonl_cases(path):
    """Case-file ingest for the jsonl_cmd adapter: one JSON object per line {id, request, expected?}; `expected` (a recording made elsewhere) is kept for the cross-check, never used as the oracle."""
    cs = []
    for n, l in enumerate(Path(path).read_text().splitlines(), 1):
        if not l.strip():
            continue
        d = json.loads(l)
        if "request" not in d:
            raise ValueError(f"{path}:{n}: case without 'request'")
        cs.append({"id": str(d.get("id", f"c{n:04d}")), "adapter": "jsonl_cmd", "request": d["request"], "provenance": f"jsonl:{Path(path).name}",
                   **({"expected": d["expected"]} if "expected" in d else {})})
    return cs


def load_cases(path):
    if str(path).endswith(".jsonl"):
        return load_jsonl_cases(path)
    d = json.loads(Path(path).read_text())
    cs = d["cases"] if isinstance(d, dict) else d
    for i, c in enumerate(cs):
        c.setdefault("id", f"c{i + 1:03d}")
        c.setdefault("provenance", f"file:{Path(path).name}")
    return cs


def save_cases(path, cases):
    Path(path).write_text(json.dumps({"cases": cases}, indent=1, sort_keys=True))


# ---- generator: boundary values --------------------------------------------------------------------------------------------------
def variants(tok):
    """boundary variants of one token (number, date, string); [] when nothing sensible."""
    out = []
    if re.fullmatch(r"\d{4}-\d\d-\d\d", tok):
        try:
            d = dt.date.fromisoformat(tok)
            out += [str(d + dt.timedelta(days=k)) for k in (-1, 1, 7)] + ["2024-02-29", "2026-12-31", "2026-01-01", "2026-13-01", "2026-02-30", ""]
        except ValueError:
            out += ["", "2026-01-01"]
        return out
    try:
        d = Decimal(tok)
    except (InvalidOperation, ValueError):
        return ["", "A" * 300, "x y", "é"] if tok else ["x"]
    step = Decimal("0.01") if "." in tok else Decimal(1)
    out += [str(d + step), str(d - step), str(d + 1), str(d - 1), "0", "-1", str(d * 10), "99999999999.99", "abc", "", "1e3"]
    return out


def mutate_cases(seeds, max_per_seed=8, total=400, kinds=("http", "cli"), skip_tokens=2):
    """Deterministic: for each seed case, vary ONE query parameter value (http) or one non-option argument (cli) at a time."""
    from urllib.parse import parse_qsl, urlencode, urlsplit
    out = []
    for s in seeds:
        n = 0
        if s["adapter"] == "http" and "http" in kinds:
            u = urlsplit(s["target"])
            qs = parse_qsl(u.query, keep_blank_values=True)
            for i, (k, v) in enumerate(qs):
                for nv in variants(v):
                    if n >= max_per_seed:
                        break
                    q2 = list(qs)
                    q2[i] = (k, nv)
                    c = {**s, "target": u.path + "?" + urlencode(q2), "id": f"{s['id']}~{k}{n}", "provenance": f"gen:boundary({k}) from {s['id']}"}
                    out.append(c)
                    n += 1
        elif s["adapter"] == "cli" and "cli" in kinds:
            for i, tok in enumerate(s["argv"]):
                if i < skip_tokens or tok.startswith("-") or tok.endswith((".dll", ".jar", ".phar", ".dsl", ".dat")):
                    continue
                for nv in variants(tok):
                    if n >= max_per_seed:
                        break
                    a2 = list(s["argv"])
                    a2[i] = nv
                    out.append({**s, "argv": a2, "id": f"{s['id']}~a{i}.{n}", "provenance": f"gen:boundary(arg{i}) from {s['id']}"})
                    n += 1
        if len(out) >= total:
            break
    return out[:total]


# ---- generator round 2 (added after mutation testing showed the gaps: see validation/91) ------------------------------------------
import ast as _ast


def constants_from(source, lo=-1e7, hi=1e9, limit=40):
    """Numeric literals of a candidate rewrite or a spec (white-box boundary seeds); the ORIGINAL still decides what is right."""
    vals = set()
    for n in _ast.walk(_ast.parse(source)):
        if isinstance(n, _ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool) and lo <= n.value <= hi:
            vals.add(str(n.value))
        elif isinstance(n, _ast.Call) and getattr(n.func, "id", "") in ("D", "Decimal") and n.args and isinstance(n.args[0], _ast.Constant) and isinstance(n.args[0].value, str):
            try:
                Decimal(n.args[0].value)
                vals.add(n.args[0].value)
            except InvalidOperation:
                pass
    return sorted(vals, key=lambda v: (abs(float(v)), v))[:limit]


def structural_cases(seeds, consts=(), sweep_dates=True, per_path_const_seeds=2, year=2026):
    """http: other methods, unknown path, trailing slash, each query param dropped / duplicated, constant-guided values, date sweep over a year (one seed per path).
    cli: dropped arguments, constant-guided numeric arguments, date sweep. Deterministic."""
    from urllib.parse import parse_qsl, urlencode, urlsplit
    out, seen_path, seen_const = [], set(), {}
    isdate = lambda v: bool(re.fullmatch(r"\d{4}-\d\d-\d\d", v))
    isnum = lambda v: bool(re.fullmatch(r"-?\d+(\.\d+)?", v))
    days = [str(dt.date(year, 1, 1) + dt.timedelta(days=i)) for i in range(365)] + ["2024-02-28", "2024-02-29", "2024-03-01"]

    def add(s, tag, **kw):
        out.append({**s, **kw, "id": f"{s['id']}~{tag}", "provenance": f"gen:{tag.split('.')[0]} from {s['id']}"})
    for s in seeds:
        if s["adapter"] == "http":
            u = urlsplit(s["target"])
            qs = parse_qsl(u.query, keep_blank_values=True)
            if u.path not in seen_path:
                seen_path.add(u.path)
                for m in ("POST", "PUT", "DELETE"):          # HEAD/OPTIONS are wire-level behaviours the request() interface cannot model
                    add(s, f"m{m}", method=m)
                add(s, "nopath", target=u.path + "/zz" + ("?" + u.query if u.query else ""))
                add(s, "slash", target=u.path + "/" + ("?" + u.query if u.query else ""))
                add(s, "noquery", target=u.path)
            for i, (k, v) in enumerate(qs):
                add(s, f"drop{i}", target=u.path + ("?" + urlencode(qs[:i] + qs[i + 1:]) if len(qs) > 1 else ""))
                add(s, f"dup{i}", target=u.path + "?" + urlencode(qs + [(k, v)]))
                if isdate(v) and (u.path, k) not in seen_const:
                    seen_const[(u.path, k)] = 1
                    for j, d in enumerate(days) if sweep_dates else []:
                        q2 = list(qs); q2[i] = (k, d)
                        add(s, f"day{i}_{j}", target=u.path + "?" + urlencode(q2))
                elif isnum(v) and seen_const.get((u.path, k), 0) < per_path_const_seeds:
                    seen_const[(u.path, k)] = seen_const.get((u.path, k), 0) + 1
                    for j, c in enumerate(consts):
                        for d, sfx in ((Decimal(c), "e"), (Decimal(c) + Decimal("0.01"), "u"), (Decimal(c) - Decimal("0.01"), "d")):
                            q2 = list(qs); q2[i] = (k, str(d))
                            add(s, f"c{i}_{j}{sfx}", target=u.path + "?" + urlencode(q2))
        elif s["adapter"] == "cli":
            a = s["argv"]
            for i, tok in enumerate(a):
                if i < 2 or tok.startswith("-") or tok.endswith((".dll", ".jar", ".phar", ".dsl", ".dat")):
                    continue
                key = (a[2] if len(a) > 2 else "", i)
                if isdate(tok) and key not in seen_const:
                    seen_const[key] = 1
                    for j, d in enumerate(days) if sweep_dates else []:
                        add(s, f"day{i}_{j}", argv=a[:i] + [d] + a[i + 1:])
                elif isnum(tok) and seen_const.get(key, 0) < per_path_const_seeds:
                    seen_const[key] = seen_const.get(key, 0) + 1
                    for j, c in enumerate(consts):
                        for d, sfx in ((Decimal(c), "e"), (Decimal(c) + Decimal("0.01"), "u"), (Decimal(c) - Decimal("0.01"), "d")):
                            add(s, f"c{i}_{j}{sfx}", argv=a[:i] + [str(d)] + a[i + 1:])
            if len(a) > 3:
                add(s, "dropLast", argv=a[:-1])
            if a[2:3] and f"{a[:2]}" not in seen_const:
                seen_const[f"{a[:2]}"] = 1
                add(s, "noargs", argv=a[:2])
                add(s, "bogus", argv=a[:2] + ["zz-unknown"])
                add(s, "help", argv=a[:2] + ["--help"])
            for i in range(3, len(a)):
                if not a[i].startswith("-") and not a[i - 1].startswith("--"):
                    add(s, f"drop{i}", argv=a[:i] + a[i + 1:])
    return out
