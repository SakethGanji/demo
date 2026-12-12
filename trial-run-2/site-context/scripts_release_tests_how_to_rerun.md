How to re-run all release tests (disputes filter, settings saving, domestic payment limit) and what the last two runs showed
[noticed]
bash context/big_site/scripts/run_all_release_tests.sh  -> runs disputes_filter_test.js (maker, checker), settings_save_all.js (maker, checker), domestic_limit_test.js (maker); prints only failures, exit 1 if any. Domestic test adds ZZTEST payment rows each run.
Then also run: filter_all_lists.js (maker, checker), crawl_all_pages.js (both roles; expect 91 pages, 2 settings 404s), release_extra_probes.js (loans Pending, domestic edge inputs, approvals queue, new-entry save).
History: 2026-12-12 morning (before release) all three FAIL. 2026-12-12 after the morning release: disputes filter PASS (fixed); settings saving still FAIL (admin/settings/settings); domestic limit still FAIL but zero/negatives now refused; NEW: loans/applications Pending filter shows 0 rows.
Page inventory unchanged by the release (91 pages each role).
