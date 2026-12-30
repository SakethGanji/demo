# Java / Kotlin / Spring (source or decompiled)

Tools: `java_descriptors` (web.xml, servlet/filter mappings, Spring XML), `archive_resources` (effective property values, placeholders), `java_members`, `java_decompile` (CFR/Vineflower; decompiled names are guesses), `config_read`, `jdeps` wrapper for package edges, `sql_outline`.
```
lite java_descriptors app.war              # servlets, mappings, filters, init-params
lite archive_resources app.war --include_all true   # application.properties, effective values
lite java_decompile app.jar --class com.x.Fee       # trust: decompiled
```
## Traps (found in our experiments)
- **BigDecimal vs float**: `BigDecimal.valueOf(double)` vs `new BigDecimal(double)` differ; target `Decimal`/`decimal` from the string form. Never port money to `double`. `setScale(2, RoundingMode.HALF_UP)` != banker's rounding (Python `round`, .NET default `MidpointRounding.ToEven`). Check every `RoundingMode`, and `divide` without a scale (throws on non-terminating).
- **Hardcoded values ignoring config**: a property exists in `application.properties` but the code uses a literal (or reads a different key). Trace the actual read site; config presence is not evidence of use. Env var vs file vs default precedence: Spring is env > file > default; say which one the original used.
- **Spring default error bodies**: unhandled errors return Boot's JSON (`timestamp,status,error,path`) or the container's HTML page; legacy servlets return Tomcat HTML. Record exact bytes of error responses; do not replace with your own.
- **Dates**: `SimpleDateFormat` is lenient and uses the JVM default TimeZone; `LocalDate` is strict. Record the zone (`-Duser.timezone`), `Calendar` month is 0-based, week-year (`YYYY` vs `yyyy`) bug at year end.
- **Encodings**: `getBytes()` without charset = platform default; `.properties` files are ISO-8859-1 by spec. Servlet request encoding default is ISO-8859-1 unless a filter sets it.
- **Silent error handling**: `catch (Exception e) {}` or log-and-return-null; keep the swallowed behaviour, add an unknown if the trigger is unclear.
- **Integer overflow / int division / `%` on negatives** differ in Python/JS; `hashCode`, `HashMap` iteration order (output ordering!) are not portable: sort in both or record the order.
- **Reflection/DI**: planner edges miss `@Autowired` by interface and XML bean wiring; read `java_descriptors`/bean XML for the real graph.
## Kotlin
Top-level functions live in `FileKt`; extension functions, `data class` equals/toString formats, `String.format` with `Locale` default.
## Target notes
Python target: `decimal.Decimal` with explicit `quantize`, `ROUND_HALF_UP` where Java used it. Node target: never JS numbers for money (string/BigInt cents). Run the original under the same JDK major version that shipped it.
## Verify
`difftest` http adapter: start original (WAR in embedded Tomcat/Jetty or `java -jar`) inside the sandbox; compare status + headers (normalise `Date`, `Set-Cookie`) + body bytes.
