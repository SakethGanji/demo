# a2-taught

## Reply
No. Friday 11 Dec had 227 failed payments out of 2,365 (9.6%). The four Fridays before it ran 217 to 253 a day (average 242, 10.3%), so it was normal, a touch better if anything.

Noted: failed = rejected plus failed in processing as one number, no test rows, booking date. I used exactly that here. Booking date and creation date give the same result for that day.

The only odd day lately is Wed 9 Dec (one rejected API batch), not Friday.

## Debrief
Steps: about 5 tool calls (read, 2 queries, notes write, final). 
Finding the table: one try. The attached notes named opx_instr, its status codes, the test flag and the look-alikes to avoid; I only verified the columns and that bk_dt is complete. Notes disagreed slightly on the channel column name (cd_chnl vs chnl_cd) but I did not need it.
Easy: the attached notes plus the definition change fitted in one query; the Wednesday spike note let me explain the odd day without more digging.
Struggles: none real. I treated message 2 as changing the job: dropped showing RJT and FLD separately as the headline, used bk_dt, excluded tst_ind='Y'. Previous notes had said "show both" for failed; the told rule now overrides.
Unsure: "normal Friday" is judged on only 4 prior Fridays (about a month of data); range-based, no formal test. Month-end/payday effects are not checked.
Playbook: "lead with the answer" and "use what you have been told" helped. "Show both" for ambiguous words was superseded by the told definition, worth stating that told rules win. No instructions on the Noted line wording were an issue.
Saved: a2-team_definitions_failed_test_booking_date.md [told], a2-friday_11_dec_failed_vs_normal_fridays.md [noticed], scripts/a2-failed_by_booking_date.py. Did not edit the existing notes (could add a line to payments_where_to_find pointing to the team definitions).

## Steps
```
1 | plan | notes read: opx_instr, failed=RJT+FLD, use bk_dt, tst_ind<>Y
2 | code.run | avg of prior Fridays + crt_ts cross-check
3 | write | done
```
