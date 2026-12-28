"""Safe-extraction layer shared by every archive / installer wrapper (MSI, CAB, OLE, NSIS, InstallShield, RPM, 7z, zip, tar).

Three stages, uniform for all formats:
 1. PRE-CHECK: list the members with a separate lister run and REFUSE to extract when the declared listing breaks a
    limit: entries, total size, per-file size, expansion ratio, path depth, '..'/absolute/drive paths, symlinks,
    hardlinks, devices, nesting depth. Refusal still returns the member listing as evidence.
 2. CONTAINED RUN: extractor runs in its own process group, empty network namespace, RLIMIT_FSIZE per file, a disk
    watcher that kills it when the output dir grows past the cap (headers can lie), timeout and RSS cap.
 3. POST-VERIFY: nothing outside <base>/root (escapes are deleted and flagged), symlinks/special files deleted and
    flagged, every member hashed (sha256), nested archives flagged. Extraction is never recursive: the caller opts in
    per level with `depth=`, and each level is re-checked."""
from __future__ import annotations
import os, re, shutil, stat
from pathlib import Path
from .common import run_supervised, sha256_file
from .wrapfw import Spec, register, run, sniff, REGISTRY

LIM = dict(max_entries=5000, max_total_mb=512, max_file_mb=128, max_ratio=200, max_depth=16, max_name=512, max_nest=3, depth=0)
ARCHIVE_KINDS = {"zip", "7z", "cab", "ole", "msi", "nsis", "rpm", "ishield", "rar", "jar", "tar", "gz"}


def unsafe_name(name: str) -> str:
    n = name.replace("\\", "/")
    if "\0" in n:
        return "NUL in name"
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n):
        return "absolute path"
    if ".." in n.split("/"):
        return "parent-directory traversal"
    return ""


def link_problem(e, linkdirs) -> str:
    """Links are never kept (deleted after extraction), but they must not be usable as a write-through path."""
    n = e["name"].replace("\\", "/")
    if any(n.startswith(d) for d in linkdirs):
        return "write-through-link"
    if e["link"]:
        t = e.get("target")
        if t is None:
            return "link (target unknown)"
        if t.startswith("/") or os.path.normpath(os.path.join(os.path.dirname(n), t)).startswith(".."):
            return "link escaping root"
    return ""


# ---------------------------------------------------------------- listers: text -> [{name,size,link,dir,enc}]
def parse_7z(text: str) -> list:
    ents = []
    for blk in re.split(r"\n\s*\n", text.strip()):
        kv = dict(l.split(" = ", 1) for l in blk.splitlines() if " = " in l)
        if "Path" not in kv:
            continue
        a = kv.get("Attributes", "")
        ents.append({"name": kv["Path"], "size": int(kv.get("Size") or 0), "dir": kv.get("Folder") == "+" or a.startswith("D"),
                     "link": bool(re.search(r"\bl[r-][w-][x-]", a)) or "Symbolic Link" in kv or "Hard Link" in kv,
                     "enc": kv.get("Encrypted") == "+"})
    return ents


def parse_tar(text: str) -> list:   # bsdtar -tvf
    ents = []
    for l in text.splitlines():
        m = re.match(r"^(\S)\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\w+\s+\d+\s+[\d:]+\s+(.*)$", l)
        if m:
            parts = re.split(r" -> | link to ", m.group(3), maxsplit=1)
            name, tgt = parts[0], (parts[1] if len(parts) > 1 else None)
            ents.append({"target": tgt, "name": name, "size": int(m.group(2)), "dir": m.group(1) == "d", "link": m.group(1) in "lh" or " link to " in l,
                         "enc": False, "special": m.group(1) in "bcp"})
    return ents


def parse_cab(text: str) -> list:   # cabextract -l
    return [{"name": m.group(2).strip(), "size": int(m.group(1)), "dir": False, "link": False, "enc": False}
            for m in (re.match(r"^\s*(\d+) \| .{19} \| (.*)$", l) for l in text.splitlines()) if m]


def parse_names(text: str) -> list:   # msiextract -l / unshield l: sizes not declared
    out = []
    for l in text.splitlines():
        l = l.strip()
        if l and not re.match(r"^(reading|extracting|unshield|-+$|\d+ files?$)", l.lower()):
            m = re.match(r"^\s*(\d+)\s+(?:\d{4}-\d\d-\d\d\s+\S+\s+)?(.*)$", l)   # unshield: "<size> [date] <name>"
            out.append({"name": (m.group(2) if m else l), "size": int(m.group(1)) if m else None, "dir": False, "link": False, "enc": False})
    return out


# ---------------------------------------------------------------- pre-check / post-verify
def make_pre(list_argv, parser):
    def pre(spec, exe, ctx):
        r = run_supervised([exe, *[a.format(**ctx) for a in list_argv]], timeout=60, mem_mb=1024, no_net=True, max_out=64 << 20)
        ents = parser(r.stdout) if r.rc == 0 and not r.killed else []
        lim = {k: int(ctx.get(k, v)) for k, v in LIM.items()}
        asize = max(1, Path(ctx["input"]).stat().st_size)
        probs, flags = [], {}
        if r.rc != 0 or r.killed or not ents:
            probs.append(f"listing failed or empty (rc={r.rc} killed={r.killed or 'no'}): cannot validate, refusing")
        if int(ctx.get("depth", 0)) > lim["max_nest"]:
            probs.append(f"nesting depth {ctx['depth']} > {lim['max_nest']}")
        if len(ents) > lim["max_entries"]:
            probs.append(f"{len(ents)} entries > max {lim['max_entries']}")
        sized = [e["size"] for e in ents if e["size"] is not None]
        tot = sum(sized)
        if tot > lim["max_total_mb"] << 20:
            probs.append(f"declared total {tot >> 20} MB > {lim['max_total_mb']} MB")
        if sized and max(sized) > lim["max_file_mb"] << 20:
            probs.append(f"largest member {max(sized) >> 20} MB > {lim['max_file_mb']} MB")
        if tot / asize > lim["max_ratio"]:
            probs.append(f"expansion ratio {tot // asize}:1 > {lim['max_ratio']}:1")
        items, linkdirs = [], {e["name"].replace("\\", "/").rstrip("/") + "/" for e in ents if e["link"]}
        for e in ents:
            f = [x for x in (unsafe_name(e["name"]), link_problem(e, linkdirs), "special" * bool(e.get("special")),
                             "encrypted" * bool(e["enc"]),
                             "deep path" * (len(e["name"].replace("\\", "/").split("/")) > lim["max_depth"]),
                             "long name" * (len(e["name"]) > lim["max_name"])) if x]
            if f:
                flags[e["name"][:80]] = f
            items.append({"path": e["name"][:200], "declared_size": e["size"], **({"flags": f} if f else {}),
                          **({"nested_archive": True} if re.search(r"(?i)\.(jar|war|ear|zip|aar|apk|7z|rar|cab|tar|tgz|tar\.gz|nupkg|whl|msi)$", e["name"]) else {})})
        bad = {k: v for k, v in flags.items() if set(v) - {"encrypted"}}
        if bad:
            probs.append(f"{len(bad)} unsafe member(s), e.g. {next(iter(bad))!r}: {'/'.join(next(iter(bad.values())))}")
        if ctx.get("list_only"):
            nn = sum(1 for i in items if i.get("nested_archive"))
            return {"refuse": "list only requested", "items": items, "partial": False,
                    "limitations": probs + ([f"{nn} nested archive(s) are listed (nested_archive=true) but not opened: their members are absent from this list; use archive_list for zip/jar/war/ear"] if nn else [])}
        return {"refuse": "; ".join(probs), "items": items, "limitations": probs} if probs else {"limitations": (
            ["declared member sizes unavailable from this lister: only the disk/size watchers bound expansion"] if not sized else [])}
    return pre


def post_verify(r, ctx) -> dict:
    out, base = Path(ctx["out"]), Path(ctx["base"])
    lim = {k: int(ctx.get(k, v)) for k, v in LIM.items()}
    lims, items, total, partial = [], [], 0, bool(r.killed) or r.rc != 0
    if r.killed:
        lims.append(f"extractor killed ({r.killed}): extraction incomplete")
    for extra in [p for p in base.iterdir() if p.name != "root"]:   # the tool wrote beside the output dir
        lims.append(f"ESCAPE: tool wrote {extra.name!r} outside the output dir; deleted")
        shutil.rmtree(extra, ignore_errors=True) if extra.is_dir() else extra.unlink()
    for dp, dns, fns in os.walk(out):
        for n in dns + fns:
            p = Path(dp, n)
            m = os.lstat(p).st_mode
            if stat.S_ISLNK(m) or not (stat.S_ISREG(m) or stat.S_ISDIR(m)):
                lims.append(f"deleted {'symlink' if stat.S_ISLNK(m) else 'special file'} {p.relative_to(out)}")
                p.unlink()
            elif stat.S_ISREG(m):
                os.chmod(p, 0o600)
                sz = p.stat().st_size
                total += sz
                k = sorted(sniff(p) & ARCHIVE_KINDS)
                items.append({"path": str(p.relative_to(out)), "size": sz, "sha256": sha256_file(p), **({"nested_archive": k} if k else {})})
    if len(items) > lim["max_entries"] or total > lim["max_total_mb"] << 20:
        lims.append("extracted output exceeds limits"); partial = True
    if r.rc != 0 and not r.killed:
        lims.append(f"extractor exit {r.rc}: " + (r.stderr or r.stdout)[-200:].strip())
    nested = sum(1 for i in items if "nested_archive" in i)
    return {"summary": f"{len(items)} files, {total} bytes extracted to {out} (derived from input sha256; {nested} nested archive(s) NOT expanded)",
            "items": sorted(items, key=lambda i: i["path"]), "limitations": lims, "partial": partial,
            "data_dir": str(out)}


def extractor(name, exe, list_argv, parser, extract_argv, kinds, lic, note="", version_argv=("--version",), **kw):
    return register(Spec(name, exe, extract_argv, post_verify, kinds=kinds, license=lic, license_note=note, version_argv=version_argv,
                         outdir=True, fsize_mb=LIM["max_file_mb"], watch_mb=LIM["max_total_mb"], timeout=180, pre=make_pre(list_argv, parser), **kw))


def safe_extract(path, list_only=False, budget=8192, **limits) -> dict:
    """Pick the right extractor by magic bytes and run the three-stage safe pipeline. keep=True: output dir stays on disk."""
    k = sniff(path)
    if "inno" in k:     # 7z would list the PE sections of the setup loader as "entries": never present those as an inventory
        return _inno_report(path)
    pick = next((n for kinds, n in (({"msi"}, "msiextract"), ({"ishield"}, "unshield"), ({"rpm", "tar", "gz"}, "bsdtar"), ({"cab"}, "cabextract"),
                                    ({"zip", "7z", "ole", "nsis", "rar", "jar"}, "7z")) if k & kinds), "7z" if "pe" in k else None)
    if not pick:
        from .common import ToolError
        raise ToolError("unsupported_archive", f"no extractor for {'/'.join(sorted(k))}", "run `identify`")
    return run(REGISTRY[pick], path, budget=budget, keep=not list_only, list_only=list_only, **limits)


def _inno_report(path):
    """Inno Setup installer: honest detection only. The file list lives in compressed Inno structures that no extractor here decodes."""
    from .common import make_evidence
    import mmap
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        m = re.search(rb"Inno Setup Setup Data \(([\d.]+)\)( \(u\))?", mm)
        ver, uni = (m.group(1).decode(), bool(m.group(2))) if m else (None, False)
    return make_evidence("safe_extract", engine={"name": "lite-inno-detect", "version": "1"}, input_path=path, command=["signature scan"], params={"list_only": True},
                         summary=f"Inno Setup installer{' ' + ver if ver else ''} (format: inno): file list NOT decoded; no entries are reported (7z would only show PE section names)",
                         data={"format": "inno", "installer": "Inno Setup", "version": ver, "unicode": uni, "entries": None},
                         partial=True, partial_reasons=["inno script not decoded"],
                         limitations=["inno script not decoded: the file list, registry/run actions and scripts are inside compressed Inno structures; use `innoextract -l` (GPL, subprocess) offline",
                                      "nothing was extracted"], unknown=["entries"])
