"""java_descriptors: read Java EE / framework deployment descriptors out of EAR/WAR/JAR (nested, in memory, bounded)."""
from __future__ import annotations
import re, struct, zipfile
from pathlib import Path
from .archive import Walker
from .common import ToolError, canon, make_evidence
from .managed import _const_pool
from . import textdecode
from .textdecode import decode_text
from . import xmlsafe
from .appdesc import p_appserver, read_annotations
from .masking import set_reveal_keys, with_masked
from .xmlsafe import MASKED, MASKED_KEYS, SECRET_RULE, Refused, mask, params, parse_xml, rows, tx, txs

JDBC_SEG = {"jdbc", "datasource", "driver", "drivername", "driverclassname", "url", "jndi", "jndiname", "host", "hostname", "port", "user", "username", "password", "pwd", "passwd", "ldap", "smtp", "dialect", "database", "db", "connection"}
I18N = re.compile(r"(messages|resources|labels|bundle|validationmessages)[_.]|_[a-z]{2}(_[A-Za-z]{2})?\.properties$", re.I)
VENDOR_KEYS = re.compile(r"jndi|url|driver|user|pass|data-?source|binding|context-root|virtual-host|security-domain|principal|role|ref-name|ejb-name", re.I)
INTEREST = re.compile(r"DataSource|ConnectionFactory|SessionFactory|EntityManager|TransactionManager|JndiObject|JdbcTemplate|Ldap|JavaMail|ConnectionPool|Pooled|Jms|Hibernate", re.I)
ANNOT = [(lbl, [b"L" + p.encode() + b"/" + s.encode() + b";" for p in pk]) for lbl, pk, s in [
    ("WebServlet", ("javax", "jakarta"), "servlet/annotation/WebServlet"), ("WebFilter", ("javax", "jakarta"), "servlet/annotation/WebFilter"),
    ("WebListener", ("javax", "jakarta"), "servlet/annotation/WebListener"), ("Stateless", ("javax", "jakarta"), "ejb/Stateless"),
    ("Stateful", ("javax", "jakarta"), "ejb/Stateful"), ("Singleton", ("javax", "jakarta"), "ejb/Singleton"),
    ("MessageDriven", ("javax", "jakarta"), "ejb/MessageDriven"), ("Entity", ("javax", "jakarta"), "persistence/Entity"),
    ("JAXRS-Path", ("javax", "jakarta"), "ws/rs/Path"), ("WebService", ("javax", "jakarta"), "jws/WebService"),
    ("SpringController", ("org",), "springframework/stereotype/Controller"),
    ("SpringRestController", ("org",), "springframework/web/bind/annotation/RestController")]]


def _flat(e, keys):
    """Leaf children + attributes of e as a dict, if any key matches `keys` (generic reader for vendor descriptors)."""
    d = {c.tag: mask(c.tag, c.text.strip()) for c in e if len(c) == 0 and c.text and c.text.strip()}
    d.update({k: mask(k, v) for k, v in e.attrib.items()})
    return d if any(keys.search(k) for k in d) else None


def p_vendor(r):
    recs, seen = [], set()
    for e in r.iter():
        d = _flat(e, VENDOR_KEYS) if isinstance(e.tag, str) else None
        if d and (e.tag, str(d)) not in seen:
            seen.add((e.tag, str(d)))
            recs.append({"tag": e.tag, **dict(list(d.items())[:8])})
    return {"records": recs}


def p_web(r):
    um = {}
    for m in r.findall("servlet-mapping"):
        um.setdefault(tx(m, "servlet-name"), []).extend(txs(m, "url-pattern"))
    fm = {}
    for m in r.findall("filter-mapping"):
        fm.setdefault(tx(m, "filter-name"), []).extend(txs(m, "url-pattern") + ["servlet:" + s for s in txs(m, "servlet-name")])
    sc = [{"resources": [{"name": tx(w, "web-resource-name"), "urls": txs(w, "url-pattern"), "methods": txs(w, "http-method")}
                         for w in c.findall("web-resource-collection")],
           "roles": txs(c, "auth-constraint/role-name"), "denies_all": c.find("auth-constraint") is not None and not txs(c, "auth-constraint/role-name"),
           "transport": tx(c, "user-data-constraint/transport-guarantee")} for c in r.findall("security-constraint")]
    return {"version": r.get("version"), "display_name": tx(r, "display-name"),
            "servlets": [{"name": tx(s, "servlet-name"), "class": tx(s, "servlet-class"), "jsp": tx(s, "jsp-file"),
                          "urls": um.get(tx(s, "servlet-name"), []), "init": params(s, "init-param")} for s in r.findall("servlet")],
            "filters": [{"name": tx(f, "filter-name"), "class": tx(f, "filter-class"), "mappings": fm.get(tx(f, "filter-name"), []),
                         "init": params(f, "init-param")} for f in r.findall("filter")],
            "listeners": txs(r, "listener/listener-class"), "context_params": params(r, "context-param"),
            "session_timeout_min": tx(r, "session-config/session-timeout"), "welcome_files": txs(r, "welcome-file-list/welcome-file"),
            "security_constraints": sc, "security_roles": txs(r, "security-role/role-name"),
            "login_config": {"method": tx(r, "login-config/auth-method"), "realm": tx(r, "login-config/realm-name"),
                             "form_page": tx(r, "login-config/form-login-config/form-login-page")} if r.find("login-config") is not None else None,
            "resource_refs": rows(r, "resource-ref", ("res-ref-name", "res-type", "res-auth", "res-sharing-scope")),
            "resource_env_refs": rows(r, "resource-env-ref", ("resource-env-ref-name", "resource-env-ref-type")),
            "env_entries": rows(r, "env-entry", ("env-entry-name", "env-entry-type", "env-entry-value")),
            "ejb_refs": rows(r, "ejb-ref", ("ejb-ref-name", "ejb-ref-type", "remote", "ejb-link")) + rows(r, "ejb-local-ref", ("ejb-ref-name", "local", "ejb-link")),
            "data_sources": rows(r, "data-source", ("name", "class-name", "url", "user", "password")),
            "error_pages": rows(r, "error-page", ("error-code", "exception-type", "location")),
            "other": {t: len(r.findall(t)) for t in ("jsp-config", "mime-mapping", "distributable", "message-destination-ref") if r.findall(t)}}


def p_ejb(r):
    beans, notes = [], []
    eb = r.find("enterprise-beans")
    for b in (eb if eb is not None else []):
        d = {"name": tx(b, "ejb-name"), "kind": b.tag, "class": tx(b, "ejb-class") or tx(b, "ejb-class-name"),
             "session_type": tx(b, "session-type"), "tx_type": tx(b, "transaction-type"), "messaging_type": tx(b, "messaging-type"),
             "persistence_type": tx(b, "persistence-type"), "run_as": tx(b, "security-identity/run-as/role-name"),
             "interfaces": [x for t in ("remote", "local", "business-remote", "business-local", "home", "local-home") for x in txs(b, t)],
             "destination": params(b, "activation-config/activation-config-property", "activation-config-property-name", "activation-config-property-value"),
             "resource_refs": txs(b, "resource-ref/res-ref-name"), "ejb_refs": txs(b, "ejb-ref/ejb-ref-name") + txs(b, "ejb-local-ref/ejb-ref-name"),
             "env_entries": [{k: v for k, v in x.items()} for x in rows(b, "env-entry", ("env-entry-name", "env-entry-value"))]}
        beans.append({k: v for k, v in d.items() if v})
    ad = r.find("assembly-descriptor")
    ctx = [{"ejbs": sorted({x for x in txs(c, "method/ejb-name")}), "methods": txs(c, "method/method-name"), "attribute": tx(c, "trans-attribute")}
           for c in (ad.findall("container-transaction") if ad is not None else [])]
    for b in beans:
        if b.get("tx_type") == "Bean" and any(b["name"] in c["ejbs"] for c in ctx):
            notes.append(f"{b['name']} is bean-managed (transaction-type Bean) but has a container-transaction entry: contradictory configuration")
    return {"version": r.get("version"), "beans": beans, "container_transactions": ctx, "notes": notes,
            "method_permissions": [{"roles": txs(m, "role-name"), "ejbs": sorted(set(txs(m, "method/ejb-name"))), "methods": txs(m, "method/method-name"),
                                    "unchecked": m.find("unchecked") is not None} for m in (ad.findall("method-permission") if ad is not None else [])],
            "security_roles": txs(r, "assembly-descriptor/security-role/role-name")}


def p_ear(r):
    mods = []
    for m in r.findall("module"):
        for kind in ("web", "ejb", "java", "connector"):
            c = m.find(kind)
            if c is not None:
                mods.append({"type": kind, "uri": tx(m, f"{kind}/{kind}-uri") or (c.text or "").strip() or tx(m, f"{kind}/web-uri"),
                             "context_root": tx(m, "web/context-root"), "alt_dd": tx(m, "alt-dd")})
    return {"version": r.get("version"), "display_name": tx(r, "display-name"), "modules": mods, "library_directory": tx(r, "library-directory"),
            "security_roles": txs(r, "security-role/role-name"), "data_sources": rows(r, "data-source", ("name", "class-name", "url", "user", "password"))}


def p_persistence(r):
    return {"version": r.get("version"), "units": [{"name": u.get("name"), "tx_type": u.get("transaction-type"), "provider": tx(u, "provider"),
            "jta_ds": tx(u, "jta-data-source"), "non_jta_ds": tx(u, "non-jta-data-source"), "classes": txs(u, "class"),
            "mapping_files": txs(u, "mapping-file"), "properties": params(u, "properties/property", "name", "value", attr=True)} for u in r.findall("persistence-unit")]}


def p_hcfg(r):
    sf = r.find("session-factory")
    sf = sf if sf is not None else r
    return {"factory": sf.get("name"), "properties": {p.get("name"): mask(p.get("name"), (p.text or "").strip()) for p in sf.findall("property")},
            "mappings": [m.get("resource") or m.get("class") or m.get("package") for m in sf.findall("mapping")]}


def p_hbm(r):
    out = []
    for c in r.iter():
        if c.tag in ("class", "joined-subclass", "subclass", "union-subclass"):
            idc = c.find("id") if c.find("id") is not None else c.find("composite-id")
            out.append({"entity": c.get("name") or c.get("entity-name"), "table": c.get("table"), "extends": c.get("extends"),
                        "id": {"name": idc.get("name"), "column": idc.get("column") or tx(idc, "column/name") or (idc.find("column").get("name") if idc.find("column") is not None else None),
                                "generator": idc.find("generator").get("class") if idc.find("generator") is not None else None} if idc is not None else None,
                        "properties": [f"{p.get('name')}" + (f"->{p.get('column')}" if p.get("column") else "") for p in c if p.tag in ("property", "many-to-one", "set", "bag", "list", "one-to-one")][:40]})
    return {"package": r.get("package"), "classes": out}


def p_spring(r):
    beans, hot, extra = [], [], {"imports": [], "jndi_lookups": [], "component_scan": [], "placeholders": []}
    hot_ids = set()
    for b in r.iter("bean"):
        cls, bid = b.get("class"), b.get("id") or b.get("name")
        beans.append(f"{bid}: {cls or 'parent=' + str(b.get('parent'))}" if bid else str(cls))
        if cls and INTEREST.search(cls) or (bid and re.search(r"dataSource", bid, re.I)) or b.get("parent") in hot_ids:
            hot_ids.add(bid)
            props = {p.get("name"): mask(p.get("name"), p.get("value") or (p.get("ref") and "ref:" + p.get("ref")) or tx(p, "value") or tx(p, "ref/bean")) for p in b.findall("property")}
            props.update({f"ctor{i}": mask("", a.get("value") or a.get("ref")) for i, a in enumerate(b.findall("constructor-arg"))})
            hot.append({"id": bid, "class": cls, "props": {k: v for k, v in props.items() if v}})
    for e in r.iter():
        t = e.tag
        if t == "import":
            extra["imports"].append(e.get("resource"))
        elif t == "jndi-lookup":
            extra["jndi_lookups"].append({"id": e.get("id"), "jndi_name": e.get("jndi-name")})
        elif t == "component-scan":
            extra["component_scan"].append(e.get("base-package"))
        elif t == "property-placeholder":
            extra["placeholders"].append(e.get("location"))
        elif t in ("embedded-database", "annotation-driven", "annotation-config", "transaction-manager"):
            extra.setdefault("config_elements", []).append(t)
    return {"bean_count": len(beans), "datasource_and_infra_beans": hot, **{k: v for k, v in extra.items() if v}, "beans": beans}


def p_log(r):
    tags = ("Console", "File", "RollingFile", "RollingRandomAccessFile", "JDBC", "Socket", "Syslog", "SMTP", "Kafka") if r.tag == "Configuration" else ("appender",)
    apps = [{"name": a.get("name"), "class": a.get("class") or a.tag,
             "params": {**{x.get("name"): mask(x.get("name"), x.get("value")) for x in a.iter("param") if x.get("name")},
                        **{k: mask(k, v) for k, v in a.attrib.items() if k in ("fileName", "filePattern", "target", "url", "user", "password")},
                        **{c.tag: mask(c.tag, (c.text or "").strip()) for c in a.iter() if len(c) == 0 and c.text and c.text.strip() and c.tag in ("file", "fileNamePattern", "target", "pattern", "url", "user", "password", "driverClass")}}}
            for a in r.iter() if a.tag in tags]
    logs = [{"name": l.get("name") or "ROOT", "level": l.get("level") or (l.find("level").get("value") if l.find("level") is not None else None),
             "appenders": [x.get("ref") for x in l if x.get("ref")]} for l in r.iter() if l.tag in ("logger", "Logger", "category", "root", "Root")]
    return {"appenders": apps, "loggers": logs}


def p_struts(r):
    if r.tag == "struts":   # Struts 2
        return {"constants": {c.get("name"): c.get("value") for c in r.findall("constant")}, "includes": [i.get("file") for i in r.findall("include")],
                "packages": [{"name": p.get("name"), "namespace": p.get("namespace"), "extends": p.get("extends")} for p in r.findall("package")],
                "actions": [{"package": p.get("name"), "name": a.get("name"), "class": a.get("class"), "method": a.get("method"),
                             "results": {x.get("name") or "success": (x.text or "").strip() for x in a.findall("result")}} for p in r.findall("package") for a in p.findall("action")]}
    g = lambda e, *ks: {k: e.get(k) for k in ks if e.get(k)}
    return {"data_sources": [{**g(d, "type", "key"), **params(d, "set-property", "property", "value", attr=True)} for d in r.iter("data-source")],
            "form_beans": [g(f, "name", "type") for f in r.iter("form-bean")], "global_forwards": [g(f, "name", "path") for f in r.findall("global-forwards/forward")],
            "actions": [{**g(a, "path", "type", "name", "scope", "validate", "parameter", "input", "forward"),
                         "forwards": {f.get("name"): f.get("path") for f in a.findall("forward")}} for a in r.iter("action")],
            "plug_ins": [{"class": p.get("className"), **params(p, "set-property", "property", "value", attr=True)} for p in r.iter("plug-in")],
            "message_resources": [m.get("parameter") for m in r.iter("message-resources")]}


def p_faces(r):
    return {"managed_beans": [{"name": tx(b, "managed-bean-name"), "class": tx(b, "managed-bean-class"), "scope": tx(b, "managed-bean-scope")} for b in r.findall("managed-bean")],
            "navigation_rules": len(r.findall("navigation-rule"))}


def p_cdi(r):
    return {"discovery_mode": r.get("bean-discovery-mode"), "alternatives": txs(r, "alternatives/class"), "interceptors": txs(r, "interceptors/class")}


def p_app(r):
    d = {**p_appserver(r), "records": p_vendor(r)["records"]}
    return d if d["records"] else {k: v for k, v in d.items() if k != "records"}


ROOTS = {"web-app": ("web", p_web), "web-fragment": ("web-fragment", p_web), "ejb-jar": ("ejb", p_ejb), "application": ("ear", p_ear),
         "persistence": ("persistence", p_persistence), "hibernate-configuration": ("hibernate-cfg", p_hcfg), "hibernate-mapping": ("hibernate-hbm", p_hbm),
         "struts-config": ("struts1", p_struts), "struts": ("struts2", p_struts), "faces-config": ("jsf", p_faces),
         "Configuration": ("log4j2", p_log), "weblogic-web-app": ("weblogic-web", p_app), "weblogic-ejb-jar": ("weblogic-ejb", p_app),
         "weblogic-application": ("weblogic-app", p_app), "web-ext": ("ibm-web-ext", p_app), "jboss-web": ("jboss-web", p_vendor), "jboss": ("jboss-ejb", p_vendor),
         "jboss-app": ("jboss-app", p_vendor), "jboss-deployment-structure": ("jboss-deployment", p_vendor), "jboss-ejb3": ("jboss-ejb3", p_vendor),
         "web-bnd": ("ibm-web-bnd", p_app), "WebAppBinding": ("ibm-web-bnd", p_app), "WebAppExtension": ("ibm-web-ext", p_app),
         "ejb-jar-bnd": ("ibm-ejb-bnd", p_app), "EJBJarBinding": ("ibm-ejb-bnd", p_app), "application-bnd": ("ibm-app-bnd", p_app),
         "ApplicationBinding": ("ibm-app-bnd", p_app), "web-app-bnd": ("ibm-web-bnd", p_app), "Context": ("tomcat-context", p_vendor), "Server": ("tomcat-server", p_vendor),
         "openejb-jar": ("openejb", p_vendor), "ejb-jar-ext": ("ibm-ejb-ext", p_vendor), "entity-mappings": ("jpa-orm", lambda r: {
             "entities": [{"class": e.get("class"), "table": e.find("table").get("name") if e.find("table") is not None else None} for e in r.findall("entity")]})}


def classify(root, info):
    t = root.tag
    if "geronimo" in "".join(info["namespaces"]) or "openejb" in "".join(info["namespaces"]):
        return ("geronimo-openejb", p_vendor)
    if t == "beans":
        return ("spring", p_spring) if any("springframework" in u for u in info["namespaces"]) else ("cdi-beans", p_cdi)
    if t == "configuration":
        if any("jakarta.apache.org/log4j" in u for u in info["namespaces"]) or root.find("appender") is not None or root.find("logger") is not None:
            return ("log4j-or-logback", p_log)
        return ("hibernate-cfg", p_hcfg) if root.find("session-factory") is not None else None
    return ROOTS.get(t) or (("vendor-web", p_vendor) if t.endswith("web-app") and t != "web-app" else None) or (("geronimo", p_vendor) if "geronimo" in "".join(info["namespaces"]) else None)


def scan_props(data, path):
    out = {}
    text, dinfo = decode_text(data[:200000], str(path), truncated=len(data) > 200000)
    textdecode.log(str(path), dinfo)
    for ln in text.splitlines():
        m = re.match(r"\s*([\w.\-]+)\s*[=:]\s*(.*)", ln)
        if m and JDBC_SEG & set(re.split(r"[._\-]|(?<=[a-z])(?=[A-Z])", m.group(1).lower())) and " " not in m.group(2).strip() and len(out) < 25:
            out[m.group(1)] = mask(m.group(1), m.group(2).strip()[:200])
    return out


def _split(item, cap=3000):
    """Items must stay pageable: while an item is over `cap` bytes, its largest list/dict field moves into size-bounded continuation items."""
    extra = []
    while len(canon(item)) > cap:
        k = max((k for k, v in item.items() if isinstance(v, (list, dict)) and len(v) > 1), key=lambda k: len(canon(item[k])), default=None)
        if not k:
            break
        v, vals = item[k], list(item[k].items()) if isinstance(item[k], dict) else item[k]
        item[k] = f"{len(v)} entries, see following items"
        chunk, size = [], 0
        for x in vals + [None]:
            if x is None or (chunk and size + len(canon(x)) > cap):
                extra.append({"file": item["file"], "kind": item["kind"], "part": k, "values": dict(chunk) if isinstance(v, dict) else chunk})
                chunk, size = [], 0
            if x is not None:
                chunk.append(x)
                size += len(canon(x))
    return [item, *extra]


def _mod_type(rel_names, container):
    if any(n.startswith("WEB-INF/") for n in rel_names):
        return "WAR"
    if "META-INF/application.xml" in rel_names:
        return "EAR"
    if "META-INF/ejb-jar.xml" in rel_names or any(n.endswith("ejb-jar.xml") for n in rel_names):
        return "EJB-JAR"
    return "JAR"


def java_descriptors(path, kind=None, member=None, include_libs=False, reveal_secrets=False, reveal_keys=""):
    """Java EE / framework descriptors from EAR/WAR/JAR (nested archives opened in memory under depth/size/entry limits): web.xml, ejb-jar.xml,
    application.xml, vendor bindings (WebSphere/WebLogic/JBoss), persistence.xml, Spring, Hibernate, log4j, Struts. kind/member filter the output.
    WebSphere (ibm-web-ext/bnd, ibm-application-bnd; xml+xmi) and WebLogic (weblogic*.xml) descriptors yield context root, role->principal bindings, session cookie, resource bindings, pool settings.
    javax/jakarta annotation values (@MessageDriven activationConfig, @Resource, @TransactionAttribute, @Schedule ...) are read from class files.
    reveal_secrets=true is an explicit opt-in that returns masked passwords in clear text; the default masks them."""
    xmlsafe.REVEAL[0] = bool(reveal_secrets)
    set_reveal_keys(reveal_keys)
    try:
        return _java_descriptors(path, kind, member, include_libs, reveal_secrets)
    finally:
        xmlsafe.REVEAL[0] = False
        set_reveal_keys("")


def _java_descriptors(path, kind, member, include_libs, reveal_secrets):
    p = Path(path)
    if not p.is_file():
        raise ToolError("input_not_found", f"{path} is not a readable file")
    w = Walker(str(p)) if (zipfile.is_zipfile(p) or p.read_bytes()[:4] == b"PK\x03\x04") else None
    if w is None and p.suffix.lower() != ".xml":
        raise ToolError("wrong_input_type", f"{path} is neither a zip-based archive nor an .xml descriptor")
    mods, items, annot, skipped, nxml, nprops, nclass = {}, [], {}, [], 0, 0, 0
    errors, seen, dups, avals = 0, set(), [], []
    before, k0 = MASKED[0], len(MASKED_KEYS)

    def handle(vpath, data):
        nonlocal errors
        try:
            root, info = parse_xml(data, vpath)
        except Refused as e:
            errors += 1
            return {"file": vpath, "kind": "unparsed", "error": str(e)}
        c = classify(root, info)
        if not c:
            skipped.append(f"{vpath} <{root.tag}>")
            return None
        b = MASKED[0]
        d = {"file": vpath, "kind": c[0], "root": root.tag, **({"doctype": info["doctype"]} if "doctype" in info else {}),
             **({"note": info["note"]} if "note" in info else {}), **c[1](root)}
        if MASKED[0] > b:
            d["contains_credential"] = True
        return d

    if w is None:
        d = handle(p.name, p.read_bytes()[:(4 << 20) + 1])
        items = _split(d) if d else []
    else:
        for vpath, zf, info, depth in w.walk():
            if vpath in seen:
                dups.append(vpath)
                continue
            seen.add(vpath)
            cont, _, rel = vpath.rpartition("!/")
            m = mods.setdefault(cont or p.name, {"names": [], "classes": 0, "nested": []})
            m["names"].append(rel)
            lib = bool(re.search(r"(^|/)(WEB-INF/lib|lib|APP-INF/lib)/", cont + "/"))
            low = rel.lower()
            if rel.endswith(".class"):
                m["classes"] += 1
                if not lib and nclass < 4000:
                    nclass += 1
                    data = w.read(zf, info, 1 << 20) or b""
                    if (b"Ljavax/" in data or b"Ljakarta/" in data) and len(avals) < 300:
                        try:
                            avals += [{"class": vpath.rsplit("!/", 1)[-1], **a} for a in read_annotations(data, _const_pool(data))]
                        except (ValueError, struct.error, IndexError):
                            pass
                    for lbl, pats in ANNOT:
                        if any(x in data for x in pats):
                            annot.setdefault(lbl, []).append(vpath.rsplit("!/", 1)[-1])
            elif low.endswith((".xml", ".xmi")) and "META-INF/maven/" not in rel and (include_libs or not lib or rel.rsplit("/", 1)[-1] in ("persistence.xml", "ejb-jar.xml")) \
                    and nxml < 800 and (not member or member in vpath):
                if info.file_size > (4 << 20):
                    items.append({"file": vpath, "kind": "unparsed", "error": f"refused: XML is {info.file_size >> 10} KB, over the 4 MB limit"})
                    errors += 1
                    continue
                nxml += 1
                data = w.read(zf, info)
                d = handle(vpath, data) if data else None
                if d:
                    items += _split(d)
            elif low.endswith(".properties") and not lib and nprops < 60 and info.file_size < 200000 and "META-INF/maven/" not in rel and not I18N.search(rel.rsplit("/", 1)[-1]):
                data = w.read(zf, info)
                kv = scan_props(data, vpath) if data else {}
                if kv:
                    nprops += 1
                    items.append({"file": vpath, "kind": "properties", "relevant_keys": kv})
        if nxml >= 800:
            w.note("800 XML files parsed: remaining XML files not examined")
    bad = [i for i in items if i["kind"] == "unparsed"]
    items = [i for i in items if i["kind"] != "unparsed"]
    if dups:
        w.note(f"{len(dups)} duplicate zip entries ignored (only the first of each name is examined), e.g. {dups[0]}")
    if avals:
        items += _split({"file": p.name, "kind": "annotations", "annotated": avals[:300]})
    if kind:
        items = [i for i in items if kind.lower() in i["kind"].lower()]
    if bad:   # one grouped item: hostile/malformed/entity-bearing XML is reported, never expanded
        items.append({"file": "(multiple)", "kind": "unparsed", "count": len(bad), "by_reason": {k: sum(1 for b in bad if b["error"].split(":")[0] + ":" + b["error"].split(":")[1][:40] == k) for k in {b["error"].split(":")[0] + ":" + b["error"].split(":")[1][:40] for b in bad}},
                      "files": [{"file": b["file"], "error": b["error"][:140]} for b in bad[:8]]})
    structure = [{"archive": c, "type": _mod_type(m["names"], c), "entries": len(m["names"]), "classes": m["classes"],
                  "library": bool(re.search(r"(^|/)(WEB-INF/lib|lib|APP-INF/lib)/", c + "/"))} for c, m in mods.items()]
    for i in items:   # application.xml says which nested archive is a web/ejb/client module
        for m in (i.get("modules") if i.get("kind") == "ear" else None) or []:
            for s_ in structure:
                if m.get("uri") and (s_["archive"] == m["uri"] or s_["archive"].endswith("!/" + m["uri"])):
                    s_["declared_in_application_xml"] = m["type"]
    libs = [s for s in structure if s["library"]]
    head = {"file": p.name, "kind": "structure", "modules": [s for s in structure if not s["library"]][:60],
            "libraries": f"{len(libs)} library jars ({sum(s['classes'] for s in libs)} classes); not parsed for descriptors except persistence.xml/ejb-jar.xml",
            "annotations": {k: {"count": len(v), "classes": v[:6]} for k, v in annot.items()}, "unclassified_xml": len(skipped), "unclassified_examples": skipped[:6]}
    cnt = {}
    for i in items:
        cnt[i["kind"]] = cnt.get(i["kind"], 0) + 1
    notes = (w.notes if w else [])
    caps = [f"java_descriptors.{n}: scan stopped after {c} {what}" for n, c, what, v in (("classes", 4000, "non-library classes (annotation scan)", nclass), ("annotations", 300, "annotation records", len(avals)), ("xml", 800, "XML files", nxml), ("properties", 60, "properties files", nprops)) if v >= c]
    lim = ["annotation values are read for javax/jakarta annotations on classes, fields and methods of non-library classes (capped at 300); annotations of WEB-INF/lib jars and Spring annotations are listed by name only",
           "vendor descriptors (WebSphere/WebLogic/JBoss/Geronimo/OpenEJB/Tomcat context) are harvested generically as key/value records, not validated against a schema",
           "XML is parsed with entity declarations and external references refused and DTDs never loaded; files that trigger this are reported as 'unparsed' items",
           ("MASKING RULE (reveal_secrets=false): " + SECRET_RULE + ". Masked in this run: " + (", ".join(sorted(set(MASKED_KEYS[k0:]))) or "nothing")) if not reveal_secrets else "reveal_secrets=true: no value masked",
           f"{errors} descriptor(s) could not be parsed" if errors else None, *notes]
    items = [head, *items]
    mc = MASKED[0] > before
    dec, dlim, dreasons = textdecode.summarize(textdecode.take_log())
    lim = [*lim, *dlim]
    return make_evidence("java_descriptors", engine={"name": "lite-descriptors", "version": "1", "xml": "defusedxml/expat"}, input_path=path,
                         command=["zipfile (in memory)", "defusedxml.fromstring"], params={"kind": kind, "member": member, "include_libs": include_libs, "reveal_secrets": bool(reveal_secrets)},
                         summary=f"{head['modules'][0]['type'] if head['modules'] else 'file'} {p.name}: {len(head['modules'])} modules, descriptors parsed: "
                                 + (", ".join(f"{k} x{v}" for k, v in sorted(cnt.items())) or "none") + (" ; reveal_secrets ON: credentials in clear text" if reveal_secrets else " ; credentials masked" if mc else ""),
                         items=items, limitations=[x for x in lim if x], partial=bool(notes or errors or caps), partial_reasons=[*caps, *dreasons], data=with_masked(dec), unknown=[])
