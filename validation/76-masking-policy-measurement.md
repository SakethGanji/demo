# 76 - Masking policy measurement (standard vs strict, round-10 code)

Date: 2026-12-29 (UTC). Source data (outside the repo, contains fake secret-shaped strings): /home/user/eval/difftest/results10 (analyze_std.out, analyze_strict.out, check10.out). This report holds counts only.

Method: the slice-5 (15 masking files, 90 secret spans, 73 benign spans) and slice-6 (48 files, 193 secret spans, 157 benign spans) corpora were run through every Lite tool that can read each file, default parameters, 63 files, 2,875 calls per run (2,061 default-parameter calls; 1,915 ok). A secret span counts as LEAKED if its value (or a 6+ character fragment of a split secret) appears anywhere in a tool's raw JSON output. Strict mode was selected both by LITE_MASK_POLICY and by the per-call flag; the two runs gave identical results.

| | standard | strict |
|---|---|---|
| slice 5 secret spans leaked (of 90) | 2 | 0 |
| slice 6 secret spans leaked (of 193) | 33 | 4 |
| all leaks shown only in persisted evidence | 0 | 0 |
| ordinary config_read values masked | 62 / 453 (13.7%) | 93 / 453 (20.5%) |

Strict-mode leaks (4 spans, 10 instances): a quoted CSV password containing a comma (config_read; fixed in round 11), a Base64 Basic credential in a Java constant pool (java_strings; fixed in round 11), a secret nested in a deflated jar (java_strings; fixed in round 11), a password next to non-ASCII characters (archive_resources and script_outline; fixed in round 11). The round-11 fixes were not re-measured on these corpora.

Other checks (all pass, 36 synthetic checks in check10.out): LITE_HOME and files at 0700/0600 including tightening of a pre-existing 0755 home; cache_purge (refuses without a target, per-artifact and all); LITE_ALLOWED_ROOTS (outside path, `../`, symlink to outside, symlinked directory, `--out` outside, two roots); `masking` and `untrusted_content` fields on all 2,875 responses; full-path reveal_keys exact (leaf-only reveals nothing; `reveal_leaf=true` opt-in). Known defects found by the run: archive_resources full-key reveal worked in about 10 of 47 files (fixed in round 11, not re-measured); raw decompile/unpack/bulk caches under LITE_HOME hold secrets by design (12, 13 and 3 spans); strict mode also hides 194 of 747 key names (standard: 10).

## What this shows and does not show
- Shows: a value-level default-deny style policy closes most leaks measured on these files, at a visible usability cost; the access-control additions work as designed in tests.
- Does not show: any guarantee. The strict policy was designed after seeing the slice-5 and slice-6 files, so these numbers are optimistic and are not a fresh-corpus result. Slice 5 to slice 6 showed 13 then 8 new leak classes under standard mode. Treat all tool output and LITE_HOME as exactly as sensitive as the artifacts.
