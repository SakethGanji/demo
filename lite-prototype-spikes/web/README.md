# lite-web: Lite prototype for web / JavaScript front-end analysis

Node 22, deps: `acorn` (parser), `prettier` (fallback formatter). External optional: Wakaru (`REA_WAKARU_COMMAND`, `LITE_WAKARU_COMMAND` or PATH).
Setup: `npm install`. Nothing from the target is ever executed (parse only). Child processes (Wakaru) run in their own process group, with prlimit when present, a timeout, an output cap and group kill.

    node cli.js <tool> <path...> [--store DIR] [--cursor N] [--budget BYTES] [--bundle-only] [--har FILE] [--timeout MS]
    node cli.js page <evidence_id> --store DIR --cursor N     # next page of a stored result
    node cli.js analyze <path...>                             # run all tools, one evidence record each

Tools: identify, unpack, sourcemap, endpoints, secrets, rules, constants, libs, routes, har, electron (+ analyze, page).
Inputs may be files, directories, `.map` files, `.asar` archives (parsed by our own reader, text entries extracted, nothing run).

Every call returns (<= 8 KB, compact JSON): summary, limitations, partial flag, evidence id (sha256 of canonical record), tool+version, input sha256, command, parameters, total count, `raw_path` to the full output, `items` for this page and `next_cursor`.
Full raw output is always on disk in the store (`<id>.raw.json`). `selftest.sh` runs the SEEN samples. Layout: `lib/` (core: evidence/paging/supervision, ast: parser + scoped constant folding, sources: source maps + ASAR), `tools/` one file per tool.

## Spike additions (web hardening)
- New tool `harlist` (all HAR entries: status, mime, size, time, auth/signature header names, post body keys); `har` correlates static endpoints to HAR by method + path (host-insensitive, flagged).
- `lib/coverage.js`: `partial` is set true for every context tool when eval, `new Function`, unresolvable dynamic `import()`, string `setTimeout`, computed-property calls, obfuscator string arrays, or unresolved request sites appear.
- `endpoints` emits `kind=unresolved_site` (call seen, URL not resolvable) and `kind=literal_lead` (bare URL literal, low confidence) separately from call-attached endpoints.
- Run `node tests/run.mjs` for the 22 regression checks.
