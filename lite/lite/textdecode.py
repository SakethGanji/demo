"""One shared text decoder for every Lite tool that reads text (never emits U+FFFD silently).
decode_text(raw, name, truncated) -> (text, info). Order: BOM (UTF-8/32/16) -> strict UTF-8 -> fallback (.properties: ISO-8859-1 per the java.util.Properties spec;
others: cp1252 then latin-1). info = {encoding, confidence (high|medium|low), replacement_chars, reasons[]}; reasons are machine-readable partial_reasons.
Decode events are logged per call chain: trackb evidence() drains the log (take_log) and records encodings + reasons."""
from __future__ import annotations
import re, threading

_LOG = threading.local()
_MB = re.compile(rb"[\xc2-\xf4][\x80-\xbf]+")


_PROLOG = re.compile(rb"\A\s*<\?xml[^>]*?\bencoding\s*=\s*[\"']([A-Za-z][\w.:-]*)[\"']")
_NATIVE = {"utf-8", "utf-16", "utf-16le", "utf-16be", "iso-8859-1", "latin1", "latin-1", "us-ascii", "ascii", "utf8"}


def xml_prolog(raw: bytes):
    """-> (declared encoding or None, codec for a BOM-less UTF-16/32 document or None): the XML prolog read the way an XML parser reads it."""
    head, codec = raw[:400], None
    for bom, c in ((b"\xef\xbb\xbf", None), (b"\xff\xfe\x00\x00", "utf-32-le"), (b"\x00\x00\xfe\xff", "utf-32-be"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
        if raw.startswith(bom):
            head = raw[len(bom):len(bom) + 400] if not c else raw[len(bom):len(bom) + 800].decode(c, "ignore").encode()
            break
    else:
        codec = {b"<\0?\0": "utf-16-le", b"\0<\0?": "utf-16-be", b"<\0\0\0": "utf-32-le", b"\0\0\0<": "utf-32-be"}.get(raw[:4])
        if codec:
            head = raw[:800].decode(codec, "ignore").encode()
    m = _PROLOG.match(head)
    return (m.group(1).decode().lower() if m else None), codec


def _fam(n):
    n = n.lower().replace("_", "-")
    return "utf-16" if "16" in n else "utf-32" if "32" in n else "utf-8" if n.startswith(("utf-8", "utf8", "ascii", "us-ascii")) else n


def decode_text(raw: bytes, name: str = "", truncated: bool = False):
    """Decoded text + info; the decoded text also goes through the masking document pass (secrets spanning lines are collected for the output scrub)."""
    text, info = _decode_text(raw, name, truncated)
    try:
        from .masking import prime
        prime(text)
    except Exception:       # noqa - the document pass is defence in depth; a failure must never break decoding
        pass
    return text, info


def _decode_text(raw: bytes, name: str = "", truncated: bool = False):
    """_decode + XML prolog handling: the declared encoding is honoured (EUC-KR, ISO-8859-1, UTF-16 with or without BOM ...); a prolog that disagrees with the bytes is a `decode.prolog_mismatch` reason."""
    import codecs
    decl, c16 = xml_prolog(raw)
    if not decl and not c16:
        return _decode(raw, name, truncated)
    try:
        dc = codecs.lookup(decl).name if decl else None
    except LookupError:
        dc = None
    if c16:
        text = raw.decode(c16, "replace")
        text, info = text, _fin(f"{c16} (no BOM, detected from '<?')", "high", text, [])
    else:
        text = None
        if dc and _fam(dc) not in ("utf-8", "utf-16", "utf-32"):
            try:
                text = raw.decode(dc)
                info = _fin(dc, "high", text, [], f"declared in the XML prolog ({decl})")
                if re.search(rb"[\xc2-\xf4][\x80-\xbf]", raw) and _decode(raw, name, truncated)[1]["encoding"] == "utf-8":
                    info["confidence"] = "low"
                    info["reasons"].append(f"decode.prolog_mismatch: prolog declares {decl} but the bytes are valid UTF-8 with multi-byte sequences; decoded as declared (values are mojibake if the prolog is wrong)")
            except UnicodeDecodeError:
                text = None
        if text is None:
            text, info = _decode(raw, name, truncated)
            if decl and not dc:
                info["reasons"].append(f"decode.unknown_declared_encoding: the XML prolog declares '{decl}', which is not a known codec")
            elif dc and _fam(dc) not in ("utf-8", "utf-16", "utf-32") or dc and _fam(dc) != _fam(info["encoding"].split(" ")[0]) and info["encoding"] != "ascii":
                info["reasons"].append(f"decode.prolog_mismatch: prolog declares {decl} but the bytes are not valid {decl}; decoded as {info['encoding']} (guess)")
            return text, info
    if dc and _fam(dc) != _fam(info["encoding"].split(" ")[0]) and not (info["encoding"] == "ascii" and _fam(dc) == "utf-8"):
        info["reasons"].append(f"decode.prolog_mismatch: prolog declares {decl} but the bytes are {info['encoding']}")
    return text, info


def xml_to_utf8(data: bytes):
    """bytes -> (bytes, reasons): expat cannot read multi-byte code pages and trusts a wrong prolog; such documents are decoded with decode_text and handed over as UTF-8."""
    decl, c16 = xml_prolog(data)
    if not decl and not c16:
        return data, []
    text, info = decode_text(data)
    warn = [r for r in info["reasons"] if r.startswith("decode.")]
    if not warn and (decl or "") in _NATIVE:
        return data, []
    text = re.sub(r"(?s)\A(\ufeff?\s*<\?xml[^>]*?\bencoding\s*=\s*[\"'])[^\"']*", r"\1utf-8", text.lstrip("\ufeff"), count=1)
    return text.encode("utf-8", "replace"), warn


def _decode(raw: bytes, name: str = "", truncated: bool = False):
    props = name.lower().endswith((".properties", ".props"))
    reasons, repl = [], 0
    boms = ((b"\xef\xbb\xbf", "utf-8-sig", "utf-8 (BOM)"), (b"\xff\xfe\x00\x00", "utf-32", "utf-32 (BOM)"), (b"\x00\x00\xfe\xff", "utf-32", "utf-32 (BOM)"),
            (b"\xff\xfe", "utf-16", "utf-16 (BOM)"), (b"\xfe\xff", "utf-16", "utf-16 (BOM)"))
    for bom, codec, label in boms:
        if raw.startswith(bom):
            body = raw
            try:
                text = body.decode(codec)
            except UnicodeDecodeError:
                if truncated:      # cut mid-character by the read limit: drop the partial unit
                    text = body[:len(body) - len(body) % 4].decode(codec, "ignore")
                else:
                    text = body.decode(codec, "replace")
                    repl = text.count("\ufffd")
                    reasons.append(f"decode.replacement_chars: {repl} undecodable unit(s) in the {label} text were replaced with U+FFFD")
            return text, _fin(label, "high" if not reasons else "low", text, reasons)
    cut = 0
    while True:
        try:
            text = raw[:len(raw) - cut].decode("utf-8")
            break
        except UnicodeDecodeError:
            cut += 1
            if not truncated or cut > 3 or cut > len(raw):
                text = None
                break
    if text is not None:
        non_ascii = any(b > 127 for b in raw)
        if props and non_ascii:
            reasons_note = "strict UTF-8 chosen over the java.util.Properties default ISO-8859-1 because the whole file is valid UTF-8 with non-ASCII sequences"
            return text, _fin("utf-8", "high", text, reasons, reasons_note)
        return text, _fin("utf-8" if non_ascii else "ascii", "high", text, reasons)
    mixed = bool(_MB.search(raw))
    if props:
        text, enc, conf = raw.decode("latin-1"), "iso-8859-1", "medium"
        note = "not valid UTF-8: decoded as ISO-8859-1 (java.util.Properties default); the real encoding is not recorded in the file"
    else:
        try:
            text, enc, conf = raw.decode("cp1252"), "cp1252", "medium"
        except UnicodeDecodeError:
            text, enc, conf = raw.decode("latin-1"), "iso-8859-1", "low"
        note = f"not valid UTF-8: decoded as {enc} (guess; the real encoding is unknown)"
    if mixed:
        conf = "low"
        reasons.append("decode.mixed_encoding: the file has both valid UTF-8 multi-byte sequences and invalid bytes; some characters may be wrong")
    if re.search("[\x80-\x9f]", text):
        conf = "low"
        reasons.append("decode.control_chars: decoded text contains C1 control characters, the guessed encoding is probably wrong")
    return text, _fin(enc, conf, text, reasons, note)


def _fin(enc, conf, text, reasons, note=None):
    n = text.count("\ufffd")
    if n and not any(r.startswith("decode.replacement_chars") for r in reasons):
        reasons.append(f"decode.replacement_chars: {n} U+FFFD character(s) in the decoded text (undecodable or literally present in the file)")
    ctl = re.search(r"[\x00-\x08\x0b\x0e-\x1a\x1c-\x1f\x7f]", text)       # tab, LF, CR, FF and ESC (ANSI colours) are normal in text
    if ctl and not any(r.startswith("decode.control_bytes") for r in reasons):
        k = len(re.findall(r"[\x00-\x08\x0b\x0e-\x1a\x1c-\x1f\x7f]", text))
        reasons.append(f"decode.control_bytes: {k} stray control character(s) (first U+{ord(ctl.group()):04X} at line {text.count(chr(10), 0, ctl.start()) + 1}) inside the text: a value may be damaged (flipped bytes) or the file is not plain text")
    info = {"encoding": enc, "confidence": conf, "replacement_chars": n, "reasons": reasons}
    if note:
        info["note"] = note
    return info


def log(name: str, info: dict):
    if not hasattr(_LOG, "v"):
        _LOG.v = []
    if any(e["file"] == name and e["encoding"] == info["encoding"] and e["reasons"] == info["reasons"] for e in _LOG.v):
        return
    _LOG.v.append({"file": name, **{k: v for k, v in info.items() if k != "reasons"}, "reasons": list(info["reasons"])})


def take_log():
    v, _LOG.v = getattr(_LOG, "v", []), []
    return v


def summarize(entries):
    """-> (data dict, limitation lines, partial_reasons) for an evidence record."""
    if not entries:
        return None, [], []
    lims = [f"text decoding: {e['file']}: {e['encoding']} (confidence {e['confidence']})" + (f"; {e['note']}" if e.get("note") else "") for e in entries[:10]]
    if len(entries) > 10:
        lims.append(f"text decoding: {len(entries) - 10} more file(s), see data.text_decoding")
    reasons = [f"{e['file']}: {r}" for e in entries for r in e["reasons"]][:20]
    return {"text_decoding": entries[:500]}, lims, reasons


# ---- fix round 11: stretches of non-printable bytes in files that are otherwise text are reported, never silently ignored
_NP_RX = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1a\x1c-\x1f\x7f]+")
_NP_LOG: list = []


def non_printable_runs(raw: bytes, min_run: int = 1, base: int = 0):
    """-> [(offset, length)] of runs of control bytes (not tab/CR/LF/ESC); offsets are file offsets (base added)"""
    return [(base + m.start(), m.end() - m.start()) for m in _NP_RX.finditer(raw) if m.end() - m.start() >= min_run]


def np_summary(runs, cap=100):
    """machine-readable form of non-printable runs: counts, first `cap` ranges with offsets, and a partial reason string"""
    if not runs:
        return None, None
    tot = sum(n for _, n in runs)
    data = {"count": len(runs), "bytes": tot, "ranges": [{"offset": o, "length": n} for o, n in runs[:cap]], **({"ranges_truncated": len(runs) - cap} if len(runs) > cap else {})}
    return data, f"non_printable_ranges: {len(runs)} stretch(es), {tot} byte(s) of non-printable control data were not read as text (first at offset {runs[0][0]}, length {runs[0][1]}); text around them is complete"


def np_log(name, runs):
    if runs:
        _NP_LOG.append((name, runs))


def take_np():
    v, _NP_LOG[:] = list(_NP_LOG), []
    return v
