# Native: C / C++ / Go / Rust (binaries or source)

Tools: `identify`, `elf_info`, `pe_info`, `strings_scan`, `native_info`, `native_functions`, `native_decompile`, `native_decompile_all` (resumable bulk export), `native_xrefs`, `native_callgraph`, `native_dossier` (one-call function brief), `native_match`, `native_trace` (symbolic walkthrough), `native_disasm`, `go_pack`, `rust_pack` (symbols/packages from stripped Go/Rust). Ghidra tools are slow: expect minutes and `call_timeout` partials.
```
lite identify ./prog && lite elf_info ./prog
lite native_functions ./prog --user_only true
lite native_dossier ./prog main
lite native_decompile_all ./prog --out work/src       # resumable, index.jsonl
lite go_pack ./goprog                                # package/function names recovered
```
Source available: `unit_planner` graphs `#include` and Go package imports; header and implementation are separate files, convert them together (the planner keeps include cycles together).
## Traps
- **Pseudo-C is not source**: variable names, types, struct layouts and loop shapes are guessed; `undefined4`, casts, and merged functions (inlining, folding by the compiler) are normal. Names recovered by `native_match` are matches with a confidence, not facts. Verify by running, not by reading.
- **Integer semantics**: C `int` overflow is UB (signed) / wraps (unsigned), `>>` on negatives, `char` signedness, `size_t` 32 vs 64, integer promotion, `%` sign. Target Java `int` wraps, Python is unbounded: mask explicitly.
- **Floating point**: x87 vs SSE, `float` vs `double` intermediates, `printf("%.2f")` rounds the binary value (ties to even on the exact binary), `-ffast-math`. Fixed-point money in C is usually integers with a scale: find the scale constant.
- **Endianness / layout**: struct padding, `#pragma pack`, `fread` of structs, byte order of file formats (checksum fields!), `wchar_t` 2 vs 4 bytes.
- **Encodings**: byte strings in unknown code pages; `setlocale`; compare bytes, not decoded text.
- **Hardcoded values ignoring config**: tables/constants in `.rodata` (`strings_scan`, `native_find_constant`) override or default config files; list them as claims.
- **Silent errors**: ignored return codes of `fopen/fread/write`, `errno` not checked, `system()` exit status masked.
- **Go**: goroutines + select order nondeterministic, map iteration order randomised, `time.Now` in output; **Rust**: panics abort with exit code 101, integer overflow wraps in release, checks in debug.
- **Packed/obfuscated**: `unpack` (UPX/NSIS); if stripped and packed, do not claim anything about logic you did not observe.
## Verify
cli adapter (argv/stdin/files; compare stdout bytes, exit code, output files) or the `bytes` adapter for codecs. Fuzz-ish boundaries from `generate`; run under the sandbox (never the binary outside it).
