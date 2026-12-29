"""elf_info and strings_scan: Ghidra-free, bytes-only readers (never load or execute the target).
elf_info: header, ALL section headers (incl. NOBITS), program headers, dynamic section (NEEDED/SONAME/RPATH/RUNPATH read from DT_* entries, not a string scan),
exported and imported dynamic symbols. strings_scan: ASCII + UTF-16LE strings of any file with offsets, ELF/PE section mapping and cursoring."""
from __future__ import annotations
import bisect, re, struct
from .common import ToolError, make_evidence
from .identify import read_file
from .masking import mask_text

MACH = {3: "x86", 62: "x86-64", 40: "ARM", 183: "AArch64", 8: "MIPS", 21: "PowerPC64", 22: "s390x", 20: "PowerPC", 243: "RISC-V"}
ETYPE = {1: "relocatable", 2: "executable", 3: "shared/PIE", 4: "core"}
SHT = {0: "NULL", 1: "PROGBITS", 2: "SYMTAB", 3: "STRTAB", 4: "RELA", 5: "HASH", 6: "DYNAMIC", 7: "NOTE", 8: "NOBITS", 9: "REL", 11: "DYNSYM", 14: "INIT_ARRAY",
       15: "FINI_ARRAY", 0x6FFFFFF6: "GNU_HASH", 0x6FFFFFFD: "VERDEF", 0x6FFFFFFE: "VERNEED", 0x6FFFFFFF: "VERSYM"}
PT = {0: "NULL", 1: "LOAD", 2: "DYNAMIC", 3: "INTERP", 4: "NOTE", 6: "PHDR", 7: "TLS", 0x6474E550: "GNU_EH_FRAME", 0x6474E551: "GNU_STACK", 0x6474E552: "GNU_RELRO", 0x6474E553: "GNU_PROPERTY"}
STT = {0: "NOTYPE", 1: "OBJECT", 2: "FUNC", 3: "SECTION", 4: "FILE", 5: "COMMON", 6: "TLS", 10: "GNU_IFUNC"}
STB = {0: "LOCAL", 1: "GLOBAL", 2: "WEAK", 10: "GNU_UNIQUE"}


def _flags(f):
    return "".join(c for b, c in ((1, "W"), (2, "A"), (4, "X"), (0x10, "M"), (0x20, "S"), (0x40, "I"), (0x400, "T"), (0x800, "C")) if f & b)


class Elf:
    def __init__(self, d: bytes):
        if d[:4] != b"\x7fELF":
            raise ToolError("not_elf", "no ELF magic")
        self.d, self.b64, self.e, self.issues = d, d[4] == 2, "<" if d[5] == 1 else ">", []
        try:
            h = struct.unpack_from(self.e + ("HHIQQQIHHHHHH" if self.b64 else "HHIIIIIHHHHHH"), d, 16)
        except struct.error:
            raise ToolError("bad_elf", "ELF header truncated")
        self.type, self.machine, _, self.entry, self.phoff, self.shoff, _, _, self.phentsize, self.phnum, self.shentsize, self.shnum, self.shstrndx = h
        self.sections, self.segments = self._shdrs(), self._phdrs()
        self._sanity()

    def _sanity(self):
        """Header counts/offsets must be plausible for this file; a damaged header is reported, never presented as fact. Content cut off at the end of the file is always reported."""
        n, ph, sh = len(self.d), (56, 32)[not self.b64], (64, 40)[not self.b64]
        if self.phnum and not self.phoff:
            self.issues.append(f"elf.header.phnum_without_phoff: e_phnum={self.phnum} but e_phoff=0 (header damaged?)")
        if self.shnum and not self.shoff:
            self.issues.append(f"elf.header.shnum_without_shoff: e_shnum={self.shnum} but e_shoff=0 (header damaged?)")
        if self.phnum and self.phentsize != ph:
            self.issues.append(f"elf.header.phentsize_invalid: e_phentsize={self.phentsize}, expected {ph}")
        if self.shnum and self.shentsize != sh:
            self.issues.append(f"elf.header.shentsize_invalid: e_shentsize={self.shentsize}, expected {sh}")
        for what, off, cnt, es in (("phoff", self.phoff, self.phnum, ph), ("shoff", self.shoff, self.shnum, sh)):
            if off and (off >= n or cnt * es > n):
                self.issues.append(f"elf.header.{what}_beyond_file: offset {off}, {cnt} entries need {cnt * es} bytes, file has {n}")
        if self.shnum and self.shoff and self.shstrndx >= self.shnum:
            self.issues.append(f"elf.header.shstrndx_invalid: e_shstrndx={self.shstrndx} >= e_shnum={self.shnum}")
        if self.type == 1 and self.phnum:
            self.issues.append(f"elf.header.relocatable_with_segments: ET_REL file declares {self.phnum} program headers")
        cut = [s["name"] or str(s["index"]) for s in self.sections if s["type"] != "NOBITS" and s["offset"] + s["size"] > n]
        cut += [f"segment:{s['type']}" for s in self.segments if s["offset"] + s["filesz"] > n]
        if cut:
            self.issues.append(f"elf.content.truncated: {len(cut)} section(s)/segment(s) extend past the end of the file (first: {cut[0]}); file is cut off or damaged")

    def _table(self, off, n, size, fmt, what):
        out, bad = [], 0
        for i in range(n):
            o = off + i * size
            if size < struct.calcsize(self.e + fmt) or o + size > len(self.d):
                bad = n - i
                break
            out.append(struct.unpack_from(self.e + fmt, self.d, o))
        if bad:
            self.issues.append(f"elf.{what}.truncated: declared {n}, readable {n - bad}")
        return out

    def _shdrs(self):
        raw = self._table(self.shoff, self.shnum, self.shentsize, "IIQQQQIIQQ" if self.b64 else "IIIIIIIIII", "sections") if self.shoff else []
        names = b""
        if self.shstrndx < len(raw):
            so, ss = raw[self.shstrndx][4], raw[self.shstrndx][5]
            names = self.d[so:so + ss]
            if so + ss > len(self.d):
                self.issues.append("elf.shstrtab.truncated: section names partly unreadable")
        return [{"index": i, "name": names[r[0]:names.find(b"\0", r[0]) if names.find(b"\0", r[0]) >= 0 else len(names)].decode("latin1") if r[0] < len(names) else "?",
                 "type": SHT.get(r[1], hex(r[1])), "flags": _flags(r[2]), "addr": hex(r[3]), "offset": r[4], "size": r[5], "link": r[6], "entsize": r[9]} for i, r in enumerate(raw)]

    def _phdrs(self):
        raw = self._table(self.phoff, self.phnum, self.phentsize, "IIQQQQQQ" if self.b64 else "IIIIIIII", "program_headers") if self.phoff else []
        out = []
        for r in raw:
            t, fl, off, va, fsz, msz = (r[0], r[1], r[2], r[3], r[5], r[6]) if self.b64 else (r[0], r[6], r[1], r[2], r[4], r[5])
            out.append({"type": PT.get(t, hex(t)), "flags": ("R" if fl & 4 else "-") + ("W" if fl & 2 else "-") + ("X" if fl & 1 else "-"), "offset": off, "vaddr": hex(va), "filesz": fsz, "memsz": msz})
        return out

    def va2off(self, va):
        for s in self.segments:
            if s["type"] == "LOAD" and int(s["vaddr"], 16) <= va < int(s["vaddr"], 16) + s["filesz"]:
                return va - int(s["vaddr"], 16) + s["offset"]
        return None

    def cstr(self, o):
        e = self.d.find(b"\0", o)
        return self.d[o:e if e >= 0 else len(self.d)].decode("latin1") if 0 <= o < len(self.d) else "?"

    def dynamic(self):
        """-> ({DT tag: [values]}, dynsym rows). Located by PT_DYNAMIC (works without section headers) else the .dynamic section."""
        loc = next(((s["offset"], s["filesz"]) for s in self.segments if s["type"] == "DYNAMIC"), None) or next(((s["offset"], s["size"]) for s in self.sections if s["name"] == ".dynamic"), None)
        tags: dict = {}
        if loc:
            fmt, sz = (self.e + "qQ", 16) if self.b64 else (self.e + "iI", 8)
            for o in range(loc[0], min(loc[0] + loc[1], len(self.d) - sz + 1), sz):
                t, v = struct.unpack_from(fmt, self.d, o)
                if t == 0:
                    break
                tags.setdefault(t, []).append(v)
            else:
                self.issues.append("elf.dynamic.truncated: DT_NULL terminator not reached")
        stro = self.va2off(tags[5][0]) if 5 in tags else None
        syms, ds = [], next((s for s in self.sections if s["type"] == "DYNSYM"), None)
        if stro is not None and (ds or 6 in tags):
            so = ds["offset"] if ds else self.va2off(tags[6][0])
            ent = 24 if self.b64 else 16
            n = ds["size"] // ent if ds else (stro - so) // ent if so is not None and stro > so else 0
            if so is None or not n:
                self.issues.append("elf.dynsym.unreadable: symbol table location/size not determinable")
            for i in range(n):
                o = so + i * ent
                if o + ent > len(self.d):
                    self.issues.append(f"elf.dynsym.truncated: declared {n}, readable {i}")
                    break
                nm, info, oth, shn, val, sz = (struct.unpack_from(self.e + "IBBHQQ", self.d, o) if self.b64 else
                                               (lambda r: (r[0], r[3], r[4], r[5], r[1], r[2]))(struct.unpack_from(self.e + "IIIBBH", self.d, o)))
                syms.append({"name": self.cstr(stro + nm), "type": STT.get(info & 15, str(info & 15)), "bind": STB.get(info >> 4, str(info >> 4)), "shndx": shn, "value": hex(val), "size": sz, "visibility": oth & 3})
        elif tags and 5 not in tags:
            self.issues.append("elf.dynamic.unreadable: DT_STRTAB missing or unmapped; names unavailable")
        return tags, syms, stro


def elf_info(path, section="all"):
    """ELF structure from bytes, no Ghidra: header, ALL sections (incl. NOBITS .bss) with type/flags/addr/offset/size, program headers, dynamic NEEDED/SONAME/RPATH/RUNPATH
    read from the dynamic section (a static binary has none), exported dynamic symbols (defined) and imports (undefined) with bind/type, hardening. Items are paged:
    section=all|sections|segments|needed|exports|imports. Damaged or truncated tables set partial=true with partial_reasons (declared vs readable counts)."""
    d = read_file(path)
    el = Elf(d)
    tags, syms, stro = el.dynamic()
    strs = lambda k: [el.cstr(stro + v) for v in tags.get(k, [])] if stro is not None else []
    needed, soname, rpath, runpath = strs(1), strs(14), strs(15), strs(29)
    exports = [s for s in syms if s["shndx"] != 0 and s["name"] and s["bind"] != "LOCAL"]
    imports = [s for s in syms if s["shndx"] == 0 and s["name"]]
    interp = next((el.d[s["offset"]:s["offset"] + s["size"]].rstrip(b"\0").decode("latin1") for s in el.sections if s["name"] == ".interp"), None)
    hdr = {"bits": 64 if el.b64 else 32, "endian": "little" if el.e == "<" else "big", "machine": MACH.get(el.machine, str(el.machine)), "type": ETYPE.get(el.type, str(el.type)),
           "entry": hex(el.entry), "interpreter": interp, "soname": soname[0] if soname else None, "needed": needed, "rpath": rpath, "runpath": runpath,
           "dynamic_present": bool(tags), "stripped": not any(s["type"] == "SYMTAB" for s in el.sections) if el.sections else None,
           "counts": {"sections": len(el.sections), "declared_sections": el.shnum, "segments": len(el.segments), "declared_segments": el.phnum, "header_plausible": not any(x.startswith("elf.header.") for x in el.issues), "dynamic_symbols": len(syms),
                      "exports": len(exports), "imports": len(imports), "needed": len(needed)}}
    if el.b64 and el.e == "<":
        from .identify import _elf_hardening
        try:
            hdr["hardening"] = _elf_hardening(d, {"type": hdr["type"]})
        except (struct.error, IndexError):
            el.issues.append("elf.program_headers.truncated: hardening flags unavailable")
    kinds = {"sections": [{"kind": "section", **s} for s in el.sections], "segments": [{"kind": "segment", **s} for s in el.segments],
             "needed": [{"kind": "needed", "name": n} for n in needed], "exports": [{"kind": "export", **s} for s in exports], "imports": [{"kind": "import", **s} for s in imports]}
    if section != "all" and section not in kinds:
        raise ToolError("bad_param", f"section must be all or one of {', '.join(kinds)}")
    items = [i for k, v in kinds.items() if section in ("all", k) for i in v]
    return make_evidence("elf_info", engine={"name": "lite-elf-reader", "version": "1"}, input_path=path, command=["parse ELF headers/dynamic section"], params={"section": section},
                         summary=f"ELF {hdr['bits']}-bit {hdr['machine']} {hdr['type']}; {len(el.sections)} sections, {len(el.segments)} segments, {len(needed)} NEEDED, {len(exports)} exports, {len(imports)} imports"
                                 + ("; static (no dynamic section)" if not tags else ""), data=hdr, items=items, partial_reasons=el.issues,
                         limitations=["hardening stack_canary/fortify are symbol-name heuristics", "imports/exports are DYNAMIC symbols only (.symtab of unstripped files is not listed)"] + el.issues)


# ---------------------------------------------------------------- strings
def _section_map(d: bytes):
    """[(start, end, name)] sorted by file offset for ELF (non-NOBITS sections) and PE (raw sections); [] for other formats."""
    spans = []
    try:
        if d[:4] == b"\x7fELF":
            spans = [(s["offset"], s["offset"] + s["size"], s["name"]) for s in Elf(d).sections if s["type"] != "NOBITS" and s["size"] and s["name"]]
        elif d[:2] == b"MZ":
            from .pe import PE
            spans = [(s["raw"], s["raw"] + s["rsize"], s["name"]) for s in PE(d).secs if s["rsize"]]
    except (ToolError, struct.error, IndexError):
        return []
    return sorted(spans)


def _document_secrets(d: bytes):
    """Document pass over the whole file (text decoded as UTF-8, else Latin-1 / UTF-16 by BOM): collects secrets spanning lines or split by non-ASCII bytes, plus the ASCII fragments
    of those that contain non-ASCII characters (the ASCII-run extraction cuts a value at such a byte). Returns f(text) that removes all of them from a string."""
    from . import masking
    body = d[:masking.PRIME_MAX]
    try:
        text = body.decode("utf-16") if body[:2] in (b"\xff\xfe", b"\xfe\xff") else body.decode("utf-8")
    except UnicodeDecodeError:
        text = body.decode("latin1")
        if body[:2] != b"MZ" and body[:4] != b"\x7fELF":
            masking.prime(body.decode("utf-8", "replace"))      # containers (zip/jar) with UTF-8 member text: keep multi-byte key names intact
    exe = body[:2] == b"MZ" or body[:4] in (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
    if exe:
        # executables: machine code is not text; the document pass sees only the printable runs, one per line (code bytes joined into pseudo-lines produced bogus matches that were then scrubbed everywhere)
        text = "\n".join(r.decode("ascii") for r in re.findall(rb"[\x20-\x7e\t]{6,}", body))
    masking.prime(text)
    for v in list(masking._SECRETS):
        if not v.isascii():
            for frag in re.findall(r"[\x20-\x7e]{3,}", v):
                masking.note_secret(frag)
    return masking.secret_scrubber()


def strings_scan(path, min_len=4, encoding="both", pattern="", start=0, end=0, max_items=200000, reveal=False, reveal_keys=None):
    """Printable strings of ANY file without Ghidra: ASCII and/or UTF-16LE (encoding=ascii|utf16|both), min_len characters, optional regex `pattern`, byte range start..end
    (0 = to the end). Each item has file offset, encoding and, for ELF/PE, the containing section. Items are paged with next_cursor. At most max_items are stored: a larger
    result is partial=true with partial_reasons giving found vs stored (narrow with pattern/start/end)."""
    from .masking import set_reveal_keys, strict_extra, with_masked
    set_reveal_keys(reveal_keys)
    if encoding not in ("ascii", "utf16", "both"):
        raise ToolError("bad_param", "encoding must be ascii, utf16 or both")
    d = read_file(path)
    min_len, end = max(1, int(min_len)), int(end) or len(d)
    rx = re.compile(pattern, re.I) if pattern else None
    scrub = _document_secrets(d) if not reveal else (lambda t: t)
    spans = _section_map(d)
    starts, pmax = [s[0] for s in spans], []
    for sp in spans:
        pmax.append(max(sp[1], pmax[-1] if pmax else 0))
    rxs = []
    if encoding in ("ascii", "both"):
        rxs.append(("ascii", re.compile(rb"[\x20-\x7e\t]{%d,}" % min_len), 1))
    if encoding in ("utf16", "both"):
        rxs.append(("utf16", re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len), 2))
    items, total = [], 0
    for enc, r, step in rxs:
        for m in r.finditer(d, int(start), end):
            txt = m.group().decode("latin1" if step == 1 else "utf-16-le")
            shown = scrub(strict_extra(mask_text(txt[:20000], reveal), reveal))      # masked FIRST: the pattern filter and the counts only ever see masked text (no prefix oracle on a hidden value)
            if rx and not rx.search(shown):
                continue
            total += 1
            if len(items) < max_items:
                i = bisect.bisect_right(starts, m.start()) - 1
                sec = spans[i][2] if i >= 0 and m.start() < pmax[i] else None
                items.append({"offset": m.start(), "encoding": enc, "text": shown[:2000], **({"section": sec} if sec else {})})
    items.sort(key=lambda i: i["offset"])
    npd = None
    seg = d[int(start):end]
    if seg and not spans and sum(32 <= b < 127 or b in (9, 10, 13) for b in seg[:1 << 20]) >= 0.5 * len(seg[:1 << 20]):      # a mostly-text file: stretches of junk bytes are reported, not silently skipped
        from .textdecode import non_printable_runs, np_summary
        npd, npr = np_summary(non_printable_runs(seg, 8, int(start)))
    reasons = [npr] if npd else []
    reasons += [f"strings.capped: {total} strings found, {len(items)} stored (max_items={max_items}); narrow with pattern/start/end"] if total > len(items) else []
    return make_evidence("strings_scan", engine={"name": "lite-strings", "version": "1"}, input_path=path, command=["regex scan"],
                         params={"min_len": min_len, "encoding": encoding, "pattern": pattern, "start": start, "end": end, "max_items": max_items},
                         summary=f"{total} strings ({encoding}, min {min_len}); {len(items)} stored" + ("; sections mapped" if spans else ""), items=items, partial_reasons=reasons, data=with_masked({"non_printable_ranges": npd} if npd else None),
                         limitations=["printable ASCII (0x20-0x7e, tab) and UTF-16LE only; other encodings (UTF-8 multibyte, UTF-16BE, code pages) are not extracted", "section is the file-offset container, not the loaded address",
                                                   "secret-shaped text (password=..., URL credentials, Bearer/JWT/cloud-key shapes, PEM keys) is masked in the listing (reveal=true shows it); the regex pattern filter and the match counts use the masked text, so a hidden value cannot be probed with a pattern; every value found secret anywhere in the file (also across lines or around non-ASCII bytes) is removed from all strings"])
