"""Conversion ledger: SQLite units with a state machine, claim-to-evidence links, an unknown registry and a hash-chained append-only event log.
discovered -> analyzed -> specified -> rewritten -> verified -> reviewed -> approved   (plus blocked / waived, reversible only by reopen()).
Preconditions are enforced here, in code: `verified` needs a difftest report reference whose reproduced ratio >= threshold and no UNRESOLVED/DIVERGENT unclassified;
`reviewed` needs a reviewer; `approved` needs a named reviewer string (second reviewer if the unit has a risk tag in SECOND_SIGNOFF). Every change appends an event
whose hash covers the previous event: verify_chain() detects edits, deletions and reordering."""
from __future__ import annotations
import hashlib, json, os, sqlite3, time
from pathlib import Path

STATES = ["discovered", "analyzed", "specified", "rewritten", "verified", "reviewed", "approved"]
SECOND_SIGNOFF = {"money", "auth", "data-migration"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS units(name TEXT PRIMARY KEY, state TEXT NOT NULL, risk TEXT NOT NULL DEFAULT '[]', info TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'active', status_reason TEXT);
CREATE TABLE IF NOT EXISTS claims(id INTEGER PRIMARY KEY, unit TEXT, text TEXT, evidence TEXT, confidence TEXT);
CREATE TABLE IF NOT EXISTS unknowns(id INTEGER PRIMARY KEY, unit TEXT, text TEXT, status TEXT DEFAULT 'open', resolution TEXT);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, ts TEXT, kind TEXT, unit TEXT, payload TEXT, prev TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS reports(unit TEXT, ref TEXT, reproduced INTEGER, total INTEGER, unresolved INTEGER, divergent INTEGER, sha TEXT);
"""


class LedgerError(Exception):
    pass


def default_path():
    return str(Path(os.environ.get("LITE_HOME", os.path.expanduser("~/.cache/rea-lite"))) / "ledger.db")


class Ledger:
    def __init__(self, path=None):
        self.path = path or default_path()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(SCHEMA)

    # -- event log
    def _event(self, kind, unit, payload):
        last = self.db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        prev = last[0] if last else "0" * 64
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        pj = json.dumps(payload, sort_keys=True)
        h = hashlib.sha256(f"{prev}|{ts}|{kind}|{unit}|{pj}".encode()).hexdigest()
        self.db.execute("INSERT INTO events(ts,kind,unit,payload,prev,hash) VALUES(?,?,?,?,?,?)", (ts, kind, unit, pj, prev, h))

    def verify_chain(self):
        """-> (ok, first bad seq or None)"""
        prev = "0" * 64
        for seq, ts, kind, unit, pj, p, h in self.db.execute("SELECT seq,ts,kind,unit,payload,prev,hash FROM events ORDER BY seq"):
            if p != prev or hashlib.sha256(f"{prev}|{ts}|{kind}|{unit}|{pj}".encode()).hexdigest() != h:
                return False, seq
            prev = h
        return True, None

    # -- units
    def add_unit(self, name, risk=(), info=None):
        if self.db.execute("SELECT 1 FROM units WHERE name=?", (name,)).fetchone():
            raise LedgerError(f"unit exists: {name}")
        self.db.execute("INSERT INTO units(name,state,risk,info) VALUES(?,?,?,?)", (name, "discovered", json.dumps(sorted(risk)), json.dumps(info or {})))
        self._event("add_unit", name, {"risk": sorted(risk)})
        self.db.commit()

    def _unit(self, name):
        r = self.db.execute("SELECT state,risk,info,status FROM units WHERE name=?", (name,)).fetchone()
        if not r:
            raise LedgerError(f"no such unit: {name}")
        return r[0], set(json.loads(r[1])), json.loads(r[2]), r[3]

    def add_claim(self, unit, text, evidence, confidence="medium"):
        self._unit(unit)
        if not evidence:
            raise LedgerError("a claim needs an evidence id or tool call (no claim without evidence)")
        self.db.execute("INSERT INTO claims(unit,text,evidence,confidence) VALUES(?,?,?,?)", (unit, text, evidence, confidence))
        self._event("claim", unit, {"text": text[:200], "evidence": evidence, "confidence": confidence})
        self.db.commit()

    def add_unknown(self, unit, text):
        self._unit(unit)
        cur = self.db.execute("INSERT INTO unknowns(unit,text) VALUES(?,?)", (unit, text))
        self._event("unknown", unit, {"id": cur.lastrowid, "text": text[:200]})
        self.db.commit()
        return cur.lastrowid

    def resolve_unknown(self, uid, resolution):
        if not self.db.execute("UPDATE unknowns SET status='resolved',resolution=? WHERE id=? AND status='open'", (resolution, uid)).rowcount:
            raise LedgerError(f"no open unknown #{uid}")
        self._event("unknown_resolved", None, {"id": uid, "resolution": resolution[:200]})
        self.db.commit()

    def attach_report(self, unit, report_path):
        """Attach a difftest JSON report (its counts are read from the file and hashed: the ledger stores numbers, not trust)."""
        self._unit(unit)
        raw = Path(report_path).read_bytes()
        d = json.loads(raw)
        c = d["counts"]
        sha = hashlib.sha256(raw).hexdigest()
        self.db.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?)", (unit, str(report_path), d["reproduced"], d["total"], c["UNRESOLVED"], c["DIVERGENT"], sha))
        self._event("report", unit, {"ref": str(report_path), "sha256": sha, "reproduced": d["reproduced"], "total": d["total"], "divergent": c["DIVERGENT"], "unresolved": c["UNRESOLVED"]})
        self.db.commit()

    def advance(self, unit, to, reviewer=None, threshold=1.0, classified_ok=False, note=""):
        state, risk, info, status = self._unit(unit)
        if status != "active":
            raise LedgerError(f"unit is {status}: reopen first")
        if to not in STATES or STATES.index(to) != STATES.index(state) + 1:
            raise LedgerError(f"illegal transition {state} -> {to} (only the next state is allowed)")
        if to == "verified":
            r = self.db.execute("SELECT reproduced,total,unresolved,divergent,ref FROM reports WHERE unit=? ORDER BY rowid DESC LIMIT 1", (unit,)).fetchone()
            if not r:
                raise LedgerError("verified needs a difftest report reference (attach_report first)")
            repro, total, unres, div, ref = r
            if total == 0 or repro / total < threshold:
                raise LedgerError(f"verified needs reproduced/total >= {threshold}: got {repro}/{total}")
            if (div or unres) and not classified_ok:
                raise LedgerError(f"report has {div} divergent and {unres} unresolved cases; classify them (classified_ok=true) or fix")
        if to in ("reviewed", "approved"):
            if not reviewer or not str(reviewer).strip():
                raise LedgerError(f"{to} needs a named reviewer")
            if to == "approved":
                rv = self._reviewers(unit)
                if not rv:
                    raise LedgerError("approved needs a prior reviewed event by a reviewer")
                if risk & SECOND_SIGNOFF and len(set(rv) | {reviewer}) < 2:
                    raise LedgerError(f"risk {sorted(risk & SECOND_SIGNOFF)} needs a second, different signer")
        if to == "approved" and self.db.execute("SELECT 1 FROM unknowns WHERE unit=? AND status='open'", (unit,)).fetchone():
            raise LedgerError("approved with open unknowns: resolve or waive them")
        self.db.execute("UPDATE units SET state=? WHERE name=?", (to, unit))
        self._event("advance", unit, {"from": state, "to": to, "reviewer": reviewer, "note": note[:200]})
        self.db.commit()

    def _reviewers(self, unit):
        return [json.loads(p)["reviewer"] for (p,) in self.db.execute("SELECT payload FROM events WHERE unit=? AND kind='advance'", (unit,)) if json.loads(p).get("reviewer")]

    def set_status(self, unit, status, reason, by=None):
        if status not in ("active", "blocked", "waived"):
            raise LedgerError("status must be active|blocked|waived")
        if status != "active" and not reason:
            raise LedgerError("blocked/waived needs a reason")
        if status == "waived" and not by:
            raise LedgerError("waived needs a named person")
        self._unit(unit)
        self.db.execute("UPDATE units SET status=?,status_reason=? WHERE name=?", (status, reason, unit))
        self._event("status", unit, {"status": status, "reason": reason[:200], "by": by})
        self.db.commit()

    def status(self):
        per = {s: 0 for s in STATES}
        for st, n in self.db.execute("SELECT state,COUNT(*) FROM units WHERE status='active' GROUP BY state"):
            per[st] = n
        other = dict(self.db.execute("SELECT status,COUNT(*) FROM units WHERE status!='active' GROUP BY status").fetchall())
        unk = [{"id": i, "unit": u, "text": t} for i, u, t in self.db.execute("SELECT id,unit,text FROM unknowns WHERE status='open'")]
        ok, bad = self.verify_chain()
        n = self.db.execute("SELECT COUNT(*) FROM units").fetchone()[0]
        return {"units": n, "per_state": per, "blocked_or_waived": other, "open_unknowns": unk, "claims": self.db.execute("SELECT COUNT(*) FROM claims").fetchone()[0],
                "events": self.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], "chain_ok": ok, "chain_first_bad_seq": bad,
                "done": bool(n) and per["approved"] + other.get("waived", 0) == n and not unk}


def ledger(op="status", path=None, unit=None, to=None, text=None, evidence=None, confidence="medium", risk=None, report=None, reviewer=None, threshold="1.0", classified_ok=None,
           reason=None, by=None, uid=None, state=None):
    """Conversion ledger (SQLite + hash-chained events). op=status|add_unit|advance|claim|unknown|resolve_unknown|attach_report|set_status|verify_chain. Preconditions are enforced
    (verified needs a difftest report >= threshold; approved needs a named reviewer, no open unknowns). path=ledger db (default LITE_HOME/ledger.db). risk=comma tags (money,auth,data-migration need two signers)."""
    from lite.common import make_evidence
    L = Ledger(path)
    try:
        if op == "add_unit":
            L.add_unit(unit, [r for r in (risk or "").split(",") if r])
        elif op == "advance":
            L.advance(unit, to, reviewer, float(threshold), str(classified_ok).lower() in ("1", "true", "yes"), text or "")
        elif op == "claim":
            L.add_claim(unit, text, evidence, confidence)
        elif op == "unknown":
            uid = L.add_unknown(unit, text)
        elif op == "resolve_unknown":
            L.resolve_unknown(int(uid), text or "")
        elif op == "attach_report":
            L.attach_report(unit, report)
        elif op == "set_status":
            L.set_status(unit, state, reason or "", by)
        elif op not in ("status", "verify_chain"):
            raise LedgerError("unknown op " + str(op))
    except LedgerError as e:
        return make_evidence("ledger", engine="ledger", params={"op": op, "unit": unit}, summary=f"REFUSED: {e}", data={"refused": True, "reason": str(e)})
    st = L.status()
    return make_evidence("ledger", engine="ledger", params={"op": op, "unit": unit}, summary=f"{st['units']} units; per state {st['per_state']}; {len(st['open_unknowns'])} open unknowns; chain_ok={st['chain_ok']}",
                         data=st, limitations=["claims are only as good as the evidence ids attached; the ledger checks presence, not truth"])
