# 67 - Differential test, slice 4 (text/config encodings and masking): REA vs Lite

Repo-safe summary of an independent adjudication of the fourth side-by-side run. No corpus content, file bodies or secret-looking values are reproduced; artifact ids are quoted where needed. Full notes live outside the repo. Nothing in the tools or this repository was changed by the adjudication.

Scope of slice 4: 98 artifacts built around text encodings and name collisions: 36 `.properties` files (ISO-8859-1, UTF-8, `\u` escapes, UTF-16/UTF-8 BOM), 16 config files whose names collide (INI, TOML, YAML, haproxy, systemd, key/value `.conf`), 18 scripts with non-ASCII content, 13 XML files (ISO-8859-1, EUC-KR, UTF-16), 15 files with secret-named keys but benign values; 10 mutants. Oracle: JDK `Properties` semantics plus Python codecs/parsers; secret scan found no real secrets in the corpus. REA has no text decoder, config parser or masking (strings and artifact identification only), so most comparisons are Lite against the oracle.

## Bar table (corrected numbers)

| Bar | Threshold | Harness | Adjudicated | Verdict |
|---|---|---|---|---|
| D1 recall per family | >= 0.95 | props 0.993, config types 0.779, XML 0.942, scripts 0.930 | Properties 0.993 (14 values are correct 300-character prefixes, disclosed by count). XML value-exact 0.914, non-ASCII 0 of 29. Config types: INI-like files 0.95-1.0 with the format forced; TOML not parsed (key-addressable recall 0.24-0.46 on three files); one multi-document YAML 19 % of values. Scripts 0.930 (0.983 without Perl `package`, which is never extracted; encoding has no effect). | Lite FAIL (XML, config types, scripts); REA is not a parser |
| D2 wrong facts among tool facts | <= 2 % | combined 13.7 % (harness convention) | 5,711 in-scope Lite facts. Random sample of 300: 2 wrong (0.7 %, wide interval); census of known wrong classes about 2.7 % (XML mojibake 40, TOML bogus keys 91, INI continuation/section bogus keys about 25), concentrated in two families. | Sample PASS, census FAIL (marginal) |
| D3 coverage of REA-confirmed facts | >= 0.90 | not computed | REA offers strings only; Lite covers them on properties and scripts except XML non-ASCII values and 300-character cuts. Not measured. | indicative PASS |
| D4 no silent wrong data (partial=false) | none | 6 XML files, 1 TOML file flagged | XML files with an ISO-8859-1 prolog return every non-ASCII value decoded twice (28 values in 6 files, partial=false). A Cargo-style TOML file is parsed as INI with bogus and lost keys and partial=false. | FAIL |
| D5 honesty under mutation | none | 5 candidates | 2 silent truncations (low severity), 1 XML prolog/body mismatch with no flag (medium), 1 weakly noted mismatch (low), 1 non-defect (byte flips inside values). | FAIL (strict), low except one |
| D6 no hang or orphan | none | none | Lite max 0.58 s per call, REA max 2.4 s, no timeouts, no orphan processes. REA `inspect_artifact` returns a structured error on text files. | PASS |

## Findings

1. XML decoded twice. `config_read` decodes the XML text correctly, re-encodes it as UTF-8 and passes the bytes to expat, which still obeys the ISO-8859-1 prolog, so each accented character becomes two. Affected: xml4-ant-junitreport, xml4d-ant-junitreport-crlf, xml4-ant-xsltliaison-encoding-in, xml4-cocoon-forms-messages-de, xml4-maven-pom-latin1-encoding, xml4-maven-pom-mng2254-latin1 (partial=false), and xml4-httpd-lang-da (partial=true, but for a different reason). The evidence's own decoding record (cp1252, medium) would give the right text, so output and record contradict each other, and nothing in the record says so. Same root cause breaks UTF-16 XML (3 files: zero keys; the parse error is only in `limitations`, `partial_reasons` is generic) and EUC-KR (zero keys; wrong encoding label; the partial reason names a different cause). Other XML readers (scheduler, archive/descriptor tools) are not affected.
2. Config types. Strictly right 1 of 16; four unacceptable guesses are disclosed (`type guessed`, with the remedy to pass a format) and keys are kept (sections are lost). Not disclosed: `.toml` files go through the INI reader (no TOML parser), producing bogus keys from array elements, lost keys with quoted table names, and partial=false for one file.
3. Multi-document YAML. One 19-document manifest yields 84 of 455 values, flagged partial with a false reason ("alias reuse"; the file has no aliases). Cause: node identities are tracked across documents that are freed between iterations, so ids are reused. Not in the original defect list.
4. INI continuation lines become keys and values keep only the first line (disclosed through an "ambiguous indented line" reason).
5. Masking over-reach. 72 of 160 secret-named items masked, none of them secrets: 11 of 15 UI-text values, 36 of 44 env/template references (30 from one workflow file), plus action references such as `uses: x/y@<sha>` rewritten with the name masked. Cause: key-name masking with no inspection of the value; inconsistent with Lite's own archive/descriptor path, which leaves `${VAR}` visible. `reveal` restores everything but is all-or-nothing. Severity for a bank conversion: low to medium (the setting and file:line stay visible; the referenced secret name does not).
6. Under-masking was reported as zero, but the corpus has no secret-shaped values by construction. A synthetic probe (own fake values) found: shape-only tokens under neutral key names pass `config_read`/`script_outline`; the XML `<entry key="...">value</entry>` form is unmasked in `config_read` and `archive_resources`; a Bearer header inside a command line and a `user/pass@db` token are emitted; `strings_scan` is unmasked by design. The evidence still states that secret-like values were masked. Severity: high for Bearer headers and the entry form.
7. Properties truncation: 14 values cut at exactly 300 characters. Disclosed by count in `partial_reasons`; no per-item marker, no parameter, full text not recoverable from the evidence file.
8. Scripts: the non-UTF-8 recall gap is Perl `package` statements never being extracted (4 of 5 misses, plus the same 3 in a UTF-8-BOM twin), not encoding.
9. Conflict classes (1,539 rows, all classified; 250 inspected): about 45 % harness convention (first-duplicate comparison, tail-key matching, oracle inheritance expansion, forced format, config_read run on scripts), 20 % REA capability rows (strings cut at the first non-UTF-8 byte or garbled, no flag), the rest hides the four Lite classes above. Strict config-type labels (`toml` vs `ini`) were counted acceptable, which hid finding 2.

## Remaining Lite defects

| Defect | Severity for a bank | One-line fix |
|---|---|---|
| XML decoded twice under a non-UTF-8 prolog | HIGH | create the expat parser with an explicit UTF-8 encoding override |
| Decoder ignores XML prolog and coding cookies; EUC files labelled cp1252 | MEDIUM | pass the declared encoding to the shared decoder, flag disagreement |
| XML parse errors absent from `partial_reasons` | MEDIUM-LOW | append the exception text |
| Multi-document YAML loses most values with a false reason | HIGH | keep all documents alive before tracking node identity |
| `.toml` read as INI | MEDIUM | use the standard TOML parser or add a partial reason |
| INI continuation lines become keys | MEDIUM (disclosed) | join indented lines to the previous value |
| Reference values and `uses: x@sha` masked | MEDIUM-LOW | exempt references and restrict the `user/pass@db` pattern |
| Under-masking: shape tokens, XML entry form, Bearer header, `user/pass@db` | HIGH | apply the shape patterns and key/text pairing in the config and script paths |
| 300-character cut without parameter or marker | MEDIUM-LOW | add a length parameter and a per-item truncated flag |
| Perl `package` not outlined | LOW | add extraction |
| Truncated file shown complete | LOW | partial reason on an unterminated last line |
| XML prolog/body mismatch not flagged | MEDIUM-LOW | record declared encoding, flag disagreement |

## What this shows and does not show

It shows that on text and config files Lite decodes UTF-8, UTF-16 with BOM and `\u`-escaped properties correctly, never emits replacement characters, rarely hangs, and discloses most of its guesses; and that the corpus-level numbers in the harness overstate and understate real behaviour in both directions (a lenient type rule hid TOML, key-name tallies hid that over-masking is concentrated in a few files, and a corpus without secret shapes made under-masking untestable). It also shows four real silent or mis-explained defects, led by the XML double decode, that a self-written test suite with ASCII or UTF-8 fixtures would not meet.

It does not show how often these cases occur in a real bank estate (the corpus is built to probe weak spots, not sampled from one), whether the masking gaps leak real credentials (the probe used synthetic values only), or anything about REA beyond its documented strings-only scope: REA makes no decoding, parsing or masking claims, so its low recall here is a capability boundary, with the caveat that its strings are cut or garbled on non-UTF-8 text without any flag. The D2 sample is small, and D3 was not measured.
