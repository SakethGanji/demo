# PHP

Tools: `script_outline` (limited PHP), `unit_planner` (namespaces, `use`, `require/include`), `config_read` (php.ini, .env, composer.json), `script_secrets`, `sql_outline`, `web_templates` for template fragments. PHP support in the analysers is shallow: expect to read source with plain `grep` and `php -l`.
```
lite unit_planner SRC --out plan.json
lite config_read php.ini
grep -rn "require\|include\|\$_GET\|\$_POST\|mysqli_\|PDO" SRC
```
## Traps
- **Loose typing**: `==` coercion (`"abc" == 0` was true before PHP 8, `"1e3" == "1000"` true), `switch` uses `==`, `in_array` without strict, string-to-number comparisons; PHP 7 vs 8 differ. Find the PHP version the original ran (composer.json `require.php`, Dockerfile) and run that.
- **Numbers**: `round()` is half away from zero with pre-rounding quirks; `number_format` rounds half up; `floor`/`intdiv`; `bcmath` (`bcadd`, scale truncates, never rounds) is the money tell: port to decimal with truncation, not rounding. Int overflow silently becomes float.
- **Dates**: `date()` uses `date.timezone` / `TZ`, `strtotime` parses many formats and relative text (`"next monday"`), `mktime` out-of-range normalises.
- **Encodings**: strings are bytes; `strlen` != `mb_strlen`; `htmlspecialchars` default flags changed in 8.1; `utf8_decode`; DB connection charset.
- **Config vs code**: `php.ini` / `ini_set` / `.htaccess` change behaviour (`display_errors`, `error_reporting`, `memory_limit`, `precision` and `serialize_precision` change float printing!). Superglobals: `register_globals`-style code in old apps.
- **Silent errors**: `@` suppression operator, `or die(...)`, ignored `mysqli_query` false returns, warnings printed into the response body (changes bytes!), `error_reporting(0)`.
- **Array order**: PHP arrays are ordered maps; `sort` is not stable before 8.0; keys that look like ints are cast.
- **Includes**: include paths resolve via `include_path`, relative to the cwd, not the file: planner edges for dynamic `include $x` are missing.
## Verify
cli adapter (`php script.php`) or http adapter with `php -S 127.0.0.1:PORT` inside the sandbox; capture warnings in the body (they are behaviour). Same PHP minor, same ini via `-c`.
