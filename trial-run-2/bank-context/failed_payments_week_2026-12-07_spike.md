Failed payments jump week of 7 Dec 2026 - cause: one API batch rejected on 9 Dec
Finding: weekly rejected (RJT) 729 -> 2,619 (week 30 Nov vs week 7 Dec). Failed-in-processing (FLD) flat 513 -> 488.
Cause: btch_id=1, 1,900 rows (txn_id 55201-57100), all created 2026-12-09 14:10, channel API, all RJT with reason AC04 (closed account), ~1.6M total, 1,424 customers (RTL/SME/CRP mix), no test rows. No returns in opx_rvsl, lifecycle only RCV,VAL,ERR.
Excluding that batch, RJT 729 vs 719 and FLD 513 vs 488: normal. Daily 10 and 11 Dec back to normal (~4% FLD, ~6% RJT).
Not known: why an API batch hit closed accounts (stale account list? customer-side?). Source: opx_instr. See payments_where_to_find.
