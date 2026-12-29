"""Shared, Ghidra-free helpers for go_pack / rust_pack / native_disasm: virtual-address image map of an ELF or PE (static, bytes only, never executes the target),
(pointer,length) string-slice recovery from data tables and from x86-64 code (lea rip-relative + mov length immediate), and residual-run listing."""
from __future__ import annotations
import re, struct
from .common import ToolError
from .elfinfo import Elf

_OK = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class Image:
    """sections: [{name, va, off, size, x(bool exec), w(bool write)}] with file backing (NOBITS excluded)."""
    def __init__(self, d: bytes):
        self.d, self.fmt, self.reloc, self.notes, self.secs = d, None, {}, [], []
        self.ptr, self.arch = 8, "unknown"
        if d[:4] == b"\x7fELF":
            el = Elf(d)
            self.fmt, self.ptr = "ELF", 8 if el.b64 else 4
            self.arch = {62: "amd64", 3: "386", 183: "arm64", 40: "arm"}.get(el.machine, str(el.machine))
            self.base = 0
            self.secs = [{"name": s["name"], "va": int(s["addr"], 16), "off": s["offset"], "size": s["size"], "x": "X" in s["flags"], "w": "W" in s["flags"]}
                         for s in el.sections if s["type"] not in ("NOBITS", "NULL") and "A" in s["flags"] and s["size"]]
            self.segs = [(int(s["vaddr"], 16), s["offset"], s["filesz"]) for s in el.segments if s["type"] == "LOAD"]
            if not self.secs and self.segs:      # section headers stripped: fall back to program headers
                self.secs = [{"name": f"LOAD{i}", "va": v, "off": o, "size": n, "x": "X" in s["flags"], "w": "W" in s["flags"]} for i, ((v, o, n), s) in enumerate(zip(self.segs, [x for x in el.segments if x["type"] == "LOAD"]))]
                self.notes.append("image.no_section_headers: sections synthesised from program headers")
            for s in el.sections:                   # R_X86_64_RELATIVE / R_AARCH64_RELATIVE: slot may hold 0 with the pointer only in the addend
                if s["type"] == "RELA" and self.ptr == 8 and s["size"] < 64 << 20:
                    for o in range(s["offset"], s["offset"] + s["size"] - 23, 24):
                        off, info, add = struct.unpack_from("<QQq", d, o)
                        if info & 0xFFFFFFFF in (8, 1027):
                            self.reloc[off] = add
        elif d[:2] == b"MZ":
            from .pe import PE
            p = PE(d)
            self.fmt, self.ptr, self.arch = "PE", 8 if p.plus else 4, {0x8664: "amd64", 0x14c: "386", 0xaa64: "arm64"}.get(p.machine, hex(p.machine))
            self.base = p.image_base
            self.secs = [{"name": s["name"], "va": p.image_base + s["va"], "off": s["raw"], "size": min(s["rsize"], max(s["vsize"], 1)), "x": bool(s["ch"] & 0x20000000), "w": bool(s["ch"] & 0x80000000)}
                         for s in p.secs if s["rsize"]]
            self.segs = [(s["va"], s["off"], s["size"]) for s in self.secs]
        elif d[:4] in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf"):
            self.fmt = "Mach-O"
            self.notes.append("image.macho: Mach-O address mapping not implemented; table/code string recovery skipped")
            self.segs = []
        else:
            raise ToolError("unsupported_format", "expected an ELF, PE or Mach-O executable", "other formats: use strings_scan")
        self.secs.sort(key=lambda s: s["va"])

    def sec(self, name):
        return next((s for s in self.secs if s["name"] == name), None)

    def va2off(self, va):
        for s in self.secs:
            if s["va"] <= va < s["va"] + s["size"]:
                return va - s["va"] + s["off"], s
        return None, None

    def off2va(self, off):
        for s in self.secs:
            if s["off"] <= off < s["off"] + s["size"]:
                return off - s["off"] + s["va"]
        return None

    def read(self, va, n):
        o, s = self.va2off(va)
        return self.d[o:o + min(n, s["va"] + s["size"] - va)] if o is not None else b""

    def rodata(self):
        """read-only, non-executable file-backed sections (strings live here)"""
        return [s for s in self.secs if not s["x"] and not s["w"] and not s["name"].startswith((".eh_frame", ".gcc_except", ".note", ".interp", ".dyn", ".rela", ".gnu", ".rel"))]


def text_ok(b: bytes, minlen=2):
    if len(b) < minlen or len(b) > 8192:
        return None
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return None if _OK.search(t) else t


def data_pairs(img: Image, minlen=2):
    """(ptr,len) slices stored in data sections (static composite literals, fmt piece tables, panic locations): -> {(va,len): [slot va, ...]}"""
    out: dict = {}
    if img.ptr != 8 or not img.fmt or img.fmt == "Mach-O":
        return out
    ro = [(s["va"], s["va"] + s["size"]) for s in img.secs if not s["x"]]
    lo, hi = min((a for a, _ in ro), default=0), max((b for _, b in ro), default=0)
    for s in img.secs:
        if s["x"] or s["name"].startswith((".eh_frame", ".rela", ".dyn", ".gnu", ".symtab", ".strtab")) or s["size"] < 16:
            continue
        d, base_off, base_va = img.d, s["off"], s["va"]
        for o in range(0, s["size"] - 15, 8):
            p, n = struct.unpack_from("<QQ", d, base_off + o)
            if p == 0 and (base_va + o) in img.reloc:
                p = img.reloc[base_va + o]
            if minlen <= n <= 4096 and lo <= p < hi:
                t = text_ok(img.read(p, n), minlen)
                if t is not None and len(t.encode()) == n:
                    out.setdefault((p, n), []).append(base_va + o)
    return out


_LEA = re.compile(rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d](....)", re.S)
_LEN = re.compile(rb"(?:\x41[\xb8-\xbf]|[\xb8-\xbf]|\x48\xc7[\xc0-\xc7]|\x48\xc7\x44\x24.|\xc7\x44\x24.)(....)", re.S)


def code_refs(img: Image, minlen=3):
    """x86-64 only: `lea reg,[rip+rel]` followed within 24 bytes by `mov reg,imm32`: when the target holds exactly imm32 printable UTF-8 bytes, a string literal slice. -> {(va,len): [code va, ...]}"""
    out: dict = {}
    if img.arch != "amd64" or img.fmt not in ("ELF", "PE"):
        return out
    d = img.d
    for s in img.secs:
        if not s["x"]:
            continue
        code, va0 = d[s["off"]:s["off"] + s["size"]], s["va"]
        for m in _LEA.finditer(code):
            tgt = va0 + m.end() + struct.unpack("<i", m.group(1))[0]
            if tgt == va0 + m.start():
                continue
            o, ts = img.va2off(tgt)
            if o is None or ts["x"]:
                continue
            window = code[m.end():m.end() + 24]
            for lm in _LEN.finditer(window):
                n = struct.unpack("<I", lm.group(1))[0]
                if minlen <= n <= 4096:
                    t = text_ok(img.read(tgt, n), minlen)
                    if t is not None and len(t.encode()) == n:
                        out.setdefault((tgt, n), []).append(va0 + m.start())
                        break
    return out


def residual_runs(img: Image, covered, minlen=8, cap=400):
    """printable runs in read-only data NOT covered by any recovered slice, as unsplit text (concatenated literals stay joined)"""
    cov = sorted((img.va2off(p)[0], img.va2off(p)[0] + n) for p, n in covered if img.va2off(p)[0] is not None)
    out, ci = [], 0
    for s in img.rodata():
        for m in re.finditer(rb"[\x20-\x7e\t\n]{%d,}" % minlen, img.d[s["off"]:s["off"] + s["size"]]):
            a, b = s["off"] + m.start(), s["off"] + m.end()
            pos = a
            for (x, y) in cov:
                if y <= pos:
                    continue
                if x >= b:
                    break
                if x - pos >= minlen:
                    out.append((pos, img.d[pos:x]))
                pos = max(pos, y)
            if b - pos >= minlen:
                out.append((pos, img.d[pos:b]))
            if len(out) > cap * 4:
                return out
    return out
