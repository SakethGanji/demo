"""File identification: format, runtime, compiler/packer hints. Parses bytes only; never loads or runs the target."""
from __future__ import annotations
from .textdecode import decode_text
import math, re, struct, zipfile
from pathlib import Path
from .archive import Walker, open_zip
from .common import ToolError

MAX_READ = 512 << 20
OBFUSCATORS = [b"ConfuserEx", b"Dotfuscator", b"SmartAssembly", b"Eazfuscator", b"Babel.NET", b"ILProtector", b"Obfuscated by"]
PACKERS = [b"UPX!", b"ASPack", b"Themida", b"VMProtect", b"PECompact", b"MPRESS", b"Enigma"]
FRAMEWORK_RE = re.compile(rb"\.NET(?:CoreApp|Framework|Standard),Version=v[\d.]+")
RUNTIME_DLL_HINTS = {"msvbvm60.dll": "Visual Basic 6", "msvbvm50.dll": "Visual Basic 5", "mfc42.dll": "MFC (C++)",
                     "mscoree.dll": ".NET (CLR loader)", "msvcrt.dll": "imports msvcrt.dll (system C runtime DLL; used by MSVC-era AND MinGW builds, not proof of MSVC)", "libcob": "GnuCOBOL (libcob)",
                     "cobrun": "Micro Focus COBOL runtime", "borlndmm.dll": "Delphi/BC++ (Borland)", "python": "embedded Python"}


PE_MACHINES = {0x14c: "x86", 0x8664: "x86-64", 0x1c4: "ARM", 0xaa64: "AArch64", 0x1c0: "ARM", 0x1c2: "ARM (Thumb)", 0x5064: "RISC-V64", 0x6264: "LoongArch64"}
OS_XOR = {0x7B79: "Linux", 0x4644: "macOS", 0xADC4: "FreeBSD", 0x1993: "NetBSD", 0x1992: "illumos"}    # ReadyToRun/crossgen XORs the COFF Machine with the target OS


def decode_machine(raw, names=None):
    """COFF Machine -> {machine, machine_raw, machine_os?, machine_note?}. ReadyToRun images store machine ^ OS marker (0xFD1D = 0x8664 ^ 0x7B79: x86-64, Linux): decoded, raw kept."""
    names = names or PE_MACHINES
    out = {"machine_raw": f"0x{raw:04x}"}
    if raw in names:
        return {**out, "machine": names[raw]}
    for x, osn in OS_XOR.items():
        if raw ^ x in names:
            return {**out, "machine": names[raw ^ x], "machine_os": osn, "machine_note": f"raw 0x{raw:04x} = 0x{raw ^ x:04x} XOR 0x{x:04x} ({osn} ReadyToRun OS marker)"}
    return {**out, "machine": hex(raw)}


def entropy(b: bytes) -> float:
    if not b:
        return 0.0
    n = len(b)
    cnt = [0] * 256
    for x in b[:1 << 20]:
        cnt[x] += 1
    n = min(n, 1 << 20)
    return -sum(c / n * math.log2(c / n) for c in cnt if c)


COMPILER_RES = [(re.compile(rb"GCC: \(([^)\n]{1,80})\) ([\w.+-]+)"), "GCC"), (re.compile(rb"clang version ([\d.]+)"), "clang")]


def compiler_from_strings(d: bytes) -> str | None:
    """Real compiler named by embedded strings, e.g. 'GCC 13-win32 (MinGW-w64)'; None when no marker. Heuristic, not proof."""
    head = d[:16 << 20]
    mingw = bool(re.search(rb"Mingw-w64 runtime failure|__mingw_|mingw-w64|libgcc_s_|MinGW", head))
    m = COMPILER_RES[0][0].search(head)
    if m:
        return f"GCC {m.group(2).decode('latin1')} ({m.group(1).decode('latin1')})" + (" - MinGW-w64 toolchain" if mingw or b"mingw" in m.group(1).lower() else "")
    if mingw:
        return "MinGW-w64 (GCC) toolchain (runtime markers; version string not found)"
    m = COMPILER_RES[1][0].search(head)
    return f"clang {m.group(1).decode()}" if m else None


def read_file(path) -> bytes:
    p = Path(path)
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file")
    if p.stat().st_size > MAX_READ:
        raise ToolError("input_too_large", f"{path} exceeds {MAX_READ >> 20} MB identify limit")
    return p.read_bytes()


def _rva2off(secs, rva):
    for va, vs, raw, rs in secs:
        if va <= rva < va + max(vs, rs):
            return rva - va + raw
    return None


def _clr_issues(d, secs, co, cb, md_rva, md_sz, flags):
    """Consistency checks on the CLR (COR20) header and the ReadyToRun header it points at -> net.clr_header.* partial reasons. Damage here is otherwise visible only as sibling-tool errors."""
    out = []
    if cb != 72:
        out.append(f"net.clr_header.inconsistent: cb={cb}, a COR20 header is 72 bytes")
    if flags & ~0x3001F:
        out.append(f"net.clr_header.inconsistent: flags 0x{flags:x} have undefined bits set")
    if md_sz == 0 or (_rva2off(secs, md_rva) or 0) + md_sz > len(d):
        out.append(f"net.clr_header.inconsistent: metadata directory rva=0x{md_rva:x} size={md_sz} lies outside the file")
    try:
        mrva, msz = struct.unpack_from("<II", d, co + 64)
        if mrva:
            mo = _rva2off(secs, mrva)
            if mo is None or d[mo:mo + 4] != b"RTR\0":
                out.append(f"net.r2r_header.inconsistent: ManagedNativeHeader rva=0x{mrva:x} size={msz} does not point at a ReadyToRun header (signature RTR missing or unmapped)")
            else:
                major, minor, rflags, nsec = struct.unpack_from("<HHII", d, mo + 4)
                bad = [] if 1 <= major <= 20 else [f"major version {major}"]
                if nsec > 64 or mo + 16 + nsec * 12 > len(d):
                    bad.append(f"{nsec} sections")
                else:
                    for i in range(nsec):
                        _, sva, ssz = struct.unpack_from("<III", d, mo + 16 + i * 12)
                        if ssz and (_rva2off(secs, sva) is None):
                            bad.append(f"section {i} rva 0x{sva:x} not mapped")
                if bad:
                    out.append("net.r2r_header.inconsistent: " + ", ".join(bad[:4]))
    except struct.error:
        out.append("net.clr_header.inconsistent: header runs past the end of the file")
    return out


def dotnet_streams(data: bytes):
    """Return (clr_info, {stream_name: (file_offset, size)}) or None when the PE has no CLR header."""
    if data[:2] != b"MZ" or len(data) < 0x100:
        return None
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return None
    nsec, = struct.unpack_from("<H", data, pe + 6)
    optsz, = struct.unpack_from("<H", data, pe + 20)
    opt = pe + 24
    plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
    dd = opt + (112 if plus else 96)
    clr_rva, clr_sz = struct.unpack_from("<II", data, dd + 14 * 8)
    st = opt + optsz
    secs = []
    for i in range(nsec):
        vs, va, rs, raw = struct.unpack_from("<IIII", data, st + i * 40 + 8)
        secs.append((va, vs, raw, rs))
    if not clr_rva:
        return None
    co = _rva2off(secs, clr_rva)
    cb, major, minor, md_rva, md_sz, flags = struct.unpack_from("<IHHIII", data, co)
    managed_native = struct.unpack_from("<II", data, co + 64)[0]
    issues = _clr_issues(data, secs, co, cb, md_rva, md_sz, flags)
    mo = _rva2off(secs, md_rva)
    if mo is None or data[mo:mo + 4] != b"BSJB":
        raise ValueError("bad metadata root")
    vlen = struct.unpack_from("<I", data, mo + 12)[0]
    version = data[mo + 16:mo + 16 + vlen].split(b"\0")[0].decode("ascii", "replace")
    p = mo + 16 + vlen + 2
    ns, = struct.unpack_from("<H", data, p)
    p += 2
    streams = {}
    for _ in range(ns):
        off, size = struct.unpack_from("<II", data, p)
        p += 8
        e = data.index(b"\0", p)
        streams[data[p:e].decode()] = (mo + off, size)
        p = (e + 4) & ~3
    return {"clr_flags": flags, "runtime_version": version, "managed_native_header": bool(managed_native), "header_issues": issues}, streams


def _elf(d: bytes, hints, lim):
    bits = 64 if d[4] == 2 else 32
    e = "<" if d[5] == 1 else ">"
    et, mach = struct.unpack_from(e + "HH", d, 16)
    machines = {3: "x86", 62: "x86-64", 40: "ARM", 183: "AArch64", 8: "MIPS", 21: "PowerPC64", 22: "s390x", 20: "PowerPC"}
    info = {"format": "ELF", "bits": bits, "endian": "little" if e == "<" else "big", "machine": machines.get(mach, str(mach)),
            "type": {1: "relocatable", 2: "executable", 3: "shared/PIE", 4: "core"}.get(et, str(et)), "runtime": "native"}
    try:
        shoff, = struct.unpack_from(e + ("Q" if bits == 64 else "I"), d, 0x28 if bits == 64 else 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from(e + "HHH", d, 0x3A if bits == 64 else 0x2E)
        fmt = e + ("IIQQQQIIQQ" if bits == 64 else "IIIIIIIIII")
        secs = [struct.unpack_from(fmt, d, shoff + i * shentsize) for i in range(shnum)]
        stro = secs[shstrndx][4]
        names = {}
        for s in secs:
            n = d[stro + s[0]:d.index(b"\0", stro + s[0])].decode("latin1")
            names[n] = s
        info["sections"] = [{"name": n, "size": s[5], "entropy": round(entropy(d[s[4]:s[4] + s[5]]), 2)}
                            for n, s in names.items() if n]
        if len(info["sections"]) > 40:   # sections is a summary; elf_info lists all of them with types/flags/addresses
            lim.append(f"capped: {len(info['sections'])} sections, first 40 listed (use elf_info for all)")
            info["sections"] = info["sections"][:40]
        info["stripped"] = ".symtab" not in names
        if ".comment" in names:
            s = names[".comment"]
            hints.append("compiler: " + "; ".join(sorted({x.decode("latin1") for x in d[s[4]:s[4] + s[5]].split(b"\0") if x})))
        if ".interp" in names:
            s = names[".interp"]; info["interpreter"] = d[s[4]:s[4] + s[5]].rstrip(b"\0").decode()
        if any(x["entropy"] > 7.4 and x["size"] > 4096 for x in info["sections"]):
            hints.append("high-entropy section: possibly packed/encrypted")
    except (struct.error, ValueError, IndexError):
        lim.append("ELF section headers truncated or malformed; section/stripped info unavailable")
    if bits == 64 and e == "<":
        try:
            info["hardening"] = _elf_hardening(d, info)
        except (struct.error, IndexError):
            lim.append("program headers truncated: hardening flags unavailable")
    try:    # DT_NEEDED from the dynamic section (static binaries have none; SONAME/dlopen names are not dependencies)
        from .elfinfo import Elf
        el = Elf(d)
        tags, _, stro = el.dynamic()
        libs = [el.cstr(stro + v) for v in tags.get(1, [])] if stro is not None else []
        so = [el.cstr(stro + v) for v in tags.get(14, [])] if stro is not None else []
        info["dynamic"] = bool(tags)
        info.update({k: v for k, v in (("soname", so[0] if so else None), ("runpath", [el.cstr(stro + v) for v in tags.get(29, [])] if stro is not None else [])) if v})
        lim.extend(x for x in el.issues if x not in "".join(lim))
    except Exception:  # noqa - damaged dynamic section: fall back to no dependency list
        libs = []
    if libs:
        info["needed_libs"] = libs
        if any(l.startswith("libcob") for l in libs):
            hints.append("GnuCOBOL runtime (libcob) linked: COBOL-compiled program")
    return info


def _elf_hardening(d: bytes, info):
    phoff, = struct.unpack_from("<Q", d, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", d, 0x36)
    h = {"pie": info["type"] == "shared/PIE", "nx": "unknown (no PT_GNU_STACK: assume executable stack)", "relro": "none"}
    bind_now = False
    for i in range(phnum):
        t, fl, off, _, _, fsz, _, _ = struct.unpack_from("<IIQQQQQQ", d, phoff + i * phentsize)
        if t == 0x6474E551:
            h["nx"] = not fl & 1
        elif t == 0x6474E552:
            h["relro"] = "partial"
        elif t == 2:
            for k in range(0, fsz, 16):
                tag, val = struct.unpack_from("<qQ", d, off + k)
                bind_now |= (tag == 24) or (tag == 30 and val & 8) or (tag == 0x6FFFFFFB and val & 1)
    if h["relro"] == "partial" and bind_now:
        h["relro"] = "full"
    h["stack_canary"] = b"__stack_chk_fail" in d
    h["fortify"] = bool(re.search(rb"__\w+_chk\b", d))
    h["note"] = "stack_canary/fortify are symbol-name heuristics (a stripped static binary can hide them)"
    return h


def _pe(d: bytes, hints, lim):
    info = {"format": "PE"}
    try:
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[pe:pe + 4] != b"PE\0\0":
            raise ValueError("no PE signature")
        mach, nsec, _, _, _, optsz, chars = struct.unpack_from("<HHIIIHH", d, pe + 4)
        opt = pe + 24
        magic = struct.unpack_from("<H", d, opt)[0]
        info.update(**decode_machine(mach),
                    bits=64 if magic == 0x20B else 32, dll=bool(chars & 0x2000), runtime="native",
                    linker_version=f"{d[opt + 2]}.{d[opt + 3]}")
        st = opt + optsz
        info["sections"] = []
        for i in range(nsec):
            nm, vs, va, rs, raw = struct.unpack_from("<8sIIII", d, st + i * 40)
            nm = nm.rstrip(b"\0").decode("latin1")
            info["sections"].append({"name": nm, "size": rs, "entropy": round(entropy(d[raw:raw + rs]), 2)})
        if any(s["name"].upper().startswith(("UPX", ".ASPACK", ".VMP", ".THEMIDA")) for s in info["sections"]):
            hints.append("packer section names present")
        if any(s["entropy"] > 7.4 and s["size"] > 4096 for s in info["sections"]):
            hints.append("high-entropy section: possibly packed")
        for sig, nm in ((b"Inno Setup Setup Data (", "inno"), (b"NullsoftInst", "nsis")):
            if sig in d:
                info["installer"] = nm
                hints.append("Inno Setup installer: sections are the setup loader's, not the packaged files; the file list is not decoded by Lite" if nm == "inno" else "NSIS installer: use `unpack`")
                break
        if b"Rich" in d[:0x400]:
            hints.append("Rich header present: built by Microsoft linker (MSVC/VB6 era)")
        dlls = sorted({m.decode().lower() for m in re.findall(rb"[A-Za-z0-9_.-]{3,30}\.[dD][lL][lL]", d[:8 << 20])})
        info["dll_name_hints"] = dlls[:25]
        if len(dlls) > 25:
            lim.append(f"capped: {len(dlls)} DLL-name strings, first 25 listed (use pe_info for the real import table)")
        for k, v in RUNTIME_DLL_HINTS.items():
            if any(k in x for x in dlls):
                hints.append("runtime hint: " + v)
        try:
            ds = dotnet_streams(d)
        except Exception as e:  # noqa
            ds = None
            lim.append(f"CLR header present but metadata unparsable: {e}")
        if ds:
            clr, streams = ds
            info["runtime"] = ".NET"
            info["dotnet"] = {**clr, "streams": sorted(streams), "ilonly": bool(clr["clr_flags"] & 1),
                              "strong_name_signed": bool(clr["clr_flags"] & 8)}
            m = FRAMEWORK_RE.search(d)
            if m:
                info["dotnet"]["target_framework"] = m.group().decode()
            if not clr["clr_flags"] & 1:
                hints.append("mixed-mode assembly (native code inside); ilspycmd covers only the IL part")
            if clr["managed_native_header"]:
                hints.append("ReadyToRun image: IL present but precompiled native code also embedded")
            if "#~" not in streams and "#-" not in streams:
                lim.append("no metadata tables stream")
        from .pe import parse   # imports tables, resources, Authenticode, packer: full detail via the pe_info tool
        pi, _, ph, pl = parse(d=d)
        info.update(subsystem=pi["subsystem"], authenticode_present=pi["authenticode"]["present"], hardening=pi["hardening"], **({"packed": pi["packed"]} if "packed" in pi else {}))
        hints.extend(h for h in ph if h not in hints)
        lim.extend(pl)
        cs = compiler_from_strings(d)
        if cs:
            info["compiler_from_strings"] = cs
            if "mingw" in cs.lower():
                hints[:] = [h for h in hints if not h.startswith("runtime hint: imports msvcrt")] + ["runtime hint: msvcrt.dll import is the MinGW default C runtime, not an MSVC build"]
    except (struct.error, ValueError, IndexError) as e:
        lim.append(f"PE headers truncated or malformed ({e}); partial identification only")
    return info


def _zip(path, hints, lim):
    info = {"format": "ZIP", "runtime": "unknown"}
    try:
        z = open_zip(str(path))
    except zipfile.BadZipFile as e:
        lim.append(f"bad zip: {e}")
        return info
    if getattr(z, "recovered", False):
        lim.append(f"RECOVERED: no usable central directory/EOCD; {len(z.infolist())} entries found by scanning local file headers"
                   + (f" ({len(z.damaged)} truncated)" if z.damaged else ""))
        info["recovered_without_central_directory"] = True
    names = z.namelist()
    infos = z.infolist()
    cls = [n for n in names if n.endswith(".class")]
    total = sum(i.file_size for i in infos)
    info.update(entries=len(names), uncompressed_bytes=total, classes=len(cls),
                nested_archives=[n for n in names if n.lower().endswith((".jar", ".war", ".ear", ".zip"))])
    if len(info["nested_archives"]) > 30:
        lim.append(f"capped: {len(info['nested_archives'])} nested archives, first 30 listed")
        info["nested_archives"] = info["nested_archives"][:30]
    if total > 50 * max(1, Path(path).stat().st_size) and total > (200 << 20):
        hints.append("compression ratio > 50x and > 200 MB expanded: possible zip bomb; extraction is refused")
    kind = "JAR"
    if any(n.startswith("WEB-INF/") for n in names):
        kind = "WAR"
    elif "META-INF/application.xml" in names or (not cls and Path(path).suffix.lower() == ".ear") or \
            (not cls and "AndroidManifest.xml" not in names and any(n.lower().endswith((".war", ".jar", ".rar")) and "/" not in n for n in names)):
        kind = "EAR"
    majors = set()
    if kind in ("EAR", "WAR"):   # nested modules: walk in memory under depth/size/entry limits
        w, mods = Walker(str(path)), {}
        for vp, zf, inf, _ in w.walk():
            if vp.endswith(".class"):
                c = vp.rpartition("!/")[0]
                mods[c] = mods.get(c, 0) + 1
                if len(majors) < 20 or mods[c] == 1:
                    try:
                        with zf.open(inf) as f:
                            majors.add(struct.unpack(">H", f.read(8)[6:8])[0])
                    except Exception:
                        pass
        info.update(nested_classes=sum(mods.values()), modules=[{"archive": c or Path(path).name, "classes": n} for c, n in mods.items()][:40])
        lim += w.notes
        cls = cls or [m for m in mods]
    elif cls:
        for n in cls[:50]:
            try:
                majors.add(struct.unpack(">H", z.open(n).read(8)[6:8])[0])
            except Exception:
                pass
    app_dirs = bool(cls) and kind == "JAR" and "META-INF/MANIFEST.MF" not in names and all("WEB-INF/" in n or "/classes/" in n for n in cls)
    if app_dirs:       # a distribution zip: classes live only inside bundled webapp directories, the archive itself is not a JAR
        info["format"], info["runtime"] = "ZIP", "unknown"
        hints.append(f"{len(cls)} class file(s) only under nested WEB-INF/classes-style directories, no META-INF/MANIFEST.MF: a distribution archive, not a JAR")
    elif cls or kind in ("EAR", "WAR"):
        info["runtime"] = "JVM"
        info["format"] = kind
        if majors:
            info["class_major_versions"] = sorted(majors)
            info["java_release"] = f"Java {max(majors) - 44}"
    elif any(n.endswith(".dex") for n in names):
        info["format"], info["runtime"] = "APK/DEX", "Dalvik"
    elif "AndroidManifest.xml" in names:      # no classes*.dex: an Android library (AAR: classes.jar + resources) or an unusual package, not an APK
        info["format"], info["runtime"] = ("AAR", "JVM (Android library)") if "classes.jar" in names or str(path).lower().endswith(".aar") else ("Android package without dex", "unknown")
    if "META-INF/MANIFEST.MF" in names:
        mf = decode_text(z.read("META-INF/MANIFEST.MF")[:4096], "MANIFEST.MF", truncated=True)[0]
        for k in ("Main-Class", "Implementation-Title", "Implementation-Version", "Created-By", "Class-Path"):
            m = re.search(rf"^{k}: (.*)$", mf, re.M)
            if m:
                info.setdefault("manifest", {})[k] = m.group(1).strip()
    if any(n.startswith("META-INF/versions/") for n in names):
        hints.append("multi-release JAR")
    if any(n.endswith(".kotlin_module") for n in names):
        hints.append("Kotlin classes present (Vineflower output is less readable)")
    if any(n.startswith("scala/") for n in names):
        hints.append("Scala runtime present")
    return info


def identify_file(path) -> tuple[dict, list, list]:
    d = read_file(path)
    hints, lim = [], []
    info = {"format": "unknown", "size": len(d), "magic": d[:8].hex()}
    if len(d) < 16:
        lim.append("file shorter than 16 bytes")
    elif d[:4] == b"\x7fELF":
        info = {**info, **_elf(d, hints, lim)}
    elif d[:2] == b"MZ":
        info = {**info, **_pe(d, hints, lim)}
    elif d[:4] == b"\xca\xfe\xba\xbe":
        major = struct.unpack(">H", d[6:8])[0]
        if major >= 45 and major < 100:
            info.update(format="Java class", runtime="JVM", class_major=major, java_release=f"Java {major - 44}")
        else:
            info.update(format="Mach-O universal", runtime="native")
    elif d[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        info.update(format="Mach-O", runtime="native")
    elif d[:2] == b"PK":
        info = {**info, **_zip(path, hints, lim)}
    for m in OBFUSCATORS + PACKERS:
        if m in d[:32 << 20]:
            hints.append(f"string marker '{m.decode()}' present: obfuscator/packer indicator (not proof)")
    if info["format"] == "unknown":
        lim.append("unrecognised format: no native/managed analysis is possible")
    return info, hints, lim
