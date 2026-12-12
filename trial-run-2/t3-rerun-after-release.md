# t3-rerun-after-release

## Reply
Two things fixed, two still broken, one new problem. I ran the saved tests and then looked wider (both roles, all 91 pages, all 25 lists, extra payment inputs).

**Fixed**
- Cards > Disputes: the "Open" filter now shows only the 4 Open rows (URL and Apply button, maker and checker).
- Domestic payments: 0, 0.00, -1 and -0.01 are now refused.

**Still broken**
- Admin > Settings > Settings: it says "Saved." but the name and the notifications tick are empty on reopening. The other 24 settings pages save fine.
- Domestic payment limit: 5000.01, 5000.5 and 5001 are still accepted, so the real limit is about 5,001, while the message says 5,000. 5001.01 and above are refused. 5000.001 is also accepted.

**New**
- Loans > Applications: the "Pending" filter shows 0 rows (it was 4 before; every other list gives 4). Reproduced by URL and by the button, as both roles.

**Unchanged**
- Same 91 pages for both roles. The same two Settings links (International payments and Standing orders) still lead to 404. No console errors apart from those 404s.

**Questions for you**
- The domestic form also accepts 0.001, "5,000", "1e3" and "+100". I don't know whether that is intended.
- A "New entry" on Accounts > Savings says "Saved." but the list stays at 12 rows. I don't know whether the list is meant to show it.

I added payments on the domestic form to test it (about 20 test rows named "ZZTEST...", now in the checker's approvals queue). I did not press Approve. I also left a test value in each settings form and one test entry on Savings. I found no way to delete any of it.

## Debrief
Steps: about 9 tool calls, all logged in steps.log.

Finding things: the attached notes, index and scripts answered everything; one search, no re-exploring. The "how to re-run" note gave the exact command.

Kept scripts re-run UNCHANGED: run_all_release_tests.sh (which runs disputes_filter_test.js x2 roles, settings_save_all.js x2 roles, domestic_limit_test.js maker), crawl_all_pages.js (maker and checker), filter_all_lists.js (maker and checker), open_as_role.js (used by the others and once by hand). Their code is unchanged; I only updated their "Last run" comment lines to say what is true after the release.
Changed: no script logic changed. Notes changed: the disputes, admin settings, domestic limit, generic screens, index and re-run notes now say what is fixed, still broken or new (the disputes note title now says FIXED).
New: scripts/release_extra_probes.js (loans Pending via form, domestic edge inputs, approvals queue as checker/maker, new-entry save, console errors). I wrote it because the kept tests only cover what was already known to be wrong, and the request was "have a proper look".

What was easy: re-running; the kept tests clearly separate fixed from not fixed. The loans/applications regression only showed up because filter_all_lists.js covers all lists, which is why I re-ran it.
Struggles: one wasted pipe (head into node gave EPIPE). The crawl JSON is a dict with a "pages" key; my first look assumed otherwise. I did not have the earlier crawl output to diff against, so "inventory unchanged" rests on the notes (91 pages, 2 settings 404s) and the same counts now.
Unsure: whether 5000.001, 0.001, "5,000", "1e3", "+100" should be accepted (business rule not told; reported as unconfirmed). Whether New entry should appear in the list. The domestic list had reset to 5 rows after the release, so I assume data resets on deploy.
Playbook: the advice to extend existing scripts and to suspect the script first helped. Nothing missing. No new told facts this time.
Saved: updated 6 notes, added nothing under a new title except the script; ZZTEST data left in the app.

## Steps
```
1 | bash | run kept release suite unchanged
 => done
2 | node | rerun crawl both roles + filter_all_lists unchanged
 => done
3 | node | summarize crawl, recheck loans/applications pending
 => see output
4 | node | new extra probes script
 => ran
5 | bash | update notes and last-run lines
 => notes updated
6 | write | reply and debrief => done
```
