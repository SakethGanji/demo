"""Safe nested-archive walker (EAR > WAR/EJB jar > WEB-INF/lib jar). Nothing is ever extracted to disk or executed;
members are read into memory under hard limits, and every limit that fires is recorded so callers can say so."""
from __future__ import annotations
import io, zipfile

NESTED = (".jar", ".war", ".ear", ".rar", ".sar", ".zip", ".par", ".esb")
LIMITS = {"depth": 4, "entries": 100000, "member": 128 << 20, "total": 768 << 20, "ratio": 500}


class Walker:
    def __init__(self, path_or_bytes, **limits):
        self.lim = {**LIMITS, **limits}
        self.src, self.notes, self.entries, self.read_bytes = path_or_bytes, [], 0, 0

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
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, OSError, ValueError) as e:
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
            zf = zipfile.ZipFile(self.src if isinstance(self.src, str) else io.BytesIO(self.src))
        except (zipfile.BadZipFile, OSError) as e:
            self.note(f"not a readable zip: {e}")
            return
        yield from self._walk(zf, "", 1)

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
            if name.lower().endswith(NESTED):
                if depth >= self.lim["depth"]:
                    self.note(f"nesting depth limit {self.lim['depth']}: {prefix + name} not opened")
                    continue
                data = self.read(zf, info)
                if data and data[:2] == b"PK":
                    try:
                        sub = zipfile.ZipFile(io.BytesIO(data))
                    except zipfile.BadZipFile:
                        self.note(f"nested archive {prefix + name} is corrupt")
                        continue
                    yield from self._walk(sub, prefix + name + "!/", depth + 1)
