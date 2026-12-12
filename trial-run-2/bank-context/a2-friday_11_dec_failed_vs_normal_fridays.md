Was Friday 11 Dec 2026 worse than a normal Friday for failed payments? No - normal, slightly better
[noticed]
opx_instr, failed=RJT+FLD, tst_ind='N', by bk_dt (team rules, see a2-team_definitions...). Fri 11 Dec: 227 of 2,365 = 9.6%. Prior 4 Fridays (13,20,27 Nov, 4 Dec): 217-253 a day, avg 241.75, 10.3% pooled (9.3-10.7%).
Daily failed rate is steady ~9-11% on every weekday; only Wed 9 Dec is off (50.1%, API batch 1, see failed_payments_week_2026-12-07_spike). bk_dt equals date(crt_ts) on 11 Dec, so date choice made no difference there.
Reusable query: select bk_dt,count(*),sum(sts_cd in('RJT','FLD')) from opx_instr where tst_ind='N' group by bk_dt.
