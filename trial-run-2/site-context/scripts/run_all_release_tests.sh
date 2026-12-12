#!/bin/bash
# Run all kept release tests (disputes filter, settings saving, domestic payment limit) as maker, plus filter/settings as checker. Prints a summary; exit 1 if any fail.
# Usage: bash run_all_release_tests.sh     (from anywhere; app must be up at http://127.0.0.1:8102)
# Also available: filter_all_lists.js (Status filter on all 25 lists), crawl_all_pages.js (page inventory).
# Last run: 2026-12-12 after the morning release: disputes filter PASS (fixed), settings saving FAIL (admin/settings), domestic limit FAIL (5000.01..5001 accepted; zero/negative now fixed). Also see release_extra_probes.js.
cd "$(dirname "$0")"; export NODE_PATH=/opt/node22/lib/node_modules; rc=0
run(){ echo "=== $*"; node "$@" > /tmp/rt_$$.txt 2>&1; r=$?; grep -v '^PASS' /tmp/rt_$$.txt; [ $r -ne 0 ] && rc=1 && echo "RESULT: FAIL ($*)" || echo "RESULT: PASS ($*)"; }
run disputes_filter_test.js maker; run disputes_filter_test.js checker
run settings_save_all.js maker;    run settings_save_all.js checker
run domestic_limit_test.js maker
rm -f /tmp/rt_$$.txt; echo; [ $rc -eq 0 ] && echo "ALL RELEASE TESTS PASS" || echo "SOME RELEASE TESTS FAIL"; exit $rc
