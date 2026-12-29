"""rust_pack: Rust binary comprehension from bytes only (ELF/PE), never executed. rustc version/commit, crate names (panic-location paths, .cargo/registry paths, /rustc/<hash>/library,
legacy-mangled symbols when present), panic locations (file:line:col from core::panic::Location tables), user-crate string literals separated from std/dependency strings (rodata locality +
known std messages; heuristic), fmt template reconstruction from adjacent (&str) pieces, and an inlined-main hint. Best effort: every heuristic is flagged partial."""
from __future__ import annotations
import re, struct
from .common import ToolError, make_evidence
from .identify import read_file
from .masking import mask_text, set_reveal_keys
from .binstr import Image, code_refs, data_pairs

_STD_MSG = re.compile(r"called `|assertion |index out of bounds|attempt to |explicit panic|RUST_BACKTRACE|capacity overflow|already (?:borrowed|mutably)|unwrap\(\)|`Option`|`Result`|"
                      r"^(?:/rustc/|library/)|\.cargo/registry|failed to |thread '|panicked at|fatal runtime error|stack backtrace|memory allocation of|invalid utf-?8|"
                      r"slice (?:index|length)|source slice|byte (?:index|range)|extension cannot|os error|failed printing|unreachable code|\[\.\.\. omitted|aborting due to|OsStr|str::from_utf8|char boundary|alternative stack|backtrace|unwinding|"
                      r"slice index|byte index|out of range|overflow|Broken pipe|Os \{|kind: |Custom \{|^(?:Ok|Err|Some|None)$|NulError|called after|poisoned", re.I)
_SYM = re.compile(rb"_ZN((?:\d{1,3}[A-Za-z_$.][\w$.]*)+)17h[0-9a-f]{16}E")


def _demangle(body: bytes):
    out, i = [], 0
    while i < len(body):
        m = re.match(rb"\d+", body[i:])
        if not m:
            break
        n = int(m.group()); i += len(m.group())
        out.append(body[i:i + n].decode("latin1")); i += n
    return out


def rust_pack(path, section="all", user_only=False, pattern="", min_len=3, reveal=False, reveal_keys=None):
    """Rust binary (ELF/PE; stripped OK): rustc version/commit, crates (std/core/alloc, registry dependencies with versions, the user's own crate), panic locations (file:line:col),
    string literals split from the rodata blob via (ptr,len) tables and x86-64 lea/len code refs and labelled user_candidate vs std/dependency (heuristic: known std message shapes), fmt template pieces rebuilt as 'a {} b {}' from adjacent slices, and an inlined-main hint. section=all|crates|panics|strings|templates. Paged; partial=true
    lists each heuristic. Static analysis only."""
    set_reveal_keys(reveal_keys)
    if section not in ("all", "crates", "panics", "strings", "templates"):
        raise ToolError("bad_param", "section must be all, crates, panics, strings or templates")
    d = read_file(path)
    img = Image(d)
    reasons = list(img.notes)
    ver = None
    m = re.search(rb"rustc version (\d+\.\d+\.\d+[\w.+-]*)(?: \(([0-9a-f]{6,12}) ([\d-]+)\))?", d)
    if m:
        ver = {"version": m.group(1).decode(), "commit_short": m.group(2) and m.group(2).decode(), "date": m.group(3) and m.group(3).decode()}
    commits = sorted({x.decode() for x in re.findall(rb"/rustc/([0-9a-f]{40})/", d)})
    registry = {}
    for nm, v in re.findall(rb"\.cargo/registry/src/[^/\x00]+/([A-Za-z0-9_.+-]+?)-(\d+\.\d+\.\d+[A-Za-z0-9.+-]*)/", d):
        registry[nm.decode()] = v.decode()
    stdcrates = sorted({x.decode() for x in re.findall(rb"/rustc/[0-9a-f]{40}/library/(\w+)/", d)})
    if not (ver or commits or registry or b"core::panicking" in d or b"rust_begin_unwind" in d or _SYM.search(d)):
        raise ToolError("not_rust", "no rustc version, /rustc/ paths, cargo registry paths or Rust panic/symbol markers", "use strings_scan / native_info; Go binaries: go_pack")
    pairs, refs = data_pairs(img), code_refs(img)
    if img.arch != "amd64":
        reasons.append(f"rust.strings.code_refs_unsupported: architecture {img.arch}; data-table strings only")
    allk = {}
    for src, tab in (("data", pairs), ("code", refs)):
        for k, v in tab.items():
            allk.setdefault(k, set()).add(src)
    text = {k: img.read(*k).decode("utf-8", "replace") for k in allk}
    # --- panic locations: a (ptr,len) slice to a *.rs path followed by u32 line, u32 col
    panics, rs_paths = [], {}
    for (p, n), slots in pairs.items():
        t = text[(p, n)]
        if not t.endswith(".rs") or " " in t:
            continue
        rs_paths[t] = p
        for slot in slots:
            b = img.read(slot + 16, 8)
            if len(b) == 8:
                line, col = struct.unpack("<II", b)
                if 0 < line < 200000 and 0 < col < 1000:
                    panics.append({"kind": "panic_location", "file": t, "line": line, "col": col, "slot": hex(slot)})
    for pth in re.findall(rb"[\w./-]{3,200}\.rs", d):
        rs_paths.setdefault(pth.decode(), 0)
    def pclass(pth):
        if pth.startswith("/rustc/") or pth.startswith("library/") or re.match(r"/?(?:rustc|rust)/[0-9a-f]{40}/", pth):
            return "std"
        if ".cargo/registry/" in pth or "/vendor/" in pth or pth.startswith("/rust/deps/"):
            return "dependency"
        return "user"
    user_paths = sorted(p for p in rs_paths if pclass(p) == "user")
    for pth in rs_paths:
        mm = re.match(r"(?:.*/\.cargo/registry/src/[^/]+/|/rust/deps/)([A-Za-z0-9_.+-]+?)-(\d+\.\d+\.\d+[A-Za-z0-9.+-]*)/", pth)
        if mm:
            registry.setdefault(mm.group(1), mm.group(2))
    ucrate = None
    for p in user_paths:
        mm = re.match(r"(.*?)/src/", p)
        if mm and mm.group(1):
            ucrate = mm.group(1).rstrip("/").split("/")[-1]
            break
    # --- symbols (unstripped only)
    syms = {}
    for mm in _SYM.finditer(d):
        comp = _demangle(mm.group(1))
        if comp:
            syms.setdefault(comp[0], set()).add("::".join(comp[:-1] if comp[-1].startswith("h") else comp))
    user_syms = sorted(f for c, fs in syms.items() if ucrate and c.replace("-", "_") == ucrate.replace("-", "_") for f in fs)
    crates = [{"kind": "crate", "name": n, "class": "std", "source": "/rustc/<hash>/library"} for n in stdcrates]
    crates += [{"kind": "crate", "name": n, "version": v, "class": "dependency", "source": "cargo registry path"} for n, v in sorted(registry.items())]
    for c, fs in sorted(syms.items()):
        if not any(x["name"] == c for x in crates):
            crates.append({"kind": "crate", "name": c, "class": "user" if ucrate and c.replace("-", "_") == ucrate.replace("-", "_") else "dependency/std", "source": "mangled symbols", "symbols": len(fs)})
    if ucrate or user_paths:
        crates.append({"kind": "crate", "name": ucrate or "(unnamed; relative path)", "class": "user", "source": "panic/location paths", "files": user_paths[:20]})
    # --- strings: (ptr,len) slices + code refs; classification by known std message shapes (rustc >= 1.9x packs literals into one template blob, so link-order locality is not reliable)
    items_s, user_n = [], 0
    def cls_of(t):
        return "std_or_dependency" if _STD_MSG.search(t) or t.endswith(".rs") or "/rustc/" in t or "/rust/deps/" in t else "user_candidate"
    for (p, n) in sorted(allk):
        t = text[(p, n)]
        if len(t) < int(min_len):
            continue
        c = cls_of(t)
        user_n += c == "user_candidate"
        items_s.append({"kind": "string", "class": c, "basis": "not a known std/runtime message shape" if c == "user_candidate" else "std/runtime message shape or library path", "address": hex(p), "len": n, "via": "+".join(sorted(allk[(p, n)])), "text": mask_text(t[:2000], reveal)})
    # --- fmt templates, two encodings: (a) older rustc: consecutive 16-byte (ptr,len) slots in a pieces array; (b) newer rustc: one byte stream in rodata: [len][literal] pieces, a 0xC0 byte per argument, 0x00 terminator
    slot2k = {s: k for k, v in pairs.items() for s in v}
    tmpl, seen = [], set()
    for s in sorted(slot2k):
        if s in seen or (s - 16) in slot2k:
            continue
        run = [s]
        while run[-1] + 16 in slot2k:
            run.append(run[-1] + 16)
        seen.update(run)
        pieces = [text[slot2k[x]] for x in run]
        if len(pieces) >= 2 and not any(p.endswith(".rs") for p in pieces):
            tmpl.append({"kind": "fmt_template", "encoding": "ptr_len_pieces", "class": "std_or_dependency" if any(_STD_MSG.search(p) for p in pieces) else "user_candidate", "pieces": [mask_text(p[:300], reveal) for p in pieces],
                         "template": mask_text("{}".join(pieces)[:600], reveal), "address": hex(s)})
    covered = set()
    def parse_tpl(blob, i):
        """[len][bytes] literal pieces and single 0xC0 argument markers, terminated by 0x00 -> (pieces, end) or None"""
        pcs, k, marks = [], i, 0
        while k < len(blob):
            b = blob[k]
            if b == 0xC0:
                marks += 1; pcs.append(None); k += 1
            elif b == 0:
                return (pcs, k + 1, marks) if k > i else None
            elif 1 <= b < 0x7F and k + 1 + b <= len(blob) and not re.search(rb"[^\x09\x0a\x0d\x20-\x7e]", blob[k + 1:k + 1 + b]):
                pcs.append(blob[k + 1:k + 1 + b].decode("latin1")); k += 1 + b
            else:
                return None
        return None
    for sec in img.rodata():
        blob = d[sec["off"]:sec["off"] + sec["size"]]
        i = 0
        while i < len(blob) - 4:
            if (i == 0 or blob[i - 1] == 0) and 1 <= blob[i] < 0x7F or (i and blob[i - 1] == 0 and blob[i] == 0xC0):
                r = parse_tpl(blob, i)
                if r and (r[2] or sum(len(x) for x in r[0] if x) >= 8):
                    pcs, end, marks = r
                    lit = [x for x in pcs if x]
                    if sum(len(x) for x in lit) >= 6 and not any(x.endswith(".rs") for x in lit):
                        tx = "".join("{}" if x is None else x for x in pcs)
                        covered.add((sec["va"] + i, end - i))
                        tmpl.append({"kind": "fmt_template", "encoding": "len_prefixed_stream", "class": cls_of(tx), "pieces": [mask_text(x[:300], reveal) for x in lit], "template": mask_text(tx[:600], reveal), "address": hex(sec["va"] + i)})
                    i = end
                    continue
            i += 1
    user_n += sum(1 for t in tmpl if t["class"] == "user_candidate" and t["encoding"] == "len_prefixed_stream")
    from .binstr import residual_runs
    for off, b in residual_runs(img, list(allk) + list(covered), 8, 300)[:300]:
        t = b.decode("latin1")
        if not _STD_MSG.search(t):
            items_s.append({"kind": "unsplit_run", "class": "user_candidate", "basis": "rodata run not covered by a slice (concatenated literals stay joined)", "offset": off, "text": mask_text(t[:2000], reveal)})
    # --- user code range: code that references a panic-location slot of the user's own file marks the user crate's functions; strings/templates referenced from there are "user"
    from .binstr import _LEA
    leas: dict = {}
    if img.arch == "amd64":
        for sec in img.secs:
            if sec["x"]:
                code = d[sec["off"]:sec["off"] + sec["size"]]
                for m in _LEA.finditer(code):
                    leas.setdefault(sec["va"] + m.end() + struct.unpack("<i", m.group(1))[0], []).append(sec["va"] + m.start())
    uslots = {int(x["slot"], 16) for x in panics if x["file"] in user_paths}
    uref = sorted(c for sl in uslots for c in leas.get(sl, []))
    urange = (uref[0] - 0x300, uref[-1] + 0x300) if uref else None
    if urange is None:
        reasons.append("rust.user_range.unknown: no code reference to a user-file panic location found; user/std split uses message shapes only")
    def refd(addr, n=0):
        cs = [c for k in range(addr, addr + max(n, 1)) for c in leas.get(k, [])] if n and n < 64 else leas.get(addr, [])
        return [c for c in cs if urange and urange[0] <= c <= urange[1]]
    for it in items_s:
        if "address" in it and (refd(int(it["address"], 16)) or any(urange and urange[0] <= c <= urange[1] for c in refs.get((int(it["address"], 16), it["len"]), []))):
            it["class"], it["basis"] = "user", "referenced from code adjacent to a user-file panic location"
    for t in tmpl:
        if t["encoding"] == "len_prefixed_stream" and refd(int(t["address"], 16)):
            t["class"] = "user"
    user_n = sum(1 for i in items_s if i["class"] == "user") + sum(1 for t in tmpl if t["class"] == "user")
    stripped = not re.search(rb"\.symtab", d[-4096:] + d[:0]) and not syms
    main_inlined = bool(user_paths or ucrate) and not user_syms
    hints = {"inlined_main_hint": main_inlined,
             "note": "no user-crate symbols (stripped or fully inlined): user code lives in the closure passed to std::rt::lang_start; use native_disasm from the entry point / panic-location xrefs" if main_inlined else "user-crate symbols present"}
    rx = re.compile(pattern, re.I) if pattern else None
    groups = {"crates": crates, "panics": sorted(panics, key=lambda x: (x["file"], x["line"])), "strings": sorted(items_s, key=lambda i: (i["class"] not in ("user", "user_candidate"), i["class"] != "user", int(i["address"], 16) if "address" in i else 1 << 60)), "templates": tmpl}
    out = [i for k, v in groups.items() if section in ("all", k) for i in v if not (user_only and i.get("class") not in (None, "user", "user_candidate"))]
    if rx:
        out = [i for i in out if rx.search(" ".join(map(str, i.values())))]
    reasons += ["rust.classification.heuristic: user vs std/dependency strings are separated by known std message shapes and paths, not by symbols or references",
                "rust.templates.heuristic: fmt pieces are adjacent (ptr,len) slots or a length-prefixed 0xC0-marker byte stream (newer rustc); placeholders are inferred, format specs ({:?}, {:>8}) are not recovered"]
    data = {"rustc": ver, "rustc_commits": commits, "user_crate": ucrate, "user_files": user_paths, "dependencies": registry, "std_crates": stdcrates, "counts": {"strings": len(items_s), "user_strings_and_templates": user_n, "user_candidate_strings": sum(1 for i in items_s if i["class"] == "user_candidate"), "user_candidate_templates": sum(1 for t in tmpl if t["class"] == "user_candidate"), "panic_locations": len(panics), "fmt_templates": len(tmpl), "symbols_user": len(user_syms)},
            "hints": hints, "format": img.fmt, "arch": img.arch, "user_symbols": user_syms[:40]}
    return make_evidence("rust_pack", engine={"name": "lite-rust-pack", "version": "1"}, input_path=path, command=["scan paths/panic locations/string slices"],
                         params={"section": section, "user_only": user_only, "pattern": pattern, "min_len": min_len},
                         summary=f"Rust {ver['version'] if ver else '?'} crate {ucrate or '?'}: {len(registry)} registry deps, {len(panics)} panic locations, {user_n} user strings/templates, {len(tmpl)} fmt templates; inlined_main_hint={main_inlined}",
                         data=data, items=out, partial_reasons=reasons, limitations=["static analysis of bytes; nothing executed", *reasons])
