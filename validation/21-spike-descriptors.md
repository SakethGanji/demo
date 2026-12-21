# 21 - Spike: can Lite close the Java EE descriptor and .NET config/metadata gaps with small code?

Date: 2026-12-21. Code: `/home/user/demo/lite-prototype-spikes/descriptors/native_managed/` (copy of `lite-prototype`; the original and `/home/user/morluto/*` were not touched; no git).
Inputs that closed the gaps being tested: `15-eval-dotnet.md` (W on M3-5 config file, P on assembly version and reference list, misleading `net_strings` error on obfuscated assembly), `16-eval-java.md` (`java_classes` rejects an EAR, no descriptor access), `VERDICT.md`.

## 0. Pre-registered question and success criteria (verbatim)

PRE-REGISTERED QUESTION: can these gaps be closed with small, robust code? SUCCESS CRITERIA:
(1) <= 700 lines of new non-test code;
(2) nested archive handling (EAR containing WARs and EJB jars, WAR containing WEB-INF/lib jars) with safe limits (depth, size, entry count) and correct identify output;
(3) descriptor parsing handles Java EE standard descriptors AND common vendor/framework ones (WebSphere ibm-web-bnd, WebLogic weblogic.xml/weblogic-ejb-jar.xml, JBoss/WildFly jboss-web.xml, persistence.xml, Spring applicationContext XML beans and datasource definitions, Hibernate cfg/hbm, log4j configs, Struts struts-config.xml);
(4) .NET: app.config/web.config sections, WCF endpoints and bindings and contracts, connection strings, appSettings, assembly name/version/public-key-token/target framework and the referenced assembly list (with versions), obfuscated-assembly-safe behavior with honest limitation text;
(5) every result is an evidence record with limitations and respects an 8 KB budget with paging;
(6) tested on >= 6 REAL-WORLD open-source archives you download from Maven Central / NuGet / PyPI (e.g. Spring PetClinic or other sample WARs/EARs, jboss/wildfly examples, an old Struts sample, Apache Tomcat example webapps, NuGet packages with .config files), not just our synthetic ones, plus the synthetic bank-portal.ear in /home/user/eval/heldout/managed/ (the held-out set is already burned for Lite, so it is fine to use it now);
(7) no crashes: malformed XML, huge XML, XXE-style entities, billion-laughs, and DTD fetches must be handled safely (no network fetch, no entity expansion).

## 1. Verdict

**FEASIBLE WITH CAVEATS.** Six of seven criteria are met in full; criterion 1 (size) is missed by about 13 percent of code lines (about 26 percent of physical lines). Nothing needed a rewrite of Lite: it is three new tools (`java_descriptors`, `net_config`, `net_assembly`), one small archive walker, a safe XML helper, a handful of edits to `identify`, `managed`, `tools`, `common`. The result is more capable than REA on these specific questions (REA returns names of nested modules or raw strings; it does not parse descriptors or configs), and is weaker than REA only on evidence identity (MVID, IL digests) and on the breadth of vendor semantics (see section 7).

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | <= 700 new non-test lines | **NOT MET**: 793 non-blank code lines, 880 physical lines | section 2 |
| 2 | nested archives, safe limits, correct identify | MET | section 3; hostile tests 12-level / 150k entries / 1.5 GB bomb / path traversal; EAR identified as `EAR / JVM`, Java release, per-module class counts |
| 3 | standard + vendor + framework descriptors | MET for the listed families, with the caveat that vendor descriptors are read generically (key/value records), not semantically | section 4 |
| 4 | .NET config, WCF, assembly identity, references, obfuscation honesty | MET | section 5 |
| 5 | evidence record, 8 KB, paging | MET: 15 real archives, every page <= 8,192 B, pages reassemble to the full item count | section 4 |
| 6 | >= 6 real archives + bank-portal.ear | MET: 13 real WAR/EAR files (Maven Central, Apache archive) plus 2 real distribution zips, 10 real NuGet assemblies, 5 real NuGet config/transform files, plus held-out bank-portal.ear and held-out .NET files | sections 4, 5 |
| 7 | hostile XML | MET: 42 hostile cases, 0 failures, 0 network requests to a local canary listener, no entity ever expanded | section 6 |

## 2. Size (criterion 1), measured

| File (all new) | `wc -l` | non-blank, non-comment |
|---|---|---|
| `lite/archive.py` (nested walker, limits) | 77 | 70 |
| `lite/xmlsafe.py` (safe XML, masking helpers) | 99 | 84 |
| `lite/descriptors.py` (`java_descriptors`) | 367 | 326 |
| `lite/dotnet_meta.py` (`net_assembly`, `net_config`) | 270 | 246 |
| **new files** | **813** | **726** |
| edits to existing files (lines added): `identify.py` +25, `managed.py` +28, `tools.py` +6, `common.py` +8 | 67 | 67 |
| **total new code** | **880** | **793** |

Verdict on the number: 793 code lines against a 700 cap. Missed by 93 lines (13 percent). Notes: (a) 46 lines are over 160 characters (dense style, like the existing prototype); reformatting to 100 columns would add roughly 100 more physical lines, so the true count is not smaller than reported. (b) What could be cut to reach 700 without losing a listed requirement: JSF and CDI readers (8 lines), `.properties` scanning (16), hibernate hbm detail (14), JPA orm.xml (4), P/Invoke and resource lists in `net_assembly` (8), the `tomcat-server`/vendor root aliases (6): about 56 lines, which leaves about 737. Reaching 700 would need dropping a requirement or leaning on a library (`dnfile`, about 35 lines saved in the metadata reader, but a new dependency). So: roughly 750 to 800 lines is the honest size of this feature set, not 700. (c) Tests are separate: `tests/hostile.py` (107), `verify_counts.py` (49), `crosscheck_net.py` (26), `table_real.py` (16), `run_real.py` (20), plus `tests/data/wcf_rich.web.config`.

New runtime dependency: `defusedxml` (pure Python, installed in the system Python; **it is not installed in `/home/user/tools/pyg-venv`**). Without it Lite still imports and every other tool works; the three new tools refuse XML with a clear "install defusedxml" message and never fall back to the stdlib parser.

## 3. What was built

- `identify`: EAR and WAR recognised even with no manifest and no top-level classes (`format: EAR`, `runtime: JVM`, Java release from nested classes, `modules[{archive, classes}]`, `nested_classes`). Fixes the 16-eval bug (`java_classes` rejected the EAR) as a side effect: `java_classes`, `java_members`, `java_strings`, `java_diff` now see module classes of an EAR (`bank-web.war!/com/acme/...`). Checked: `java_strings --sql-only` on bank-portal.ear returns the 3 SQL statements and the JDBC URL; `java_members` lists 7 types.
- `archive.Walker`: in-memory, never extracts to disk. Limits (all recorded as limitations when they fire): depth 4, 100,000 entries, 128 MB per member, 768 MB total read, compression ratio 500x for members over 1 MB, path-traversal names skipped, declared sizes not trusted (reads are capped), corrupt nested archives noted and skipped, duplicate entry names ignored with a count.
- `java_descriptors(path, kind, member, include_libs)`: structure item (modules, type, class counts, annotation-configured classes, unclassified XML with root tag) then one item per descriptor. Items over 3 KB are split into continuation items so paging holds the 8 KB budget; `kind=` and `member=` filter. Loose `.xml` files also accepted.
- `net_config`: app.config, web.config, `*.exe.config`, NuGet `*.transform` and `*.xdt` (flagged as patches, not live config); given a `.dll` it reads the sibling `.config`.
- `net_assembly`: ECMA-335 table reader (about 70 lines: row sizes for all 45 tables, coded indexes, heap sizes) giving assembly name, version, culture, public key token, target framework and 8 other attribute strings, `AssemblyRef` list with versions and tokens, P/Invoke native modules, manifest resources, table counts, obfuscation indicators.
- `net_strings`: no longer says "not a .NET assembly" for an obfuscated assembly. It returns an empty list with an explicit limitation: it IS .NET, the `#US` heap holds N strings, literals are probably encrypted or moved, look for a decode helper, run `net_assembly`.
- `common.view`: a single item that is still too large after string shrinking is now replaced by a preview marker (full item stays on disk), so the 8 KB budget always holds (found by this spike: pages of 8.8 and 9.2 KB occurred before the fix).

## 4. Java results on real archives (criteria 2, 3, 5, 6)

Environment: all runs in-process on the 4-core box, times are wall seconds for `identify` then `java_descriptors`. "Pages" = pages needed at the 8 KB default; "max page" = largest page returned. Every cell below was produced by `tests/table_real.py`; every `ok` flag means pages reassembled to the full item count and no page exceeded 8,192 B.

| Archive (source) | Size | identify | desc time | items / pages / max page | Descriptor kinds parsed |
|---|---|---|---|---|---|
| bank-portal.ear (held-out synthetic) | 5 KB | EAR, Java 11, 2 modules, 7 classes | 0.00 s | 4 / 1 / 3.9 KB | ear, web, ejb |
| bank-ear-2.2.ear (Apache Geronimo sample, Maven Central) | 35 KB | EAR, Java 5, 2 modules | 0.00 s | 4 / 1 / 3.9 KB | ear, web, persistence |
| daytrader-ear-2.1.7.ear (Apache Geronimo DayTrader, Maven Central) | 0.7 MB | EAR, Java 5, 5 modules, 150 classes | 0.03 s | 10 / 3 / 6.7 KB | ear, web, ejb, persistence, jboss-ejb (jboss.xml), jboss-web, geronimo plan |
| struts2-showcase-2.3.37.war (Maven Central) | 13.9 MB | WAR, Java 8, 8,225 nested classes | 0.18 s | 69 / 19 / 7.7 KB | web, spring, struts2 x44 |
| struts2-mailreader-2.3.37.war (Maven Central) | 4.8 MB | WAR, Java 8 | 0.05 s | 11 / 2 / 7.6 KB | web, struts2 x6, tomcat context.xml |
| tomee-webapp-8.0.16.war (Apache TomEE, Maven Central) | 38.8 MB | WAR, Java 9, 93 lib jars, 24,065 classes | 0.38 s | 2 / 1 / 3.2 KB | web |
| cas-server-webapp-3.4.12.war (Jasig CAS, Maven Central) | 19.8 MB | WAR, Java 6 | 0.22 s | 22 / 3 / 7.9 KB | web, spring x15, log4j.xml, persistence, properties |
| continuum-webapp-1.4.2.war (Apache Continuum, Maven Central) | 21.3 MB | WAR, Java 5 | 0.27 s | 24 / 10 / 7.8 KB | web, jboss-web, spring, struts2 x2, log4j.xml |
| archiva-webapp-2.2.4.war (Apache Archiva, Maven Central) | 62.4 MB | WAR, Java 7, 34,383 classes | 0.61 s | 5 / 1 / 6.5 KB | web, spring x2 |
| jspwiki-war-2.11.0.war (Apache JSPWiki, Maven Central) | 33.0 MB | WAR, Java 9 | 0.33 s | 3 / 1 / 3.7 KB | web, geronimo plan (empty) |
| uportal-war-4.3.1.war (Jasig uPortal, Maven Central) | 78.5 MB | WAR, Java 7, 36,722 classes | 0.48 s | 96 / 15 / 8.0 KB | web x5 (44 servlets), spring x70, hibernate.cfg x3, hbm, orm, persistence x3 units, log4j/logback x2, properties, tomcat context |
| struts-mailreader-1.3.10.war (Apache Struts 1 sample, archive.apache.org) | 1.7 MB | WAR, Java 4 | 0.02 s | 4 / 1 / 6.8 KB | web (DTD 2.3 doctype, not fetched), struts-config |
| struts-examples-1.3.10.war, struts-cookbook-1.3.10.war (same bundle) | 2.3 / 1.6 MB | WAR | 0.03 s | 15 / 5, 6 / 1 | web, struts-config x9 and x2 |
| struts-1.3.10-apps.zip (zip of 7 WARs; depth 3: zip > war > lib jar) | 20.4 MB | `ZIP` (not recognised as a Java archive; see limits) | 0.26 s | 35 / 11 / 8.0 KB | web x8, struts-config x17, jsf x2 |
| apache-tomcat-9.0.40.zip (Apache Tomcat distribution incl. `webapps/examples`) | 12.0 MB | `JAR`, Java 8 (heuristic mislabel) | 0.11 s | 16 / 2 / 7.9 KB | web x8 (examples: 17 servlets, 4 filters, 4 listeners, 2 security constraints), tomcat context x5, server.xml |

Peak RSS across all runs: 64 MB for a 78 MB WAR (in-memory walk; nothing written to disk).

### 4.1 Found versus a manual check

Two independent checks:

1. **Automated, independent of the parser** (`tests/verify_counts.py`): counts of `<servlet>`, URL patterns of `<servlet-mapping>`, filters, listeners, security constraints, resource-refs, context-params in `web.xml`; sessions, message-driven, entity, container-transactions in `ejb-jar.xml`; modules in `application.xml`, using regex over comment-stripped raw text and a separate zip walker. Result: **27 descriptors compared across 13 real archives and the held-out EAR (plus the Tomcat zip), 0 differences.**
2. **Manual reading** of the descriptors against the output, for the cases where facts matter:
   - bank-portal.ear (held-out ground truth M6): modules bank-web.war (context root `/portal`) and bank-ejb.jar; servlet Transfer = TransferServlet at `/secure/transfer`; filter AuthFilter at `/secure/*`; listener AuditListener; context-param `portal.jdbc.url` = `jdbc:oracle:thin:@//ora-prd-07.acme.internal:1521/PORTALSVC`; session timeout 15; security constraint `/admin/*` role BRANCH_MANAGER; resource-ref `jdbc/PortalDS` javax.sql.DataSource Container; FeeCalcBean Stateless container-managed; LedgerBean Stateful bean-managed with an all-methods `Required` container-transaction entry, **flagged as contradictory** (the "config smell" in the ground truth); 5 web classes and 2 EJB classes. This answers M6-1, 2, 4, 5 (session), 7 (constraint, resource ref), 9 from descriptors. Not in descriptors (and not claimed): JNDI string `java:/jdbc/LedgerDS`, `FeeLink`'s JNDI name, the hard-coded password; those are class constants, answered by `java_strings` (checked: on the EAR it now works, it finds the JDBC URL and SQL, but its existing credential masking does not catch the `portal_app` / password constants; unchanged pre-existing behaviour).
   - Geronimo bank-ear: context root `/bank`, ejb module and web module, two servlets with mappings `/customer_info`, `/exchange_rates`, persistence unit BankPU (OpenJPA, two datasources, 3 entity classes); annotation scan: 3 `@Entity`, 1 `@Stateless` class (names only).
   - DayTrader EAR: 4 modules from application.xml (context root `/daytrader`), 34 servlets of which 30 have URL mappings (4 are JSP-only and are reported as `jsp`, not as classes), 3 resource-refs; `jboss.xml` JNDI bindings (`ejb/Trade`, JMS factories and destinations); `jboss-web.xml` resource-ref `jdbc/TradeDataSource -> java:jdbc/TradeDataSource`; persistence unit `daytrader` JTA with datasource `jdbc/TradeDataSource` and 4 OpenJPA properties; `ejb-jar.xml` is empty and the EJBs are found only through annotations (2 `@Stateless`, 2 `@MessageDriven`, 5 `@Entity`).
   - CAS 3.4.12: servlet `cas` with 18 URL patterns, 3 filters, 2 listeners, context-params incl. `log4jConfigLocation`, session timeout 5; 15 Spring files (beans listed, ticket registry etc.); log4j.xml with 6 appenders and loggers; persistence unit CasPersistence (6 classes). Spring Web Flow `login-webflow.xml` is listed as unclassified with its root tag.
   - uPortal: Spring `datasourceContext.xml` resolved to `basePooledDataSource` (TomcatDataSourceFactory pool settings) and the three child datasources `PortalDb`, `RawEventsDb`, `AggrEventsDb` (beans that only have a `parent`, with `driverClassName`/`url`/`username`/`password` as `${...}` placeholders); `rdbm.properties` gives the placeholders' values (`jdbc:hsqldb:hsql://localhost:8887/uPortal`, user `sa`); `persistence.xml` three units each pointing at a `hibernate.cfg.xml` (three parsed, 41 mapped classes in the main one); `global.hbm.xml`, `orm.xml`, logback and command-line logback.
   - Struts 1 mailreader: `struts-config.xml` form beans (BaseForm, LogonForm, RegistrationForm, SubscriptionForm), global forwards, actions with type, form, scope, validate, forwards; `web.xml` ActionServlet `*.do` with init-param `config`.
   - Struts 2 (showcase, mailreader, continuum): `struts.xml` packages, namespaces, actions with class, method, results; constants; includes.
   - Tomcat examples: 17 servlets, 4 filters, 4 listeners, 2 security constraints, resource-refs.

### 4.2 Vendor descriptor coverage honesty (criterion 3)

| Family | Real-world file tested | Result |
|---|---|---|
| web.xml, ejb-jar.xml, application.xml | many (above) | structured parse |
| persistence.xml, orm.xml | Geronimo, DayTrader, CAS, uPortal | structured parse |
| Spring beans / datasource definitions | CAS (15), uPortal (70), Continuum, Showcase, Archiva | bean index (`id: class`), datasource / session factory / transaction manager / JNDI lookup beans with properties (secrets masked), imports, component-scan, placeholders, `parent` inheritance for datasources |
| Hibernate cfg / hbm | uPortal | cfg properties and mapped classes; hbm entity, table, id, property names (uPortal's hbm holds only named queries, so its class list is empty: the entity-bearing hbm path was **not exercised on real data**) |
| log4j / logback / log4j2 | CAS, Continuum, uPortal | appenders (class, file, pattern), loggers, levels; undeclared `log4j:` prefix tolerated |
| Struts 1 `struts-config.xml`, Struts 2 `struts.xml` | Struts 1.3.10 apps, 3 Struts 2 WARs | structured parse |
| JBoss `jboss.xml`, `jboss-web.xml` | DayTrader, Continuum | generic key/value records (JNDI names, resource refs, context-root) |
| WebLogic `weblogic.xml`, `weblogic-ejb-jar.xml`, WebSphere `ibm-web-bnd.xml/.xmi` | **no real file found**; only the generic path (root-tag dispatch to the vendor reader) exists | **UNPROVEN on real data.** No open-source archive on Maven Central contained them; the code recognises the roots and harvests records, but its output has not been compared with a real WebLogic or WebSphere descriptor |
| Geronimo, OpenEJB, Tomcat `context.xml`/`server.xml` | DayTrader, JSPWiki, Tomcat | generic records |

## 5. .NET results (criterion 4)

### 5.1 Assembly identity and references: independent cross-check

`net_assembly` was compared with `dnfile` (an independent PE/CLR parser, used only as a test oracle in a scratch venv) on 13 assemblies: name, version, public key token, and the full `AssemblyRef` list with versions had to match.

| Assembly (NuGet unless noted) | name / version / public key token | target framework | refs | match |
|---|---|---|---|---|
| EntityFramework 6.4.4 | EntityFramework 6.0.0.0 / b77a5c561934e089 | .NETFramework v4.5 | 11 | yes |
| EntityFramework.SqlServer | 6.0.0.0 / b77a5c561934e089 | v4.5 | 7 | yes |
| System.Web.Http.WebHost 5.2.9 | 5.2.9.0 / 31bf3856ad364e35 | v4.5 | 8 | yes |
| Newtonsoft.Json 13.0.3 (net45) | 13.0.0.0 / 30ad4fe6b2a6aeed | v4.5 | 8 | yes |
| Microsoft.ServiceBus (WindowsAzure.ServiceBus 5.2.0) | 3.0.0.0 / 31bf3856ad364e35 | v4.5.2 | 19 | yes |
| Unity.Container 5.11 | 5.11.11.0 / 489b6accfaf20ef0 | v4.7 | 5 | yes |
| Castle.Core 5.1.1 (net462) | 5.0.0.0 / 407dd0808d44fbdc | v4.6.2 | 5 | yes |
| System.ServiceModel.Primitives 4.10.3 (netstandard2.0) | 4.10.3.0 / b03f5f7f11d50a3a | none in metadata (stated in limitations) | 2 | yes |
| System.Web.Mvc 5.2.9 | 5.2.9.0 / 31bf3856ad364e35 | v4.5 | 16 | yes |
| log4net 2.0.15 | 2.0.15.0 / 669e0ddf0bb1aa2a | v4.5 | 7 | yes |
| held-out Acme.Ledger v2, Acme.Teller, Acme.Ledger obfuscar | 2.0.0.0 / 1.0.0.0 / 2.0.0.0, no token | net8.0 | 2 / 4 / 3 | yes |

13 of 13 match. Output is 1.8 to 4.5 KB per assembly (inside the 8 KB budget, no paging needed). The held-out ground truth M1-10 ("net8.0, assembly version 1.0.0.0 vs 2.0.0.0") is answered; the second-ledger version 2.0.0.0 matches the ground-truth note.

### 5.2 Config files

Real files: NuGet content files of Elmah 1.2.2 (`web.config.transform`), EntityFramework 6.4.4 (`App.config.transform`, `Web.config.install.xdt`), WindowsAzure.ServiceBus 5.2.0 (`app.config.install.xdt`, contains WCF extension registrations and a SharedAccessKey placeholder), Microsoft.AspNet.Mvc 5.2.9 (`Web.config.install.xdt`, binding redirect), held-out `Acme.Teller.dll.config`. All parsed; the transform files are labelled "patch, not a live configuration". Elmah: httpModules, system.webServer modules, configSections, `location` block. Mvc: binding redirect `System.Web.Mvc 1.0.0.0-5.2.9.0 -> 5.2.9.0` with its public key token. Held-out Teller config: connection string with the password masked (`Password=***`) and the WCF client endpoint (`net.tcp://core-gw.acme.internal:8523/TellerService`, `netTcpBinding`, contract `Acme.Teller.ITellerService`): this closes the previous M3-5 loss.

**Gap in the real-world evidence:** none of the downloaded NuGet packages carries a full WCF service configuration (services, endpoints, bindings, behaviors) or a real connection-strings block; only the held-out client config does. The full WCF path was therefore tested on a hand-written realistic config (`tests/data/wcf_rich.web.config`, written by me, modelled on standard WCF configs): 1 service with 3 endpoints (wsHttp, basicHttp, mex) and a base address, a client endpoint with binding configuration and behavior, two bindings with security mode and credential type, two behaviors including nested `clientCredentials/windows`, three connection strings (SQL with SQL auth, SQL integrated, Oracle with descriptor), appSettings with `ApiKey` and `Mq.Password` masked, system.web (compilation, authorization rules, sessionState with connection string, `machineKey` present with key values withheld, membership provider), httpModules, handlers, binding redirect, diagnostics listener, unknown section `log4net`. Every field was checked by reading against the file; all correct. That is a self-authored test, not independent evidence.

Defects found by real files and fixed during the spike: `publicKeyToken` was masked as a secret (the "token" rule); `clientCredentialType` was masked ("credential" rule); `SharedAccessKey=` in a connection-like value was not masked. All three are corrected and re-tested.

### 5.3 Obfuscated assemblies (honesty)

Held-out `Acme.Ledger-v2-obfuscar.dll` (Obfuscar, HideStrings): `net_assembly` still gives identity, version, the 3 references, and reports two indicators: "5 of 7 type names are 1-2 characters or non-printable" and "#US heap absent or empty although the assembly has code: string literals are removed, encrypted or moved to resources"; the limitation text says static reading may not recover names or strings and that **no decryption is attempted**. `net_strings` now returns an empty list with the "this IS a .NET assembly; literals likely encrypted/removed" limitation instead of the false error. Damaged inputs (truncated at half, zeroed metadata, random bytes, bit-flipped metadata) all return a structured error or a result, never a traceback (section 6).

Not tested: any real-world obfuscated assembly (ConfuserEx, Dotfuscator, SmartAssembly, control-flow obfuscation, packers). The indicators are heuristics tuned against one Obfuscar sample.

## 6. Hostile and malformed input (criterion 7): `tests/hostile.py`, 42 cases, 0 failures

A local HTTP listener on 127.0.0.1 counts any request; entity and DTD payloads point at it. **Requests received: 0.** The `/etc/passwd` content never appeared in any output. Peak RSS of the tool for the zip bombs: 21 MB (the 1.5 GB figure printed by the test script is the test generating the bomb in memory).

| Case | Result |
|---|---|
| billion-laughs in web.xml; quadratic blow-up (50,000 references to a 50 KB entity); XXE `file:///etc/passwd`; XXE to http canary; parameter-entity to http canary | refused: `EntitiesForbidden`, reported as an `unparsed` item, nothing expanded, no fetch |
| `<!DOCTYPE web-app SYSTEM "http://127.0.0.1:port/evil.dtd">` | parsed as a normal web.xml (real files use this pattern), DTD not loaded, no request |
| truncated, mismatched tags, empty file, BOM only, NUL bytes, invalid UTF-8, 5 KB of random bytes | `unparsed` item with "malformed XML: ..."; run continues |
| 5 MB XML | refused: over the 4 MB limit |
| 3.9 MB of 450,000 unclosed nested elements; 120,000 closed nested elements; 3.9 MB of attributes on one element | first: malformed, reported; second: parsed (0.4 s); third: parsed (0.4 s) |
| Highly compressible XML member (> 500x ratio, > 1 MB) | treated as a zip bomb and not read; limitation recorded (also hits legitimate extremely repetitive XML) |
| log4j.xml using an undeclared `log4j:` prefix | tolerated: prefix stripped, noted in the item |
| WAR with a nested jar holding a 1.5 GB member; WAR with direct 1.5 GB XML and 300 MB class member | not read (ratio / member limit), limitation recorded, 21 MB RSS, 0.0 s |
| 12 levels of nested zips | stops at depth 4, limitation recorded |
| 150,000 entries | stops at the entry limit (100,000), `partial`, limitation recorded, 0.9 s |
| path-traversal and absolute member names | skipped and noted (nothing is extracted to disk at all) |
| corrupt nested jar; truncated zip; random bytes named .war; nonexistent path | note on the nested jar; structured errors for the others |
| `net_config`: XXE, billion-laughs, http XXE, truncated, wrong root, 4 MB+ file, binary | structured `xml_refused` / `not_a_config`; no traceback |
| `net_assembly`: truncated at half, 200 bytes, zeroed metadata, random, MZ only, bit-flipped metadata | structured `bad_metadata` / `wrong_input_type`, or a result; first run found an uncaught `IndexError`, fixed |
| entity-bearing XML in a real archive (Struts mailreader `WEB-INF/webtest.xml`, an Ant-style file with `<!ENTITY>` declarations) | refused with the same reason; this is the only legitimate file in the corpus that the safety policy rejects |

Policy trade-off to know about: any XML containing entity declarations is refused. Some legitimate XML (Ant files, DocBook, some `faces-config` or Spring files with internal entities) will show up as `unparsed` rather than being expanded.

## 7. REA comparison (same files, `rea-eval-managed`, CLI)

| Question / file | REA | Lite after this spike |
|---|---|---|
| EAR structure, bank-portal.ear | `inspect-artifact`: 12.8 KB; format `ear`, nested modules listed by name and format; **no descriptor content** (no context root, servlet, EJB type, constraint) | `identify` 1.0 KB + `java_descriptors` 3.9 KB: all of the above |
| DayTrader EAR | `inspect-artifact` 23.6 KB, inventory only | 10 items in 3 pages (<= 6.7 KB each), descriptors parsed |
| Struts 2 mailreader WAR | `inspect-artifact` 6.3 KB, inventory | descriptors parsed (11 items) |
| .NET identity + references, Newtonsoft.Json | `inspect-managed-artifact` 7.8 KB summary: version, token, target framework, **reference count (8) but not the names**, MVID; complete evidence is 1.3 MB and needs paging | 2.7 KB: same identity plus the 8 reference names, versions, tokens |
| held-out `Acme.Teller.dll.config` | `inspect-file-strings` 3.3 KB: raw string runs, password in clear, no structure | `net_config`: parsed connection string (password masked), WCF endpoint and contract |
| Obfuscated Ledger v2 | 6.5 KB, no obfuscation signal, no limitation beyond the generic one | obfuscation indicators plus honest limitation |
| Evidence identity | **REA better**: evidence ids, MVID, per-attribute value hashes, token digests, retained evidence, MVID-bound tokens | Lite: SHA-256 of input, tool, engine, params; no MVID, no IL digests |
| Vendor semantics | REA has no descriptor parsing at all in these runs, so there is nothing to compare | Lite's vendor handling is generic key/value harvesting |
| Speed | 0.9 to 4.6 s per call (node start) | 0.0 to 0.7 s per call in process (identify on a 78 MB war 1.8 s) |

Where REA is better, per the evidence: evidence identity (MVID, IL digests, retained and re-pageable evidence), the managed/native boundary tools (Lite only lists P/Invoke module names), and BAML/protobuf tools (untouched by this spike). Where Lite is now better: descriptor and config content, reference names, obfuscation honesty, size of output.

## 8. Existing behaviour not regressed

`tests/selftest.py managed` on the modified tree: 13 of 14 as before; M10 ("Java what changed") fails identically on the **unmodified** original prototype in this environment (same summary, `TIER2_RATE`, `VERSION`, no `HALF_EVEN -> HALF_UP` string), so it is a pre-existing environment difference, not a regression from this work. The native lane and MCP server were not re-run (not touched); the new tools register through the same `tools.py` registry, so the CLI lists and calls them (`python -m lite --list`).

## 9. What remains unproven

1. **WebSphere and WebLogic descriptors on real files** (no open-source archive found). Only the generic reader exists; its output on real vendor files is unverified.
2. **Real obfuscated .NET** (ConfuserEx, Dotfuscator, control-flow obfuscation, packers): only one Obfuscar sample. The indicator thresholds are untuned.
3. **Real WCF server configuration**: only a self-written config was used for services/behaviors; real-world variations (custom binding elements, `system.serviceModel` extensions, `configSource`, `<location>` overrides, config inheritance from machine.config, `.svc` files, `web.config` transforms applied in order) are not interpreted. `configSource="x.config"` references are not followed.
4. **Annotation-driven Java EE**: servlets, URL patterns, EJB names, JNDI names declared with annotations are detected by class (names only), not parsed. Spring Boot fat jars (`BOOT-INF/lib`) were not tested; component-scan results are not resolved. Java EE descriptors in `WEB-INF/lib` jars are not parsed by default.
5. **Semantic cross-checks** (does the servlet class exist, does the mapped EJB exist) are not done; only one contradiction check exists (bean-managed vs container-transaction).
6. **Hibernate hbm with real entities**: the only real hbm file had no entities; the entity path is unexercised on real data.
7. `identify` heuristics: a plain zip holding WARs reports `ZIP`; a distribution zip with a few top-level classes (Tomcat) reports `JAR`. `java_descriptors` still works on both.
8. **Scale beyond 80 MB**: tested up to 78 MB WAR (0.5 s). The 768 MB total read budget and 100,000 entry cap are untested at their edges with real data (only with synthetic bombs).
9. Output masking is by key name and a few value patterns; a secret under an innocuous key name will be shown. Existing Lite `java_strings`/`net_strings` masking is unchanged and misses class-constant passwords.
10. Maintenance cost: the metadata table reader (row layouts for ECMA-335) is the single piece that a mistake would silently corrupt; it is covered by the 13-assembly oracle comparison but not by fuzzing beyond the damaged-input cases.

## 10. Bottom line for the decision

The Java EE descriptor gap and the .NET config/metadata gap are closeable with small, robust code: about 790 code lines (not 700), no new heavy dependency (`defusedxml`, pure Python), and verified against 13 real WAR/EAR files and 2 real zips, 13 real or held-out assemblies and 6 real or held-out config files, with 0 differences on 27 descriptor structure counts and 13 of 13 assembly identity/reference matches, and 0 failures in 42 hostile cases. It would turn the Java EAR M6 loss (7 correct for REA vs 5 for Lite) and the .NET config and metadata losses into Lite wins on those questions, and it removes two of the three reasons `VERDICT.md` gave for keeping REA beside Lite for Java and .NET. Remaining reasons to keep REA nearby: evidence identity (MVID, IL digests), managed/native boundary verification, BAML/protobuf, and the unproven vendor-descriptor and obfuscation points above.

## 11. Reproduce

```
cd /home/user/demo/lite-prototype-spikes/descriptors/native_managed
export LITE_HOME=$(mktemp -d)          # needs python with defusedxml
python3 -m lite java_descriptors /path/app.ear [--kind web] [--member web.xml] ; python3 -m lite page <next_cursor>
python3 -m lite net_config web.config ; python3 -m lite net_assembly some.dll ; python3 -m lite identify app.ear
python3 tests/hostile.py                      # 42 hostile cases + network canary
python3 tests/verify_counts.py a.war b.ear    # independent descriptor counts
python3 tests/crosscheck_net.py *.dll         # needs dnfile (test oracle only)
python3 tests/table_real.py a.war b.ear       # per-archive table with paging check
```
Downloads used (all public): Maven Central `org/apache/geronimo/samples/bank-ear/2.2`, `org/apache/geronimo/daytrader/daytrader-ear/2.1.7`, `org/apache/struts/struts2-showcase/2.3.37`, `struts2-mailreader/2.3.37`, `org/apache/tomee/tomee-webapp/8.0.16`, `org/jasig/cas/cas-server-webapp/3.4.12`, `org/apache/continuum/continuum-webapp/1.4.2`, `org/apache/archiva/archiva-webapp/2.2.4`, `org/apache/jspwiki/jspwiki-war/2.11.0`, `org/jasig/portal/uportal-war/4.3.1`; archive.apache.org `struts/1.3.10/struts-1.3.10-apps.zip`, `tomcat/tomcat-9/v9.0.40/bin/apache-tomcat-9.0.40.zip`; NuGet `newtonsoft.json 13.0.3`, `log4net 2.0.15`, `entityframework 6.4.4`, `elmah 1.2.2`, `windowsazure.servicebus 5.2.0`, `microsoft.aspnet.mvc 5.2.9`, `castle.core 5.1.1`, `microsoft.aspnet.webapi.webhost 5.2.9`, `unity 5.11.10`, `system.servicemodel.primitives 4.10.3`, `nlog.config 4.7.15`. No file from PyPI was needed. Scratch downloads are under the session scratchpad, not in the repo.
