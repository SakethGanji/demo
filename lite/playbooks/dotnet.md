# .NET / C# (source or decompiled)

Tools: `net_assembly` (identity, refs, resources), `net_metadata` (types/methods without a decompiler), `net_decompile` (ilspycmd; names may be guesses, obfuscators), `net_config` (app.config, appsettings), `net_strings`, `net_members`.
```
lite net_assembly Legacy.dll
lite net_metadata Legacy.dll --limit 200
lite net_decompile Legacy.dll --type Acme.Fee      # trust: decompiled
lite net_config Legacy.exe.config
```
## Traps
- **decimal vs double**: `decimal` is base-10 with scale preserved (`1.10m` prints `1.10`); `Math.Round(decimal)` default is **ToEven**, `Math.Round(x, 2, MidpointRounding.AwayFromZero)` is half-up. Check the overload. Targets: Python `Decimal` + explicit rounding, Java `BigDecimal`.
- **Culture**: `ToString()`, `double.Parse`, `DateTime.Parse` depend on `CurrentCulture` (decimal comma, date order). Find `CultureInfo.InvariantCulture` vs implicit. Record the culture of the environment that produced the golden outputs.
- **DateTime**: `Kind` (Utc/Local/Unspecified), `DateTime.Now` vs `UtcNow`, DST gaps, `DateTimeOffset`. Tests with fixed clocks only.
- **Encoding**: `File.ReadAllText` detects BOM else UTF-8; `Encoding.Default` differs between .NET Framework (ANSI code page) and .NET Core (UTF-8). `Encoding.GetEncoding(1252)` needs the code pages provider on Core.
- **Config precedence**: `app.config` < env < command line in Core's `ConfigurationBuilder`, order depends on the builder code; `appsettings.{Env}.json` overrides. Values the code never reads are noise.
- **Silent failure**: `try { } catch { }`, `Task` exceptions never awaited, `Process.Start` exit code ignored in a worker loop.
- **Ordering/hashing**: `Dictionary` enumeration order is insertion-ish but not guaranteed; `string.GetHashCode` is randomised per process on Core.
- **Interop/DllImport/COM**: not portable; list as unknown, never invent behaviour.
- **Services/Workers**: cron-like loops (`BackgroundService`, `Timer`) need a fake clock in difftest; record the effect (files, rows), not the timing.
## Verify
cli adapter for console apps (exit code + stdout + stderr + files written in tmpfs); http adapter for ASP.NET. Run the original with the same runtime (`DOTNET_ROLL_FORWARD` can change behaviour) in the sandbox; the Linux CLR differs from Windows on path separators, case sensitivity, line endings (`\r\n`).
