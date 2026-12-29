"""Managed-code tools: .NET via ilspycmd, Java via Vineflower/CFR. All decompilation is cached by input SHA-256."""
from __future__ import annotations
import hashlib, json, os, re, struct, zipfile
from pathlib import Path
from .archive import Walker
from .common import (CFG, ToolError, cache_dir, make_evidence, require_ok, reset_dir, run_supervised, sha256_file)
from .identify import dotnet_streams, identify_file, read_file
from .outline import diff_outlines, outline

SQL_RE = re.compile(r"\b(select\s.+\sfrom|insert\s+into|update\s+\S+\s+set|delete\s+from|merge\s+into|create\s+table|"
                    r"alter\s+table|drop\s+table|exec(ute)?\s+\w+|call\s+\w+\(|truncate\s+table)\b", re.I | re.S)
CONN_RE = re.compile(r"(jdbc:[\w:]+[:/@]\S+|(?:\b(?:server|data source|host|initial catalog|database|provider|uid|user id|pwd|password|"
                     r"integrated security|dsn)\s*=[^;]*;?\s*){2,})", re.I)
from .masking import mask_literal, mask_source, mask_text, set_reveal_keys, with_masked
_MASKNOTE_SRC = "string literals that match the shared credential rules are masked (reveal=true / reveal_keys= to show)"
SECRET_RE = re.compile(r"((?:password|pwd)\s*=)[^;]+", re.I)
_ver_cache: dict = {}


def _version(name: str) -> str:
    if name in _ver_cache:
        return _ver_cache[name]
    v = "unknown"
    try:
        if name == "ilspycmd":
            r = run_supervised([CFG["ilspycmd"], "--version"], timeout=30)
            v = r.stdout.splitlines()[0].replace("ilspycmd:", "").strip() if r.stdout else v
        else:
            v = re.search(r"([\d.]+)\.jar$", CFG[name]).group(1)
    except Exception:
        pass
    _ver_cache[name] = v
    return v


def _need(path, runtime: str):
    info, _, lim = identify_file(path)
    ok = (runtime == "dotnet" and info.get("runtime") == ".NET") or (runtime == "java" and info.get("runtime") == "JVM")
    if not ok:
        raise ToolError("wrong_input_type", f"{path} is {info.get('format')} / runtime {info.get('runtime')}, expected "
                        f"{'a .NET assembly' if runtime == 'dotnet' else 'a JAR/WAR/EAR/.class'}", "; ".join(lim) or "run `identify` first")
    return info


def _ev(tool, path, engine, cmd, params, **kw):
    return make_evidence(tool, engine=engine, input_path=path, command=cmd, params=params, **kw)


# ======================================================================= .NET
def _ilspy(path, timeout=300):
    d = cache_dir("ilspy", sha256_file(path))
    meta = d / "meta.json"
    if not meta.exists():
        _need(path, "dotnet")
        out = reset_dir(d / "src")
        r = run_supervised([CFG["ilspycmd"], "-p", "-o", out, path], timeout=timeout, mem_mb=3000, watch=out)
        require_ok(r, "ilspycmd", timeout)
        if not list(out.rglob("*.cs")):
            raise ToolError("decompile_empty", "ilspycmd produced no C# files (malformed assembly?)", r.stderr[-300:])
        meta.write_text(json.dumps({"command": " ".join(r.command)}))
    srcs = {str(f.relative_to(d / "src")): f.read_text("utf-8", "replace") for f in sorted((d / "src").rglob("*.cs"))
            if f.name != "AssemblyInfo.cs"}
    return srcs, json.loads(meta.read_text())["command"]


_mcache = [None, None]


def _members(srcs, type_q=None, name_q=None):
    if _mcache[0] is not srcs:      # the outline of a big decompile is expensive: scan once per srcs dict
        _mcache[:] = [srcs, [{**m, "file": f} for f, t in srcs.items() for m in outline(t, f.endswith(".kt"))]]
    return [m for m in _mcache[1] if (not type_q or type_q in m["type"]) and (not name_q or name_q.lower() in m["name"].lower())]


def _list_members(tool, path, srcs, cmd, engine, type_q, name_q, kind, reasons=(), data=None, extra_lim=(), extra_items=(), fixup=None):
    ms = _members(srcs, type_q, name_q) if not fixup else [m for m in fixup(_members(srcs)) if (not type_q or type_q in m["type"]) and (not name_q or name_q.lower() in m["name"].lower())]
    if kind:
        ms = [m for m in ms if m["kind"] == kind]
    types = {}
    for m in ms:
        types[m["type"]] = types.get(m["type"], 0) + 1
    items = [{"type": m["type"], "kind": m["kind"], "name": m["name"], "signature": mask_source(m["header"]),
              "lines": f"{m['start']}-{m['end']}"} for m in ms] + list(extra_items)    # no cap: the full list is stored and paged with next_cursor
    for x in extra_items:
        types[x["type"]] = types.get(x["type"], 0) + 1
    summ = f"{len(types)} types, {len(ms) + len(extra_items)} members" + (f" (filter type={type_q!r} name={name_q!r})" if type_q or name_q else "")
    return _ev(tool, path, engine, [cmd], {"type": type_q, "name": name_q, "kind": kind},
               summary=summ + "; types: " + ", ".join(f"{t}({n})" for t, n in list(types.items())[:12]), items=items,
               limitations=["member list comes from decompiled source via a heuristic outline scanner, not metadata tables",
                            "compiler-generated members (lambdas, closures, state machines) appear as the decompiler renders them", *extra_lim],
               partial_reasons=reasons, data=data)


def _outline_gap(path, srcs):
    """Cross-check the decompiled outline against the metadata tables: -> (partial_reasons, data, limitations). A metadata type that owns methods or fields but
    is absent from the decompiler outline is a recall loss of this tool; net_metadata lists it."""
    from .netmeta import Meta
    try:
        mt = Meta(path)
    except ToolError as e:
        return [], None, [f"metadata cross-check unavailable: {e.message}"]
    norm = lambda n: re.sub(r"`\d+", "", n.replace("+", "."))
    have, ty, nm, nf, miss = {m["type"] for m in _members(srcs)}, mt.types, len(mt.methods), len(mt.fields), []
    for t, r in enumerate(ty, 1):
        n = mt.tname(t)
        hi_m, hi_f = (ty[t][5], ty[t][4]) if t < len(ty) else (nm + 1, nf + 1)
        if (hi_m > r[5] or hi_f > r[4]) and "<" not in n and ">" not in n and norm(n) not in have:
            miss.append(n)
    data = {"metadata": {"types": len(mt.types), "methods": nm, "fields": nf}, "outline_types": len(have), "metadata_types_missing_from_outline": len(miss)}
    reasons = [f"net_members.outline_gap: {len(miss)} of {len(mt.types)} metadata types with members are absent from the decompiled outline (first: {', '.join(miss[:3])})"] if miss else []
    return reasons, data, ["decompiled outline is cross-checked against metadata tables (data.metadata); use net_metadata for the complete type/method/field list"]


def net_members(path, type=None, name=None, kind=None):
    srcs, cmd = _ilspy(path)
    reasons, data, lim = _outline_gap(path, srcs)
    return _list_members("net_members", path, srcs, cmd, {"name": "ilspycmd", "version": _version("ilspycmd")}, type, name, kind, reasons, data, lim)


def _select(srcs, type_q, member_q):
    ms = _members(srcs, type_q, None)
    ms = [m for m in ms if m["type"] == type_q or m["type"].endswith("." + type_q)] or ms
    if not ms:
        raise ToolError("not_found", f"no type matching {type_q!r}", "use net_members / java_members to list types")
    if member_q:
        ms = [m for m in ms if m["name"] == member_q or m["key"].endswith("::" + member_q)]
        if not ms:
            raise ToolError("not_found", f"no member {member_q!r} in {type_q!r}", "use net_members / java_members to list names")
    return ms


def _source_text(srcs, ms, member):
    if member:
        return "\n\n".join(f"// {m['key']}\n{m['text']}" for m in ms)
    return "\n".join(srcs[f] for f in sorted({m["file"] for m in ms}))


def net_decompile(path, type, member=None, reveal=False, reveal_keys=None, function=None):
    member = member or function
    srcs, cmd = _ilspy(path)
    ms = _select(srcs, type, member)
    set_reveal_keys(reveal_keys)
    text = mask_source(_source_text(srcs, ms, member), reveal)
    return _ev("net_decompile", path, {"name": "ilspycmd", "version": _version("ilspycmd")}, [cmd],
               {"type": type, "member": member}, summary=f"C# for {type}{'.' + member if member else ''}: {len(text)} chars",
               text=text, limitations=["C# is decompiler inference; local names and compiler-generated constructs may differ from source", _MASKNOTE_SRC if not reveal else "reveal=true: string literals shown in clear"], data=with_masked(None))


def user_strings(path, issues=None):
    data = read_file(path)
    ds = dotnet_streams(data)
    if not ds:
        raise ToolError("not_dotnet", f"{path} has no CLR header: not a .NET assembly")
    if "#US" not in ds[1]:
        return []   # a valid assembly whose literals were removed, encrypted or moved to resources (obfuscators do this)
    off, size = ds[1]["#US"]
    heap, i, out = data[off:off + size], 1, []
    if off + size > len(data) and issues is not None:
        issues.append(f"net_strings.heap_truncated: #US heap declared {size} bytes, {max(len(data) - off, 0)} present")
    while i < len(heap):
        b = heap[i]
        try:
            if b < 0x80:
                ln, hl = b, 1
            elif b < 0xC0:
                ln, hl = ((b & 0x3F) << 8) | heap[i + 1], 2
            else:
                ln, hl = struct.unpack(">I", heap[i:i + 4])[0] & 0x1FFFFFFF, 4
        except (IndexError, struct.error):
            if issues is not None:
                issues.append(f"net_strings.heap_damaged: unreadable string length at heap offset {i}; remaining {len(heap) - i} bytes not decoded")
            break
        if ln and i + hl + ln > len(heap) + 1 and issues is not None:
            issues.append(f"net_strings.heap_damaged: string at heap offset {i} claims {ln} bytes past the heap end; scan stopped")
            break
        if ln:
            out.append({"token": f"0x70{i:06x}", "value": heap[i + hl:i + hl + ln - 1].decode("utf-16-le", "replace")})
        i += hl + ln
    return out


def classify_strings(strs, srcs, reveal=False):
    """SQL / connection-string extraction. Credentials are masked in the output."""
    outl = {f: outline(t, f.endswith(".kt")) for f, t in srcs.items()}
    items = []
    for s in strs:
        v = s["value"]
        kind = "sql" if SQL_RE.search(v) else "connection_string" if CONN_RE.search(v) else None
        if not kind:
            continue
        esc = v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        found = [m["key"] for ms in outl.values() for m in ms if esc in m["text"]][:6]
        masked = v if reveal else mask_text(SECRET_RE.sub(r"\1***", v), flags=False)
        items.append({"kind": kind, "value": masked, "contains_credential": masked != v, "found_in": found,
                      **{k: x for k, x in s.items() if k not in ("value",)}})
    return items


def net_strings(path, pattern=None, sql_only=False, reveal=False, reveal_keys=None):
    """.NET: user strings (#US heap) read directly from the metadata (no decompiler needed). sql_only=true extracts SQL and connection strings (passwords masked) and, when the
    decompiler can run, the members containing them (a decompiler failure only drops `found_in`, never the strings)."""
    set_reveal_keys(reveal_keys)
    issues = []
    strs = user_strings(path, issues)
    srcs, cmd, soft = {}, "parse #US heap (ECMA-335 II.24.2.4)", []
    if sql_only:
        try:
            srcs, cmd = _ilspy(path)
        except ToolError as e:        # the strings do not depend on the decompiler: report them, say what is missing
            soft.append(f"net_strings.decompiler_failed: {e.code}: {e.message[:160]}; `found_in` (member attribution) is unavailable")
    lim = ["only ldstr user strings (#US heap); resource strings, identifiers and runtime-built strings are not included"]
    if len(strs) < 2:
        lim.append(f"HONEST LIMITATION: this IS a .NET assembly but its #US heap holds {len(strs)} string(s). Literals are likely encrypted/removed by an obfuscator "
                   "(look for a decode helper in net_decompile) or stored in resources; absence of strings here is not evidence the code has none. Run net_assembly for obfuscation signals.")
    if sql_only:
        items, tool = classify_strings(strs, srcs, reveal), "net_sql"
        lim += ["'found_in' is a textual match against decompiled members", "passwords in connection strings are masked (***)"]
    else:
        items, tool = [{"token": s["token"], "value": mask_literal(s["value"], reveal)} for s in strs], "net_strings"
        if pattern:
            items = [i for i in items if re.search(pattern, i["value"], re.I)]
    return _ev(tool, path, {"name": "lite-us-heap-parser" + ("+ilspycmd" if sql_only else ""), "version": _version("ilspycmd") if sql_only else "1"}, [cmd],
               {"pattern": pattern, "sql_only": sql_only}, summary=f"{len(items)} {'SQL/connection strings' if sql_only else 'user strings'} "
               f"of {len(strs)} in #US heap", items=items, limitations=lim, partial_reasons=[*issues, *soft], data=with_masked(None))


def net_diff(a, b, reveal=False, reveal_keys=None):
    set_reveal_keys(reveal_keys)
    sa, ca = _ilspy(a)
    sb, cb = _ilspy(b)
    return _diff_result("net_diff", a, b, sa, sb, {"name": "ilspycmd", "version": _version("ilspycmd")}, [ca, cb], [], reveal)


def _deep_src(o, reveal):
    if isinstance(o, str):
        return mask_source(o, reveal)
    if isinstance(o, dict):
        return {k: _deep_src(v, reveal) for k, v in o.items()}
    return [_deep_src(v, reveal) for v in o] if isinstance(o, list) else o


def _diff_result(tool, a, b, sa, sb, engine, cmds, notes, reveal=False):
    d = diff_outlines({f: outline(t, f.endswith(".kt")) for f, t in sa.items()}, {f: outline(t, f.endswith(".kt")) for f, t in sb.items()})
    ch = _deep_src(d["changes"], reveal)
    what = [f"{c['member'].split('::')[-1]}: {w['kind']} {w['old']} -> {w['new']}" for c in ch for w in c.get("what", [])
            if w["kind"] in ("constant", "string", "condition", "identifier")]
    cnt = lambda s: sum(c["status"] == s for c in ch)
    ident = sha256_file(a) == sha256_file(b)
    summ = ("inputs are byte-identical" if ident else
            f"{len(ch)} members differ ({cnt('changed')} changed, {cnt('added')} added, {cnt('removed')} removed, "
            f"{d['unchanged_members']} unchanged); " + "; ".join(what[:12]))
    return make_evidence(tool, engine=engine, input_path=a, command=cmds,
                         params={"other": {"path": str(b), "sha256": sha256_file(b)}}, summary=summ, items=ch,
                         limitations=notes + ["diff is between decompiled sources; decompiler-invented local names are canonicalised",
                                              "members are matched by (type, name, parameter text); a renamed member shows as removed+added",
                                              "resources and attributes outside member bodies are not compared"])


# ======================================================================= Java
def _zip_safe(path):
    z = zipfile.ZipFile(path)
    tot = sum(i.file_size for i in z.infolist())
    if tot > (1 << 30) or len(z.infolist()) > 100000:
        raise ToolError("archive_too_large", f"archive expands to {tot >> 20} MB / {len(z.infolist())} entries; refusing",
                        "possible zip bomb")
    return z


def _java_input(path):
    """A path Vineflower can read: the jar/class itself, or a directory extracted from a WAR/EAR (WEB-INF/classes)."""
    info = _need(path, "java")
    if info["format"] not in ("WAR", "EAR"):
        return str(path)
    d = cache_dir("javaextract", sha256_file(path))
    if not (d / ".ok").exists():
        out = reset_dir(d / "classes")
        for vp, data in _nested_classes(path):   # WAR/EAR: classes of every non-library module, never written outside `out`
            tgt = (out / vp.replace("!/", "/_/").replace("WEB-INF/classes/", "")).resolve()
            if out.resolve() in tgt.parents:
                tgt.parent.mkdir(parents=True, exist_ok=True)
                tgt.write_bytes(data)
        (d / ".ok").write_text("1")
    return str(d / "classes")


def _vf(path, engine="vineflower", timeout=None):
    """Decompile (cached per input sha256). Never fails on a decompiler timeout: whatever the engine wrote before the wall-clock bound
    (LITE_JAVA_TIMEOUT, default 300 s) is used and the result is marked partial (see _vf_partial). Scans .java AND .kt output (Vineflower writes .kt for Kotlin)."""
    if engine not in ("vineflower", "cfr"):
        raise ToolError("bad_param", "engine must be vineflower or cfr")
    timeout = int(timeout or os.environ.get("LITE_JAVA_TIMEOUT", 300))
    src = _java_input(path)
    d = cache_dir("java", f"{sha256_file(path)}-{engine}")
    old = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else None
    if not old or (old.get("partial") and old.get("timeout", 0) < timeout):
        out = reset_dir(d / "src")
        cmd = ([CFG["java"], "-Xmx2g", "-jar", CFG["cfr"], src, "--outputdir", out, "--silent", "true"] if engine == "cfr"
               else [CFG["java"], "-Xmx2g", "-jar", CFG["vineflower"], src, out])
        r = run_supervised(cmd, timeout=timeout, mem_mb=3500, watch=out)
        got = [*out.rglob("*.java"), *out.rglob("*.kt")]
        reasons = []
        if r.killed and got:
            reasons.append(f"{engine}.{r.killed}: killed after {r.elapsed:.0f}s (bound {timeout}s); {len(got)} source files were written before the stop")
        else:
            require_ok(r, engine, timeout)
        if not got:
            raise ToolError("decompile_empty", f"{engine} produced no .java/.kt files (no classes in the input, or malformed/unsupported class files?)", (r.stderr or r.stdout)[-300:])
        old = {"command": " ".join(r.command), "partial": reasons, "timeout": timeout}
        (d / "meta.json").write_text(json.dumps(old))
    srcs = {str(f.relative_to(d / "src")): f.read_text("utf-8", "replace") for f in sorted([*(d / "src").rglob("*.java"), *(d / "src").rglob("*.kt")])}
    return srcs, old["command"], {"name": engine, "version": _version(engine)}


def _vf_partial(path, engine="vineflower"):
    m = cache_dir("java", f"{sha256_file(path)}-{engine}") / "meta.json"
    return json.loads(m.read_text()).get("partial", []) if m.exists() else []


def _desc(d):
    """JVM descriptor -> readable '(int, String[]) void' style text."""
    P = {"B": "byte", "C": "char", "D": "double", "F": "float", "I": "int", "J": "long", "S": "short", "Z": "boolean", "V": "void"}
    out, i = [], 0
    while i < len(d):
        n = 0
        while d[i] == "[":
            n, i = n + 1, i + 1
        if d[i] == "L":
            e = d.index(";", i)
            t, i = d[i + 1:e].replace("/", "."), e + 1
        elif d[i] in P:
            t, i = P[d[i]], i + 1
        else:
            t, i = d[i], i + 1      # '(' or ')'
        out.append(t + "[]" * n)
    s = ", ".join(out)
    return s


def _class_members(b: bytes):
    """(binary class name, [(kind, name, descriptor, access)]) from a class file: constant pool + field/method tables only (no decompiler)."""
    pool = _const_pool(b)
    i = pool[0][1]
    acc, this, sup, ni = struct.unpack_from(">HHHH", b, i)
    i += 8 + 2 * ni
    out = []
    for kind in ("field", "method"):
        n, = struct.unpack_from(">H", b, i)
        i += 2
        for _ in range(n):
            fa, nm, ds, na = struct.unpack_from(">HHHH", b, i)
            i += 8
            for _ in range(na):
                i += 6 + struct.unpack_from(">I", b, i + 2)[0]
            out.append((kind, pool.get(nm, ("", "?"))[1], pool.get(ds, ("", "?"))[1], fa))
    return pool.get(pool[this][1], ("", "?"))[1], out


_ANON = re.compile(r"\$(?=[A-Za-z_])")


def _dotted(cn):
    return _ANON.sub(".", cn.replace("/", "."))      # Outer$Inner -> Outer.Inner; anonymous Outer$1 stays


def _nparams(sig):
    inner = sig[sig.find("(") + 1:sig.rfind(")")] if "(" in sig else ""
    d, n, cur = 0, 0, ""
    for ch in inner:
        d += (ch in "<([") - (ch in ">)]")
        if ch == "," and d == 0:
            n, cur = n + 1, ""
        else:
            cur += ch
    return n + 1 if inner.strip() else 0


def _class_index(path):
    out = {}
    for n, b in _class_entries(path):
        if n.endswith(".class"):
            try:
                cn, ms = _class_members(b)
            except (ValueError, struct.error, IndexError, KeyError):
                continue
            out[_dotted(cn)] = ms
    return out


def _fix_members(ms, srcs, cidx):
    """Outline members -> corrected copies: Kotlin top-level functions (decompiled .kt with no enclosing class) belong to the file-facade class `<pkg>.<File>Kt`, not to the package."""
    out, pk = [], {}
    for m in ms:
        f = m["file"]
        if f.endswith(".kt"):
            pkg = pk.setdefault(f, (re.search(r"(?m)^[ \t]*package[ \t]+([\w.]+)", srcs.get(f, "")) or [0, ""])[1])
            if m["type"] == pkg:
                stem = f.rsplit("/", 1)[-1][:-3]
                t = f"{pkg}.{stem}" if pkg else stem
                m = {**m, "type": t, "key": m["key"].replace(pkg + "::", t + "::", 1) if pkg else t + "::" + m["key"], "attribution": "kotlin_file_facade" if t in cidx else "kotlin_file_facade_inferred"}
        out.append(m)
    return out


def _classfile_extra(cidx, ms):
    """Members present in the class-file tables but absent from the decompiler outline -> (items, omitted counts, classes_without_source). Synthetic, bridge, lambda and <clinit> are omitted on purpose."""
    have, om = {}, {"synthetic": 0, "bridge": 0, "lambda": 0, "clinit": 0}
    for m in ms:
        have.setdefault((m["type"], m["name"]), set()).add(_nparams(m["header"]) if m["kind"] == "method" else -1)
    nosrc = {t for t in cidx if not any(h[0] == t or h[0].startswith(t + ".") for h in have)}
    items = []
    for t, cms in sorted(cidx.items()):
        simple = re.split(r"[.$]", t)[-1]
        for kind, nm, ds, fa in cms:
            if nm == "<clinit>":
                om["clinit"] += 1
            elif fa & 0x1000:
                om["synthetic"] += 1
            elif kind == "method" and fa & 0x40:
                om["bridge"] += 1
            elif "lambda$" in nm or nm.startswith("$"):
                om["lambda"] += 1
            else:
                nm = simple if nm == "<init>" and not simple.isdigit() else nm
                np_ = len(_split_desc(ds[1:ds.index(")")])) if kind == "method" else -1
                if np_ in have.get((t, nm), ()):
                    continue
                items.append({"type": t, "kind": kind, "name": nm, "signature": (f"{_desc(ds.partition(')')[2])} {nm}({_desc(ds[1:ds.index(')')])})" if kind == "method" else f"{_desc(ds)} {nm}"),
                              "lines": None, "source": "classfile"})
    return items, om, len(nosrc)


def _split_desc(d):
    """JVM parameter descriptor -> list of parameter types"""
    out, i = [], 0
    while i < len(d):
        j = i
        while d[j] == "[":
            j += 1
        j = d.index(";", j) if d[j] == "L" else j
        out.append(d[i:j + 1])
        i = j + 1
    return out


def _nested_classes(path, include_libs=False):
    """[(virtual path, bytes)] for .class members of the archive and of nested archives (archive_list's Walker: depth/size/ratio/entry guards, every cut is noted); classes of
    WEB-INF/lib / lib jars are skipped unless include_libs (their number is kept in _class_entries.libs_skipped, so callers report partial)."""
    w, out, libs = Walker(str(path)), [], 0
    for vp, zf, inf, _ in w.walk():
        if vp.endswith(".class"):
            if not include_libs and re.search(r"(^|/)(WEB-INF/lib|lib)/[^!]*!/", vp):
                libs += 1
                continue
            data = w.read(zf, inf, 16 << 20)
            if data:
                out.append((vp, data))
    _class_entries.notes, _class_entries.libs_skipped = w.notes, libs
    return out


def _class_entries(path, include_libs=False):
    _class_entries.libs_skipped = 0
    try:
        info = _need(path, "java")
    except ToolError:
        if not zipfile.is_zipfile(path):
            raise
        out = [(n.replace("WEB-INF/classes/", ""), b) for n, b in _nested_classes(path, include_libs)]      # a zip that only holds jars: look inside (guarded walk)
        if not out and not _class_entries.libs_skipped:
            raise
        return out
    if info["format"] == "Java class":
        return [(Path(path).name, read_file(path))]
    return [(n.replace("WEB-INF/classes/", ""), b) for n, b in _nested_classes(path, include_libs)]


def java_classes(path, filter=None):
    info = _need(path, "java")
    items = [{"name": n, "size": len(b), "java_major": struct.unpack(">H", b[6:8])[0] if len(b) > 8 else None,
              "sha256": hashlib.sha256(b).hexdigest()[:16]} for n, b in _class_entries(path) if not filter or filter in n]
    lim = []
    if info.get("nested_archives"):
        lim.append("classes of WEB-INF/lib / lib/ library jars are not listed (module classes of EAR/WAR are); analyse a library jar as a separate input")
    lim += getattr(_class_entries, "notes", [])
    return _ev("java_classes", path, {"name": "lite-zip-reader", "version": "1"}, ["zipfile.read"], {"filter": filter},
              summary=f"{len(items)} classes; {info.get('java_release', '?')}; format {info['format']}", items=items, limitations=lim)


def java_members(path, cls=None, name=None, kind=None, engine="vineflower"):
    """Java/Kotlin: classes and members. Outline of the decompiled source (with line ranges) completed from the class-file member tables: members the decompiler outline misses (inner/anonymous
    classes, constructors, Kotlin properties and companion members) are added with source=classfile. Kotlin top-level functions are attributed to their file-facade class (FooKt), not the
    package. Omitted on purpose and counted in data.omitted: synthetic, bridge, lambda$ and <clinit> members. The decompiler run is bounded (LITE_JAVA_TIMEOUT, 300 s): a cut is partial=true."""
    srcs, cmd, eng = _vf(path, engine)
    reasons, lim = list(_vf_partial(path, engine)), []
    cidx = _class_index(path)
    fix = lambda ms: _fix_members(ms, srcs, cidx)
    q = cls.replace("/", ".") if cls else None
    allm = fix(_members(srcs))
    extra, om, nosrc = _classfile_extra(cidx, allm)
    extra = [x for x in extra if (not q or q in x["type"]) and (not name or name.lower() in x["name"].lower()) and (not kind or x["kind"] == kind)]
    if nosrc:
        reasons.append(f"java_members.no_source: {nosrc} classes have no decompiled source; their members are listed from class files (signatures only)")
    lim += ["members marked source=classfile come from the class-file tables, not the decompiler (no line ranges)",
            f"synthetic_omitted: {om['synthetic'] + om['bridge'] + om['lambda']} compiler-generated members (Kotlin/Scala/Java synthetics, bridges, lambda$, anonymous-class helpers) are not user-visible and are not listed; user-visible members are not cut",
            f"omitted on purpose (not listed): {om['synthetic']} synthetic, {om['bridge']} bridge, {om['lambda']} lambda$/$-prefixed members, {om['clinit']} <clinit> initialisers"]
    dropped = sum(1 for m in allm if m["name"] == "SourceDebugExtension" and m["kind"] == "method")
    fixup = lambda ms: [m for m in fix(ms) if not (m["name"] == "SourceDebugExtension" and m["kind"] == "method")]     # annotation text, never a member
    r = _list_members("java_members", path, srcs, cmd, eng, q, name, kind, reasons, extra_lim=lim, extra_items=extra, fixup=fixup,
                      data={"members_from_classfile_only": len(extra), "omitted": om, "synthetic_omitted": om["synthetic"] + om["bridge"] + om["lambda"], "classes": len(cidx)})
    return r


def java_decompile(path, cls, member=None, engine="vineflower", reveal=False, reveal_keys=None, function=None):
    """Decompile one class (class=... / cls) or one function (function=NAME, alias of member): the scope you ask for is returned whole; the response is paged by the evidence budget with a real next_cursor (pass it to `page`), and partial=true says so when more pages remain. Never silently truncated."""
    member = member or function
    srcs, cmd, eng = _vf(path, engine)
    q = cls.replace("/", ".").removesuffix(".class").split("$")[0]
    ms = _select(srcs, q, member)
    set_reveal_keys(reveal_keys)
    text = mask_source(_source_text(srcs, ms, member), reveal)
    return _ev("java_decompile", path, eng, [cmd], {"class": cls, "member": member, "engine": engine},
               summary=f"Java source for {cls}: {len(text)} chars", text=text,
               limitations=["source is decompiler output; generics, lambdas and inner classes may be rewritten", _MASKNOTE_SRC if not reveal else "reveal=true: string literals shown in clear"], data=with_masked(None))


def _const_pool(b: bytes):
    n = struct.unpack(">H", b[8:10])[0]
    i, k, pool = 10, 1, {}
    while k < n:
        t = b[i]
        if t == 1:
            ln = struct.unpack(">H", b[i + 1:i + 3])[0]
            pool[k] = ("u", b[i + 3:i + 3 + ln].decode("utf-8", "replace")); i += 3 + ln
        elif t in (3, 4):
            pool[k] = ("i" if t == 3 else "f", struct.unpack(">i" if t == 3 else ">f", b[i + 1:i + 5])[0]); i += 5
        elif t in (5, 6):
            pool[k] = ("l" if t == 5 else "d", struct.unpack(">q" if t == 5 else ">d", b[i + 1:i + 9])[0]); i += 9; k += 1
        elif t in (7, 8, 16, 19, 20):
            pool[k] = ("s" if t == 8 else "c", struct.unpack(">H", b[i + 1:i + 3])[0]); i += 3
        elif t in (9, 10, 11, 12, 17, 18):
            i += 5
        elif t == 15:
            i += 4
        else:
            raise ValueError(f"bad constant tag {t}")
        k += 1
    pool[0] = ("end", i)    # offset just after the constant pool
    return pool


def java_strings(path, cls=None, sql_only=False, numbers=False, reveal=False, reveal_keys=None, include_libs=False):
    set_reveal_keys(reveal_keys)
    entries = [(n, b) for n, b in _class_entries(path, bool(include_libs)) if not cls or cls.replace(".", "/") in n]
    skipped, anotes = getattr(_class_entries, "libs_skipped", 0), list(getattr(_class_entries, "notes", []))
    pr = ([f"java_strings.library_jars_skipped: {skipped} class file(s) inside lib/ or WEB-INF/lib jars were not read; pass include_libs=true"] if skipped else []) + [f"java_strings.archive: {x}" for x in anotes]
    strs, bad = [], 0
    for n, b in entries:
        try:
            pool = _const_pool(b)
        except (ValueError, struct.error, IndexError):
            bad += 1
            continue
        for v in pool.values():
            if v[0] == "end":
                continue
            if v[0] == "s" and pool.get(v[1], ("",))[0] == "u":
                strs.append({"class": n, "value": pool[v[1]][1]})
            elif numbers and v[0] in "ilfd":
                strs.append({"class": n, "value": repr(v[1]), "numeric": True})
    lim = ["only constant-pool constants; strings built at runtime or loaded from resources are not visible"]
    if bad:
        lim.append(f"{bad} class files had an unparsable constant pool")
    if sql_only:
        srcs, cmd, eng = _vf(path)
        items = classify_strings(strs, srcs, reveal)
        lim += ["'found_in' is a textual match against decompiled members", "passwords in connection strings are masked (***)"]
        cmds = [cmd]
    else:
        items, eng, cmds = [{**x, "value": mask_literal(x["value"], reveal) if not x.get("numeric") else x["value"]} for x in strs], {"name": "lite-classfile-parser", "version": "1"}, ["constant-pool parse"]
    return _ev("java_sql" if sql_only else "java_strings", path, eng, cmds, {"class": cls, "sql_only": sql_only, "numbers": numbers},
               summary=f"{len(items)} {'SQL/connection strings' if sql_only else 'string constants'} from {len(entries)} classes",
               items=items, limitations=lim, data=with_masked(None), partial_reasons=pr)


def java_diff(a, b, engine="vineflower", reveal=False, reveal_keys=None):
    set_reveal_keys(reveal_keys)
    sa, ca, eng = _vf(a, engine)
    sb, cb, _ = _vf(b, engine)
    ha, hb = ({n: hashlib.sha256(x).hexdigest() for n, x in _class_entries(p)} for p in (a, b))
    notes = [f"classes only in A: {sorted(set(ha) - set(hb))}" if set(ha) - set(hb) else "",
             f"classes only in B: {sorted(set(hb) - set(ha))}" if set(hb) - set(ha) else ""]
    r = _diff_result("java_diff", a, b, sa, sb, eng, [ca, cb], [n for n in notes if n], reveal)
    return r
