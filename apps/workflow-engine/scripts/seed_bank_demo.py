"""A small demo bank database and the two connections the bots' runnable use cases need.

Creates the Postgres database ``bank_demo`` on the local server (dropped and rebuilt on every run) with:
  bank.wires           40 payments, some stuck past the settlement window
  bank.conversations   about 4,000 closed support conversations over 8 weeks; the share with no resolution code
                       rises sharply in the last three weeks, most on WhatsApp
and adds to the project a read-only connection ``bank`` and a writable one ``bank_rw``.

    python3 scripts/seed_bank_demo.py [engine base url] [project]

Demo data only. The database name is fixed so this can never touch another database.
"""

from __future__ import annotations

import os
import sys

import httpx
import psycopg2

DB = "bank_demo"
HOST, PORT = os.environ.get("WORKFLOW_DB_HOST", "localhost"), int(os.environ.get("WORKFLOW_DB_PORT", "5432"))
USER, PASSWORD = os.environ.get("WORKFLOW_DB_USER", "workflow"), os.environ.get("WORKFLOW_DB_PASSWORD", "workflow")

SQL = """
CREATE SCHEMA bank;
CREATE TABLE bank.wires (wire_id TEXT PRIMARY KEY, amount NUMERIC NOT NULL, status TEXT NOT NULL, created_at TIMESTAMP NOT NULL);
INSERT INTO bank.wires
SELECT 'W' || lpad(g::text, 4, '0'),
       (ARRAY[18, 42, 75, 120, 260, 480, 950, 2400])[1 + g % 8],
       CASE WHEN g % 5 = 0 THEN 'stuck' WHEN g % 7 = 0 THEN 'returned' ELSE 'sent' END,
       now() - make_interval(hours => 6 + g * 7)
FROM generate_series(1, 40) g;

CREATE TABLE bank.conversations (id BIGSERIAL PRIMARY KEY, channel TEXT NOT NULL, status TEXT NOT NULL,
                                 closed_by TEXT NOT NULL, resolution_code TEXT, closed_at TIMESTAMP NOT NULL);
INSERT INTO bank.conversations (channel, status, closed_by, resolution_code, closed_at)
SELECT ch, 'closed', CASE WHEN g % 6 = 0 THEN 'bot' ELSE 'agent' END,
       CASE WHEN random() < (CASE WHEN age_days <= 20 THEN (CASE ch WHEN 'whatsapp' THEN 0.78 WHEN 'chat' THEN 0.58 ELSE 0.41 END)
                                  ELSE 0.20 END)
            THEN NULL ELSE (ARRAY['resolved', 'refund', 'escalated', 'duplicate'])[1 + g % 4] END,
       now() - make_interval(days => age_days, hours => g % 24)
FROM (SELECT g, (ARRAY['whatsapp', 'chat', 'email'])[1 + g % 3] AS ch, (g % 56) AS age_days FROM generate_series(1, 4000) g) x;
"""


def main() -> None:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api"
    project = sys.argv[2] if len(sys.argv) > 2 else "default"
    admin = psycopg2.connect(host=HOST, port=PORT, user=USER, password=PASSWORD, dbname="postgres")
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{DB}" WITH (FORCE)')
        cur.execute(f'CREATE DATABASE "{DB}"')
    admin.close()
    c = psycopg2.connect(host=HOST, port=PORT, user=USER, password=PASSWORD, dbname=DB)
    with c.cursor() as cur:
        cur.execute("SELECT setseed(0.42)")
        cur.execute(SQL)
    c.commit()
    c.close()
    url = f"postgresql://{USER}:{PASSWORD}@{HOST}:{PORT}/{DB}"
    with httpx.Client(base_url=base, timeout=30) as api:
        have = {x["name"]: x["id"] for x in api.get(f"/projects/{project}/connections").json()}
        for name, readonly in (("bank", True), ("bank_rw", False)):
            if name in have:  # replaced, so it always points at the database just built
                api.delete(f"/projects/{project}/connections/{have[name]}").raise_for_status()
            r = api.post(f"/projects/{project}/connections", json={"name": name, "kind": "postgres", "url": url, "readonly": readonly})
            r.raise_for_status()
            print(f"connection {name}: {'read-only' if readonly else 'writable'}")
    print(f"database {DB}: rebuilt")


if __name__ == "__main__":
    main()
