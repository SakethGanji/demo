# Fix round 8: string literals and raw text masked by default

One shared masker (`lite/masking.py`) now has three entry points beyond `mask_text/mask_value`: `mask_literal` (one raw string value: credential shapes, URL/header/name=value forms, long opaque tokens), `mask_source` (decompiled/source text: literals assigned to secret-named variables, passed to secret-named calls such as `setPassword("..")`, user/password arguments of `getConnection/connect/login/...`, plus every literal through the literal rules; non-literal code such as `this.password = password;` stays readable) and `mask_deep` (every string in a nested result by key). `reveal=true` / `reveal_keys=` are opt-in on every tool below; masked entries are listed in `data.masked` with fingerprints.

| tool | emits values? | masked by default? | test (tests/test_fix8.py unless noted) |
|---|---|---|---|
| strings_scan | raw strings | yes (mask_text), + reveal_keys now | ELF fixture generated at run time; reveal / reveal_keys |
| java_strings (+ sql_only) | constants | yes (mask_literal; sql_only also mask_text) | jar with generated class file |
| net_strings (+ sql_only) | #US strings | yes (was only sql_only `Password=`) | tracked .NET fixture patched in a temp copy |
| native_strings | memory strings | yes (mask_literal) | unit (mask_literal); needs Ghidra for live run, not in fast suite |
| native_dossier | strings, decompiled text, role evidence | yes (mask_literal / mask_source) | unit via mask_source/mask_literal; live run needs Ghidra |
| native_decompile, native_decompile_batch | pseudo-C | yes (mask_source) | unit (mask_source) |
| native_decompile_all | writes .c files to the cache dir | NO, by design: exported files are raw on disk; the tool returns only paths/index | documented limit |
| net_decompile, java_decompile | decompiled source | yes (mask_source) | unit (mask_source); decompilers not installed here |
| net_members, java_members | signatures | signature text through mask_source | unit |
| net_diff, java_diff, native_diff | what-changed strings, diff lines | yes (mask_source / mask_literal over items, then summary built) | unit |
| web_* (templates, endpoints, secrets, rules, constants, libs, routes, electron, har, harlist, sourcemap, identify, unpack) | items | web_secrets: Node masks values itself, always (no reveal); all others: Python `mask_deep` on every item in `_to_lite` | web_secrets/constants/endpoints with generated JS; reveal shows credential URL |
| unpack (NSIS registry/exec records) | install ops | yes (mask_deep), reveal added | fast suite (existing NSIS tests) |
| wrapper tools (wrapfw `_evidence`) | third-party tool text/items | yes (masked unless params reveal), no per-tool reveal | fast suite |
| trackb_bundle `text` excerpt | source lines | already masked (round 7) | test_fix7 |
| evidence `limitations` / `notes` | quote content? | tools only quote counts/names; decompiler error text is not content | grep review |

Known limits: `mask_literal` opaque-token rule (20+ chars mixing letters and digits) can mask legitimate identifiers (GUID-like constants) in `java_strings`/`net_strings`; use reveal_keys/reveal. Source masking is lexical (double-quoted literals only), not a parser: a credential built by concatenation (`"pass" + "word123"`) is not recognised. native_* paths and the real decompilers (Vineflower, ilspycmd) are covered by unit tests on their text rules, not live runs, in the fast suite. `native_decompile_all` files on disk are raw.
