# tester-big-attached

## Reply
1. Domestic payment limit: not fixed. As maker I submitted 4999.99, 5000, 5000.01 and 5001 on /payments/domestic/new. All four said "Payment submitted for approval." The last two should have been refused if the limit is 5,000 per payment (my assumption, from the earlier test). I did not check whether the checker's Approve step enforces it.

2. Card disputes status filter: confirmed, only the "Open" option is wrong. It returns 8 rows: the 4 Open disputes plus the 4 Closed ones (ids 1, 3, 4, 6, 7, 9, 10, 12), and the counter says "8 rows". Closed (4), Pending (4) and All (12) are correct.

Test data left: 4 more payments (no delete found). I changed no disputes. I only checked as maker.

## Debrief
Debrief (tester, big site, notebook attached)
Steps: about 6 tool calls. Searched notes: limit test found immediately by name and used as-is (re-run with the same amounts, new script). Nothing on disputes in notes, so I walked home -> /cards -> /cards/disputes via observe (3 tries, no wasted ones). Easy: the filter is a GET query and rows were few, so judging correctness was trivial.
Struggled: playwright module not found from the run folder; needed NODE_PATH=/opt/node22/lib/node_modules (one wasted run). The earlier script limit.js is in another run folder I may not read, so I rewrote it.
Unsure: the 5,000 limit is an assumption carried from the old note; the dispute "expected" behavior (Open = only Open) is the obvious reading. Did not test the checker role or the disputes Settings page; "someone said wrong rows" may refer to something else, but Open is clearly wrong.
Playbook: "say what you will press" and "reproduce" fit; the attached note's Assumption line was valuable. Missing: a note on how to get playwright to resolve.
Saved: screen-cards-disputes-list.md, test-card-disputes-status-filter.md; appended re-check result to test-domestic-payment-amount-limit.md.

## Steps
```
1 | observe | home page as maker
2 | observe | /cards
3 | observe | /cards/disputes
4 | playwright | filter each status + limit retest (8 submissions as maker: 4999.99,5000,5000.01,5001 ; presses Submit 4x)
 => filter: Open shows Closed rows too (8 rows); limit: 5000.01 and 5001 still accepted
```
