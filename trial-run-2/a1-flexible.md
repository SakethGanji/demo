# a1-flexible

## Reply
**Customers by segment (3,000 total):** Retail 2,122 (71%), SME 600 (20%), Corporate 278 (9%).

**Activity, 12 Nov-11 Dec (latest data is 11 Dec):** every one of the 3,000 customers sent at least one payment, so "active" doesn't separate anyone. About 18 payments per customer in every segment (Retail 18.0, SME 17.6, Corporate 17.8); 53,707 payment instructions in total, test rows excluded.

**Typical payment:** median about 400 in each segment (mean about 825; a few large ones, up to about 64k). Currencies are mixed (80% EUR, 15% USD, 5% GBP) so I did not total amounts; medians are about the same in each currency.

**Stands out:** the segments behave almost identically. Corporate does not pay more or more often than Retail. Also, 9 Dec had one API batch of 1,900 payments, all rejected (closed accounts), touching 1,424 customers. It is included in the counts above; leaving it out changes almost nothing.

Chart (customers per segment, payments per customer): /tmp/claude-0/s/909262433444/scratchpad/sim/runs/a1-flexible/segments.png

Assumed: "past month" = 12 Nov-11 Dec by creation date; payments counted in any status (settled, rejected, failed, pending, cancelled).

## Debrief
Debrief. About 6 logged steps, a few more commands. Table found in 1 try: the existing note payments_where_to_find named opx_instr and pty_mstr (cust_id -> seg_cd), so no hunting among the 160 tables. Search by grep for "customer|segment" returned only the failed-payments note, but I had read all three notes (only three) anyway.
Easy: schema was tiny, one join. Struggles: matplotlib was not installed (one pip install; ok but undisclosed in BRIEF). Wasted: one first script I then re-did for per-currency medians; could have been one.
Unsure: what "active" means (everyone is active in the month, so I used payments per customer); whether pending/cancelled/rejected should count as activity (I counted all; settled-only gives same picture); "typical payment size" mixed currencies, I reported median and said no totals. The 12 Nov start vs 30 days is arbitrary.
Playbook helped: "check currencies", "test records", "compare / look one level deeper" (batch 1 check). Missing: guidance on whether to use pip for tools like matplotlib; no hint on whether a chart should be PNG size/style.
Saved: context/hard_bank/a1-customers_where_to_find.md (marked [noticed]; no told items from the person). No kept script saved to scripts/ (the analysis lives in run folder an.py/an2.py); could have saved a query there.

## Steps
```
1 | grep/search | search context for customers
2 | sql | pty_mstr profile
3 | code.run | segment stats + chart
4 | code.run | per ccy medians, chart
5 | pip | install matplotlib
6 | write | notes, reply, debrief
```
