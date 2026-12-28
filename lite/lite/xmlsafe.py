"""Hostile-input-safe XML reading shared by the Java descriptor and .NET config readers.
Policy: expat via defusedxml; entity declarations and external references are refused (never expanded, never fetched),
a DOCTYPE with only an external DTD reference is tolerated (the DTD is NOT loaded), size is capped, namespaces stripped."""
from __future__ import annotations
import re
from xml.etree.ElementTree import ParseError
try:
    import defusedxml.ElementTree as DET
    from defusedxml import DefusedXmlException
except ImportError:   # never fall back to the stdlib parser: report the missing dependency instead
    DET = None
    DefusedXmlException = ()

XML_MAX = 4 << 20
SECRET = re.compile(r"pass(word|wd|phrase)?\b|pwd|secret|(?<!publickey)token|api[-_.]?key|credential(?!type)|private[-_.]?key|shared[-_.]?access", re.I)
PLACEHOLDER = re.compile(r"\$\{[^}]*\}|#\{[^}]*\}|%[A-Za-z_]+%|")
MASKED = [0]   # count of values masked so far (callers diff it to set contains_credential)
REVEAL = [False]   # explicit opt-in (java_descriptors reveal_secrets=true): secrets are returned in clear text; default masks them


class Refused(Exception):
    pass


def mask(key, val):
    """Mask secrets: by key name, plus password=... inside connection strings and user:pass@ in URLs."""
    if not isinstance(val, str) or not val.strip() or REVEAL[0]:
        return val
    if SECRET.search(key or "") and not PLACEHOLDER.fullmatch(val.strip()):
        MASKED[0] += 1
        return "***"
    new = re.sub(r"(?i)((?:password|pwd|passwd|sharedaccesskey|accountkey|secret|apikey|client_secret)\s*=)[^;&\s\"']+", r"\1***", val)
    new = re.sub(r"(//[^/:@\s]+:)[^@/\s]+@", r"\1***@", new)
    MASKED[0] += new != val
    return new


def parse_xml(data: bytes):
    """-> (root, info). Raises Refused with a human-readable reason; never expands entities, never touches the network."""
    if DET is None:
        raise Refused("refused: defusedxml is not installed (pip install defusedxml); XML is not parsed with the unsafe stdlib parser")
    if len(data) > XML_MAX:
        raise Refused(f"refused: XML is {len(data) >> 10} KB, over the {XML_MAX >> 20} MB limit")
    info = {}
    m = re.search(rb"<!DOCTYPE\s+([^\s>\[]+)(?:\s+(?:PUBLIC\s+\"([^\"]*)\"|SYSTEM)\s+\"([^\"]*)\")?", data[:4096])
    if m:
        info["doctype"] = " ".join(x.decode("latin1") for x in m.groups() if x)[:160]
    for attempt in (0, 1):
        try:
            root = DET.fromstring(data, forbid_dtd=False, forbid_entities=True, forbid_external=True)
            break
        except DefusedXmlException as e:
            raise Refused(f"refused: {type(e).__name__} - entity declarations / external references are never expanded or fetched")
        except ParseError as e:
            if attempt == 0 and "unbound prefix" in str(e):   # e.g. log4j.xml using log4j: without xmlns
                data = re.sub(rb"(</?)[A-Za-z0-9_.-]+:", rb"\1", data)
                info["note"] = "undeclared namespace prefixes were stripped to parse this file"
                continue
            raise Refused(f"malformed XML: {e}")
        except (RecursionError, MemoryError, ValueError, UnicodeError, OverflowError) as e:
            raise Refused(f"refused: {type(e).__name__} while parsing (hostile or corrupt XML)")
    ns = set()
    for e in root.iter():
        if isinstance(e.tag, str):
            if e.tag.startswith("{"):
                u, e.tag = e.tag[1:].split("}", 1)
                ns.add(u)
            for k in [k for k in e.attrib if k.startswith("{")]:
                e.attrib[k.split("}", 1)[1]] = e.attrib.pop(k)
    info["namespaces"] = sorted(ns)[:6]
    return root, info


def tx(e, path):
    c = e.find(path)
    return c.text.strip() if c is not None and c.text and c.text.strip() else None


def txs(e, path):
    return [c.text.strip() for c in e.findall(path) if c.text and c.text.strip()]


def params(e, path, k="param-name", v="param-value", attr=False):
    """{name: value} from <x><param-name/><param-value/></x> children (or from attributes when attr=True), secrets masked."""
    out = {}
    for c in e.findall(path):
        key, val = (c.get(k), c.get(v)) if attr else (tx(c, k), tx(c, v))
        if key:
            out[key] = mask(key, val)
    return out


def rows(e, path, fields):
    """[{field: text}] for every <path> child; absent fields dropped; text of secrets masked."""
    out = []
    for c in e.findall(path):
        d = {f: mask(f, tx(c, f) or c.get(f)) for f in fields if tx(c, f) or c.get(f)}
        if d:
            out.append(d)
    return out
