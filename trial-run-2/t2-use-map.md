# t2-use-map

## Reply
Yes, it's real, and it's only the Admin settings page. On /admin/settings/settings, Save says "Saved." but when you reopen it the name is empty and notifications are off again. Same for maker and checker. I ran the same save-and-reload on the other 24 settings pages and they all keep their values. Four payments pages (international, standing orders, domestic, approvals) have no settings page at all (404), even though international and standing orders show a "Settings" link.

Release tests are set up and re-runnable with one command: `bash context/big_site/scripts/run_all_release_tests.sh`. Today all three fail, on real problems:
- Disputes filter: "Open" shows 8 rows, the 4 Open plus 4 Closed. Closed, Pending and All are right.
- Settings saving: Admin settings only, as above.
- Domestic payment limit (your rule: up to 5,000, 5,000 exactly fine, above refused, zero/negative refused): zero and negatives are accepted (0, 0.00, -1, -0.01 all went through as "Pending approval"). The limit is also slightly off: 5,000.01, 5,000.5 and 5,001 are accepted, and it only refuses from 5,001.01 up. 5,000 exactly and anything above 5,001.01 behave correctly.

What I left behind: test values ("ZZTEST-...") in every settings form, and about 30 "ZZTEST" payments in the domestic payments list, which I found no way to delete. Each re-run of the payment test adds a few more.

## Debrief
Steps: about 10 tool calls (9 logged). 
Finding screens: one try; the attached index/notes gave all URLs and forms. Domestic form field names were guessed (beneficiary, amount) and worked; the settings form needed one hand probe.
Reused: notes northbank_ops_site_index, screen_generic_list_new_settings, screen_payments_special, screen_disputes_open_filter_bug; helper open_as_role.js (required by all new scripts); the SKIP/row-counting trick from filter_all_lists.js (header row inside tbody) copied into the disputes test.
Added to scripts/: settings_save_all.js, disputes_filter_test.js, domestic_limit_test.js, run_all_release_tests.sh (one command runs all, maker and checker where relevant, exit 1 on failure). Notes added: screen_admin_settings_does_not_save, screen_payments_domestic_limit, scripts_release_tests_how_to_rerun, plus an update line on the index. The 5,000 rule is the person's words; saved as told in the domestic note's first line.
Easy: the map made everything quick; scripts first approach. Reproduced each defect by hand then via script, both roles for settings/disputes.
Struggled/wasted: a sed edit broke a throwaway probe script twice; the limit surprise (1,000,000 refused but 5001 accepted) cost 3 probes to find the effective threshold (5001.00 accepted, 5001.01 refused). Probing by hand left test payments behind before the kept test existed.
Unsure: whether checker should also be tested for domestic payments (the screen is a maker action; only maker tested). Settings tests overwrite settings forms with test values; I did not capture and restore original values (originals were empty/off, so not restorable by anything but blanking them). No delete found for payments, so rows remain. International/standing-orders settings 404 is reported but not judged a defect (link exists, unclear intent).
Playbook: "after a save, reload and read back", "under/at/over" and "suspect the script first" helped. Missing: nothing that bit me; the log-every-step rule is heavy for tight probe loops.

## Steps
```
1 | search | read context map notes (index, settings, payments, scripts) => map says generic settings form Name+notifications, never saved; domestic/new has Beneficiary+Amount
2 | node | save settings by hand on admin/settings/settings and one other, reload, read back
3 | node | wrote scripts/settings_save_all.js: save+reload on every settings page, both roles => see output
4 | node | probe payments/domestic/settings, approvals/settings and domestic amounts 4999.99/5000/5000.01/0/-1/abc/empty as maker => see output
5 | write | kept scripts disputes_filter_test.js, domestic_limit_test.js, run_all_release_tests.sh; run them
6 | node | check why 1000000 was refused
7 | node | find where limit starts refusing (5002,5500,6000,9999,10000,10000.01)
8 | node | probe 5000.5,5001.5,5001.99,5001.01
9 | write | fix test header/cases, save notes, reply, debrief
```
