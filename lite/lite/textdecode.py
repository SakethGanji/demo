"""One shared text decoder for every Lite tool that reads text (never emits U+FFFD silently).
decode_text(raw, name, truncated) -> (text, info). Order: BOM (UTF-8/32/16) -> strict UTF-8 -> fallback (.properties: ISO-8859-1 per the java.util.Properties spec;
others: cp1252 then latin-1). info = {encoding, confidence (high|medium|low), replacement_chars, reasons[]}; reasons are machine-readable partial_reasons.
Decode events are logged per call chain: trackb evidence() drains the log (take_log) and records encodings + reasons."""
from __future__ import annotations
import re, threading

_LOG = threading.local()
_MB = re.compile(rb"[\xc2-\xf4][\x80-\xbf]+")


def decode_text(raw: bytes, name: str = "", truncated: bool = False):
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
    info = {"encoding": enc, "confidence": conf, "replacement_chars": n, "reasons": reasons}
    if note:
        info["note"] = note
    return info


def log(name: str, info: dict):
    if not hasattr(_LOG, "v"):
        _LOG.v = []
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
