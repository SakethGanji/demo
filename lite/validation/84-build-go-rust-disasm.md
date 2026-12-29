# 84 - go_pack, rust_pack, native_disasm

Static, bytes-only tools (nothing is executed; no Ghidra). Code: `lite/binstr.py` (ELF/PE image map, (ptr,len) string slices, lea+len code refs), `lite/gopack.py`, `lite/rustpack.py`, `lite/disasm.py`; registry line in `lite/tools.py`; tests in `tests/test_go_rust_pack.py` (wired into `tests/run_all.py`, registry group `gorust(3)`).

## native_disasm
`target` = 0xADDR or name (ELF .symtab, or gopclntab names for stripped Go), `end=` or `length` (default 256; sized symbols use their size). Wraps `objdump -d --no-show-raw-insn`. Rejects ranges over 65536 bytes (`range_too_large`), unmapped addresses, unknown names. partial when the instruction cap cuts output, a symbol has no size, the address is in a data section, or objdump is missing (hex fallback, no instructions).

## go_pack
Build info (Go version, main path, module, deps, build flags) from the inline or pointer buildinfo blob; functions with file:line from gopclntab (magics 1.16 / 1.18 / 1.20+; Go 1.2-1.15 layout reported unsupported); user / std / dependency classes (generic shape suffixes and `vendor/` handled); string literals split out of the concatenated table by data (ptr,len) tables and x86-64 `lea rip` + length-immediate code refs, with the user functions that reference each string; leftover rodata runs as `unsplit_run`; struct tags with field names and `main.` type names via descriptor-shaped byte patterns (heuristic, always flagged partial).
Known limits: code-ref lengths are mov immediates, so comparison widths can give short fragments of a longer literal; non-amd64 gets data-table strings only; Mach-O is detected but not mapped.

## rust_pack
rustc version/commit (`.comment`, `/rustc/<hash>/`), std crates, registry/vendored dependencies with versions, user source paths, panic locations (file:line:col from Location tables), user vs std/dependency strings (code adjacent to a user-file panic location marks user code; known std message shapes mark std), fmt templates rebuilt as `a {} b` from (ptr,len) piece arrays (older rustc) or the length-prefixed 0xC0-marker stream (rustc 1.9x), inlined-main hint when the user crate has no symbols. All classification is heuristic and flagged partial.

## Results (fixtures built at run time, tests all PASS)
- Go `-ldflags '-s -w'` fixture: module `example.com/ratesvc`, go1.24.7, `main.quote` at main.go:9, strings `/v2/ledger/settle`, `^ACCT-[0-9]{8}$`, `surcharge-tier-gamma:%s` attributed to user functions, tags `json:"region_code"`/`json:"fx_rate"` with field names, type `*main.Config`.
- Rust `strip = true` release fixture: rustc 1.97.0, panic location `src/main.rs:5`, template `settlement-batch started for desk EMEA-77 with fee {}` classed user (rustc inlines literal args into the template).

## Delivered samples (read-only, no answer key used)
- app5 (Go, `svc`): go1.24.7, module `bank/router`, `-trimpath`, CGO off, 6225 functions of which 11 user (`main.loadConfig`, `ibanValid`, `fee`, `valueDate`, `route`, `allow`, `main` and closures with line numbers); about 30 user-attributed string literals (regex, ISO20022-style codes, route paths, env var names, JSON bodies); a few code-ref fragments are truncated (see limits).
- app6 (Rust, `eod`): rustc 1.97.0, deps addr2line/gimli/miniz_oxide/rustc-demangle (std's own), 203 panic locations (11 in `src/main.rs` with lines), 30 fmt templates (5 user-class: `TOTAL recs={} interest={} fees={}`, `{} {} {} int={} fee={} new={}`, `ERR line={} code={}`, ...), inlined-main hint true. A handful of std strings leak into the user class because the user code window is address-adjacency based.
