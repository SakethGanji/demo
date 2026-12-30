"""Deploy pack shared helpers: YAML with line numbers (multi-doc, alias-bounded), evidence wrapper, masked-value helper. Static parsing only; nothing is executed or rendered by a real engine."""
from __future__ import annotations
import re
from pathlib import Path
import yaml
from .trackb_common import read_text, evidence as _evidence, files_under, rel   # noqa: F401
from .masking import mask_value, mask_text, note_name

NODE_BUDGET = 300000


class _L(yaml.SafeLoader):
    pass


_L.yaml_implicit_resolvers = {k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:timestamp"] for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def _scalar(v):
    return v if v is None or isinstance(v, (str, int, float, bool)) else str(v)


def _conv(node, path, lm, ld, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("yaml node budget exhausted (alias expansion or huge document)")
    lm[path] = node.start_mark.line + 1
    if isinstance(node, yaml.MappingNode):
        out = {}
        for kn, vn in node.value:
            if kn.tag == "tag:yaml.org,2002:merge":
                subs = vn.value if isinstance(vn, yaml.SequenceNode) else [vn]
                for s in subs:
                    if isinstance(s, yaml.MappingNode):
                        for k, v in _conv(s, path, {}, ld, budget).items():
                            out.setdefault(k, v)
                continue
            k = str(ld.construct_object(kn, deep=True))
            out[k] = _conv(vn, path + (k,), lm, ld, budget)
            lm[path + (k,)] = kn.start_mark.line + 1
        return out
    if isinstance(node, yaml.SequenceNode):
        return [_conv(n, path + (i,), lm, ld, budget) for i, n in enumerate(node.value)]
    return _scalar(ld.construct_object(node, deep=True))


def load_docs(text):
    """-> (docs [(obj, linemap, start_line)], error|None). linemap: path tuple -> 1-based line (keys point at the key's line)."""
    docs, err = [], None
    ld = _L(text)
    try:
        while ld.check_node():
            n = ld.get_node()
            lm = {}
            docs.append((_conv(n, (), lm, ld, [NODE_BUDGET]), lm, n.start_mark.line + 1))
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        err = f"yaml.parse_error: {str(e).splitlines()[0][:140] if str(e) else type(e).__name__}"
    finally:
        ld.dispose()
    return docs, err


def ln(lm, *path):
    """line of the deepest existing prefix of path"""
    p = tuple(path)
    while p and p not in lm:
        p = p[:-1]
    return lm.get(p, 1)


def g(o, *ks, default=None):
    for k in ks:
        if isinstance(o, dict):
            o = o.get(k)
        elif isinstance(o, list) and isinstance(k, int) and 0 <= k < len(o):
            o = o[k]
        else:
            return default
        if o is None:
            return default
    return o


def sv(key, value):
    """value shown through the shared masker; names (keys) are never masked here"""
    return mask_value(str(key), value) if isinstance(value, str) else value


_NAME_FIELDS = ("key", "name", "names", "keys", "env", "env_name", "var", "variable", "header", "field", "identifier")


def note_names_in(o, d=0):
    """register every name-valued field of the result (Secret/ConfigMap keys, env names, ...) so the output scrub never masks them, wherever they are quoted in free text"""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in _NAME_FIELDS:
                note_name(v)
            elif d < 8:
                note_names_in(v, d + 1)
    elif isinstance(o, list) and d < 8:
        for v in o[:5000]:
            note_names_in(v, d + 1)


def sev(tool, path, params, summary, items, reasons=(), data=None, limitations=(), unknown=()):
    note_names_in(items), note_names_in(data)
    return _evidence(tool, path, params, summary, items, limitations=limitations, partial=bool(reasons), unknown=unknown, partial_reasons=list(reasons), data_extra=data)


def read_files(path, exts, names=(), match=None):
    """-> [(file, text)], notes, undecodable; path is a file or a directory (symlinks not followed)"""
    fs, notes = files_under(path, exts, set(names))
    out, bad = [], []
    for f in fs:
        if match and not match(f):
            continue
        t, nn = read_text(f)
        notes += nn
        (out.append((f, t)) if t is not None else bad.append(rel(f, path)))
    return out, notes, bad


PORT_RX = re.compile(r"^\d{1,5}$")


def as_port(v):
    try:
        s = str(v).strip().split("/")[0]
        return int(s) if PORT_RX.match(s) and 0 < int(s) < 65536 else None
    except Exception:
        return None
