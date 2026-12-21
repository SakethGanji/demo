"""mdbtools (GPL, subprocess only): Access (.mdb/.accdb) table list, schema and bounded row export."""
import csv, io
from ..wrapfw import Spec, register, lines

def _tables(r, ctx):
    t = [x for x in r.stdout.split("\n") if x.strip()]
    return {"summary": f"{len(t)} user tables", "items": [{"table": x.strip()} for x in t]}

def _schema(r, ctx):
    body = [l for l in lines(r.stdout) if not l.startswith("--")]
    return {"summary": f"schema: {sum(l.upper().startswith('CREATE TABLE') for l in body)} tables", "text": "\n".join(body)}

def _export(r, ctx):
    rows = list(csv.reader(io.StringIO(r.stdout)))
    lim = int(ctx.get("limit") or 50)
    items = [dict(zip(rows[0], row)) for row in rows[1:1 + lim]] if rows else []
    return {"summary": f"{ctx['table']}: {max(0, len(rows) - 1)} rows, {len(items)} returned; columns {rows[0] if rows else []}", "items": items,
            "limitations": ["row data may contain customer PII: it is stored in the evidence file on disk"] + ([f"capped at {lim} rows"] if len(rows) - 1 > lim else [])}

K = dict(kinds=("mdb",), license="GPL-2.0+ (utilities) / LGPL (libmdb)", license_note="GPL utilities: subprocess only, never linked",
         version_argv=("--version",), version_re=r"mdbtools v(\d+\.\d+\.\d+)", timeout=60, mem_mb=1024, install_hint="apt install mdbtools")
register(Spec("mdb_tables", "mdb-tables", ["-1", "{input}"], _tables, **K))
register(Spec("mdb_schema", "mdb-schema", ["{input}"], _schema, **K))
register(Spec("mdb_export", "mdb-export", ["{input}", "{table}"], _export, **K))
