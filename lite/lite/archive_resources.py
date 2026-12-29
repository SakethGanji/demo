"""archive_resources: every resource/config file inside a WAR/EAR/JAR (nested archives opened in memory, nothing extracted or executed) as parsed key->value:
.properties, Spring-style and hand-rolled bean XML (beans, property / constructor-arg values incl. list/map/props, imports, placeholder configurers), Tomcat
context.xml resources, web.xml context-params and any other XML (generic path->value flattening with line numbers); ${...} placeholders resolved against the
properties files; effective value per key when several sources define it."""
from __future__ import annotations
import re, zipfile
from pathlib import Path
from . import xmlsafe
from .archive import Walker
from .common import ToolError, make_evidence
from . import textdecode
from .textdecode import decode_text
from .javaprops import parse_properties
from .masking import set_reveal_keys, with_masked
from .xmlsafe import Refused, mask, parse_xml

SKIP_DIR = re.compile(r"META-INF/maven/|(^|/)node_modules/")
TEXT_EXT = (".xml", ".xmi", ".properties", ".yml", ".yaml", ".conf", ".cfg", ".ini", ".json", ".txt", ".tld", ".xsd", ".wsdl", ".sql", ".csv", ".env", ".toml")
CONF_TEXT = (".yml", ".yaml", ".json", ".ini", ".cfg", ".conf", ".env", ".csv", ".toml")
I18N = re.compile(r"_[a-z]{2}(_[A-Z]{2})?\.properties$")
PH = re.compile(r"\$\{([^}:]+)(?::([^}]*))?\}")


def _lines(text):
    t = re.sub(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<!DOCTYPE[^>\[]*(?:\[.*?\])?>", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)
    return [t.count("\n", 0, m.start()) + 1 for m in re.finditer(r"<[A-Za-z_]", t)]


def _props(text, issues=None):
    """java.util.Properties format (shared with config_read): -> [(key, value, line)]"""
    ents, iss = parse_properties(text)
    if issues is not None:
        issues += iss
    return [(k, v, n) for n, k, v in ents]


def _val(e, ln):
    """bean value element/attrs -> python scalar/list/dict."""
    if "value" in e.attrib:
        return e.attrib["value"]
    if "ref" in e.attrib or "bean" in e.attrib:
        return {"ref": e.attrib.get("ref") or e.attrib.get("bean")}
    kids = [k for k in e if isinstance(k.tag, str)]
    if not kids:
        return (e.text or "").strip() or None
    k = kids[0]
    t = k.tag
    if t in ("list", "set", "array"):
        return [_val(c, ln) for c in k if isinstance(c.tag, str)]
    if t == "map":
        return {c.attrib.get("key", c.attrib.get("key-ref", "?")): _val(c, ln) for c in k if isinstance(c.tag, str) and c.tag == "entry"}
    if t == "props":
        return {c.attrib.get("key", "?"): (c.text or "").strip() for c in k if isinstance(c.tag, str)}
    if t == "value":
        return (k.text or "").strip()
    if t == "ref":
        return {"ref": k.attrib.get("bean") or k.attrib.get("local")}
    if t == "bean":
        return {"inner_bean": k.attrib.get("class"), "properties": {p.attrib.get("name"): _val(p, ln) for p in k if p.tag == "property"}}
    return {"element": t}


def _attr_keys(parent_kp, tag, attrib):
    """{attr: key path} with the SAME key-path rule config_read uses for XML: `root/child@attr`; an element with key|name|id and a value|connectionstring|url|uri|path attribute
    contributes `parent/<name>` for the value and `parent/<name>@attr` for the other attributes"""
    ekp = f"{parent_kp}/{tag}" if parent_kp else tag
    a = {k.lower(): k for k in attrib}
    kk = next((attrib[a[x]] for x in ("key", "name", "id") if x in a and attrib[a[x]]), None)
    vk = next((a[x] for x in ("value", "connectionstring", "url", "uri", "path") if x in a), None)
    out = {}
    for k in attrib:
        if kk and vk:
            out[k] = f"{parent_kp}/{kk}" if k == vk else f"{parent_kp}/{kk}@{k}"
        else:
            out[k] = f"{ekp}@{k}"
    return out


def _kp_of(e, par):
    names = []
    while e is not None:
        names.append(e.tag)
        e = par.get(e)
    return "/".join(reversed(names))


def _mk(k, v):
    return mask(k, v) if isinstance(v, str) else v


def _mask_deep(k, v):
    if isinstance(v, dict):
        return {a: _mask_deep(f"{k}/{a}" if k else a, b) for a, b in v.items()}
    if isinstance(v, list):
        return [_mask_deep(k, x) for x in v]
    return _mk(k, v)


def _walk_xml(root, ln, path="", kp=None):
    """generic flatten: (path, value, line, key path) for attributes and leaf text; the key path is the config_read format (see _attr_keys)."""
    kp = path.lstrip("/") if kp is None else kp
    out, cnt = [], {}
    for e in root:
        if not isinstance(e.tag, str):
            continue
        cnt[e.tag] = cnt.get(e.tag, 0) + 1
        p = f"{path}/{e.tag}" + (f"[{cnt[e.tag]}]" if sum(1 for x in root if x.tag == e.tag) > 1 else "")
        ak = _attr_keys(kp, e.tag, e.attrib)
        for a, v in e.attrib.items():
            out.append((f"{p}/@{a}", v, ln.get(id(e)), ak[a]))
        kids = [k for k in e if isinstance(k.tag, str)]
        if (e.text or "").strip() and not kids:
            nk = e.attrib.get("key") or e.attrib.get("name")      # <entry key="db.password">v</entry>: the text belongs to the named key
            if not nk and (e.tag.endswith("-value") or e.tag in ("value", "string")):       # <param-name>jwtSecret</param-name><param-value>v</param-value>
                nk = next(((c.text or "").strip() for c in root if isinstance(c.tag, str) and c.tag in ("param-name", "property-name", "env-entry-name", "name", "key") and (c.text or "").strip()), None)
            out.append((f"{p}[@key={nk}]" if nk else p, e.text.strip(), ln.get(id(e)), f"{kp}/{nk}" if nk else f"{kp}/{e.tag}"))
        out += _walk_xml(e, ln, p, f"{kp}/{e.tag}")
    return out


def _bean_file(root, ln, vpath, add_src, imports, phlocs):
    beans = []
    par = {c: p for p in root.iter() for c in p}
    for e in root.iter():
        if not isinstance(e.tag, str):
            continue
        t = e.tag
        if t == "import" and e.attrib.get("resource"):
            imports.append({"from": vpath, "resource": e.attrib["resource"], "line": ln.get(id(e))})
        elif t in ("property-placeholder", "property-override") and e.attrib.get("location"):
            phlocs.append({"file": vpath, "locations": [x.strip() for x in e.attrib["location"].split(",")], "line": ln.get(id(e)), "via": "context:" + t})
        elif t == "bean":
            bkp = _kp_of(e, par)
            props = {p.attrib.get("name"): _mask_deep(f"{bkp}/{p.attrib.get('name')}", _val(p, ln)) for p in e if p.tag == "property"}
            ctor = [{"index": c.attrib.get("index"), "name": c.attrib.get("name"), "type": c.attrib.get("type"), "value": _mask_deep(f"{bkp}/{c.attrib['name']}" if c.attrib.get("name") else f"{bkp}/constructor-arg@value", _val(c, ln))} for c in e if c.tag == "constructor-arg"]
            b = {"id": e.attrib.get("id") or e.attrib.get("name"), "class": e.attrib.get("class"), "line": ln.get(id(e)), **{k: e.attrib[k] for k in ("scope", "parent", "init-method", "destroy-method", "lazy-init", "factory-method") if k in e.attrib}}
            if props:
                b["properties"] = props
            if ctor:
                b["constructor_args"] = ctor
            beans.append(b)
            if re.search(r"PropertyPlaceholderConfigurer|PropertySourcesPlaceholderConfigurer|PropertyOverrideConfigurer", e.attrib.get("class", "")):
                loc = [x for k in ("location", "locations") for x in (([props.get(k)] if isinstance(props.get(k), str) else props.get(k) or []))]
                phlocs.append({"file": vpath, "locations": [x.strip() for l in loc if isinstance(l, str) for x in l.split(",")], "line": b["line"], "via": b["class"].rsplit(".", 1)[-1]})
    return beans


def _resolve(v, table):
    """resolve ${k[:default]} in v against table {key: effective}. -> (value, unresolved[])."""
    unres = []

    def sub(m):
        if m.group(1) in table:
            return str(table[m.group(1)])
        if m.group(2) is not None:
            return m.group(2)
        unres.append(m.group(1))
        return m.group(0)
    for _ in range(5):
        n = PH.sub(sub, v)
        if n == v:
            break
        v = n
    return v, unres


def archive_resources(path, member="", kind="", include_libs=False, reveal_secrets=False, budget=8192, include_all=False, reveal_keys=""):
    """List and read EVERY text resource in a WAR/EAR/JAR (nested archives, in memory): .properties (key, value, line), Spring/hand-rolled bean XML (bean id/class/scope, property and constructor-arg values incl. list/map/props, <import> chains, placeholder configurers and their locations), Tomcat context.xml (Resource/Environment), web.xml context-params, custom XML rule files (path->value with line numbers), yaml/json/text. ${...} placeholders in bean values are resolved against the .properties files; `effective_values` gives one effective value per config key; when several sources define a key with different values and no placeholder-configurer location order shows precedence, all values are listed and conflict=true. member= (substring of the path) and kind=properties|beans|context|xml|text filter. Credentials masked unless reveal_secrets=true. reveal_keys=a.b,c shows only the named keys in clear: the key path is the SAME as config_read prints (properties: the key itself; XML: tag path `root/child@attr` or `parent/<name>` for key|name + value elements, e.g. `web-app/context-param/jwtSecret`, `Context/Resource@password`, `beans/bean/password`; yaml/json/ini/conf/env/csv/toml resources: config_read's keys, e.g. `a.password`, `row1.password`), matched in full and case-insensitively (`:` and `/` read as `.`); reveal_leaf=true also allows the last segment. The `key` field of every entry shows the path to use. By default i18n bundles (name_xx[_YY].properties), Maven metadata (META-INF/maven/) and node_modules are NOT read; include_all=true reads them too. Skipped files are counted per class in the index item (`skipped`) and in partial_reasons."""
    p = Path(path)
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file")
    xmlsafe.REVEAL[0] = bool(reveal_secrets)
    set_reveal_keys(reveal_keys)
    try:
        return _run(p, path, member, kind, include_libs, reveal_secrets, int(budget), bool(include_all))
    finally:
        xmlsafe.REVEAL[0] = False
        set_reveal_keys("")


def _run(p, path, member, kind, include_libs, reveal, budget, include_all=False):
    if p.read_bytes()[:4] != b"PK\x03\x04" and not zipfile.is_zipfile(p):
        raise ToolError("wrong_input_type", f"{path} is not a zip-based archive (WAR/EAR/JAR)")
    w = Walker(str(p))
    files, srcs, beans_by_file, imports, phlocs, bad, index = [], {}, {}, [], [], [], []
    skipped, skip_ex, pissues = {}, {}, []
    b0, k0 = xmlsafe.MASKED[0], len(xmlsafe.MASKED_KEYS)

    def src(key, value, vpath, line, via, rk=None):
        srcs.setdefault(key, []).append({"file": vpath, "line": line, "value": mask(rk or key, value), "via": via})
    for vpath, zf, info, depth in w.walk():
        rel = vpath.rpartition("!/")[2]
        cont = vpath.rpartition("!/")[0]
        lib = bool(re.search(r"(^|/)(WEB-INF/lib|lib|APP-INF/lib)/", cont + "/"))
        low = rel.lower()
        if low.endswith(".class") or not low.endswith(TEXT_EXT):
            continue
        why = ("maven_metadata" if "META-INF/maven/" in rel else "node_modules" if SKIP_DIR.search(rel) else "i18n_bundle" if I18N.search(low.rsplit("/", 1)[-1]) else
               "library_jar_resource" if lib and not include_libs else None)
        if why and not (include_all and why != "library_jar_resource"):
            if not member or member in vpath:
                skipped[why] = skipped.get(why, 0) + 1
                skip_ex.setdefault(why, vpath)
            continue
        if member and member not in vpath:
            continue
        data = w.read(zf, info, 4 << 20)
        if data is None:
            index.append({"file": vpath, "type": "unread", "size": info.file_size})
            continue
        text, dinfo = decode_text(data, low, truncated=len(data) >= 4 << 20)
        textdecode.log(vpath, dinfo)
        entry = {"file": vpath, "size": len(data)}
        if low.endswith(".properties"):
            kv = _props(text, pissues)
            entry.update(type="properties", entries=[{"key": k, "value": mask(k, v), "line": n} for k, v, n in kv])      # key path = the property key itself
            for k, v, n in kv:
                src(k, v, vpath, n, "properties")
        elif low.endswith((".xml", ".xmi", ".tld", ".xsd", ".wsdl")):
            try:
                root, info_ = parse_xml(data, vpath)
            except Refused as e:
                bad.append({"file": vpath, "error": str(e)[:160]})
                index.append({"file": vpath, "type": "unparsed"})
                continue
            ln = {id(e): l for e, l in zip((e for e in root.iter() if isinstance(e.tag, str)), _lines(text))}
            tags = {e.tag for e in root.iter() if isinstance(e.tag, str)}
            nb = [e for e in root.iter() if e.tag == "bean"]
            if root.tag == "beans" or (nb and root.tag in ("beans", "blueprint", "objects")):
                bs = _bean_file(root, ln, vpath, src, imports, phlocs)
                beans_by_file[vpath] = bs
                entry.update(type="beans", root=root.tag, beans=len(bs), line=ln.get(id(root)))
            elif root.tag == "Context" or (root.tag == "Resource" and "auth" in root.attrib):
                ents, par = [], {c: p for p in root.iter() for c in p}
                for e in root.iter():
                    if e.tag in ("Resource", "Environment", "Parameter", "ResourceLink", "Manager", "Valve"):
                        pk = _kp_of(par.get(e), par) if par.get(e) is not None else ""
                        ak = _attr_keys(pk, e.tag, e.attrib)
                        a = {k: mask(ak[k], v) for k, v in e.attrib.items()}
                        ents.append({"element": e.tag, "line": ln.get(id(e)), **a})
                        if e.tag in ("Environment", "Parameter") and "name" in e.attrib:
                            src(e.attrib["name"], e.attrib.get("value", ""), vpath, ln.get(id(e)), "context.xml " + e.tag, ak.get("value"))
                entry.update(type="context", root=root.tag, entries=ents, attributes={k: mask(f"{root.tag}@{k}", v) for k, v in root.attrib.items()})
            else:
                flat = [{"path": pth, "key": kp_, "value": mask(kp_, v), "line": l} for pth, v, l, kp_ in _walk_xml(root, ln, "/" + root.tag)]
                flat += [{"path": f"/{root.tag}/@{a}", "key": f"{root.tag}@{a}", "value": mask(f"{root.tag}@{a}", v), "line": ln.get(id(root))} for a, v in root.attrib.items()]
                entry.update(type="xml", root=root.tag, entries=flat[:600], entries_total=len(flat))
                if root.tag == "web-app":
                    for e in root.iter("context-param"):
                        k, v = e.findtext("param-name"), e.findtext("param-value")
                        if k:
                            src(k.strip(), (v or "").strip(), vpath, ln.get(id(e)), "web.xml context-param", f"web-app/context-param/{k.strip()}")
                    entry["type"] = "xml (web.xml)"
        elif low.endswith(CONF_TEXT):
            from .trackb_config import parse_config
            try:
                cents, cfmt, _p = parse_config(Path(low.rsplit("/", 1)[-1]), text)
            except Exception as ex:       # noqa - an unreadable config falls back to the text view
                cents, cfmt = [], f"unparsed ({type(ex).__name__})"
            lines = text.splitlines()
            entry.update(type="config", format=cfmt, entries=[{"key": k, "value": mask(k, v), "line": n} for n, k, v in cents[:600] if isinstance(v, str)], entries_total=len(cents), lines=len(lines))      # key path = config_read's; no raw text view (its in-text keys have no path, so reveal_keys could not be exact)
        else:
            lines = text.splitlines()
            entry.update(type="text", lines=len(lines), head=[mask("", l)[:200] for l in lines[:30]], partial=len(lines) > 30)
        index.append({k: entry[k] for k in ("file", "type", "size") if k in entry})
        files.append(entry)
    # imports chain + placeholder configurers
    names = {f["file"].rsplit("/", 1)[-1] for f in files}
    for i in imports:
        i["resolved"] = any(f["file"].endswith(i["resource"].split(":")[-1].lstrip("/")) for f in files)
    order = {}
    for pl in phlocs:
        for j, loc in enumerate(pl["locations"]):
            loc2 = loc.split(":", 1)[-1].lstrip("/")
            pl.setdefault("resolved_locations", []).append({"location": loc, "file": next((f["file"] for f in files if f["file"].endswith(loc2)), None)})
            order[loc2] = j
    eff, conflicts = {}, 0
    for k, vs in sorted(srcs.items()):
        distinct = {v["value"] for v in vs}
        row = {"key": k, "sources": vs}
        if len(distinct) == 1:
            row["effective"] = vs[0]["value"]
        else:
            ranked = [(order.get(next((q for q in order if v["file"].endswith(q)), ""), -1), i, v) for i, v in enumerate(vs)]
            if phlocs and all(r[0] >= 0 for r in ranked):
                row["effective"] = max(ranked)[2]["value"]
                row["precedence"] = "placeholder-configurer locations list order shown in the XML (later location wins, Spring PropertiesLoaderSupport semantics)"
            else:
                row.update(effective=None, conflict=True, note="several sources define this key with different values and the archive does not show which wins")
                conflicts += 1
        eff[k] = row.get("effective")
        eff_row = row
        srcs[k] = eff_row
    table = {k: v for k, v in eff.items() if v is not None}
    unresolved = []
    for vp, bs in beans_by_file.items():
        for b in bs:
            def res(x, where):
                if isinstance(x, str) and "${" in x:
                    r, u = _resolve(x, table)
                    unresolved.extend({"bean": b["id"], "placeholder": q, "file": vp} for q in u)
                    return {"raw": x, "resolved": r, **({"unresolved": u} if u else {})}
                if isinstance(x, dict):
                    return {a: res(c, where) for a, c in x.items()}
                if isinstance(x, list):
                    return [res(c, where) for c in x]
                return x
            if "properties" in b:
                b["properties"] = res(b["properties"], "p")
            if "constructor_args" in b:
                b["constructor_args"] = res(b["constructor_args"], "c")
    items = [{"kind": "index", "archive": p.name, "files": index, "skipped": {k: {"count": v, "first": skip_ex[k]} for k, v in skipped.items()}, "imports": imports, "placeholder_configurers": phlocs, "unparsed": bad}]
    for f in files:
        t = f["type"].split()[0]
        if kind and kind not in (t, f["type"]):
            continue
        if t == "beans":
            f = {**f, "beans": beans_by_file[f["file"]]}
        items.append({"kind": t, **f})
    if not kind or kind in ("effective", "properties"):
        items.append({"kind": "effective_values", "keys": len(srcs), "conflicts": conflicts, "values": [v for v in srcs.values() if isinstance(v, dict)], "unresolved_placeholders": unresolved})
    nm = xmlsafe.MASKED[0] - b0
    dec, dlim, dreasons = textdecode.summarize(textdecode.take_log())
    return make_evidence("archive_resources", engine={"name": "lite-archive-resources", "version": "1"}, input_path=path, command=["zipfile (in memory)", "defusedxml"],
                         params={"member": member, "kind": kind, "include_libs": include_libs, "include_all": include_all, "reveal_secrets": bool(reveal)},
                         summary=f"{p.name}: {len(files)} resource files, {len(srcs)} config keys, {conflicts} conflicting keys, {len(unresolved)} unresolved placeholders" + (f", {nm} credential values masked" if nm else ""),
                         items=items, limitations=["text resources only: .class files are never read; nested library jars need include_libs, i18n bundles/Maven metadata/node_modules need include_all (the counts of what was left out are in the index item `skipped`)",
                                                   "placeholder resolution covers ${key[:default]} against properties files, context.xml Environment/Parameter and web.xml context-params; system properties, JNDI and environment variables are not known: such placeholders are listed as unresolved",
                                                   "XML line numbers are start-tag lines; XML parsed with entities/external references refused", *w.notes, *dlim,
                                                   "reveal_secrets=true: no value masked" if reveal else "credential-like keys masked (java_descriptors masking rule)"],
                         partial=bool(w.notes or bad), data=with_masked(dec), partial_reasons=dreasons + [f"archive_resources.skipped.{k}: {v} file(s) not read (first: {skip_ex[k]}); " + ("pass include_libs=true" if k == "library_jar_resource" else "pass include_all=true") for k, v in skipped.items()] + [f"archive_resources.properties: {x}" for x in pissues[:10]] + [f"archive_resources.{f['file']}: kept {len(f['entries'])} of {f['entries_total']} XML entries" for f in files if f.get("entries_total", 0) > len(f.get("entries") or [])], unknown=[], budget=budget)
