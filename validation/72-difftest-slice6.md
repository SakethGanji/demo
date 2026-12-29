# 72 - Differential test, slice 6 (masking only): REA vs Lite

Repo-safe summary of an independent adjudication of the sixth side-by-side run. Only artifact ids, oracle span ids (`<id>#<n>`), form tags and generation recipes appear; no secret-shaped value or corpus text is reproduced. Full notes live outside the repo. The adjudication changed no tool and no repository code.

Scope: 48 synthetic artifacts (config, script, SQL, CSV, XML, YAML, TOML, ELF, class, jar, minified JS, non-ASCII), 350 oracle spans (193 fake secrets, 157 benign secret-named values), 3,323 Lite calls over 42 tools; REA has no masking (its raw strings expose 184 of 193 spans, 95 %). All values are generated; the forms were chosen by the corpus builder.

## Bar table (masking family, corrected)

| Bar | Threshold | Harness | Adjudicated | Verdict |
|---|---|---|---|---|
| D2 precision | wrong facts <= 2 % | 96 over-mask triples (38 benign spans) | Masking is not a fact family in the D2 sense. Value precision carried from slice 5 (0.03 %). Hard-negative over-masking: 29 of 157 benign spans masked by real masking tools (18 %; 25 or 16 % if four label-arguable spans are excluded), plus 9 spans that only `web_secrets` (a candidate finder, by design) shows masked. Severity LOW. | PASS (value); over-masking recorded |
| D4 unfixed LITE-WRONG classes <= 5, none silent with partial=false | | 48 leaking spans, 122 tool/file/span triples | 8 root causes plus 1 harness-forced case; 76 of 122 triples carry partial=false; no output marks a missed value. Slice 5 found 13 classes (fixed in round 9, none of those forms appear here); a fresh corpus found 8 different ones. | FAIL |

## Findings

1. All 48 leaking spans are real: the value (or, for four split fragments, an adjacent half) is in the stdout of a default call. 0 oracle mislabels; 7 spans are arguable by value or role (split halves in a JS bundle and a stripped ELF, a 43-character `sig` value, two base64 literals passed to a decoder). 47 of 48 are reachable with default parameters; one (`props6-connection-strings#0`) only with a forced wrong `--format`. 48 of 193 is 24.9 % of spans; 145 are hidden in every tool and op.
2. None is a Layer-2 failure. The output scrubber removes every value that Layer 1 or the document pass recorded; in all 48 cases the value was never recorded, so there was nothing to scrub. The defect is recognition. Latent gap: fields in the scrubber's skip list (`file`, `path`, `member`, `command`, `input`, `params`) are never scrubbed; no case in this corpus.
3. The same value is hidden by one tool and shown by another. `strings_scan` (line rules, `mask_text`) leaks 35 text spans where `config_read` (parser with the key) leaks 14 in default mode; `native_strings` and `java_strings` hide a hex token and a base64 literal that `strings_scan` shows. 26 of the 39 text-file spans are hidden by at least one default echo tool.
4. Over-masking is real, low severity and the mirror image of the leaks: the decision is made on the key name, with no look at the value. A value classifier (placeholder, reference, number, path, URL without credentials, enumeration) rescues 25 of the 29 real over-masks.
5. Caches outside the evidence folder (java decompiler output, 12 spans; unpacked web bundle, 7; Ghidra bulk sources, 3) hold the raw values. They are working data re-masked when served; masking them at rest would change what later calls analyse.
6. `reveal_keys` has three defects (below). `web_secrets` and `bundle_map` ignore reveal.

## Root causes (spans / triples)

| RC | Spans | Triples | Forms | Gap | General fix? |
|---|---|---|---|---|---|
| RC1a whitespace-separated directive | 6 | 22 | nginx/apache directives (SetEnv, PerlSetVar, bind password, API-key header), Dockerfile ENV, PowerShell `Set-Item Env:` | name/value rules need `=`, `:` or `:=` | yes, bounded |
| RC1b secret as positional argument | 5 | 12 | ConvertTo-SecureString, `net use`, `htpasswd -b`, SQL `SET PASSWORD ... = PASSWORD()` | role comes from the command, not a name | partly (command table grows with every CLI) |
| RC2 tabular positional | 6 | 19 | CSV password/token columns (quoted, with comma), SQL INSERT column list vs VALUES, (name,value) tuples | key lives in a header or column list | yes, bounded |
| RC3 key vocabulary | 7 | 19 | password words in six non-English languages, `crypto.key` | English-only vocabulary | vocabulary no (unbounded); shape fallback yes |
| RC4 multi-line / block | 6 | 12 | OpenVPN inline blocks and static-key body, XML name and value on separate lines, CDATA, TOML triple-quoted string | per-line masking; the document pass covers only some constructs | yes, bounded |
| RC5 free-standing literal | 15 | 32 | ELF .rodata strings and split arrays, class constants, jar copies, JS literals, Java string concatenation, decoder arguments | no key at the point of emission; literal rule needs 20+ opaque or 32+ hex characters; `strings_scan` does not use the literal rule at all | partly: shared literal policy and field binding yes; concatenated or split secrets no |
| RC6 escaped URL token | 1 | 3 | webhook URL with `\/` escapes in JSON | shape rule expects `://`; no `webhook` vocabulary | yes |
| RC7 regex consumption | 1 | 2 | flow map `a: {password: v}` | a non-secret key's match swallows the inner pair (reproduced) | yes, a bug fix |
| RC8 forced wrong format | 1 | 1 | JDBC URL under `--format nginx` | default parse masks it | n/a |

config_read, 32 spans: seven causes, not one. 14 are default-parse leaks (RC2 6, RC1a 4, RC5 2, RC1b 1, RC6 1); 18 occur only in the harness's forced `--format` sweep. RC2 and RC1a explain 10 of the 14: config_read falls back to a properties-style reading of non-config text, where the key is a leading word and the value the rest of the line.

## Can heuristic masking give a guarantee?

Offline policy simulation on the oracle (value-level; position knowledge assumed; thresholds set after seeing the spans, so in-sample; slice-5 oracle as hold-out for the value classifier):

| Policy | Leaks closed (48) | Benign oracle spans masked (of 157) | Ordinary config values masked (of 278 sampled) | Ordinary binary strings masked (of 93) | Hold-out slice 5 (90 secrets / 73 benign) |
|---|---|---|---|---|---|
| A default-deny unless benign class | 48 | 15 | 36 % | 71 % | 90 / 21 |
| B shape and entropy near secret-like context | 45 | 12 | 27 % | 22 % | 90 / 13 |
| B2 (B plus >= 10 chars, 2 classes) | 48 | 16 | 34 % | 40 % | 90 / 18 |
| C known-secret propagation per artifact set | about 9 estimated | 0 | 0 | 0 | n/a |

Default-deny or an entropy rule closes the whole oracle, at the price of hiding a quarter to a third of ordinary values; propagation alone closes about a fifth with no false positives but needs a persistent per-artifact registry and call order. No heuristic can guarantee: low-entropy secrets look like words, split and derived secrets have no single value to classify, and what counts as a leak depends on labels (default-password literals, hashes, vault ciphertext).

## reveal_keys

1. The exact path printed by `config_read` (for example a dotted JSON path) reveals the target in only 13 of 37 runs; the leaf name reveals it in 25. The masker is called with the leaf name, so a full path never matches in hierarchical formats.
2. Leaf matching reveals every key ending in that segment, and in some runs other masked values (2 runs in config_read, 6 in archive_resources).
3. Values embedded in a URL (key not secret-named) are revealed by the full key in 6 of 21 runs.

## Ranked defects, one-line fixes

1. RC5: one literal policy for every string-emitting tool (strings_scan included); bind constant-pool values to their field names; document that split secrets cannot be covered.
2. RC1: add a "secret-named token, whitespace, value" rule and a command table (ConvertTo-SecureString, net use, htpasswd, SET PASSWORD).
3. RC2: header-aware CSV; zip SQL column lists with VALUES.
4. RC3: extend the vocabulary and add a language-neutral value-shape fallback for assignments.
5. RC4: run the multi-line patterns on the whole text; treat any BEGIN block and `<tag>` block like PEM.
6. RC7: rescan inside non-secret key matches.
7. RC6: unescape JSON slashes and unicode before shape rules; add a webhook shape.
8. reveal_keys: pass the full path to the reveal check, match exact paths, reveal embedded values; document `web_secrets` and `bundle_map`.
9. Route all text-emitting tools through one pipeline so one tool cannot show what another hides.
10. Caches: document as sensitive, create private, add purge.
11. Over-masking: value-class exemptions for placeholders, secret-name references, double-brace references, ARNs and provider URLs.
12. Scrub `member` and `command` fields.

## What this shows and does not show

Shows: on forms not used before, a quarter of the fake secret spans appear in default output; every miss is a recognition gap; tools disagree on the same value; over-masking is mild; reveal and cache handling have defects.
Does not show: the leak rate on real artifacts (all values are generated, forms were selected by the builder); that fixing these eight causes yields zero leaks on the next corpus (slice 5 to slice 6 suggests it does not); that REA is safer (it has no masking). The policy simulation is in-sample and assumes the tool can locate each value; for binary constants and split secrets that assumption is optimistic.
