# analyst-hard-attached

## Reply
Worst channel over the last two weeks (30 Nov to 11 Dec, test rows excluded): API, at 50.7% failed (48.4% rejected + 2.4% failed in processing). But that is almost entirely one bad batch on 9 Dec (1,900 payments rejected for closed accounts, already known). Without it, API is 10.2%, and Branch is worst at 11.3% (small volume, 1,183 payments). Web 10.3%, Mobile 9.9%, File 9.9%.

Mobile has got slightly better: 10.3% failed in the week of 30 Nov, 9.6% in the week of 7 Dec (rejected 6.4% -> 5.8%, failed-in-processing 3.9% -> 3.8%). A small move on ~4,100 payments a week, so "a bit better, basically steady".

Assumed: "failed" = rejected (RJT) + failed in processing (FLD); "last two weeks" = the two working weeks to Fri 11 Dec (weekends have no rows); rate = share of payment instructions created.

## Debrief
Steps: 3 tool calls of substance (read notes, one query for cd_chnl/channels, one script) plus writing.
Finding the table: took zero tries; notes (payments_where_to_find) named opx_instr, its columns, the FLD vs RJT ambiguity and the look-alikes. The spike note explained the API batch immediately, so I knew to show API with and without it.
Easy: everything. Weekend gap noted in the notes, which shaped the window.
Unsure: whether the person wants RJT counted as "failed" (shown both split). Branch's lead is on small volume; I did not test significance. Mobile change is small, not tested statistically.
Playbook: "use attached work first" and "show both readings" helped. Nothing missing.
Tables looked at, in order: 1) opx_instr (from notes), 2) cd_chnl (from notes, look-up). Nothing hunted for. I did not open any table the notes warned against (pay_txn, pay_fail_smry, payments_v1, pmt_hdr untouched).
Note: batch_id=1 filter came from the spike note; I did not re-verify its 1,900 rows, but API's 64.8% rejected in w7Dec is consistent.
Saved to context: channel failure-rate note.

## Steps
```
1 | sql.run | check cd_chnl and distinct chnl/sts in opx_instr
2 | code.run | failure rate by channel, two weeks and per week, with/without batch 1, excl test
3 | write | reply, debrief, context notes
```
