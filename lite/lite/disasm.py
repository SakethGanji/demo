"""native_disasm: static, Ghidra-free disassembly of an address range or named function using binutils objdump (never executes the target); without objdump a hex-dump fallback
(clearly marked, no instructions). Names resolve via ELF .symtab or, for stripped Go binaries, gopclntab."""
from __future__ import annotations
import re, shutil, struct, subprocess
from .common import ToolError, make_evidence
from .identify import read_file
from .binstr import Image

MAX_RANGE = 0x10000
MAX_INSNS = 5000


def _elf_syms(d):
    from .elfinfo import Elf
    try:
        el = Elf(d)
    except ToolError:
        return {}
    out = {}
    for s in el.sections:
        if s["type"] == "SYMTAB" and s["link"] < len(el.sections):
            st = el.sections[s["link"]]
            ent = 24 if el.b64 else 16
            for o in range(s["offset"], s["offset"] + s["size"] - ent + 1, ent):
                if el.b64:
                    nm, info, _, shn, val, sz = struct.unpack_from(el.e + "IBBHQQ", d, o)
                else:
                    nm, val, sz, info, _, shn = struct.unpack_from(el.e + "IIIBBH", d, o)
                if info & 15 in (1, 2) and shn:
                    name = el.cstr(st["offset"] + nm)
                    if name:
                        out.setdefault(name, (val, sz))
    return out


def _resolve(d, target, reasons):
    """-> (start, size or None, label)"""
    t = str(target).strip()
    if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", t):
        return int(t, 0), None, t
    syms = _elf_syms(d)
    if t in syms:
        return syms[t][0], syms[t][1] or None, t
    try:
        from .gopack import PCL_FIND
        for f in PCL_FIND(d):
            if f["name"] == t:
                return f["entry"], None, t
    except Exception:  # noqa
        pass
    raise ToolError("symbol_not_found", f"no symbol named {t!r} (.symtab or gopclntab)", "pass 0xADDRESS (see go_pack functions / elf_info / pe_info) or a name from the symbol table")


def native_disasm(path, target, end="", length=256, syntax="intel", max_instructions=2000):
    """Static disassembly of target = 0xADDRESS | function name (ELF .symtab, or Go gopclntab names) over end=0xADDR or length bytes (default 256; a named ELF function with a
    symbol size uses that size). Uses binutils objdump (no execution); reports partial when the range is cut by the instruction cap, by the max range (65536 bytes) or when no
    objdump is installed (hex fallback, no instructions). Items are paged instructions {address, text}. syntax=intel|att."""
    if syntax not in ("intel", "att"):
        raise ToolError("bad_param", "syntax must be intel or att")
    d = read_file(path)
    img = Image(d)
    reasons: list = []
    start, size, label = _resolve(d, target, reasons)
    if end:
        stop = int(str(end), 0)
        if stop <= start:
            raise ToolError("bad_param", "end must be greater than the start address")
        n = stop - start
    else:
        n = int(length) if not size else min(size, MAX_RANGE)
        if size and size > MAX_RANGE:
            reasons.append(f"disasm.range_capped: function size {size} exceeds {MAX_RANGE}; first {MAX_RANGE} bytes")
    if n <= 0 or n > MAX_RANGE:
        raise ToolError("range_too_large", f"range of {n} bytes outside 1..{MAX_RANGE}", "narrow with end= or length=; disassemble large functions in chunks")
    if img.va2off(start)[0] is None:
        raise ToolError("not_mapped", f"address {hex(start)} is not inside any file-backed section", "use elf_info/pe_info for the section map")
    if not img.va2off(start)[1]["x"]:
        reasons.append(f"disasm.non_executable: {hex(start)} is in {img.va2off(start)[1]['name']} (data); output is a best-effort decode of data bytes")
    if not end and not size and not re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", str(target).strip()):
        reasons.append(f"disasm.size_unknown: symbol has no recorded size; first {n} bytes shown, the function may continue (use end= or a larger length)")
    items, engine = [], {"name": "objdump", "version": "binutils"}
    exe = shutil.which("objdump")
    if exe:
        r = subprocess.run([exe, "-d", "--no-show-raw-insn", "-w", "-M", syntax, f"--start-address={hex(start)}", f"--stop-address={hex(start + n)}", str(path)], capture_output=True, text=True, timeout=60, errors="replace")
        if r.returncode:
            raise ToolError("objdump_failed", r.stderr.strip()[:300] or "objdump failed", "the file format/architecture may not be supported by this binutils build")
        for ln in r.stdout.splitlines():
            m = re.match(r"\s*([0-9a-f]+):\t(.*)$", ln)
            if m:
                items.append({"address": "0x" + m.group(1), "text": m.group(2).strip()})
        if len(items) > int(max_instructions):
            reasons.append(f"disasm.capped: {len(items)} instructions in range, first {int(max_instructions)} kept (narrow with end=)")
            items = items[:int(max_instructions)]
        if not items:
            reasons.append("disasm.empty: objdump produced no instructions (not code, or unsupported architecture)")
    else:
        engine = {"name": "lite-hexdump-fallback", "version": "1"}
        raw = img.read(start, n)
        items = [{"address": hex(start + o), "text": "(bytes) " + raw[o:o + 16].hex(" ")} for o in range(0, len(raw), 16)]
        reasons.append("disasm.no_objdump: binutils objdump not installed; hex bytes only, no instructions decoded")
    return make_evidence("native_disasm", engine=engine, input_path=path, command=["objdump", "-d", hex(start), hex(start + n)], params={"target": str(target), "end": str(end), "length": length, "syntax": syntax},
                         summary=f"{label}: {len(items)} lines from {hex(start)} to {hex(start + n)} ({img.arch})", data={"start": hex(start), "stop": hex(start + n), "arch": img.arch, "label": label}, items=items,
                         partial_reasons=reasons, limitations=["static linear-sweep disassembly (objdump): data in code, overlapping instructions and indirect-jump targets are not resolved; no symbolisation of calls in stripped binaries", *reasons])
