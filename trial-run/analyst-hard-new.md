# analyst-hard-new

## Reply
**Short answer: it is one bulk batch of rejections on Wed 9 Dec, and it is not still going on.**

Which "failed" do you mean? There are two statuses:
- **Rejected by us before sending (RJT)** went from 729 (week of 30 Nov) to 2,619 (week of 7 Dec). This is the jump.
- **Failed in processing (FLD)** barely moved: 513 to 488.

What drove it: 1,900 payments in a single bulk batch (batch 1) on the corporate API channel, all created at 14:10 on 9 Dec. Every one was rejected with reason AC04, closed account. They total about 1.6M across 1,424 customers, and none are test records. Leave that batch out and rejections are flat (729 vs 719), so nothing else changed.

Still going on? No. 10 and 11 Dec are back to normal, around 4% failed and 6% rejected of about 2,400 payments a day. I found no second batch.

I could not tell from the data why the batch hit closed accounts. A stale account list on the sender's side is my guess, and I have not checked it. I counted by creation date, weekdays only, as the data has no weekend rows.

## Debrief
Steps: about 8 logged tool calls, plus 2 notes saved. Right table found on try 1 of the real analysis (after one full-catalogue listing); about 4 minutes of work.

Tables looked at, in order:
1. All ~160 tables (name, row count, columns) in one listing. About 150 are filler (acct_*, aml_*, gl_*, ... 20 rows each, generic columns); I ruled them out from the listing by size and column names, not one by one.
2. cd_sts / cd_rsn / cd_chnl: code lists, right and useful.
3. pay_fail_smry: WRONG. Only 9 daily counts, dated Nov 2025. Stale summary.
4. payments_v1: WRONG. 0 rows.
5. pay_txn: WRONG. Same layout as opx_instr, but dates are Nov 2025 and rows match opx_instr one for one. An old copy a year behind.
6. pmt_hdr: WRONG (partial). Only 10-11 Dec 2026, 5,300 rows for 4,800 ids (duplicates), every id also in opx_instr. Would have missed the spike entirely.
7. opx_instr: RIGHT. 61,900 unique txn_ids, Nov-Dec 2026, includes the spike.
8. opx_instr_lc (lifecycle events), opx_rvsl (post-settlement returns), pty_mstr (customers): supporting. Used to confirm the batch had ERR events, no returns, and a normal customer mix.

Easy: the layout trap (three tables with identical columns) was spotted by date range and distinct-count checks. Code tables gave plain meanings.
Struggle: "failed" is ambiguous (FLD vs RJT). The spike is only in RJT, so I led with that and showed both. I wrote the notes late (after the analysis) rather than the instant I found the table; the playbook says do it immediately.
Unsure: the root cause of the batch; whether the person counts RJT as "failed"; I did not check customer-level overlap with known closed accounts (no account table found).
Playbook: the "look-alikes" and "show both readings" advice helped. Missing: nothing serious.
Saved to context/hard_bank: payments_where_to_find.md, failed_payments_week_2026-12-07_spike.md.

## Steps
```
1 | Bash | read brief/playbooks, made folders => ok
2 | code.run | list all tables w/ rowcount, cols => see
3 | sql.run | peek code tables, small tables, candidates => 
4 | => pay_txn=2025 copy, pay_fail_smry=Nov2025, payments_v1 empty, pmt_hdr 2 days w/ dup ids, opx_instr Nov-Dec 2026 main
5 | code.run | daily FLD/RJT; spike is RJT on 12-09 => dig dims
6 | code.run | batch 1 profile, opx_rvsl trend, lifecycle => 
7 | sql.run | batch window/custs => 
8 | remember | wrote 2 notes => ok
```
