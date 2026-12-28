"""net_assembly (metadata tables: identity, references, attributes, P/Invoke, resources, obfuscation signals) and
net_config (app.config / web.config / *.transform: appSettings, connectionStrings, WCF, system.web, binding redirects)."""
from __future__ import annotations
import hashlib, re, struct
from pathlib import Path
from .common import ToolError, make_evidence
from .identify import dotnet_streams, read_file
from . import textdecode
from .xmlsafe import MASKED, Refused, mask, parse_xml

# ---- ECMA-335 table layouts: w=u16 d=u32 S=#Strings G=#GUID B=#Blob  "t<hex>"=table index  "c<name>"=coded index
CODED = {"TypeDefOrRef": (2, [2, 1, 0x1B]), "HasConstant": (2, [4, 8, 0x17]), "HasCustomAttribute": (5, [6, 4, 1, 2, 8, 9, 0xA, 0, 0xE, 0x17, 0x14, 0x11, 0x1A, 0x1B, 0x20, 0x23, 0x26, 0x27, 0x28, 0x2A, 0x2C, 0x2B]),
         "HasFieldMarshal": (1, [4, 8]), "HasDeclSecurity": (2, [2, 6, 0x20]), "MemberRefParent": (3, [2, 1, 0x1A, 6, 0x1B]), "HasSemantics": (1, [0x14, 0x17]),
         "MethodDefOrRef": (1, [6, 0xA]), "MemberForwarded": (1, [4, 6]), "Implementation": (2, [0x26, 0x23, 0x27]), "CustomAttributeType": (3, [None, None, 6, 0xA, None]),
         "ResolutionScope": (2, [0, 0x1A, 0x23, 1]), "TypeOrMethodDef": (1, [2, 6])}
LAYOUT = {0: "wSGGG", 1: "cResolutionScope S S", 2: "d S S cTypeDefOrRef t4 t6", 3: "t4", 4: "wSB", 5: "t6", 6: "dwwSBt8", 7: "t8", 8: "wwS", 9: "t2 cTypeDefOrRef",
          0xA: "cMemberRefParent S B", 0xB: "w cHasConstant B", 0xC: "cHasCustomAttribute cCustomAttributeType B", 0xD: "cHasFieldMarshal B", 0xE: "w cHasDeclSecurity B",
          0xF: "wd t2", 0x10: "d t4", 0x11: "B", 0x12: "t2 t14", 0x13: "t14", 0x14: "w S cTypeDefOrRef", 0x15: "t2 t17", 0x16: "t17", 0x17: "wSB", 0x18: "w t6 cHasSemantics",
          0x19: "t2 cMethodDefOrRef cMethodDefOrRef", 0x1A: "S", 0x1B: "B", 0x1C: "w cMemberForwarded S t1A", 0x1D: "d t4", 0x1E: "dd", 0x1F: "d", 0x20: "dwwwwdBSS",
          0x21: "d", 0x22: "ddd", 0x23: "wwwwdBSSB", 0x24: "d t23", 0x25: "ddd t23", 0x26: "d S B", 0x27: "dd S S cImplementation", 0x28: "dd S cImplementation",
          0x29: "t2 t2", 0x2A: "ww cTypeOrMethodDef S", 0x2B: "cMethodDefOrRef B", 0x2C: "t2A cTypeDefOrRef"}
WANT = {0x00, 0x01, 0x02, 0x0A, 0x0C, 0x1A, 0x1C, 0x20, 0x23, 0x28}
ATTRS = {"TargetFrameworkAttribute": "target_framework", "AssemblyFileVersionAttribute": "file_version",
         "AssemblyInformationalVersionAttribute": "informational_version", "AssemblyTitleAttribute": "title",
         "AssemblyCompanyAttribute": "company", "AssemblyProductAttribute": "product", "AssemblyDescriptionAttribute": "description",
         "AssemblyConfigurationAttribute": "configuration", "AssemblyCopyrightAttribute": "copyright"}


def read_tables(d: bytes, streams, want=None, damage=None):
    """{table: [row...]}, {table: declared row count}. want: tables to materialise (default WANT). damage: list that receives 'table 0x..: declared N rows, readable M' notes."""
    want = WANT if want is None else want
    if "#~" not in streams:
        return None
    o, size = streams["#~"]
    hs = d[o + 6]
    valid, = struct.unpack_from("<Q", d, o + 8)
    p = o + 24
    rows = {}
    for t in range(64):
        if valid >> t & 1:
            rows[t], = struct.unpack_from("<I", d, p)
            p += 4
    if hs & 0x40:
        p += 4
    idx = {"S": 2 + 2 * bool(hs & 1), "G": 2 + 2 * bool(hs & 2), "B": 2 + 2 * bool(hs & 4)}
    def ci(name):
        bits, tabs = CODED[name]
        return 4 if max((rows.get(t, 0) for t in tabs if t is not None), default=0) >= (1 << (16 - bits)) else 2
    out = {}
    for t in range(0x2D):
        n = rows.get(t, 0)
        cols = []
        for s in re.findall(r"c[A-Z][A-Za-z]+|t[0-9A-F]+|[wdSGB]", LAYOUT[t]):
            cols.append(2 if s == "w" else 4 if s == "d" else idx[s] if s in idx else ci(s[1:]) if s[0] == "c" else 4 if rows.get(int(s[1:], 16), 0) > 0xFFFF else 2)
        rs = sum(cols)
        if t in want and n:
            lst, avail = [], max(0, (len(d) - p) // rs) if rs else n
            if avail < n and damage is not None:
                damage.append(f"net.table_0x{t:02x}.truncated: declared {n} rows, readable {avail}")
            for r in range(min(n, avail)):
                q, row = p + r * rs, []
                for c in cols:
                    row.append(int.from_bytes(d[q:q + c], "little"))
                    q += c
                lst.append(row)
            out[t] = lst
        p += n * rs
    return out, rows


def _name(d, streams, off):
    o, size = streams["#Strings"]
    e = d.find(b"\0", o + off, o + size)
    return d[o + off:e].decode("utf-8", "replace")


def _blob(d, streams, off):
    o, size = streams["#Blob"]
    b = d[o + off]
    n, hl = (b, 1) if b < 0x80 else ((b & 0x3F) << 8 | d[o + off + 1], 2) if b < 0xC0 else (int.from_bytes(d[o + off:o + off + 4], "big") & 0x1FFFFFFF, 4)
    return d[o + off + hl:o + off + hl + n]


def _pkt(key, flags):
    if not key:
        return None
    return hashlib.sha1(key).digest()[-8:][::-1].hex() if flags & 1 else key.hex()


def net_assembly(path):
    """.NET metadata without a decompiler: assembly name/version/public-key-token/target framework, referenced assemblies with versions, custom-attribute
    strings, P/Invoke modules, manifest resources, and obfuscation signals. Reads metadata tables only; never loads the assembly."""
    try:
        return _net_assembly(path)
    except (IndexError, struct.error, ValueError, UnicodeError, OverflowError) as e:
        raise ToolError("bad_metadata", f"metadata is truncated or inconsistent ({type(e).__name__}: {e}); assembly is damaged or deliberately malformed",
                        "nothing could be read safely; try ilspycmd/net_members on a known-good copy")


def _net_assembly(path):
    d = read_file(path)
    try:
        ds = dotnet_streams(d)
    except Exception as e:   # noqa
        raise ToolError("bad_metadata", f"CLR header present but metadata is damaged: {e}")
    if not ds:
        raise ToolError("wrong_input_type", f"{path} has no CLR header: not a .NET assembly")
    clr, streams = ds
    lim = ["identity/reference data comes from metadata tables, not from running or loading the assembly",
           "custom-attribute values are read only for a fixed list of string attributes (target framework, versions, title, company, product)"]
    try:
        rt = read_tables(d, streams) if "#Strings" in streams else None
    except (IndexError, struct.error, ValueError, OverflowError, MemoryError) as e:
        rt = None
        lim.append(f"metadata tables truncated or inconsistent ({type(e).__name__})")
    if not rt:
        raise ToolError("bad_metadata", "assembly has a CLR header but no readable #~ table stream or #Strings heap (heavily protected or corrupt)")
    T, rows = rt
    S = lambda i: _name(d, streams, i) if i < streams["#Strings"][1] else ""
    a = T.get(0x20, [[]])[0]
    ident = {}
    if a:
        _, ma, mi, bu, rv, fl, key, nm, cu = a
        kb = _blob(d, streams, key) if "#Blob" in streams else b""
        ident = {"name": S(nm), "version": f"{ma}.{mi}.{bu}.{rv}", "culture": S(cu) or "neutral", "public_key_token": _pkt(kb, fl) if kb else None,
                 "signed_strong_name": bool(clr["clr_flags"] & 8), "retargetable": bool(fl & 0x100)}
    tr, mr = T.get(1, []), T.get(0xA, [])
    for ca in T.get(0xC, []):
        par, typ, val = ca
        if par & 31 == 14 and par >> 5 == 1 and typ & 7 == 3 and 0 < typ >> 3 <= len(mr):   # parent = the Assembly, ctor = MemberRef
            cls = mr[(typ >> 3) - 1][0]
            if cls & 7 == 1 and 0 < cls >> 3 <= len(tr):
                nm = S(tr[(cls >> 3) - 1][1])
                if nm in ATTRS:
                    b = _blob(d, streams, val)
                    if b[:2] == b"\x01\x00" and len(b) > 2:
                        n, hl = (b[2], 1) if b[2] < 0x80 else (((b[2] & 0x3F) << 8) | b[3], 2)
                        ident[ATTRS[nm]] = b[2 + hl:2 + hl + n].decode("utf-8", "replace")
    refs = [{"name": S(r[6]), "version": f"{r[0]}.{r[1]}.{r[2]}.{r[3]}", "public_key_token": _pkt(_blob(d, streams, r[5]), r[4]) if r[5] else None}
            for r in T.get(0x23, [])]
    pinv = sorted({S(m[0]) for m in T.get(0x1A, [])}) if 0x1A in T else []
    types = T.get(2, [])
    names = [S(t[1]) for t in types][:5000]   # obfuscation heuristic sample only (not a listing)
    short = sum(1 for n in names if len(n) <= 2 or any(ord(c) < 32 or ord(c) > 0x2FFF for c in n))
    obf = []
    if names and len(names) > 3 and short / len(names) > 0.5:
        obf.append(f"{short} of {len(names)} type names are 1-2 characters or non-printable: names look obfuscated/renamed")
    ustr = streams.get("#US")
    if not ustr or ustr[1] <= 4:
        obf.append("#US (user string) heap is absent or empty although the assembly has code: string literals are removed, encrypted or moved to resources")
    for m in (b"ConfuserEx", b"Dotfuscator", b"SmartAssembly", b"Eazfuscator", b"Obfuscar", b"ILProtector", b"Babel"):
        if m in d[:32 << 20]:
            obf.append(f"marker '{m.decode()}' present in the file")
    if "target_framework" not in ident:
        lim.append("no TargetFrameworkAttribute (older compiler or netstandard/reference assembly): only the CLR metadata version is known, not the target framework")
    if obf:
        lim.append("obfuscation indicators found: type/member names and strings may be unrecoverable by static metadata reading; "
                   "decryption of strings is NOT attempted (the stub would have to be run or emulated)")
    if len(T.get(0x28, [])) > 40:
        lim.append(f"capped: {len(T[0x28])} manifest resources, first 40 listed")
    data = {"identity": ident, "clr": {"runtime_version": clr["runtime_version"], "flags": clr["clr_flags"], "ilonly": bool(clr["clr_flags"] & 1)},
            "referenced_assemblies": refs, "pinvoke_native_modules": pinv, "pinvoke_import_count": len(T.get(0x1C, [])),
            "manifest_resources": [S(r[2]) for r in T.get(0x28, [])][:40], "manifest_resources_total": len(T.get(0x28, [])), "counts": {"types": rows.get(2, 0), "methods": rows.get(6, 0), "type_refs": rows.get(1, 0),
            "member_refs": rows.get(0xA, 0)}, "obfuscation_indicators": obf}
    items = [{"section": "identity", **ident}, *[{"section": "reference", **r} for r in refs],
             {"section": "native_and_resources", **{k: data[k] for k in ("pinvoke_native_modules", "pinvoke_import_count", "manifest_resources", "counts")}},
             {"section": "obfuscation", "indicators": obf or ["none found (absence of indicators is not proof)"]}]
    return make_evidence("net_assembly", engine={"name": "lite-metadata-reader", "version": "1"}, input_path=path, command=["parse ECMA-335 tables"], params={},
                         summary=f"{ident.get('name')} {ident.get('version')} token={ident.get('public_key_token')} fw={ident.get('target_framework') or clr['runtime_version']}; "
                                 f"{len(refs)} references" + ("; OBFUSCATION INDICATORS" if obf else ""), items=items, limitations=[*lim, *clr.get("header_issues", [])], partial=bool(obf) or bool(clr.get("header_issues")), partial_reasons=clr.get("header_issues", []))


# ---------------------------------------------------------------------------------------------- config files
def attrs(e, drop=()):
    return {k: mask(k, v) for k, v in e.attrib.items() if k not in drop}


def tree(e, depth=3):
    """attributes plus nested children of a small config element, secrets masked"""
    out = attrs(e)
    if depth:
        for c in e:
            if isinstance(c.tag, str):
                out.setdefault(c.tag, tree(c, depth - 1))
    return out


def conn_parts(cs):
    kv = {k.strip().lower(): v.strip() for k, _, v in (x.partition("=") for x in cs.split(";")) if k.strip()}
    return {k: kv[k] for k in ("data source", "server", "initial catalog", "database", "integrated security", "provider", "user id", "uid", "dsn") if k in kv}


def net_config(path):
    """.NET configuration (app.config, web.config, *.exe.config, NuGet *.config.transform): appSettings, connectionStrings (credentials masked), WCF services/
    endpoints/bindings/behaviors/contracts, system.web, assembly binding redirects, diagnostics, other sections. Given a .dll/.exe, reads the sibling .config."""
    p = Path(path)
    if p.suffix.lower() in (".dll", ".exe") and Path(str(p) + ".config").is_file():
        p = Path(str(p) + ".config")
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file (and no sibling '{p.name}.config' exists)")
    before = MASKED[0]
    try:
        root, info = parse_xml(p.read_bytes()[:(4 << 20) + 1], p.name)
    except Refused as e:
        raise ToolError("xml_refused", str(e), "input is malformed, oversized or contains entity declarations; nothing was expanded or fetched")
    items, lim = [], ["XML parsed with entity declarations/external references refused; DTDs never loaded; credentials masked (***)"]
    if root.tag != "configuration":
        raise ToolError("not_a_config", f"root element is <{root.tag}>, expected <configuration>")
    xdt = any("xdt" in u or "Microsoft.Web.XmlTransform" in u for u in info["namespaces"]) or "Transform=" in p.read_text("utf-8", "replace")[:200000]
    if xdt:
        lim.append("file uses XML-Document-Transform attributes (NuGet *.transform / *.xdt): it is a patch applied to a config, not a live configuration")
    handled = set()

    def cp(seq, n, what):   # every list cut is disclosed
        seq = list(seq)
        if len(seq) > n:
            lim.append(f"capped: {what}: {len(seq)} found, first {n} listed")
        return seq[:n]

    def sec(name, **kw):
        handled.add(name)
        items.append({"section": name, **kw})
    for s in root.findall("appSettings"):
        sec("appSettings", file=s.get("file"), settings=[{"key": a.get("key"), "value": mask(a.get("key"), a.get("value"))} for a in s if a.tag == "add"])
    for s in root.findall("connectionStrings"):
        sec("connectionStrings", connections=[{"name": a.get("name"), "provider": a.get("providerName"), "connection_string": mask("", a.get("connectionString")),
                                                **conn_parts(a.get("connectionString") or "")} for a in s if a.tag == "add"])
    sm = root.find("system.serviceModel")
    if sm is not None:
        handled.add("system.serviceModel")
        eps = lambda e: [attrs(x) for x in e.findall("endpoint")]
        items.append({"section": "wcf.services", "services": [{"name": s.get("name"), "behavior": s.get("behaviorConfiguration"),
                      "base_addresses": [b.get("baseAddress") for b in s.findall("host/baseAddresses/add")], "endpoints": eps(s)} for s in sm.findall("services/service")]})
        items.append({"section": "wcf.client", "endpoints": eps(sm.find("client")) if sm.find("client") is not None else [],
                      "note": "contract = service interface type; binding+bindingConfiguration select an entry under wcf.bindings"})
        items.append({"section": "wcf.bindings", "bindings": [{"type": bt.tag, "name": b.get("name"), **attrs(b, ("name",)),
                      "security": {**attrs(b.find("security")), **({"transport": attrs(b.find("security/transport"))} if b.find("security/transport") is not None else {}),
                                   **({"message": attrs(b.find("security/message"))} if b.find("security/message") is not None else {})} if b.find("security") is not None else None}
                      for bt in sm.findall("bindings/*") for b in bt if b.tag == "binding"]})
        items.append({"section": "wcf.behaviors", "behaviors": [{"kind": k.tag, "name": b.get("name"), "settings": {c.tag: tree(c) for c in b if isinstance(c.tag, str)}}
                      for k in sm.findall("behaviors/*") for b in k if b.tag == "behavior"],
                      "other": [c.tag for c in sm if c.tag not in ("services", "client", "bindings", "behaviors")]})
    sw = root.find("system.web")
    if sw is not None:
        handled.add("system.web")
        d = {t: attrs(sw.find(t)) for t in ("compilation", "httpRuntime", "authentication", "customErrors", "sessionState", "identity", "trust", "pages", "globalization") if sw.find(t) is not None}
        if sw.find("machineKey") is not None:
            d["machineKey"] = {"present": True, "explicit_keys": any(k in sw.find("machineKey").attrib for k in ("validationKey", "decryptionKey")), "note": "key values withheld"}
        d["authorization"] = [{"rule": r.tag, **attrs(r)} for r in sw.findall("authorization/*")]
        d["modules_handlers"] = [{"in": g.tag, **attrs(x)} for g in sw if g.tag in ("httpModules", "httpHandlers") for x in g if x.tag in ("add", "remove")]
        d["modules_handlers"] = cp(d["modules_handlers"], 40, "system.web modules/handlers")
        d["providers"] = [{"in": g.tag, **attrs(x)} for g in sw if g.tag in ("membership", "roleManager", "profile") for x in g.iter("add")]
        d["providers"] = cp(d["providers"], 20, "system.web providers")
        items.append({"section": "system.web", **d})
    sws = root.find("system.webServer")
    if sws is not None:
        handled.add("system.webServer")
        items.append({"section": "system.webServer", "handlers": cp((attrs(x) for x in sws.findall("handlers/add")), 40, "system.webServer handlers"), "modules": cp((x.get("name") for x in sws.findall("modules/add")), 40, "system.webServer modules")})
    ab = [x for x in root.iter("dependentAssembly")]
    if ab:
        handled.add("runtime")
        items.append({"section": "assemblyBinding", "redirects": [{**attrs(x.find("assemblyIdentity")), **attrs(x.find("bindingRedirect")), **({"codeBase": x.find("codeBase").get("href")} if x.find("codeBase") is not None else {})} for x in ab if x.find("assemblyIdentity") is not None]})
    st = root.find("startup")
    if st is not None:
        handled.add("startup")
        items.append({"section": "startup", "runtimes": [attrs(x) for x in st.iter() if x.tag in ("supportedRuntime", "requiredRuntime")]})
    sd = root.find("system.diagnostics")
    if sd is not None:
        handled.add("system.diagnostics")
        items.append({"section": "system.diagnostics", "listeners": cp((attrs(x) for x in sd.iter("add") if x.get("type")), 20, "diagnostics listeners")})
    cs = root.find("configSections")
    if cs is not None:
        handled.add("configSections")
        items.append({"section": "configSections", "declared": cp((attrs(x) for x in cs.iter() if x.tag in ("section", "sectionGroup")), 40, "configSections")})
    items[:] = [i for i in items if not (i["section"].startswith("wcf.") and not any(v for k, v in i.items() if k not in ("section", "note")))]
    other = [{"section": c.tag, "attributes": attrs(c), "children": sorted({x.tag for x in c.iter() if x is not c and isinstance(x.tag, str)})[:12]} for c in root if c.tag not in handled and isinstance(c.tag, str)]
    items += other
    mc = MASKED[0] > before
    if info.get("doctype"):
        lim.append(f"DOCTYPE {info['doctype']} present and ignored")
    if not items:
        lim.append("no recognised configuration sections")
    summ = f"{p.name}: " + ", ".join(i["section"] for i in items if not i["section"].startswith("wcf.") or i["section"] == "wcf.services") + ("; credentials masked" if mc else "")
    return make_evidence("net_config", engine={"name": "lite-config-reader", "version": "1", "xml": "defusedxml/expat"}, input_path=p, command=["defusedxml.fromstring"],
                         params={}, summary=summ, items=items, limitations=lim, partial_reasons=[f"{f}: {r}" for e in textdecode.take_log() for f in [e["file"]] for r in e["reasons"]])
