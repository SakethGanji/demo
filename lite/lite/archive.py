"""Safe nested-archive walker (EAR > WAR/EJB jar > WEB-INF/lib jar). Nothing is ever extracted to disk or executed;
members are read into memory under hard limits, and every limit that fires is recorded so callers can say so."""
from __future__ import annotations
import io, struct, zipfile, zlib

NESTED = (".jar", ".war", ".ear", ".rar", ".sar", ".zip", ".par", ".esb")
LIMITS = {"depth": 4, "entries": 100000, "member": 128 << 20, "total": 768 << 20, "ratio": 500}


class RecoveredZip:
    """ZIP without a usable central directory / end-of-central-directory record (truncated download, damaged tail): entries are found by scanning
    for local file headers. Same read interface as zipfile.ZipFile (infolist/namelist/open/read). Entries whose data is cut off are flagged in `damaged`."""
    recovered = True

    def __init__(self, data: bytes, cap=128 << 20, max_entries=100000):
        self.data, self.cap, self._at, self.damaged, self._infos = data, cap, {}, [], []
        pos = 0
        while len(self._infos) < max_entries:
            pos = data.find(b"PK\x03\x04", pos)
            if pos < 0 or pos + 30 > len(data):
                break
            _, flags, method, _, _, crc, csz, usz, nl, el = struct.unpack_from("<HHHHHIIIHH", data, pos + 4)
            name = data[pos + 30:pos + 30 + nl].decode("cp437" if not flags & 0x800 else "utf-8", "replace")
            start = pos + 30 + nl + el
            end, size = None, usz
            if method == 8 and (flags & 8 or csz == 0):      # sizes in a data descriptor: inflate to find where the stream ends
                d = zlib.decompressobj(-15)
                try:
                    out = d.decompress(data[start:], cap + 1)
                    end, size = (len(data) - len(d.unused_data) if d.eof else None), len(out)
                except zlib.error:
                    pass
            elif method == 0 and flags & 8 and csz == 0:
                nxt = data.find(b"PK", start)
                while nxt >= 0 and data[nxt:nxt + 4] not in (b"PK\x07\x08", b"PK\x03\x04", b"PK\x01\x02"):
                    nxt = data.find(b"PK", nxt + 2)
                end = nxt if nxt >= 0 else None
                csz = size = (end - start) if end else 0
            else:
                end = start + csz if start + csz <= len(data) else None
            if end is None:
                self.damaged.append(name)
                end = len(data)
            zi = zipfile.ZipInfo(name)
            zi.compress_type, zi.header_offset, zi.flag_bits = method, pos, flags
            zi.compress_size, zi.file_size, zi.CRC = max(end - start, 0), size if size or method == 0 else usz, crc
            self._infos.append(zi)
            self._at[name] = start
            pos = max(end, pos + 4)
        if not self._infos:
            raise zipfile.BadZipFile("no local file headers found")

    def infolist(self):
        return list(self._infos)

    def namelist(self):
        return [i.filename for i in self._infos]

    def open(self, info):
        info = info if isinstance(info, zipfile.ZipInfo) else next(i for i in self._infos if i.filename == info)
        raw = self.data[self._at[info.filename]:self._at[info.filename] + info.compress_size]
        if info.compress_type == 0:
            return io.BytesIO(raw[:info.file_size or len(raw)])
        if info.compress_type != 8:
            raise NotImplementedError(f"compression method {info.compress_type}")
        return io.BytesIO(zlib.decompressobj(-15).decompress(raw, self.cap + 1))

    def read(self, name):
        return self.open(name).read()


def open_zip(src):
    """zipfile.ZipFile when the central directory is intact, else a RecoveredZip scan of local headers (attribute `recovered` tells which)."""
    try:
        return zipfile.ZipFile(io.BytesIO(src) if isinstance(src, bytes) else src)
    except (zipfile.BadZipFile, OSError):
        data = src if isinstance(src, bytes) else open(src, "rb").read()
        if data[:4] != b"PK\x03\x04":
            raise zipfile.BadZipFile("not a zip (no local file header at offset 0)")
        return RecoveredZip(data)


class Walker:
    def __init__(self, path_or_bytes, **limits):
        self.lim = {**LIMITS, **limits}
        self.src, self.notes, self.entries, self.read_bytes, self.opened = path_or_bytes, [], 0, 0, set()

    def note(self, msg):
        if msg not in self.notes and len(self.notes) < 20:
            self.notes.append(msg)

    def read(self, zf, info, cap=None):
        """Bytes of one member, or None when over a limit. Declared sizes are not trusted: reads are capped."""
        cap = min(cap or self.lim["member"], self.lim["member"])
        if info.file_size > cap:
            self.note(f"member {info.filename} ({info.file_size >> 20} MB declared) over the {cap >> 20} MB member limit: not read")
            return None
        if self.read_bytes + info.file_size > self.lim["total"]:
            self.note(f"total read budget of {self.lim['total'] >> 20} MB reached: remaining members not read")
            return None
        if info.file_size > (1 << 20) and info.compress_size and info.file_size / info.compress_size > self.lim["ratio"]:
            self.note(f"member {info.filename} compresses > {self.lim['ratio']}x: treated as a zip bomb, not read")
            return None
        try:
            with zf.open(info) as f:
                data = f.read(cap + 1)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, OSError, ValueError, zlib.error) as e:
            self.note(f"member {info.filename} unreadable ({type(e).__name__}: {e})")
            return None
        if len(data) > cap:
            self.note(f"member {info.filename} larger than declared: not read")
            return None
        self.read_bytes += len(data)
        return data

    def walk(self):
        """Yield (vpath, zipfile, ZipInfo, depth) for every file member, descending into nested archives.
        vpath looks like 'app.ear!/web.war!/WEB-INF/web.xml'."""
        try:
            zf = open_zip(self.src)
        except (zipfile.BadZipFile, OSError) as e:
            self.note(f"not a readable zip: {e}")
            return
        self._note_recovered(zf, "input")
        yield from self._walk(zf, "", 1)

    def _note_recovered(self, zf, label):
        if getattr(zf, "recovered", False):
            self.note(f"{label}: central directory / end-of-central-directory record missing or damaged: {len(zf.infolist())} entries RECOVERED by scanning local file headers"
                      + (f"; {len(zf.damaged)} entr{'y' if len(zf.damaged) == 1 else 'ies'} truncated (e.g. {zf.damaged[0]})" if zf.damaged else "")
                      + "; entry order/metadata may differ from the original archive")

    def _walk(self, zf, prefix, depth):
        for info in zf.infolist():
            if info.is_dir():
                continue
            self.entries += 1
            if self.entries > self.lim["entries"]:
                self.note(f"entry limit {self.lim['entries']} reached: archive listing is incomplete")
                return
            name = info.filename
            if name.startswith("/") or ".." in name.split("/") or "\\" in name:
                self.note(f"unsafe member name {name!r} skipped (path traversal; nothing is extracted anyway)")
                continue
            yield prefix + name, zf, info, depth
            if name.lower().endswith(self.lim.get("ext") or NESTED):
                if depth >= self.lim["depth"]:
                    self.note(f"nesting depth limit {self.lim['depth']}: {prefix + name} not opened")
                    continue
                data = self.read(zf, info)
                if data and data[:2] == b"PK":
                    try:
                        sub = open_zip(data)
                    except zipfile.BadZipFile:
                        self.note(f"nested archive {prefix + name} is corrupt")
                        continue
                    self.opened.add(prefix + name)
                    self._note_recovered(sub, prefix + name)
                    yield from self._walk(sub, prefix + name + "!/", depth + 1)


# ----------------------------------------------------------------------------- archive_list tool
LIST_EXT = NESTED + (".aar", ".apk", ".nupkg", ".whl", ".vsix", ".egg", ".xpi", ".kar", ".hpi", ".jpi", ".jmod", ".sublime-package")
OTHER_ARCH = (".tar", ".tgz", ".tar.gz", ".tar.bz2", ".tar.xz", ".7z", ".cab", ".gz", ".msi", ".rpm", ".deb")


def archive_list(path, depth=3, max_entries=100000, max_total_mb=4096, filter=""):
    """List EVERY member of a zip-family archive (zip/jar/war/ear/aar/apk/nupkg/whl...) and, recursively, of archives inside it, in memory (nothing extracted, nothing executed).
    Paths read outer.ear!/inner.war!/WEB-INF/lib/x.jar!/pkg/A.class. depth = how many levels of nested archives to open (0 = top level only, max 8). Guards: max_entries listed,
    max_total_mb declared uncompressed bytes, per-member 128 MB, 500x ratio (zip bomb), 768 MB read budget for opening nested archives; any guard or depth limit that cuts the
    listing sets partial=true with partial_reasons and per-archive `opened=false`. Corrupt central directories are recovered by scanning local headers (flagged). Non-zip nested
    archives (tar/7z/cab...) are listed with nested_archive=true, opened=false. filter= substring restricts the listed items (counts are of the whole archive). Paged with next_cursor."""
    from pathlib import Path
    from .common import ToolError, make_evidence
    p = Path(path)
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file")
    depth, max_entries = max(0, min(int(depth), 8)), max(1, int(max_entries))
    w = Walker(str(p), depth=depth + 1, entries=max_entries, ext=LIST_EXT)
    items, arch, declared, reasons, stopped = [], [], 0, [], False
    for vp, zf, info, d in w.walk():
        declared += info.file_size
        if declared > int(max_total_mb) << 20:
            reasons.append(f"archive_list.size_guard: declared uncompressed total passed {max_total_mb} MB after {len(items)} entries; listing stopped")
            stopped = True
            break
        low = vp.lower()
        nested = low.endswith(LIST_EXT + OTHER_ARCH)
        it = {"path": vp, "depth": d - 1, "size": info.file_size, "compressed": info.compress_size, **({"encrypted": True} if info.flag_bits & 1 else {}), **({"nested_archive": True} if nested else {})}
        if nested:
            arch.append(it)
        if not filter or filter in vp:
            items.append(it)
    for it in arch:
        it["opened"] = it["path"] in w.opened
    unopened = [a for a in arch if not a["opened"]]
    lim_hit = [a for a in unopened if a["path"].lower().endswith(LIST_EXT) and a["depth"] >= depth]
    other = [a for a in unopened if a not in lim_hit and not a["path"].lower().endswith(LIST_EXT)]
    if lim_hit:
        reasons.append(f"archive_list.depth_limit: {len(lim_hit)} nested archive(s) not opened at depth={depth} (first: {lim_hit[0]['path']}); raise depth")
    if other:
        reasons.append(f"archive_list.unsupported_nested: {len(other)} nested non-zip archive(s) (tar/7z/cab/...) listed but not opened (first: {other[0]['path']}); use safe_extract")
    rest = [a for a in unopened if a not in lim_hit and a not in other]
    if rest:
        reasons.append(f"archive_list.nested_unreadable: {len(rest)} nested zip archive(s) not opened (corrupt, over a size/ratio guard or read budget; see limitations)")
    if w.entries > max_entries:
        reasons.append(f"archive_list.entry_limit: stopped at max_entries={max_entries}; more members exist")
    if not w.entries and w.notes:
        raise ToolError("wrong_input_type", f"{path}: {w.notes[0]}", "archive_list reads zip-family archives; use safe_extract list_only for other formats")
    summ = f"{w.entries} members listed (nested depth limit {depth}); {len(arch) - len(unopened)} nested archive(s) opened, {len(unopened)} not opened" + (f"; {len(items)} match filter" if filter else "")
    return make_evidence("archive_list", engine={"name": "lite-archive-walker", "version": "1"}, input_path=path, command=["zipfile (in memory)"],
                         params={"depth": depth, "max_entries": max_entries, "max_total_mb": max_total_mb, "filter": filter}, summary=summ, items=items,
                         limitations=["nothing was extracted or executed; nested archives are read into memory under member/ratio/total guards", *w.notes],
                         partial_reasons=reasons, data_inline=None)
