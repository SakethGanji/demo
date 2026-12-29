"""hcl_read: Terraform .tf / .tfvars (and .tf.json) blocks with attribute values, references and line numbers. Own tokenizer; nothing is evaluated."""
from __future__ import annotations
import json, re
from .deploy_common import read_files, rel, sev, sv

BLOCK_TYPES = {"resource", "variable", "output", "module", "locals", "data", "provider", "terraform", "moved", "import", "check"}
REF_RX = re.compile(r"(?<![\w.\"'$-])(var|local|module|data|path|each|count|self)\.([A-Za-z_][\w-]*)((?:\.[A-Za-z_][\w-]*|\[[^\]]*\])*)")
RES_RX = re.compile(r"(?<![\w.\"'-])([a-z][a-z0-9]*_[a-z0-9_]+)\.([A-Za-z_][\w-]*)((?:\.[A-Za-z_][\w-]*|\[[^\]]*\])*)")


class P:
    def __init__(self, t):
        self.t, self.i, self.n, self.reasons = t, 0, len(t), []

    def line(self, i=None):
        return self.t.count("\n", 0, self.i if i is None else i) + 1

    def ws(self, nl=True):
        t = self.t
        while self.i < self.n:
            c = t[self.i]
            if c in " \t\r" or (nl and c == "\n"):
                self.i += 1
            elif c == "#" or t.startswith("//", self.i):
                j = t.find("\n", self.i)
                self.i = self.n if j < 0 else j
            elif t.startswith("/*", self.i):
                j = t.find("*/", self.i + 2)
                self.i = self.n if j < 0 else j + 2
            else:
                break

    def ident(self):
        m = re.compile(r"[A-Za-z_][\w.-]*").match(self.t, self.i)
        if m:
            self.i = m.end()
            return m.group()

    def string(self):
        """at a '"': -> raw text between quotes (escapes kept); skips ${...} nesting"""
        t, i, depth = self.t, self.i + 1, 0
        start = i
        while i < self.n:
            c = t[i]
            if c == "\\":
                i += 2
                continue
            if t.startswith("${", i) or t.startswith("%{", i):
                depth += 1
                i += 2
                continue
            if depth and c == "}":
                depth -= 1
            elif c == '"' and not depth:
                self.i = i + 1
                return t[start:i]
            i += 1
        self.i = self.n
        self.reasons.append(f"hcl.unterminated_string at line {self.line(start)}")
        return t[start:]

    def expr(self):
        """raw expression text up to the end of the logical line (balanced brackets/strings/heredocs)"""
        t, i, depth, start = self.t, self.i, 0, self.i
        mh = re.compile(r"<<-?([A-Za-z_]\w*)[ \t]*\n").match(t, i)
        if mh:
            end = re.compile(r"^[ \t]*" + re.escape(mh.group(1)) + r"[ \t]*$", re.M).search(t, mh.end())
            self.i = end.end() if end else self.n
            return t[start:self.i]
        while i < self.n:
            c = t[i]
            if c == '"':
                self.i = i
                self.string()
                i = self.i
                continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
                if depth < 0:
                    break
            elif c == "\n" and depth <= 0:
                break
            elif c == "#" or t.startswith("//", i):
                j = t.find("\n", i)
                i = self.n if j < 0 else j
                continue
            i += 1
        self.i = i
        return t[start:i].strip()


def classify(raw):
    raw = raw.strip()
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2 and "${" not in raw and "%{" not in raw:
        s = raw[1:-1]
        return "string", s.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\"), []
    if re.fullmatch(r"-?\d+(\.\d+)?", raw):
        return "number", float(raw) if "." in raw else int(raw), []
    if raw in ("true", "false"):
        return "bool", raw == "true", []
    if raw == "null":
        return "null", None, []
    scan = raw
    if raw.startswith('"'):                  # template string: only the ${...} parts are expressions
        scan = " ".join(re.findall(r"\$\{([^}]*)\}", raw))
    refs = sorted({f"{m.group(1)}.{m.group(2)}{m.group(3)}" for m in REF_RX.finditer(scan)} | {f"{m.group(1)}.{m.group(2)}{m.group(3)}" for m in RES_RX.finditer(scan) if m.group(1) not in ("var", "local", "module", "data", "path", "each", "count", "self")})
    return "expr", raw, refs


def parse_body(p, close, top=False, depth=0):
    attrs, blocks = {}, []
    while True:
        p.ws()
        if p.i >= p.n:
            if close:
                p.reasons.append("hcl.unterminated_block (EOF before closing brace)")
            return attrs, blocks, p.n
        if close and p.t[p.i] == "}":
            e = p.i
            p.i += 1
            return attrs, blocks, e
        ln0 = p.line()
        c = p.t[p.i]
        name = p.string() if c == '"' else p.ident()
        if not name:
            p.reasons.append(f"hcl.unexpected_char {p.t[p.i]!r} at line {ln0}")
            j = p.t.find("\n", p.i)
            p.i = p.n if j < 0 else j + 1
            continue
        p.ws(False)
        if p.i < p.n and p.t[p.i] in "=:" and not p.t.startswith("==", p.i):
            p.i += 1
            p.ws(False)
            raw = p.expr()
            kind, val, refs = classify(raw)
            attrs[name] = {"kind": kind, "value": val, "raw": raw if kind == "expr" else None, "references": refs, "line": ln0}
            continue
        labels = []
        while p.i < p.n and p.t[p.i] in '"' or (p.i < p.n and re.match(r"[A-Za-z_]", p.t[p.i])):
            labels.append(p.string() if p.t[p.i] == '"' else p.ident())
            p.ws(False)
        if p.i < p.n and p.t[p.i] == "{":
            p.i += 1
            if depth > 40:
                p.reasons.append(f"hcl.nesting_too_deep at line {ln0}")
                return attrs, blocks, p.n
            a2, b2, e = parse_body(p, True, depth=depth + 1)
            blocks.append({"type": name, "labels": labels, "line": ln0, "end_line": p.line(e), "attributes": a2, "blocks": b2})
        else:
            p.reasons.append(f"hcl.unparsed at line {ln0}: {name[:30]}")
            j = p.t.find("\n", p.i)
            p.i = p.n if j < 0 else j + 1


def _address(b):
    t, l = b["type"], b["labels"]
    return {"resource": ".".join(l[:2]), "data": "data." + ".".join(l[:2]), "variable": f"var.{l[0]}" if l else "var", "output": f"output.{l[0]}" if l else "output", "module": f"module.{l[0]}" if l else "module"}.get(t, t + (("." + ".".join(l)) if l else ""))


def _render_attrs(attrs, keyname=None):
    out = {}
    for k, a in attrs.items():
        v = a["value"]
        out[k] = {"line": a["line"], "kind": a["kind"], "value": sv(keyname or k, v) if isinstance(v, str) else v, **({"references": a["references"]} if a["references"] else {})}
    return out


def _block_item(b, f):
    keyname = b["labels"][0] if b["type"] == "variable" and b["labels"] else None
    attrs = {k: ({**v, "value": sv(keyname, v["value"])} if keyname and k == "default" and isinstance(v["value"], str) else v) for k, v in _render_attrs(b["attributes"]).items()}
    it = {"file": f, "block": b["type"], "labels": b["labels"], "address": _address(b), "line": b["line"], "end_line": b["end_line"], "attributes": attrs}
    if b["blocks"]:
        it["nested"] = [{"type": n["type"], "labels": n["labels"], "line": n["line"], "attributes": _render_attrs(n["attributes"]), **({"nested": [{"type": m["type"], "line": m["line"], "attributes": _render_attrs(m["attributes"])} for m in n["blocks"]]} if n["blocks"] else {})} for n in b["blocks"]]
    if b["type"] == "locals":
        it["locals"] = attrs
    return it


def parse_hcl(text, fname="", tfvars=False):
    p = P(text)
    attrs, blocks, _ = parse_body(p, False, True)
    items = []
    if tfvars:
        items += [{"file": fname, "block": "tfvar", "name": k, "line": a["line"], **_render_attrs({k: a})[k]} for k, a in attrs.items()]
    else:
        items += [{"file": fname, "block": "attribute", "name": k, "line": a["line"], **_render_attrs({k: a})[k]} for k, a in attrs.items()]
    items += [_block_item(b, fname) for b in blocks]
    return items, p.reasons


def hcl_read(path, kind="", reveal=False):
    """Terraform: .tf/.tfvars/.tf.json blocks (resource, variable, output, module, locals, data, provider, terraform) with labels, address (aws_x.name, var.x, data.t.n), attribute kinds (string/number/bool/expr), references (var.x, local.x, module.m.out, data.t.n.attr, type.name) and file:line / end_line; nested blocks (ingress, lifecycle, dynamic) included. Variable default values and secret-named attributes go through the shared masker (names are never masked). kind= filters block types (comma list). Expressions are kept as raw text, never evaluated."""
    want = {k.strip() for k in kind.split(",") if k.strip()}
    fl, notes, bad = read_files(path, {".tf", ".tfvars", ".json"}, set(), lambda f: f.suffix != ".json" or f.name.endswith(".tf.json") or f.name.endswith(".tfvars.json"))
    items, reasons = [], list(notes)
    for f, t in fl:
        rf = rel(f, path)
        if f.suffix == ".json":
            try:
                items += _json_items(json.loads(t), rf)
            except ValueError as e:
                reasons.append(f"{rf}: json.parse_error {e}")
            continue
        its, rs = parse_hcl(t, rf, f.suffix == ".tfvars")
        items += its
        reasons += [f"{rf}: {r}" for r in rs[:5]] + ([f"{rf}: {len(rs) - 5} more parse reasons"] if len(rs) > 5 else [])
    if want:
        items = [i for i in items if i["block"] in want]
    cnt = {}
    for i in items:
        cnt[i["block"]] = cnt.get(i["block"], 0) + 1
    return sev("hcl_read", path, {"kind": kind, "reveal": reveal}, f"{len(fl)} file(s): " + ", ".join(f"{v} {k}" for k, v in sorted(cnt.items())), items, reasons, {"counts": cnt}, unknown=bad)


def _json_items(doc, f):
    out = []
    for btype, body in (doc.items() if isinstance(doc, dict) else []):
        if btype in ("resource", "data") and isinstance(body, dict):
            for rt, names in body.items():
                for nm, attrs in (names or {}).items():
                    out.append({"file": f, "block": btype, "labels": [rt, nm], "address": (("data." if btype == "data" else "") + f"{rt}.{nm}"), "line": 1, "attributes": {k: {"line": 1, "kind": "json", "value": sv(k, v) if isinstance(v, str) else v} for k, v in (attrs or {}).items()}})
        elif isinstance(body, dict):
            for nm, attrs in body.items():
                out.append({"file": f, "block": btype, "labels": [nm], "address": f"{'var' if btype == 'variable' else btype}.{nm}", "line": 1, "attributes": {k: {"line": 1, "kind": "json", "value": (sv(nm, v) if k == "default" else sv(k, v)) if isinstance(v, str) else v} for k, v in (attrs if isinstance(attrs, dict) else {}).items()}})
    return out
