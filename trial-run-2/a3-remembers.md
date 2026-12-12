# a3-remembers

## Reply
254 payments failed on Thursday 10 Dec 2026 (out of 2,359, about 10.8%).

That uses your usual rules: rejected plus failed in processing as one number, test rows excluded, by booking date. Detail: 145 rejected, 109 failed in processing. That is in line with a normal weekday (Fri 11 Dec: 227; Tue 8 Dec: 254). I took "Thursday" as the most recent one, 10 Dec.

## Debrief
Steps: about 4 tool calls. Search of notes hit on the first grep; the right table (opx_instr) and the team's definitions were already noted, so no exploring.
Notes used: payments_where_to_find.md, a2-team_definitions_failed_test_booking_date.md (told rules), a2-friday_11_dec_failed_vs_normal_fridays.md (comparison context), failed_payments_week_2026-12-07_spike.md (confirmed 10 Dec back to normal). channel_failure_rates note matched the grep but I did not open it.
Kept script: scripts/a2-failed_by_booking_date.py. I RE-RAN it unchanged (it printed 10 Dec: 2,359 rows, 145 RJT, 109 FLD, 254 failed). I also wrote a tiny new throwaway check (runs/a3-remembers/chk.py) as a second way: same 254; by crt_ts also 254; including tests it would be 258.
Easy: everything. Unsure: "Thursday" assumed to be 10 Dec (most recent); the script's output is long, I just grepped the needed rows.
Playbook helped: look at notes first, re-run kept code, second-way check. Nothing missing.
Saved: a3-thursday_10_dec_failed_count.md in context (small finished-work note); no new scripts needed.

## Steps
```
1 | grep | search notes for failed/thursday
2 | code.run | re-run kept script a2-failed_by_booking_date.py => (pending)
 => 254 failed on Thu 10 Dec (145 RJT + 109 FLD) of 2,359; matches via direct query
```
