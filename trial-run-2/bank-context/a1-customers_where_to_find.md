Where to find customers and segments (customer count, activity, typical payment size)
[noticed]
Customers: pty_mstr (3,000 rows, one row = one customer, cust_id unique): seg_cd RTL 2,122, SME 600, CRP 278; nm is just "Customer N". Every opx_instr cust_id matches it (no orphans).
Activity = payments in opx_instr (see payments_where_to_find), joined on cust_id; filter tst_ind='N' (1,122 test rows). No separate "customer activity" table was looked for beyond that.
Month 12 Nov-11 Dec 2026 (crt_ts, last data 11 Dec): 53,707 real instructions; ALL 3,000 customers have at least one, so "active customers" does not tell segments apart: use payments per customer (about 18 in each segment).
Amounts are mixed EUR 80% / USD 15% / GBP 5%: never add across ccy. Median ~400, mean ~825 in every ccy and segment (right-skewed, max 63,814). Segments look almost identical in size of payment.
API batch 1 (9 Dec, 1,900 rows, all rejected) hits 1,424 customers in all segments; barely moves medians.
Chart code: runs/a1-flexible/an2.py (matplotlib needed pip install).
