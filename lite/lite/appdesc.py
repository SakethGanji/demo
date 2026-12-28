"""WebSphere / WebLogic descriptor readers and Java annotation-value reader for java_descriptors."""
from __future__ import annotations
import re, struct
from .xmlsafe import mask, tx, txs

LEAF_KEYS = re.compile(r"pool|capacity|max-beans|initial-beans|connection-factory|destination|jndi|datasource|data-source|timeout|shrink|login-timeout|statement-cache", re.I)
COOKIE_KEYS = re.compile(r"cookie|session|timeout|secure|http-?only", re.I)


def _name(e):
    return e.get("name") or tx(e, "role-name") or e.get("role") or (e.find("role").get("href", "").rsplit("#", 1)[-1] if e.find("role") is not None else None)


def _members(e):
    """Principals bound to one role element: <user name/>, <group name/>, <special-subject type/>, <principal-name>, xmi users/groups/specialSubjects."""
    users = [c.get("name") for c in e if c.tag in ("user", "users") and c.get("name")]
    groups = [c.get("name") for c in e if c.tag in ("group", "groups") and c.get("name")]
    special = [c.get("type") or c.get("name") for c in e if c.tag in ("special-subject", "specialSubjects")]
    return {k: [x for x in v if x] for k, v in (("users", users), ("groups", groups), ("special_subjects", special),
                                               ("principals", txs(e, "principal-name"))) if any(v)}


def p_appserver(r):
    """Structured reading of ibm-web-ext/ibm-web-bnd/ibm-application-bnd (xml and xmi) and weblogic*.xml."""
    out, roles, ds, session, pool = {}, {}, [], {}, {}
    for e in r.iter():
        if not isinstance(e.tag, str):
            continue
        t = e.tag
        if t in ("context-root",) or (t in ("WebAppExtension", "WebAppBinding") and e.get("contextRoot")):
            out.setdefault("context_root", e.get("uri") or e.get("contextRoot") or (e.text or "").strip() or None)
        elif t in ("security-role", "security-role-assignment") or (t == "authorizations" and e.find("role") is not None):
            m = _members(e)
            n = _name(e)
            if n and m:
                roles.setdefault(n, {}).update({k: sorted(set(roles.get(n, {}).get(k, []) + v)) for k, v in m.items()})
        elif t in ("resource-ref", "resource-description", "resRefBindings", "resource-env-description", "ejb-ref", "res-env-ref"):
            nm = e.get("name") or (e.find("bindingResourceRef").get("href", "").rsplit("#", 1)[-1] if e.find("bindingResourceRef") is not None else None) or tx(e, "res-ref-name") or tx(e, "res-env-ref-name") or tx(e, "ejb-ref-name")
            b = e.get("binding-name") or e.get("jndiName") or tx(e, "jndi-name")
            if b or nm:
                ds.append({k: v for k, v in (("ref", nm), ("binding", b)) if v})
        elif t == "application-param":
            out.setdefault("application_params", {})[tx(e, "param-name")] = mask(tx(e, "param-name"), tx(e, "param-value"))
        elif t == "realm-name":
            out["realm"] = (e.text or "").strip()
        elif t in ("cookie", "cookieConfig", "session-descriptor", "session-management", "sessionManagement", "tuningParams", "invalidationTimeout"):
            session.update({k: mask(k, v) for k, v in e.attrib.items() if COOKIE_KEYS.search(k) or t in ("cookie", "cookieConfig")})
            session.update({c.tag: (c.text or "").strip() for c in e if len(c) == 0 and c.text and c.text.strip() and COOKIE_KEYS.search(c.tag)})
        elif t in ("pool", "jdbc-connection-pool-params", "message-driven-descriptor", "connection-pool-params") or (t.endswith("pool-params")):
            pool.update({c.tag: mask(c.tag, (c.text or "").strip()) for c in e.iter() if len(c) == 0 and c.text and c.text.strip() and LEAF_KEYS.search(c.tag)})
    if r.tag in ("weblogic-ejb-jar", "ejb-jar-bnd", "EJBJarBinding"):
        for b in r.iter("weblogic-enterprise-bean"):
            for d in b.iter("message-driven-descriptor"):
                pool.setdefault("beans", {})[tx(b, "ejb-name")] = {c.tag: (c.text or "").strip() for c in d.iter() if len(c) == 0 and c.text and c.text.strip() and LEAF_KEYS.search(c.tag)}
    for k, v in (("security_role_bindings", roles), ("session_cookie", session), ("resource_bindings", ds), ("pool_settings", pool)):
        if v:
            out[k] = v
    return out


# ---------------------------------------------------------------- Java annotation values (RuntimeVisible/InvisibleAnnotations)
def read_annotations(b: bytes, pool):
    """[{target, annotation, values}] for javax/jakarta annotations of one class, its fields and methods. Never raises on malformed input beyond struct/Index errors."""
    u = lambda i: pool.get(i, ("", ""))[1]
    pos = [pool[0][1]]

    def rd(n):
        v = int.from_bytes(b[pos[0]:pos[0] + n], "big")
        pos[0] += n
        return v

    def elem():
        t = chr(b[pos[0]]); pos[0] += 1
        if t in "BCDFIJSZ":
            v = pool.get(rd(2), ("", None))[1]
            return bool(v) if t == "Z" else v
        if t == "s":
            return u(rd(2))
        if t == "e":
            rd(2); return u(rd(2))
        if t == "c":
            return u(rd(2))
        if t == "@":
            return ann()
        if t == "[":
            return [elem() for _ in range(rd(2))]
        raise ValueError("bad element tag")

    def ann():
        ty = u(rd(2))
        vals = {u(rd(2)): elem() for _ in range(rd(2))}
        return {"@": ty[1:-1].replace("/", "."), **vals}

    def clean(a):
        """Flatten nested ActivationConfigProperty entries to {propertyName: value} with secrets masked."""
        def f(v):
            if isinstance(v, dict) and v.get("@", "").endswith("ActivationConfigProperty"):
                return {"__kv": (v.get("propertyName"), mask(v.get("propertyName"), v.get("propertyValue")))}
            if isinstance(v, list):
                items = [f(x) for x in v]
                if items and all(isinstance(x, dict) and "__kv" in x for x in items):
                    return dict(x["__kv"] for x in items)
                return items
            if isinstance(v, dict):
                return {k: (mask(k, x) if isinstance(x, str) else f(x)) for k, x in v.items() if k != "@"}
            return v
        return {k: (mask(k, v) if isinstance(v, str) else f(v)) for k, v in a.items() if k != "@"}

    def attrs(target, out):
        for _ in range(rd(2)):
            nm, ln = u(rd(2)), rd(4)
            end = pos[0] + ln
            if nm in ("RuntimeVisibleAnnotations", "RuntimeInvisibleAnnotations"):
                for _ in range(rd(2)):
                    a = ann()
                    if a["@"].startswith(("javax.", "jakarta.")):
                        out.append({"target": target, "annotation": a["@"], "values": clean(a)})
            pos[0] = end

    out = []
    try:
        pos[0] += 6
        n = rd(2)
        pos[0] += 2 * n
        for kind in ("field", "method"):
            for _ in range(rd(2)):
                rd(2); nm = u(rd(2)); rd(2)
                attrs(f"{kind}:{nm}", out)
        attrs("class", out)
    except (IndexError, ValueError, struct.error, KeyError):
        pass
    return out
