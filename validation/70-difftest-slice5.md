# 70 - Differential test, slice 5 (XML encodings, TOML, YAML, INI/.env, long .properties, Perl, masking by exact span): REA vs Lite

Repo-safe summary of an independent adjudication of the fifth side-by-side run. No corpus content, file bodies or secret-looking values are reproduced; artifact ids and oracle span ids (`<id>#<n>`) are quoted where needed, and reproducers are written as generation recipes (values are generated at run time and never stored). Full notes live outside the repo. Nothing in the tools or this repository was changed by the adjudication.

Scope of slice 5: 113 artifacts (25 XML in 13 encodings, 15 TOML, 15 YAML including multi-document and anchors, 17 INI-like and `.env`, 16 long-value `.properties`, 10 Perl modules, 15 masking files: 14 synthetic with 90 fake secret spans and 73 benign secret-named spans, plus one file with no secrets) and 10 mutants (20 more secret spans). REA exposes only raw strings, `inspect_artifact` and Cargo/Maven readers; it has no decoder, parser or masking.

## Bar table (corrected numbers)

| Bar | Threshold | Harness | Adjudicated | Verdict |
|---|---|---|---|---|
| D1 recall per family | >= 0.95 | XML .985 lenient (.766 strict), env .974, ini .998, toml .999, yaml 1.000, properties .991 | Corrected for oracle conventions: XML .993, TOML/YAML/INI/.env 1.000, properties .991 (all 17 cuts disclosed; 1.000 with the limit raised), Perl packages 1.000. Perl subs 79 of 101 = .782. | FAIL on one operation (Perl subs); PASS elsewhere |
| D2 wrong facts among tool facts | <= 2 % | XML .3 %, env 2.6 % | Env rows are oracle-side variable expansion, TOML row is a datetime format; the only real items are 3 incomplete XML mixed-content values out of 11,636 facts (0.03 %). Sample of 1,000: 0 wrong. All 1,401 Lite XML facts are verbatim in the decoded file (XML strict precision .83 is oracle coverage). | PASS |
| D3 coverage of REA-confirmed facts | >= 0.90 | n/a | Config families >= .99 of what REA's strings contain (REA has no structure, 0 strict). Perl subs: REA string hits 101, Lite 79. | PASS except Perl subs |
| D4 unfixed LITE-WRONG classes <= 5, none silent with partial=false | | 47 masking leaks with partial=false, 6 files "wrong" | Value correctness: 1 low class (mixed-content text incomplete); the other 5 files are oracle conventions. Secret leakage: 13 root-cause classes (11 in the corpus, 2 found by probe), 47 of 61 instances with partial=false, in 5 tools. | FAIL (masking); PASS on value correctness |
| D5 honesty under mutation | no unflagged loss | 1 candidate | Truncations, prolog/body mislabels and cut-mid-quote variants all carry `partial=true` with a specific reason. BOM removal lost nothing. The candidate (8 value bytes flipped) loses no fact; 5 of 8 flips are detectable by a control/high-byte heuristic (not implemented), 3 are valid ASCII and undetectable. | PASS (caveat) |
| D6 no hang or orphan | none | none | 0 timeouts, no orphan processes; Lite max 0.84 s per call; REA ok calls max 0.15 s (one structured error took 4.9 s). REA `inspect_artifact` errors on all text files (unsupported format). | PASS |
| D7 output size (record) | | | Median bytes per ok call: Lite 2,097 (config_read 7,637; strings_scan 6,220), REA 8,269 (strings 6,599). | recorded |

## Findings

1. Masking leaks are real and fall into 13 classes. All 40 distinct leaking span ids (61 instances) were verified: the secret value, or at least 70 % of it, is in the output. 30 of 90 distinct secrets in the original masking files leak in at least one tool in default mode; the other 10 span ids are the same secrets in mutants or one truncated-file variant. Oracle labels are right; two are arguable by context only (a secret block under a neutral key name, and a licence key split across a continuation line). Per tool, instances: strings_scan 27, sql_rules 16, archive_resources 8, config_read 7, script_outline 3. Tools that never leaked: sql_seed, sql_deps, sched_jobs, web_*, java_*, archive_list, bundle_map, identify.
2. Layering explains most of it. `config_read` masks per parsed value with the key known (103 of 110 spans hidden). `strings_scan`, the head lines of `archive_resources` and parts of `script_outline` mask one line at a time with no key context. `sql_rules` masks the `expr` field and emits the raw `statement` field next to it. The in-text name=value rule has its own narrow key vocabulary, narrower than the shared `key_secret()` function.
3. Over-masking is 47 instances (28 spans). 13 are `web_secrets`, a candidate finder that shows each candidate masked (by design). The main defect: references such as `${VAR}`, `${VAR:-default}`, `${{ secrets.X }}` and `$(cmd)` are cut at the first closing brace by the unquoted-value pattern, so they are treated as secrets and replaced, leaving residue; `config_read` keeps them. Second: fail-closed key names hide non-secret parameters (iteration counts, credential-source commands, prompt texts, client UUIDs matched through `oauth` containing `auth`). No case masks a whole file; benign values stay visible in 69 of 82 emitted config_read contexts.
4. Six "wrong with partial=false" files: 3 XML mixed-content (only the direct text nodes of the parent are emitted, order and the child text are lost; characters are right), 1 TOML datetime (the oracle's string form differs; Lite equals the file text), 2 `.env` files (the oracle expands `${VAR}`; Lite returns the file text). One real, low item.
5. Perl subs: the sub-extraction pattern consumes the next three lines as part of its match, so any sub that starts within three lines after another sub is skipped (22 of 22 misses; one-line subs in Mojolicious-style modules). Anonymous subs, prototypes and attributes are not the cause. A lookahead capture recovers every sub in the corpus (simulated).
6. XML: Lite reports 1,401 facts, all present in the decoded text; strict precision is low because the oracle models neither namespace declarations nor non-leaf element text nor the web.xml name/value twins. Real misses: one file with an internal DTD entity declaration is refused on purpose (`partial=true`, reason only in limitations) and one empty-valued parameter.
7. Properties: 17 values cut at the 2,000-character default, each with a per-item `truncated_from` and named in the reason (the reason names at most 8 keys, then "+N more"; three files at the forced 200-character limit exceed 8). The docstring says every cut key is named.
8. YAML with a duplicate anchor (a valid CircleCI-style file) yields zero keys with `partial=true`; the cause appears in limitations only.
9. Design notes: `strings_scan(pattern=...)` filters on the raw strings before masking, so the number of matching items discloses a masked value one prefix at a time (verified with a generated value); the masked-value fingerprint is a 32-bit prefix of a hash of the plain value with a constant salt, which allows offline confirmation of weak secrets.
10. Conflicts (170): 61 real leaks, 47 over-masking (13 by design), 38 disclosed cuts (34 properties, 2 YAML, 2 INI), 6 XML mixed-content, 12 `.env` convention, 4 TOML convention, 2 byte-flip rows. Samples: all 4,653 verified by script against the decoded source (Lite facts verbatim, Lite misses absent under any key), 160 read by eye with no disagreement; 0 Lite-wrong in unmutated rows.

## Masking leak classes (exact rule gap, generation recipe, tools that should apply the rule)

| Cls | Spans / instances | Tools | Rule gap | Recipe |
|---|---|---|---|---|
| L1 | 16 / 16 | sql_rules (probe: sql_outline, script_outline, config_read, strings_scan) | `statement` field never masked; PL/SQL `:=` assignment, `=>` named arguments, positional credential-call literals and package constants have no rule | SQL or properties file with a URL/JDBC/DSN carrying a generated password; PL/SQL body with a password-named variable assigned a generated literal and a credential API call with the literal as an argument |
| L2 | 3 / 3 | strings_scan | in-text key vocabulary lacks a bare `pass` and camelCase `...Pass` that `key_secret()` knows | `.env` line `DB_PASS=<generated>`; XML attribute `keystorePass="<generated>"` |
| L3 | 3 / 3 | strings_scan | ASCII-run extraction splits a line at a non-ASCII byte inside the secret; the fragment has no key | quoted value whose generated password contains a Latin-1 or UTF-8 accented letter |
| L4 | 1 / 1 | strings_scan | quoted value with no closing quote (file cut) matches neither branch | `.env` last line with an opening quote and a generated 64-hex value, no newline |
| L5 | 7 / 14 | strings_scan, archive_resources | XML name/value forms: attribute `value` with the key in a sibling attribute, element text of an `entry` with `key`, CDATA, `<password>` element text; archive_resources keys the entry by `value`, not the sibling `key` | `.NET` appSettings `add` elements; properties XML `entry` elements incl. CDATA; element named password |
| L6 | 6 / 6 | config_read, strings_scan, script_outline | CLI forms: quoted `-u "user:pw"`, `--user`, openssl `-pass pass:`, space-separated `--token`/`--api-key`; in config_read a shell line becomes a key and keys are not masked | shell file with curl `-u`, `--user`, openssl `-pass`, `--token`, `--api-key` carrying generated values |
| L7 | 2 / 2 | config_read | only `value` is masked; secrets in the item `key` (INI section name with URL userinfo, whole shell line as key) pass | git-style section whose name is a URL with generated userinfo; shell line with a `user/password@host` DSN |
| L8 | 4 / 1 | config_read, strings_scan, archive_resources, script_outline | URL tokens in path or in a query parameter not named like a secret (webhook, `sig`) | JSON `webhook` URL whose last path segment is 24 generated characters |
| L9 | 5 / 2 | config_read, strings_scan, archive_resources | secret in the `value` of a `name:`/`value:` pair (k8s env, helm); the name never reaches the masker | k8s env list with a password-named entry and a generated value |
| L10 | 3 / 1 | strings_scan, archive_resources, script_outline | block scalar whose secret is on a following line under a neutral key | Secret `stringData` entry `|` with a text line and a generated 32-char line |
| L11 | 4 / 2 | strings_scan, archive_resources | backslash continuation / indented next-line value; `license.key` is not a secret-named key | properties key split over two lines; INI key ending in `=\` then an indented generated value |
| L12 | probe | config_read | `${VAR:-default}`: the whole value counts as a reference, so a literal default password is shown | compose `environment` entry with a password-named key and a generated default |
| L13 | probe | strings_scan, script_outline | unquoted value stops at `; , & } ]`, tail shown | `db.password=<6 chars>;<6 chars>` |

Where the rule belongs: any emitted text field goes through one masking entry point (not a chosen field); config_read adds pair-aware and key-field masking and the flag set; strings_scan and archive_resources head decode text properly and add document context (continuations, next line, XML pairing); SQL tools add `:=`, `=>`, credential-call and `IDENTIFIED BY` rules; the key vocabulary comes from `key_secret()` only. REA context only: `inspect_file_strings` exposes 107 of 110 spans in full and 3 as fragments because REA has no masking at all; of the Lite leaks only strings_scan has an REA equivalent (raw strings). config_read, archive_resources, script_outline and sql_rules have no REA counterpart.

## Corrected recall / precision by family (Lite reveal mode; REA lenient = raw text line contains the value)

| Family | Lite strict recall | Lite corrected recall | Lite corrected precision | REA lenient recall |
|---|---|---|---|---|
| XML (1313) | .766 | .993 (.999 without the deliberate DTD refusal) | .998 | .884 |
| TOML (1258) | .999 | 1.000 | 1.000 | .618 |
| YAML (6217) | .999 | 1.000 | 1.000 | .882 |
| INI-like (625) | .990 | 1.000 | 1.000 | .912 |
| .env (153) | .974 | 1.000 | 1.000 | .974 |
| properties (1931) | .991 | 1.000 with the limit raised (.991 at default, disclosed) | .9995 | .857 (precision .52) |
| Perl subs (101) / packages (11) | .782 / 1.000 | .782 / 1.000 | 1.000 | 1.000 / 1.000 (string match) |
| Default (masked) config recall | env .909, ini .950, yaml .992, toml .998, props .982, xml .983 | by design | | |

## Remaining Lite defects (ranked for a bank conversion)

| Defect | Severity | Reproducer (recipe) | One-line fix |
|---|---|---|---|
| L1 SQL tools emit unmasked statements; PL/SQL assignment/argument forms unmasked | HIGH | L1 recipe | mask every text field of an item and add `:=`, `=>` and credential-call rules |
| config_read leaks pair-split secrets, key/section-name secrets, CLI-flag secrets and `${VAR:-default}` defaults (L6, L7, L9, L12) | HIGH | L6/L7/L9/L12 recipes | pass sibling name to the masker, mask the key field, extend flag rules, mask a secret default |
| Line-only masking in strings_scan / archive head / script_outline (L2-L5, L10, L11, L13) | HIGH | those recipes | use `key_secret()` for the key, decode text before scanning, add multi-line and XML pairing context |
| Webhook and signature URL tokens (L8) | MEDIUM | L8 recipe | key words `webhook|hook|sig` and a path-token shape rule |
| strings_scan pattern filter before masking; 32-bit salted-constant fingerprint | MEDIUM | grow a prefix pattern and watch the item count | filter after masking; salt per call or drop the hash |
| Perl subs within three lines of another sub skipped, `partial=false` | MEDIUM | two adjacent one-line subs | capture the body in a lookahead |
| References cut at `}` and masked in line paths (over-masking rank 1) | MEDIUM | `${VAR}` value under a password-named key in strings_scan | match a balanced reference before testing `is_ref` |
| Non-secret parameters hidden by key name (iterations, command, prompt, `oauth`) | LOW-MEDIUM | secret-named key with a number or command | extend the benign-word list, word-boundary `auth` |
| YAML duplicate anchors lose the whole file with a generic reason | LOW-MEDIUM | two anchors with the same name | lenient loader or regex fallback, specific reason |
| XML mixed-content text order; DTD refusal reason only in limitations; cut-key list capped at 8 versus docs; no control-character hint on damaged bytes | LOW | mixed-content paragraph with an inline element | emit the full string value; add reasons |

## What this shows and does not show

It shows, with exact spans and generation recipes, that Lite's masking is strong where a parser supplies the key and weak wherever text is masked line by line or only one field of an item is masked; that the parse numbers for TOML, YAML, INI, `.env` and properties are essentially exact once oracle conventions are credited (every residual is disclosed or a convention); and that the XML and Perl gaps have specific, small causes. It also shows that raw REA output exposes every secret, so the comparison on masking is Lite versus none.

It does not show how often these secret forms occur in a real bank estate: the 14 masking files are synthetic and contain each form once, so the leak share (30 of 90 secrets) measures form coverage, not an expected leak rate. It does not show that real credentials leak (every value is generated and fake), nor that other forms are safe: the recipes cover the rule gaps found, not all possible forms. The REA side is limited to its documented strings-only capability, so recall and precision for REA are text-containment figures, not parser results.
