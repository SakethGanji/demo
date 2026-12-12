# The note the first notebook left (attached to the second)

Where to find payments (one row per payment instruction) - use opx_instr
Right table: opx_instr (61,900 rows, one row = one payment instruction, txn_id unique), crt_ts 2026-11-09 to 2026-12-11. Columns: txn_id, crt_ts, val_dt, bk_dt, amt, ccy, sts_cd, chnl_cd, cust_id, btch_id (null unless a bulk batch), tst_ind (Y=test), rsn_cd.
Look-up tables: cd_sts (STL settled, RJT rejected by us before sending, FLD failed in processing, PND, CXL), cd_rsn, cd_chnl; pty_mstr (cust_id -> seg_cd, name). opx_instr_lc = lifecycle events per txn; opx_rvsl = returns after settlement (not a failure status).
"Failed" is ambiguous: FLD (failed in processing) vs RJT (rejected). Show both. Weekends have no rows.
Look-alikes that are WRONG: pay_txn (same layout but dates Nov 2025, an old copy), pay_fail_smry (9 daily counts Nov 2025, stale), payments_v1 (empty), pmt_hdr (only 10-11 Dec 2026, 5,300 rows for 4,800 ids = duplicates, subset of opx_instr), the ~150 tables like acct_bal/gl_txn/aml_txn (20 rows each, filler, no payments).
