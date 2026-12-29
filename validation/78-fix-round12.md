# Fix round 12: standard-mode over-masking of ordinary strings

## Root causes
1. `masking.mask_literal`: the long-opaque-token rule (`_OPQ_LIT`: 20+ chars of `[A-Za-z0-9+/_.-]` with a digit and a letter) fired on ordinary hyphen/underscore/dot-joined
   words ("fixture-string-number-00-abcdef"), versions, UUIDs and md5/sha digests. Fix: new `random_token()` (segment word/number ratio via the strict classifier's `_seg_ok`,
   Shannon entropy >= 3.2 bits/char, >= 2 character classes, length >= 20); UUIDs and pure hex digests are not secrets by themselves (hex under a secret-named key is still masked by the key rules).
   Strict mode is unchanged.
2. `elfinfo._document_secrets` (strings_scan on ELF/PE): the document pass decoded machine code as latin-1 and ran the text rules over it; the bogus hits (x86 byte runs, `part`, `%s %s`) joined the per-call
   scrub set and were removed from every other string. Fix: for executables the pass sees only printable runs (>= 6 chars, one per line, PEM and config text still found).
3. The "40 -> 33" count: not dedup. The inline envelope is budget-paged (8 KB), so `items` in the first response is a page; the test counted the inline page. `test_s1_native.py` now reads the
   full `raw_output` list (total 40) and also asserts no `****` value. The summary/paging total counts every string once.

## Measurement (standard mode; 16 corpus/corpus2 files, 9.2k + 45.4k = 54,576 strings; Ghidra native_strings on 3 files; files never executed, `python -I`)
| | masked | fraction |
|---|---|---|
| before (round 11 code) | 1,331 | 2.44% (strings_scan 1,179 of 45,392 = 2.6%; java/net/native 152 of 9,184 = 1.66%) |
| after | 118 | 0.22% |

Files: strings_scan on libsqlite3, pg_dump, ruby, libcurl.dll, jq.exe, makensis.exe; java_strings on okhttp, gson, commons-lang3, log4j-api; net_strings on Newtonsoft.Json, Dapper, NLog;
native_strings on t32.exe, patch.exe, zip.

## 25 masked examples after the fix (sample of 107 in the 9 files re-checked), by hand (forms only)
Ordinary (false positives of in-text rules, 22): printf-style `AUTH <fmt> <fmt>`, `APOP`/`AUTHENTICATE` + format args (3); SQL `a::oid` casts read as `key:value` (4); `MSFUNC = %s` style
assignments in generated SQL (2); error sentences containing "token"/"password"/"length"/"part" (5); `-p`-prefixed command-line option names in an installer help text (3); `Authorization:` header
templates with only format placeholders (2); `Unexpected JsonToken` message (1); "Invalid token: {0}" (1); a connect string template `%s/%s` (1).
Secret-like (3): none were real credentials in this corpus; the 3 classified secret-like are credential-flag/header *forms* (`Credential=<placeholder>` in a signing template, Bearer header template), correctly hidden by design.
Remaining false positives are the context rules (key-name words next to `:`/`=`/space); left alone because tests/test_fix9 leak matrix, fix10 and fix11 rely on them.

## Tests
- tests/test_s1_native.py (slow, Ghidra 12.2 + MinGW): all PASS, 40 of 40, paging every string exactly once.
- `run_all.py --fast`: all suites pass, 0 fail (fix9 218, fix10 40, fix11 174, fix12 7, others unchanged); tests/web_eval/check.py: 3 PASS.
- New fast test tests/test_fix12.py (64 lines, wired as fix12_ordinary_strings): 17 ordinary styles unmasked via shared masker, strings_scan, java_strings; a run-time generated random token (also inside a hyphenated name) is still masked.
No secret-shaped literal is stored in any tracked file.
