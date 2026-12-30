"""Generator round 3 (validation/97): the extra generators recommended by validation/91 section 3. All deterministic, all pure functions of the seed cases (+ optional constants/tables).
  multi_param_cases  pairwise boundary grid: two parameters at a boundary TOGETHER (single-parameter boundaries cannot kill `dti > cap and net < 0` style mutants)
  error_path_cases   missing / extra / mistyped fields (http query + JSON body, jsonl_cmd request objects, cli arguments)
  string_form_cases  numeric / date / time / boolean string forms (hex, exponent, signs, unicode digits, ISO variants ...)
  file_variant_cases cli input-file parsing: variants of a file named on the command line (CRLF, BOM, comments, dropped/duplicated/padded lines, +-1 on numbers); cases carry `files`
  threshold_cases    threshold / table boundaries: constants and table keys at -1 / -0.01 / 0 / +0.01 / +1, date keys at +-1 day
Seeds are the usual case dicts (adapter http | cli | jsonl_cmd). The ORIGINAL still decides what is right: generators only choose inputs."""
from __future__ import annotations
import ast as _ast, datetime as dt, json, re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

isdate = lambda v: isinstance(v, str) and bool(re.fullmatch(r"\d{4}-\d\d-\d\d", v))
isnum = lambda v: isinstance(v, str) and bool(re.fullmatch(r"-?\d+(\.\d+)?", v))
PROGRAM_EXT = (".dll", ".jar", ".phar", ".py", ".js", ".cjs", ".mjs", ".exe", ".so", ".php", ".sh")      # launcher/program tokens: never treated as input files
OPT_FILE_EXT = (".dll", ".jar", ".phar", ".dsl", ".dat")


def _add(out, s, tag, **kw):
    out.append({**s, **kw, "id": f"{s['id']}~{tag}", "provenance": f"gen:{tag.split('.')[0]} from {s['id']}"})


def _cli_slots(s, skip=2):
    """indices of argv tokens that are plain values (not program/launcher tokens, options, or binaries)."""
    return [i for i, t in enumerate(s["argv"]) if i >= skip and not t.startswith("-") and not t.endswith(OPT_FILE_EXT)]


def _http_qs(s):
    u = urlsplit(s["target"])
    return u, parse_qsl(u.query, keep_blank_values=True)


def _near(c, steps=("0.01", "1")):
    d = Decimal(c)
    out = [str(d)]
    for st in steps:
        out += [str(d + Decimal(st)), str(d - Decimal(st))]
    return out


def multi_param_cases(seeds, consts=(), per_seed=120, max_consts=2):
    """For seeds with >= 2 numeric parameters (http query / cli args): every pair of numeric slots set together to boundary values (0, 1, and each of the first constants -0.01/0/+0.01);
    full cross product per pair, thinned by a deterministic stride to `per_seed`."""
    out = []
    vals = list(dict.fromkeys(["0", "1"] + [x for c in list(consts)[:max_consts] for x in _near(c, ("0.01",))]))
    for s in seeds:
        slots = []
        if s["adapter"] == "http":
            u, qs = _http_qs(s)
            slots = [i for i, (_, v) in enumerate(qs) if isnum(v)]
        elif s["adapter"] == "cli":
            slots = [i for i in _cli_slots(s) if isnum(s["argv"][i])]
        if len(slots) < 2:
            continue
        mine = []
        for a in range(len(slots)):
            for b in range(a + 1, len(slots)):
                for ia, va in enumerate(vals):
                    for ib, vb in enumerate(vals):
                        if s["adapter"] == "http":
                            q2 = list(qs); q2[slots[a]] = (q2[slots[a]][0], va); q2[slots[b]] = (q2[slots[b]][0], vb)
                            _add(mine, s, f"mp{slots[a]}_{slots[b]}_{ia}_{ib}", target=u.path + "?" + urlencode(q2))
                        else:
                            a2 = list(s["argv"]); a2[slots[a]] = va; a2[slots[b]] = vb
                            _add(mine, s, f"mp{slots[a]}_{slots[b]}_{ia}_{ib}", argv=a2)
        out += mine[::max(1, -(-len(mine) // per_seed))]
    return out


BAD_SCALARS = [None, "", " ", "x", "NaN", "Infinity", "-0", 0, -1, 1.5, True, [], {}, "\u0663", "1" * 40, "null", "true"]


def _walk(v, path=(), depth=0):
    yield path, v
    if depth < 3 and isinstance(v, dict):
        for k, x in v.items():
            yield from _walk(x, path + (k,), depth + 1)
    elif depth < 3 and isinstance(v, list):
        for i, x in enumerate(v[:3]):
            yield from _walk(x, path + (i,), depth + 1)


def _set(root, path, val, drop=False):
    root = json.loads(json.dumps(root))
    cur = root
    for p in path[:-1]:
        cur = cur[p]
    if drop:
        if isinstance(cur, dict):
            del cur[path[-1]]
        else:
            cur.pop(path[-1])
    else:
        cur[path[-1]] = val
    return root


def _mistype(v):
    out = [None, "", "x", 0, -1, 1.5, True, [], {}, "NaN"]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        out += [str(v), 10 ** 15]
    elif isinstance(v, str):
        out += [v.upper(), v + " ", " " + v, "\u00e9"] + ([int(v)] if v.lstrip("-").isdigit() else [])
    return [x for x in out if x != v or type(x) is not type(v)][:10]


def error_path_cases(seeds, per_seed=150):
    out = []
    for s in seeds:
        n0 = len(out)
        if s["adapter"] == "jsonl_cmd":
            r = s["request"]
            _add(out, s, "ep_empty", request={})
            if isinstance(r, dict):
                _add(out, s, "ep_extra", request={**r, "zz_extra": 1})
            _add(out, s, "ep_null", request=None)
            _add(out, s, "ep_str", request="x")
            _add(out, s, "ep_list", request=[])
            for pi, (path, v) in enumerate(_walk(r)):
                if not path:
                    continue
                _add(out, s, f"ep_drop{pi}", request=_set(r, path, None, drop=True))
                for j, nv in enumerate(_mistype(v)):
                    _add(out, s, f"ep_ty{pi}_{j}", request=_set(r, path, nv))
        elif s["adapter"] == "http":
            u, qs = _http_qs(s)
            _add(out, s, "ep_extraq", target=u.path + "?" + urlencode(qs + [("zz", "1")]))
            for i, (k, v) in enumerate(qs):
                for j, nv in enumerate(["", " ", "x", "NaN", "null", "[]", "\u0663", "1" * 40, "-", "%"]):
                    q2 = list(qs); q2[i] = (k, nv)
                    _add(out, s, f"ep_q{i}_{j}", target=u.path + "?" + urlencode(q2))
            body = s.get("body")
            if body:
                try:
                    jb = json.loads(body)
                except ValueError:
                    jb = None
                if jb is not None:
                    for pi, (path, v) in enumerate(_walk(jb)):
                        if not path:
                            continue
                        _add(out, s, f"ep_bdrop{pi}", body=json.dumps(_set(jb, path, None, drop=True)))
                        for j, nv in enumerate(_mistype(v)):
                            _add(out, s, f"ep_bty{pi}_{j}", body=json.dumps(_set(jb, path, nv)))
                    if isinstance(jb, dict):
                        _add(out, s, "ep_bextra", body=json.dumps({**jb, "zz_extra": 1}))
                for j, nb in enumerate(["", "{", "null", "[]", "not json", "{}"]):
                    _add(out, s, f"ep_braw{j}", body=nb)
        elif s["adapter"] == "cli":
            a = s["argv"]
            _add(out, s, "ep_extra", argv=a + ["zz-extra"])
            _add(out, s, "ep_extra2", argv=a + ["zz-extra", "zz-extra2"])
            for i in _cli_slots(s):
                _add(out, s, f"ep_drop{i}", argv=a[:i] + a[i + 1:])
                for j, nv in enumerate(["", " ", "x", "NaN", "-", "\u0663", "1" * 40, "--"]):
                    _add(out, s, f"ep_a{i}_{j}", argv=a[:i] + [nv] + a[i + 1:])
            _add(out, s, "ep_stdin_junk", stdin="zz junk\n")
        mine = out[n0:]
        del out[n0:]
        out += mine[::max(1, -(-len(mine) // per_seed))]      # deterministic stride thinning keeps every kind of variant
    return out


NUM_FORMS = ["0x1F", "0b101", "0o17", "017", "1e3", "1E3", "1.5e-2", "+5", "-0", "-0.0", " 5", "5 ", "5.", ".5", "1_000", "1,000", "\uff15", "\u0665", "NaN", "Infinity", "-Infinity", "00", "0.0", "1e400", "9" * 20]
DATE_FORMS = ["2026-1-1", "20260101", "2026/01/01", "01/02/2026", "2026-01-01T00:00:00", "2026-01-01T00:00:00Z", "2026-01-01 00:00", "2026-W01-1", "0000-01-01", "9999-12-31",
              "2026-01-01+02:00", " 2026-01-01", "2026-01-01 ", "2026-02-29", "\uff12\uff10\uff12\uff16-01-01", "2026-001"]
TIME_FORMS = ["24:00", "23:59:60", "12:00:00.5", "12:00+02:00", "12:00:00Z", "1200", "12.30", "00:00", "7:5", "12:00 PM"]
BOOL_FORMS = ["true", "True", "TRUE", "1", "0", "yes", "no", "on", "off", "t", "y"]


def string_form_cases(seeds, per_slot=None):
    """Replace one numeric/date/time/boolean-looking value at a time with alternative textual forms (every parameter slot class gets its own set)."""
    out = []
    cap = per_slot or 60
    for s in seeds:
        slots = []
        if s["adapter"] == "http":
            u, qs = _http_qs(s)
            slots = [(i, v) for i, (_, v) in enumerate(qs)]
        elif s["adapter"] == "cli":
            slots = [(i, s["argv"][i]) for i in _cli_slots(s)]
        elif s["adapter"] == "jsonl_cmd" and isinstance(s["request"], dict):
            for pi, (path, v) in enumerate(_walk(s["request"])):
                if path and isinstance(v, (str, int, float)) and not isinstance(v, bool):
                    forms = (DATE_FORMS if isdate(v) else TIME_FORMS + NUM_FORMS if isnum(str(v)) else BOOL_FORMS)[:cap]
                    for j, f in enumerate(forms):
                        _add(out, s, f"sf{pi}_{j}", request=_set(s["request"], path, f))
            continue
        for i, v in slots:
            forms = DATE_FORMS if isdate(v) else (NUM_FORMS + TIME_FORMS if isnum(v) else (BOOL_FORMS if v.lower() in ("true", "false", "yes", "no", "on", "off", "0", "1") else []))
            if re.fullmatch(r"\d\d:\d\d(:\d\d)?", v or ""):
                forms = TIME_FORMS
            for j, f in enumerate(forms[:cap]):
                if s["adapter"] == "http":
                    q2 = list(qs); q2[i] = (q2[i][0], f)
                    _add(out, s, f"sf{i}_{j}", target=u.path + "?" + urlencode(q2))
                else:
                    _add(out, s, f"sf{i}_{j}", argv=s["argv"][:i] + [f] + s["argv"][i + 1:])
    return out


def _file_variants(text, limit=40):
    lines = text.split("\n")
    nl = [i for i, l in enumerate(lines) if l.strip()]
    v = {"crlf": text.replace("\n", "\r\n"), "bom": "\ufeff" + text, "empty": "", "no_final_nl": text.rstrip("\n"), "extra_blank": text + "\n\n", "lead_blank": "\n" + text,
         "comment_hash": "# zz\n" + text, "comment_semi": "; zz\n" + text, "dup_first": (lines[0] + "\n" if lines else "") + text, "tab_pad": "\n".join("\t" + l + " " for l in lines),
         "upper": text.upper(), "trail_garbage": text + "zz garbage line\n", "zoned": re.sub(r"\d(?=\D*$)", lambda m: "{ABCDEFGHI"[int(m.group())], text, count=1)}
    for i in nl[:12]:
        v[f"drop{i}"] = "\n".join(lines[:i] + lines[i + 1:])
        v[f"dup{i}"] = "\n".join(lines[:i + 1] + lines[i:])
    nums = list(re.finditer(r"(?<![\w.])\d+(\.\d+)?(?![\w.])", text))
    for k, m in enumerate(nums[:16]):
        tok = m.group()
        d = Decimal(tok)
        step = Decimal("0.01") if "." in tok else Decimal(1)
        for sfx, nv in (("p", d + step), ("m", d - step)):
            v[f"n{k}{sfx}"] = text[:m.start()] + str(nv) + text[m.end():]
    return list(v.items())[:limit]


def file_variant_cases(seeds, root, per_seed=40):
    """cli seeds whose argv names an existing file (relative to root/seed cwd): one case per file variant, content delivered through `files` ({name: text}); the token in argv becomes
    `{tmp}/name` (the driver writes the files into a private temp dir inside the sandbox on BOTH sides)."""
    out, seen = [], set()
    for s in seeds:
        if s["adapter"] != "cli":
            continue
        for i, t in enumerate(s["argv"]):
            if i < 1 or t.startswith("-") or t.endswith(PROGRAM_EXT):
                continue
            p = Path(root) / s.get("cwd", ".") / t
            try:
                ok = p.is_file() and p.stat().st_size < 200_000
                txt = p.read_text() if ok else None
            except (OSError, UnicodeDecodeError):
                continue
            if txt is None or (str(p), s["argv"][2:3] and s["argv"][2]) in seen:
                continue
            seen.add((str(p), s["argv"][2:3] and s["argv"][2]))
            for tag, content in _file_variants(txt, per_seed):
                _add(out, s, f"fv{i}_{tag}", argv=s["argv"][:i] + ["{tmp}/" + Path(t).name] + s["argv"][i + 1:], files={Path(t).name: content})
    return out


def threshold_cases(seeds, consts=(), keys=(), per_seed=200):
    """Constants (numeric, from spec/source) and table keys at -1, -0.01, 0, +0.01, +1 for each numeric slot; table keys (strings) injected into each string/date slot, dates also +-1 day."""
    out = []
    for s in seeds:
        slots = []
        if s["adapter"] == "http":
            u, qs = _http_qs(s)
            slots = [(i, v) for i, (_, v) in enumerate(qs)]
            segs = u.path.split("/")
            if len(segs) > 2 and segs[-1]:      # table key as the LAST PATH SEGMENT (/api/status/<code>, /wires/<id>): thinned to 40 per seed
                ks = list(keys) + [k.upper() for k in keys if k.upper() != k]
                for j, k in enumerate(ks[::max(1, -(-len(ks) // 40))]):
                    _add(out, s, f"t_path{j}", target="/".join(segs[:-1] + [k]) + ("?" + u.query if u.query else ""))
        elif s["adapter"] == "cli":
            slots = [(i, s["argv"][i]) for i in _cli_slots(s)]
        n = 0
        for i, v in slots:
            cand = []
            if isnum(v):
                for c in consts:
                    try:
                        cand += [(f"t{i}_{c}_{k}", x) for k, x in enumerate(_near(c))]
                    except InvalidOperation:
                        pass
            elif isdate(v):
                for k in keys:
                    if isdate(k):
                        d = dt.date.fromisoformat(k)
                        cand += [(f"t{i}_{k}_{o}", str(d + dt.timedelta(days=o))) for o in (-1, 0, 1)]
            if not isdate(v) and not isnum(v):
                cand += [(f"t{i}_k{j}", k) for j, k in enumerate(keys) if not isdate(k)]
                cand += [(f"t{i}_k{j}u", k.upper()) for j, k in enumerate(keys) if not isdate(k) and k.upper() != k]
            for tag, nv in cand:
                if n >= per_seed:
                    break
                n += 1
                if s["adapter"] == "http":
                    q2 = list(qs); q2[i] = (q2[i][0], nv)
                    _add(out, s, tag, target=u.path + "?" + urlencode(q2))
                else:
                    _add(out, s, tag, argv=s["argv"][:i] + [nv] + s["argv"][i + 1:])
    return out


def table_keys_from(source, limit=60):
    """String literals that look like table keys (short identifiers / codes / ISO dates) from a rewrite source or spec: seeds for threshold_cases(keys=...)."""
    keys = []
    for n in _ast.walk(_ast.parse(source)):
        if isinstance(n, _ast.Constant) and isinstance(n.value, str) and 1 <= len(n.value) <= 24 and re.fullmatch(r"[A-Za-z0-9_\-./:]+", n.value) and not n.value.startswith("_"):
            keys.append(n.value)
    return sorted(dict.fromkeys(keys))[:limit]


PROFILES = ("multi", "errors", "strings", "files", "thresholds")


def extra_cases(seeds, profile="all", consts=(), keys=(), root=".", total=4000):
    """All round-3 generators (or the comma-separated subset in `profile`), deduplicated by id, capped at `total`."""
    want = set(PROFILES) if profile in (None, "", "all") else set(str(profile).split(","))
    out = []
    if "multi" in want:
        out += multi_param_cases(seeds, consts)
    if "errors" in want:
        out += error_path_cases(seeds)
    if "strings" in want:
        out += string_form_cases(seeds)
    if "files" in want:
        out += file_variant_cases(seeds, root)
    if "thresholds" in want:
        out += threshold_cases(seeds, consts, keys)
    seen, res = set(), []
    for c in out:
        if c["id"] not in seen:
            seen.add(c["id"]); res.append(c)
    if len(res) > total:      # thin evenly (every generator stays represented) instead of cutting the tail
        res = res[::-(-len(res) // total)]
    return res[:total]
