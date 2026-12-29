# Fix round 9: two-layer masking (structure-aware rules + output scrub), generator-based leak matrix

Repo-safe: no secret-shaped value, corpus text or fixture file appears here or in the tests; every secret in `tests/test_fix9.py` is generated at run time (random + concatenated fragments) into a temp directory.

## Design

| Layer | Where | What |
|---|---|---|
| 1 structure-aware | `lite/masking.py` (`mask_value`, `mask_creds`, `prime`), `trackb_config`, `archive_resources`, `elfinfo` | Key vocabulary comes only from `key_secret()` (bare `PASS/PWD/PW`, camel/snake, concatenated `KEYSTOREPASS`, `license.key`); in-text pairs use any key `key_secret()` knows with `=`, `:`, `:=`, `=>`, also `name TYPE(n) := 'x'`; unquoted values run to the end of the line when the key starts the line; unterminated quotes; XML `name`/`value` attribute and `<name>/<value>` pairs, `<entry key=..>text|CDATA`, `<password>text`; `name:`/`value:` pairs across lines; long CLI flags (`--token V`, `--api-key V`, `--secret=V`), `-u "user:pw"`, `-pass pass:V`; credential-call literals (last literal of `SET_AUTHENTICATION(r,'u','pw')`); URL path token and signature/token query parameters; `${VAR:-default}` masks only a literal default |
| 1b document pass | `masking.prime()`, called from `textdecode.decode_text` (every text read by every tool, also cached SQL parses) and by `strings_scan` on the whole file | finds what line masking cannot: PEM bodies (each line), continuation lines (`k=a\` + next line, also under `license.key`), block scalars (secret-named key: all lines; neutral key: opaque lines), `name:`/`value:` on separate lines, plus every in-text rule on every line; results go into a per-call SET of secret values |
| 2 output scrub | `masking.scrub_output()`, called inside `common.make_evidence` (so also the on-disk `raw_output`) | (a) value-shape rules over items/data/text: PEM, URL/DSN credentials, Authorization/Bearer/Basic, JWT/AWS/GitHub/Slack/Stripe shapes, URL tokens, opaque token next to a secret-named key; (b) every occurrence of every value in the SET (plain, JSON-escaped, XML-escaped; short values only at word boundaries) is replaced in EVERY field: summary, limitations, partial reasons, `statement`, excerpts, evidence snippets. Skipped for reveal=true; shape pass skipped when reveal_keys is set. Set cleared per call (`tools.dispatch`, `worker`) |

Other specifics: `sql_rules` masks `statement` at source as well; `strings_scan` masks first, then filters (pattern and match counts see masked text only), decodes the file as text for the document pass and scrubs the ASCII fragments of secrets that contain non-ASCII characters; config_read pairs a `value` with its sibling `name`/`key` and masks the key field (URL userinfo); fingerprint salt is per process (no offline confirmation of weak secrets); the `-p` flag heuristic (low confidence, `mkdir -p dir`) never enters the scrub set.

Over-masking: `${VAR}` / `${VAR:-default}` / `${{ secrets.X }}` / `$(cmd)` / `$1` are balanced references, not cut at `}`; numeric, boolean and flag values under compound names (`PasswordHashIterations`, `passwordMinLength`, `tokenExpirySeconds`, `--password-file`) are not masked (a number under a bare name such as `pin` still is); more descriptive suffix words are benign (iterations, rounds, cost, command, prompt, scope ...); UUID values and `*Id` keys are not opaque-token secrets; `oauth` no longer matches `auth`. `web_secrets` stays by design.

## Other adjudicated defects

| Defect | Status |
|---|---|
| Perl subs swallowed by the previous match | fixed: header-only match, attributes/prototypes handled, anonymous subs excluded, 3-line lookahead cut at the next `sub` |
| XML mixed content | fixed: element text = text + child text + tails in document order (children still listed) |
| partial reason lists at most 8 keys | fixed: reason adds `cut_count=N` and names `data.cut_keys`; `data.cut_count` / `data.cut_keys` hold the full list |
| flip_values8 | fixed: `decode.control_bytes` partial reason (count, first code point, line) for stray control characters in decoded text (TAB/LF/CR/FF/ESC exempt) |

## Per-class status (slice 5 classes L1-L13)

| Class | Status | By |
|---|---|---|
| L1 sql statement / `:=` / `=>` / credential calls / constants | fixed | statement masked at source, scrub set, `:=`/`=>`/declaration rules, call-argument rule |
| L2 bare `pass`, camelCase `...Pass` | fixed | in-text keys use `key_secret()` |
| L3 non-ASCII split in strings_scan | fixed | whole-file text pass + ASCII-fragment scrub (fragments of fewer than 3 ASCII characters stay) |
| L4 unterminated quote | fixed | unterminated-quote alternative |
| L5 XML name/value, entry text, CDATA, `<password>` | fixed | XML pair rules, archive_resources masks `value` by the sibling name |
| L6 CLI flags | fixed | long flags, quoted `-u`, `-pass pass:`; config_read key field masked |
| L7 secrets in key/section name | fixed | key field through the URL/shape rules + scrub set |
| L8 URL path/query tokens | fixed for mixed letter+digit tokens of 20+ characters and named signature/token parameters | tokens without digits or shorter than 20 are not recognised |
| L9 name/value pairs | fixed | config_read pairing, in-text and document pass |
| L10 block scalar under neutral key | fixed for opaque (20+ char mixed) lines | low-entropy prose under a neutral key cannot be told from text |
| L11 continuation / next-line value | fixed | continuation join, `license.key` vocabulary, indented value under a secret key |
| L12 `${VAR:-default}` | fixed | literal default masked, reference kept |
| L13 value cut at `; , & } ]` | fixed for values starting a line | mid-line `Password=a;User=b` still ends at `;` (connection-string syntax) |

## Test: `tests/test_fix9.py` (wired into `run_all.py` as `fix9_leak_matrix`)

Matrix: 25 secret forms (10 key spellings, special characters, non-ASCII, hex, JWT, AWS, GitHub, Stripe, Slack, URL credential, JDBC `user/pw@`, Bearer header, webhook path token, signature query, secret default, opaque value under a neutral key, unterminated quote) x 11 text formats (properties, env, ini, yaml, toml, json, shell, sql, web.config `add`, properties-xml `entry`, element text) plus CLI, k8s name/value + block scalars, continuation, git section, PL/SQL, Latin-1 and 8 WAR/JAR containers, each read by every text tool that can read it (config_read, strings_scan, script_outline, sql_rules, sql_outline, sql_seed, sql_deps, sched_jobs, bundle_map; archives: archive_resources, java_descriptors, strings_scan, archive_list, bundle_map). Asserted on the whole JSON of the returned view plus the persisted record, plain and JSON-escaped: 193 tool calls, 3,823 (form, call) checks, 0 leaks (baseline before the fix: 435). Also: reveal=true returns the values (config_read, strings_scan; 5 containers), reveal_keys reveals one key only, over-masking of refs/numbers/booleans/paths/flags, no prefix oracle through `pattern`, scrub unit tests, Perl, XML mixed content, cut_count, control bytes. Test file: 272 lines (budget 450, stop 650).

## Not fixed / known limits

- YAML duplicate anchors (valid CircleCI-style files) still yield zero keys with a generic reason; DTD-refusal reason still only in limitations.
- A low-entropy secret under a neutral key name with no shape (`note: hunter2`) cannot be recognised; fail-closed key names and value shapes only.
- Mid-line connection-string values still end at `;` and `&`; query tokens need a letter and a digit.
- Fragments of fewer than 3 ASCII characters of a non-ASCII secret remain visible in strings_scan.
- native_* tools (Ghidra daemon) get the same scrub in `make_evidence` and the per-call reset in `worker.py`, but their live runs are slow-suite only and were not run here.
- `-p value` heuristic still masks `mkdir -p logs` in the line itself (pre-existing over-masking; no longer spread to other fields).
- Cost: priming reads every text file once more; a 3.5 MB, 120k-line properties file takes about 6 s in config_read and 7 s in strings_scan (was 0.8 s max on the corpus files).
