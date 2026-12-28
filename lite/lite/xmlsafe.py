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
_WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
_LAST = {"password", "passwd", "pwd", "passphrase", "pass", "secret", "token", "credential", "credentials", "apikey", "secretkey", "privatekey", "accesskey", "passcode", "pin"}
_KEYQ = {"api", "private", "secret", "access", "signing", "encryption", "shared", "master", "client", "auth"}
_VALW = {"encrypted", "value", "hash", "text", "plain", "cleartext", "string", "data", "bytes"}
_ROOT = {"password", "passwd", "pwd", "passphrase", "secret", "token", "credential", "credentials", "apikey"}
SHAPES = re.compile(r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*|(?i:bearer)\s+[\w.~+/=-]{16,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|xox[abprs]-[\w-]{10,}")
SECRET_RULE = ("a key is secret when its LAST word (camelCase/snake/kebab split) is password|passwd|pwd|passphrase|pass|secret|token|credential(s)|apikey|pin, or ends in api|private|secret|access|signing|encryption|shared|master|client|auth + key, "
               "or contains password|secret|token|credential and ends in encrypted|value|hash|text|plain|string|data (e.g. tokenValue, password-encrypted); a value is secret by shape when it is a JWT, Bearer credential, AWS/GitHub/Slack token or private-key block; "
               "names and other words never are (tokenHeader, tokenName, secretRef, passwordPolicy stay readable); password=/user:pass@ inside strings is masked in place")


def is_secret_key(key) -> bool:
    w = [x.lower() for x in _WORDS.findall(key or "")]
    if not w:
        return False
    last = w[-1]
    return last in _LAST or (last == "key" and len(w) > 1 and w[-2] in _KEYQ) or (last in _VALW and any(x in _ROOT for x in w[:-1])) or "".join(w[-2:]) in _LAST
PLACEHOLDER = re.compile(r"\$\{[^}]*\}|#\{[^}]*\}|%[A-Za-z_]+%|")
MASKED = [0]
MASKED_KEYS: list = []   # names (never values) of the keys masked so far; java_descriptors reports them   # count of values masked so far (callers diff it to set contains_credential)
REVEAL = [False]   # explicit opt-in (java_descriptors reveal_secrets=true): secrets are returned in clear text; default masks them


class Refused(Exception):
    pass


def mask(key, val):
    """Mask secrets through the shared lite.masking rules (key names, value shapes, URL/DSN credentials, headers); counts and names the masked keys."""
    if not isinstance(val, str) or not val.strip() or REVEAL[0]:
        return val
    from . import masking
    new = masking.mask_value(key, val)
    if new != val:
        MASKED[0] += 1
        MASKED_KEYS.append(key or "(value)")
    return new


def parse_xml(data: bytes, name: str = ""):
    """-> (root, info). Raises Refused with a human-readable reason; never expands entities, never touches the network."""
    if DET is None:
        raise Refused("refused: defusedxml is not installed (pip install defusedxml); XML is not parsed with the unsafe stdlib parser")
    if len(data) > XML_MAX:
        raise Refused(f"refused: XML is {len(data) >> 10} KB, over the {XML_MAX >> 20} MB limit")
    info = {}
    from . import textdecode
    data, warn = textdecode.xml_to_utf8(data)       # legacy/multi-byte prolog encodings and prolog/body mismatches
    if warn:
        info["encoding_warning"] = warn
        textdecode.log(name or "(xml)", {"encoding": "xml prolog", "confidence": "low", "reasons": warn})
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
