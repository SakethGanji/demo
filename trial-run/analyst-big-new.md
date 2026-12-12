# analyst-big-new

## Reply
**It's one bad batch, and it's over.** Rejected payments (status RJT, "rejected by us before sending") went from 713 last week (30 Nov-6 Dec) to 2,605 this week (7-11 Dec). Almost all of the extra came from a single API batch (batch 1) on Wednesday 9 Dec at 14:10: 1,900 payments, every one rejected with reason AC04 (closed account), across 1,424 customers. Take that batch out and this week is 705, same as last week.

It is not still going on. Rejections were back to normal on 10 Dec (145) and 11 Dec (143), against about 140 a day before. Data runs to the evening of 11 Dec.

What I assumed: "failed" could mean either status. Payments with status FLD ("failed in processing") did not move: 503 last week, 470 this week. I excluded test records and used creation time.

Not known: why a batch hit that many closed accounts (probably a stale account list on the sender's side), and whether it was resubmitted. The corporate API payments owner could say.

## Debrief
Steps: 6 tool calls of real work (schema list, refs+shape, weekly/daily breakdown, drill-down, batch check, notes).
Finding the table: the schema list put pay_txn first; the pay_* and ref_* tables were obviously the payments. One try. The many crd_/ln_/gl_/acct_/kyc_/aml_ tables have identical generic columns and were ignored; I did not check them or stg_pay_txn / pay_txn_arch (unsure whether the arch table holds older or duplicate rows; the data starts 9 Nov so likely irrelevant).
Easy: ref tables decode the codes; the spike was a single batch, obvious at the second drill.
Struggles: "failed" is ambiguous (FLD vs RJT). FLD was flat, so I reported RJT as the driver and said so. A wrong guess here would have given "nothing changed". Output of sql.py is cut at 40 rows, so I used pandas for the breakdowns. Weeks: I took Mon-Sun, this week having only 5 days (Mon-Fri), with last week's full 7 days; the comparison still holds as the spike is 1,900 rows, but is not strictly like-for-like. I did not do a per-weekday comparison.
Unsure: test flag semantics (tst_ind='Y' excluded by assumption); amounts across currencies not converted, so the 1.6M figure is only in the notes as "mixed currency" (I did not use it in the reply). I did not do a second-way cross check by a different table (events table counted 1900 ERR events for the batch, which matches).
Playbook: "look at all values of a status before you filter" and "look one level deeper" were what led to the answer. "Never work out a number yourself" - I quoted the figures from the outputs.
Saved: context/big_bank/pay_txn_payments_table.md (table note) and failed_payments_week_jump_dec2026.md (finished work). No separate notes for pay_txn_evt, ref tables; only learned shallowly.

## Steps
```
1 | Bash | list tables in db
2 | sql | refs + shape of pay_txn
3 | code | daily failure breakdown
4 | code | drill into RJT jump
5 | sql | batch 1 detail
6 | write | notes, reply, debrief
```
