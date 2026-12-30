# Node / JavaScript / TypeScript (incl. bundles and web front ends)

Tools: `web_identify`, `web_unpack` / `web_sourcemap` (recover sources from bundles), `web_routes`, `web_endpoints`, `web_constants`, `web_secrets`, `web_rules`, `web_libs`, `web_templates`, `web_electron`, `web_har` / `web_harlist` (real traffic -> seeds), `web_page`, `config_read` (package.json, .env).
```
lite web_identify dist/                # bundler, minified?, sourcemaps present?
lite web_sourcemap dist/app.js.map     # original sources if the map embeds them
lite web_routes dist/server.cjs        # routes and handlers
lite web_har traffic.har               # request/response pairs as difftest seeds
```
## Traps
- **Number formatting**: JS numbers are doubles: `0.1+0.2`, `(1.005).toFixed(2)` = `"1.00"`, `toFixed` rounds the binary value, `Number.toString` switches to exponent at 1e21 and below 1e-6, `-0` prints `0`, `JSON.stringify(NaN)` = `null`. Integers above 2^53 lose precision (ids!). Money in a JS original is probably cents in integers or strings: find out which.
- **Rounding**: `Math.round(-2.5)` = `-2` (half toward +inf), unlike Java/Python. `parseInt` without radix, `parseFloat("1e3x")`, implicit coercion (`"5" * "2"`, `[] + {}`).
- **Dates**: `new Date("2024-01-01")` is UTC, `new Date("2024-01-01T00:00")` local; month 0-based; `toLocaleString` depends on ICU/locale; DST via `TZ`.
- **Encoding**: Buffer `toString()` defaults to utf8 with replacement chars; `latin1` aliases; strings are UTF-16 (length of emoji = 2).
- **Config vs code**: `process.env.X || default` treats empty string as unset; dotenv does not override existing env; bundlers inline `process.env.NODE_ENV` at build time -> the deployed bundle ignores later config.
- **Async/silent errors**: unhandled promise rejections (exit codes differ by Node version), `.catch(() => {})`, `forEach(async ...)` not awaited, callback errors ignored. Record behaviour on the failing path explicitly.
- **Object key order**: integer-like keys sort first; `Map`/`Set` keep insertion order; target dicts/maps must match when serialised.
- **Express defaults**: `X-Powered-By`, ETag, `404` HTML body `Cannot GET /x`, JSON body parser errors, trailing slash and case-insensitive routes. Record exact bytes of error responses.
- **Minified/bundled input**: names are lost; take names from source maps, string constants and route tables, label the rest `trust: decompiled`. Prettier output is formatting only.
## Verify
http adapter: start the original with `node server.cjs` in the sandbox (port inside the netns); strip `Date`/`ETag` via normalisers (counted). Keep `TZ=UTC`, same Node major.
