# 85 - Build: masking is values-only; brief output; never-silent paging

Scope: lite/masking.py, lite/common.py (view/make_evidence), lite/tools.py (dispatch), lite/worker.py, lite/mcp_server.py, lite/cli.py, lite/managed.py (java/net_decompile), tests/test_fix13.py. Repo-safe: no secret-shaped literals; tests generate fakes at run time.

## Problem (from validation 82, modern-stack run, defect 4/5/11)
- standard and strict masking hid KEY and ENV-VAR NAMES, so a Secret key name versus the name a Deployment reads was invisible.
- a business constant (numeric value under a token/key-looking name) was masked throughout decompiled source.
- semver ranges were masked as credentials.
- decompile/web output looked truncated with no way to page.
- every response carried a trailing byte-count line and 40-60 lines of boilerplate.

## Root causes found
1. `secretKeyRef.key: db-password` matched the secret-name rules (`key` + `password`), so the NAME was logged as a secret VALUE. Layer 2 then scrubbed that string everywhere, including the key path `stringData.db-password` (it printed as `stringData.****`).
2. The document pass (`prime`) paired `key: smtp-password` with the next `value:` line and logged the wrong key.
3. Strict mode ran every string field through the value classifier, including result fields that hold names (`key`, `name`): bracketed paths like `containers[0].env[1].name` are not benign, so they were masked.
4. No version/semver/URL/port exemption in `clearly_not_secret`; strict `benign_value` did not accept `^1.2.3` or `image:1.2.3`.
5. `_lit_in` masked any literal assigned to a secret-named field, numeric or not.

## Changes
Masking (names are metadata, values are protected):
- `key_secret()` returns False for reference slots: a leaf `key|name|secretKey|property` under `secretKeyRef`, `configMapKeyRef`, `keyRef`, `remoteRef`, `valueFrom` ...
- prime(): a `name:/key:` line within 3 lines after such a ref is not paired with a `value:` line.
- strict walk skips result fields `key, name, names, keys, env, header, headers, var, field, identifier, symbol` when the string is name-shaped (no spaces/quotes/commas; a CSV row read as a key is data and is still processed).
- Layer 2 is NOT skipped for name fields (kept for leak safety: fix11 CSV-as-properties case needs it); the root cause (names logged as values) is fixed at the source instead.
- `is_version()` (1.2.3, ^1.2.3, ~4.17.21, >=1.0 <2.0, 1.x, 2.3.4-rc1+b5, `a || b`), `_plain_url()` (no userinfo, no opaque path/query token), `port|ports|range|ranges` in the benign suffix words; strict `benign_value` accepts versions and `image:tag`.
- numeric literal under a compound secret-looking name in source (`TOKEN_BUCKET_REFILL = "50"`) is not masked; a bare secret name (`pin`) still is.
- Allowlist: `mask_allow=` param (comma list or list) and `LITE_MASK_ALLOW` env; fnmatch patterns on the full key path or the last segment, case-insensitive; per call (does not persist). It overrides everything for the matching keys (the caller chose it), e.g. `*.rate,*.limit,*threshold*`.
- Fingerprint salt is now one per LITE_HOME (file `mask_salt`, mode 0600) instead of per process, so the same secret fingerprints identically across calls and across the daemon worker. Offline confirmation of a guessed value needs that file, which is already as sensitive as LITE_HOME.
- Every response gets (when something was masked): `masked_summary` ("N values masked (policy P); reveal with reveal_keys=KEY1,KEY2 (full key path)"), `masked_values` ([{key, fp}], max 100) and `masked_equal` (groups of keys whose masked values are identical = same secret in two places). N counts distinct values (fingerprints), not log events. A logged key that contains a masked value (flag syntax such as `-pSECRET`) is never listed (found and fixed during testing: it leaked into the summary).

Output (`brief=true` / `LITE_BRIEF=1`, every tool, CLI `--brief`, MCP schema):
- dropped: `bytes_returned`, `untrusted_content/_note`, `command`, `params`, `engine`, `input`, `tool`, empty `unknown`, the generic "output truncated to budget" note, limitations already sent in this process.
- kept: summary, items/text/data, page, next_cursor, partial, partial_reasons, id, raw_output, masked_summary/values/equal, `masking` (policy string only), non-empty `unknown`.
- CLI prints compact JSON and no stderr byte-count line in brief mode. Errors are never trimmed.

Paging and scope:
- `java_decompile` / `net_decompile`: `function=` (alias of `member`); `class=` is accepted as the documented spelling of `cls` / `type`. Unknown options are rejected with bad_params instead of silently ignored.
- Every text/items result is served by `view()` with a real `next_cursor` for `page`; a page with a cursor is the complete result in pieces, so `partial` stays false (existing fix4/fix5 tests require this; the limitation line names the cursor).
- Silent shortening is now flagged: an oversized single item that is shortened in the view sets `partial=true` with reason `item_shrunk` (full item in raw_output).
- Not done: whole-fat-jar decompile over 120 s (a tool-runtime issue, out of scope here).

## Tests
`tests/test_fix13.py` (41 checks, wired into `run_all.py` as `fix13_masking_values_only`): k8s Secret/Deployment names visible in both policies, secretKeyRef key shown, env names shown, values masked, equal-fingerprint groups, summary line has no value, reveal_keys from the summary works; semver/version/plain URL/port unmasked and URL credentials masked in both policies; mask_allow param and env, non-persistence; source business constant; brief and LITE_BRIEF; default output unchanged; paging reassembles the whole text; shrunk item partial; `function=`/`class=` accepted.
Assertions changed in existing tests: none (no test asserted that names are masked). One design change I made after the first run: the tests in fix4/fix5 (paged output is not partial) forced partial to stay false for cursor pages.

## Verification
- fix9 218/0, fix10 40/0, fix11 174/0, fix12 7/0, fix13 41/0 (first full fast-suite run; only fix4, fix5, s4_trackb failed, from the paging change).
- Fast suite also showed, on the run before the paging revert, fix4 1 fail, fix5 1 fail, s4_trackb 1 fail, all caused by the partial-on-cursor change; after the revert fix13, fix4, fix5 and s4_trackb pass when run alone. The full fast suite was not re-run after that last revert.
- Leak counts on the slice 5/6 masked corpus (harness12): NOT re-run. The harness launches Ghidra ELF decompile shards and a scorer that depends on the answer key; it is not cheap and the key is off limits here. Proxy evidence: the fix9 leak matrix (220 strict calls, 22 recipes including the 8 slice-6 root causes) and fix11 strict key tests pass with no leaks; they exercise the same masking paths. Previous numbers to compare against when the harness is re-run: standard slice5 2 / slice6 32 spans, strict 0 / 1.

## Known limits
- Names that coincide with a secret VALUE elsewhere in the same call are still scrubbed by Layer 2 (a value equal to a name is ambiguous).
- mask_allow overrides secret-named keys on purpose; a too-broad pattern such as `*` reveals everything.
- Fingerprint across different LITE_HOME directories differs (different salt).
