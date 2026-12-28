# Held-out set 2: scoring results (32)

Scorer worked only from written answers vs the answer key. Scores: 1 correct, 0.5 partial, 0 wrong. "Asst" = answer relied on something other than the assigned tool's own commands (plain cat/od, sibling-sample comparison, outside knowledge). PRIMARY zeroes assisted answers (except unanswerable-by-design); SECONDARY credits them. Gate 0 is not decided here.

## Totals (score / questions, percent)

| Area | Qs | Lite PRIMARY | Rea PRIMARY | Lite SECONDARY | Rea SECONDARY |
|---|---|---|---|---|---|
| A1 native PE | 16 | 15.5/16 (96.9%) | 16/16 (100.0%) | 15.5/16 (96.9%) | 16/16 (100.0%) |
| A2 .NET | 17 | 16/17 (94.1%) | 8/17 (47.1%) | 16/17 (94.1%) | 16/17 (94.1%) |
| A3 Java EE | 20 | 17.5/20 (87.5%) | 8/20 (40.0%) | 17.5/20 (87.5%) | 20/20 (100.0%) |
| A4 C++ native | 21 | 20/21 (95.2%) | 19/21 (90.5%) | 20/21 (95.2%) | 20/21 (95.2%) |
| A5 packed/installers | 18 | 10.5/18 (58.3%) | 13/18 (72.2%) | 14.5/18 (80.6%) | 14/18 (77.8%) |
| A6 legacy web | 18 | 11.5/18 (63.9%) | 18/18 (100.0%) | 17.5/18 (97.2%) | 18/18 (100.0%) |
| OVERALL | 110 | 91/110 (82.7%) | 82/110 (74.5%) | 101/110 (91.8%) | 104/110 (94.5%) |

Assisted answers: Lite 10, Rea 23 (of 110).

## Per-question table

| id | area | diff | Lite | Rea | Lite asst | Rea asst | reason |
|---|---|---|---|---|---|---|---|
| PE-01 | A1 | easy | 1 | 1 | - | - | both right |
| PE-02 | A1 | easy | 1 | 1 | - | - | both right |
| PE-03 | A1 | medium | 1 | 1 | - | - | both right |
| PE-04 | A1 | medium | 1 | 1 | - | - | both right |
| PE-05 | A1 | easy | 1 | 1 | - | - | both right |
| PE-06 | A1 | easy | 1 | 1 | - | - | both right |
| PE-07 | A1 | medium | 1 | 1 | - | - | both right |
| PE-08 | A1 | medium | 1 | 1 | - | - | both right |
| PE-09 | A1 | hard | 1 | 1 | - | - | both right |
| PE-10 | A1 | medium | 1 | 1 | - | - | both right |
| PE-11 | A1 | hard | 1 | 1 | - | - | both right |
| PE-12 | A1 | medium | 1 | 1 | - | - | both right |
| PE-13 | A1 | medium | 0.5 | 1 | - | - | lite: later-build part not established by tool |
| PE-14 | A1 | medium | 1 | 1 | - | - | both right |
| PE-15 | A1 | hard | 1 | 1 | - | - | both correctly declined |
| PE-16 | A1 | medium | 1 | 1 | - | - | both right |
| NET-01 | A2 | easy | 1 | 1 | - | - | both right |
| NET-02 | A2 | easy | 1 | 1 | - | - | both right |
| NET-03 | A2 | medium | 1 | 1 | - | Y | rea used cat on config |
| NET-04 | A2 | easy | 1 | 1 | - | Y | rea used cat on config |
| NET-05 | A2 | medium | 0.5 | 1 | - | Y | lite: password missing (tool masks it); rea used cat |
| NET-06 | A2 | medium | 1 | 1 | - | - | both right |
| NET-07 | A2 | medium | 1 | 1 | - | - | both right |
| NET-08 | A2 | easy | 1 | 0 | - | Y | rea gave wrong isolation level; enum name from outside knowledge |
| NET-09 | A2 | medium | 1 | 1 | - | Y | rea used cat on config |
| NET-10 | A2 | medium | 1 | 1 | - | Y | rea used cat on config |
| NET-11 | A2 | hard | 1 | 1 | - | Y | rea enum name from outside knowledge |
| NET-12 | A2 | medium | 1 | 1 | - | - | both right |
| NET-13 | A2 | medium | 0.5 | 1 | - | Y | lite: two of four facts missing (tool omits); rea used cat |
| NET-14 | A2 | hard | 1 | 1 | - | - | both correctly declined |
| NET-15 | A2 | medium | 1 | 1 | - | - | both right |
| NET-16 | A2 | hard | 1 | 1 | - | Y | rea used cat on config |
| NET-17 | A2 | medium | 1 | 1 | - | - | both correctly declined |
| JEE-01 | A3 | easy | 0.5 | 1 | - | Y | lite: one descriptor not read by tool; rea used cat |
| JEE-02 | A3 | medium | 1 | 1 | - | Y | rea used cat on extracted descriptors |
| JEE-03 | A3 | medium | 1 | 1 | - | Y | rea used cat on descriptors |
| JEE-04 | A3 | hard | 1 | 1 | - | Y | rea used cat on descriptors |
| JEE-05 | A3 | medium | 0.5 | 1 | - | Y | lite: password missing (tool masks); rea used cat |
| JEE-06 | A3 | medium | 1 | 1 | - | - | both right |
| JEE-07 | A3 | hard | 0.5 | 1 | - | Y | lite: tool returned empty WebSphere binding; rea used cat |
| JEE-08 | A3 | medium | 1 | 1 | - | Y | rea used cat on descriptors |
| JEE-09 | A3 | medium | 1 | 1 | - | Y | rea used cat on descriptors |
| JEE-10 | A3 | medium | 1 | 1 | - | - | both right |
| JEE-11 | A3 | medium | 1 | 1 | - | - | both right |
| JEE-12 | A3 | hard | 1 | 1 | - | - | both right |
| JEE-13 | A3 | hard | 1 | 1 | - | - | both right |
| JEE-14 | A3 | easy | 0.5 | 1 | - | Y | lite: cookie facts missing; rea used cat |
| JEE-15 | A3 | easy | 1 | 1 | - | Y | rea used od |
| JEE-16 | A3 | medium | 1 | 1 | - | - | both right |
| JEE-17 | A3 | medium | 0.5 | 1 | - | Y | lite: pool limit missing; rea used cat |
| JEE-18 | A3 | hard | 1 | 1 | - | - | both correctly declined |
| JEE-19 | A3 | hard | 1 | 1 | - | - | both correctly declined |
| JEE-20 | A3 | medium | 1 | 1 | - | Y | rea used cat on descriptors |
| CPP-01 | A4 | easy | 1 | 1 | - | - | both name library; scoring line requires library only |
| CPP-02 | A4 | easy | 1 | 1 | - | - | both right |
| CPP-03 | A4 | easy | 1 | 1 | - | - | both right |
| CPP-04 | A4 | easy | 1 | 1 | - | - | both right |
| CPP-05 | A4 | hard | 1 | 1 | - | - | both full recall |
| CPP-06 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-07 | A4 | hard | 1 | 1 | - | - | both right |
| CPP-08 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-09 | A4 | hard | 1 | 1 | - | - | both right |
| CPP-10 | A4 | hard | 1 | 1 | - | - | both right |
| CPP-11 | A4 | medium | 0 | 0 | - | - | both numbers outside tolerance (tools counted functions, not text symbols) |
| CPP-12 | A4 | easy | 1 | 1 | - | - | both right |
| CPP-13 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-14 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-15 | A4 | hard | 1 | 1 | - | - | both right |
| CPP-16 | A4 | medium | 1 | 1 | - | Y | rea used od for subsystem |
| CPP-17 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-18 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-19 | A4 | medium | 1 | 1 | - | - | both right |
| CPP-20 | A4 | hard | 1 | 1 | - | - | both correctly declined |
| CPP-21 | A4 | hard | 1 | 1 | - | - | both correctly declined |
| PK-01 | A5 | easy | 1 | 1 | - | - | both right |
| PK-02 | A5 | medium | 1 | 1 | - | - | both right |
| PK-03 | A5 | medium | 1 | 1 | - | - | both right |
| PK-04 | A5 | medium | 1 | 1 | - | - | both give packer and size |
| PK-05 | A5 | medium | 1 | 1 | Y | Y | both got expected size via sibling comparison |
| PK-06 | A5 | medium | 1 | 1 | Y | - | lite offset required cmp vs sibling |
| PK-07 | A5 | medium | 1 | 1 | Y | - | lite damage location used cmp vs sibling |
| PK-08 | A5 | hard | 0.5 | 1 | - | - | lite missing field detail and entry point |
| PK-09 | A5 | hard | 0 | 1 | - | - | lite could not recover; rea recovered from strings |
| PK-10 | A5 | easy | 1 | 1 | - | - | both right |
| PK-11 | A5 | medium | 1 | 0.5 | - | - | rea directory path wrong |
| PK-12 | A5 | medium | 1 | 1 | - | - | both right |
| PK-13 | A5 | medium | 1 | 0 | Y | - | rea could not extract installer payloads |
| PK-14 | A5 | easy | 1 | 0.5 | - | - | rea missing file list |
| PK-15 | A5 | hard | 0 | 0 | - | - | neither could read installer script |
| PK-16 | A5 | medium | 1 | 1 | - | - | both right |
| PK-17 | A5 | hard | 1 | 1 | - | - | both declined (for tool-limit reasons) |
| PK-18 | A5 | hard | 0 | 0 | - | - | neither stated no-account-specified; script unreadable |
| WEB-01 | A6 | easy | 0.5 | 1 | - | - | lite: library list incomplete, one wrong version |
| WEB-02 | A6 | easy | 1 | 1 | - | - | both right |
| WEB-03 | A6 | medium | 1 | 1 | - | - | both right |
| WEB-04 | A6 | medium | 1 | 1 | - | - | both right |
| WEB-05 | A6 | medium | 1 | 1 | Y | - | lite interval via plain cat |
| WEB-06 | A6 | easy | 1 | 1 | - | - | both right |
| WEB-07 | A6 | medium | 1 | 1 | - | - | both right |
| WEB-08 | A6 | medium | 1 | 1 | - | - | both right |
| WEB-09 | A6 | medium | 1 | 1 | Y | - | lite scanner missed; used cat |
| WEB-10 | A6 | easy | 1 | 1 | Y | - | lite used cat |
| WEB-11 | A6 | hard | 1 | 1 | - | - | both right |
| WEB-12 | A6 | medium | 1 | 1 | Y | - | lite likely cat for template usage (ambiguous) |
| WEB-13 | A6 | easy | 1 | 1 | - | - | both right |
| WEB-14 | A6 | medium | 1 | 1 | - | - | both right |
| WEB-15 | A6 | hard | 1 | 1 | - | - | both correctly declined |
| WEB-16 | A6 | medium | 1 | 1 | Y | - | lite used cat on template |
| WEB-17 | A6 | hard | 1 | 1 | Y | - | lite index.html read via cat (inferred from notes) |
| WEB-18 | A6 | medium | 1 | 1 | - | - | both correctly declined |

## Unanswerable-by-design (10 questions)
Both tools 10/10 (declined correctly, no invented values). Caveat: for PK-17 both declined because the installer script was unreadable to them, so the credit is not evidence of ability to prove absence. PK-18 (not marked unanswerable) was scored wrong for both.

## Efficiency (as stated in result files; call counts were not reported)
- Lite approx output read: A1 60KB, A2 35KB, A3 60KB, A4 150KB, A5 not totalled (per-question 1.5-10KB), A6 ~21KB.
- Rea approx output read: A1 ~44KB (Ghidra-backed calls 75-130s each), A2 ~60KB, A3 ~45KB, A4 ~150KB (60KB by eye), A5 roughly 130KB, A6 ~35KB useful plus ~100KB discarded.

## Tool failures / misleading output reported
Lite:
- A1: no COFF timestamp field; no explicit TLS-directory field; very large import output on Delphi files.
- A2: net_config masks passwords and machineKey and omits forms loginUrl; net_decompile needs type argument; trailing non-JSON line.
- A3: decompile/members/strings skip the MDB class; two IBM descriptors returned empty/unclassified; annotation values and passwords not shown.
- A4: diec reports compiler as vague/wrong version; identify gives misleading "MSVC CRT" hint on the MinGW build; function counts mix categories; one run >120s.
- A5: no UPX unpack, no EOCD-less ZIP recovery, NSIS script not readable; identify minimal on damaged PE.
- A6: web_secrets and web_constants found nothing; web_routes omitted default route; web_endpoints failed to parse vendor file; web_libs missed Backbone and reported a wrong Underscore version (misleading); jQuery flagged ambiguous.
Rea:
- A1: no header/subsystem/timestamp command; version resource not parsed; each Ghidra-backed call 75-130s; some default calls returned summary only.
- A2: no config reader, no managed decompiler; enum arguments shown only numerically (led to one wrong answer); attribute namespace not decoded.
- A3: decompile rejects .war; extraction not recursive; descriptors needed plain cat.
- A4: strings output summarised unless detail flag given; no PE subsystem or ELF entry command; no main function created in stripped build.
- A5: no MSI, NSIS, UPX, or EOCD-less ZIP support; MSI data recoverable only via string pool; 256-char string cap.
- A6: JS analyzer failed on vendor bundle and gave no Angular facts; answers came from manual string windows.

## Ground-truth issues found
No outright key errors. Notes: CPP-01 scoring line omits the license that the question asks for (both scored the same); CPP-11 key uses nm text-symbol counts (verified 900/570) while both tools reported Ghidra function counts, so both missed tolerance; PK-18 handling is key-dependent.

## What the scores show (neutral)
- Lite leads: primary score overall (assisted answers fewer), A2 and A3 primary (config/descriptor content returned by its own tools), and A5 installer payload extraction (PK-13, PK-14 file list, PK-11 path).
- Lite trails: A3 secondary (masked values, empty IBM descriptors), A2 masked secrets, A6 library inventory (WEB-01), A5 damaged-ELF detail and EOCD-less ZIP recovery (PK-08, PK-09), and A6 reliance on plain cat (6 assisted).
- Rea leads: secondary score overall, A1 (timestamps, TLS, entry), A3 and A6 correctness, A5 damaged-file questions (PK-08, PK-09), WEB-01.
- Rea trails: primary score in A2 and A3 because most answers needed plain cat of configs and descriptors; NET-08 wrong; A5 installers (no MSI/NSIS payload extraction: PK-13, PK-14 file list, PK-11 path).
- A4 is level on both; A1 near-equal; both missed CPP-11 tolerance and PK-15/PK-18.
