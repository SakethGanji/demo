# Wave-1 tooling research: database logic, integration formats, scripts/batch, end-user computing

Date: 2026-12-21. Scope: non-mainframe legacy, source or definition files assumed to exist.
Purpose: find wrappable CLI/library tools for provider-style integration into a vendored REA.

## How to read the evidence tags

- **[V]** verified this session by fetching the cited page (URL in the row or the Sources list).
- **[K]** from general knowledge, NOT verified this session. Treat as a lead, re-check before committing.
- **[?]** could not determine. Fetched GitHub pages usually did not show release dates (the Releases
  panel was empty in the page text), and the GitHub REST API was blocked in this environment
  (HTTP 403). So "latest release date" is verified only where a PyPI page gave it.
- Star counts are as shown on the GitHub page when fetched, i.e. 2026-12-21.

## Cross-cutting findings

1. No single open-source tool covers PL/SQL + T-SQL + DB2 + Sybase with lineage. Expect a
   per-dialect stack: SQLGlot or sqlfluff (breadth), SqlScriptDOM (T-SQL, exact), ANTLR PL/SQL grammar
   (Oracle procedural), plus commercial GSP/SQLFlow for the gap (Sybase, DB2 procedural).
2. Procedural logic (PL/SQL, T-SQL bodies, DB2 SQL PL, Sybase T-SQL) is the weak spot of the
   Python lineage tools. SQLGlot and sqllineage target set-based SQL (SELECT/INSERT/MERGE). Neither
   page claims procedural-body support [V] (sqlglot, sqllineage pages). Business-rule extraction from
   procedures therefore needs a real grammar (ANTLR/ScriptDOM) plus our own visitor, or a commercial parser.
3. Most "message/format" libraries are Java. A Java runtime sidecar is a platform decision, not a per-tool one.
4. Copyleft hits that matter to a bank: **jPOS (AGPL-3.0) [V]**, ShellCheck (GPL-3.0) [V],
   mdbtools (GPL utilities, LGPL libs) [V], bots-edi-parser (GPLv3) [V], cb2xml (LGPL-2.1) [V],
   JSqlParser (LGPL-2.1 OR Apache-2.0, choose Apache) [V]. Running an unmodified GPL CLI as a
   separate supervised subprocess and consuming its output is generally not "linking", but have
   counsel confirm; AGPL is the one to avoid embedding or modifying. This is a legal question, not
   resolved here.
5. Honest gap list (no good OSS found this session): Informatica PowerCenter and DataStage lineage,
   IBM ACE/IIB message flows, Crystal Reports .rpt, Autosys JIL, Windows batch, Sybase procedural SQL.

---

## 1. Database logic

Questions an agent asks: "What rule does this procedure implement?" "Which tables/columns does it read or
write?" "What calls it / what does it call?" "Which triggers fire on this table?" "Where does column X come from?"

| Tool | What it does | License | Maturity | Runtime / CLI | In -> Out | Fit and gaps |
|---|---|---|---|---|---|---|
| **SQLGlot** | SQL parser, transpiler, optimizer, AST access, diff | MIT [V] | ~9.9k stars, pushed 2026-12-21 [V] | Python; library (CLI not confirmed) | SQL text -> AST (Python objects; JSON via own serializer [K]) | Official dialects incl. Oracle, TSQL; Teradata community; **DB2 not listed, Sybase not listed** [V]. Lineage module exists [K] (the README page did not mention it). Procedural bodies: page silent. Best for "what tables does this statement touch" and column lineage on set-based SQL. |
| **sqllineage** | Table and column lineage from SQL | MIT [V] | 1.7k stars [V]; v1.5.9 released 2026-09-05; Python >=3.10 [V] | Python CLI + lib | SQL file/-e -> text; no JSON mentioned [V] | Good table-level answers, column-level with `-l column`. Unparsable SQL raises error; wildcards unresolved without metadata; no stored-procedure support mentioned [V]. We would wrap the library and emit JSON ourselves. |
| **sqlfluff** | Linter/parser with many dialects | MIT [V] | v4.6.1 on PyPI, Python >=3.10 [V]; release date [?] | Python CLI + lib | SQL -> `sqlfluff parse --format json` parse tree [K] | Dialects incl. oracle, tsql, db2 [K]. Strong "does it parse and what is the structure" check, weak on semantics. Parse trees are verbose (budgeting needed). |
| **Microsoft SqlScriptDOM** | Full-fidelity T-SQL parser and AST, includes procedural T-SQL | MIT [V] | 289 stars [V]; Microsoft-owned | .NET library (not a CLI; we write a small wrapper). Linux via .NET [K] | T-SQL -> AST -> our JSON | Best exact answer for T-SQL (SQL Server, and Sybase ASE T-SQL only partly [K]). Needs a thin .NET host. Source: [MS blog](https://techcommunity.microsoft.com/blog/azuresqlblog/scriptdom-net-library-for-t-sql-parsing-is-now-open-source/3804284). |
| **ANTLR grammars-v4** | Grammar repository; includes PL/SQL, T-SQL, others | repo license not shown on page [?] (BSD/MIT-style per-grammar [K]) | 11.1k stars [V]; cobol85 and awk confirmed in listing [V]; plsql/tsql/db2 present in the repo [K], not seen in truncated listing | JVM/any ANTLR target | Source -> parse tree | Raw material, not a tool. Gives PL/SQL procedural structure, but we must write visitors for call graph, DML targets, rule text. Cost: L per dialect. |
| **bytebase/plsql-parser** | ANTLR4 Oracle 11g/12c PL/SQL parser packaged | Apache-2.0 [V via search] | last pushed Dec 2024 [V via search], so slow | Go/ANTLR [?] | PL/SQL -> parse tree | Most maintained packaged PL/SQL parser found; no lineage built on it. [Search result](https://github.com/bytebase/plsql-parser) |
| **JSqlParser** | Java SQL parser (Oracle, MSSQL, Sybase, DB2, others) | LGPL-2.1 OR Apache-2.0 [V] | 6.0k stars [V]; release date [?] | Java lib | SQL -> Java AST | Lists Sybase and DB2 dialect support [V], more than SQLGlot. Statement-level, not procedural blocks [K]. Good for table extraction in DB2/Sybase statements. |
| **SchemaCrawler** | Extract schema, FK graph, lint, diagrams from a live DB via JDBC | multiple licenses; types not named on page [V partial]. Commonly cited as LGPL/EPL/Apache mix [K] | 1.8k stars [V]; Java 17+ [V] | Java CLI, Docker image [V] | Live DB -> text, diagrams, RDF, scripts [V]; JSON/YAML serialization [K] | Answers "what tables/views/routines/triggers exist and how do they relate" if we have a DB (or a restored dev copy). Not a code analyzer. Needs JDBC access, so read-only credentials. |
| **OpenLineage / Marquez** | Lineage event spec and metadata store | Apache-2.0 [V for OpenLineage]; Marquez [K] | OpenLineage 2.8k stars [V] | Spec + clients; Marquez is a service | Events -> graph API | The page did not mention a static SQL parser [V]. Useful as an OUTPUT schema for our lineage facts, not as an analyzer. Marquez is a server, wrong shape for a supervised CLI. |
| **Gudu General SQL Parser / SQLFlow** (commercial) | Parser SDK (Java/.NET) and lineage product, many vendors | Commercial | AWS Marketplace on-prem listed ~USD 6.8k/yr [V via search]; per-server license [V via search] | Java/.NET SDK; on-prem option | SQL -> lineage JSON [K] | Claims 15 to 30+ vendors, but DB2/Sybase/PL/SQL support not confirmed [?]. Strongest candidate to fill the Sybase/DB2/Oracle procedural gap. Source: [ComponentSource](https://www.componentsource.com/product/gudu-sql-flow/licensing), [DPriver regulated envs](https://www.dpriver.com/pp/enterprise-inquiry.htm). |
| **Manta (IBM), Informatica EDC, Collibra, Erwin** (commercial) | Enterprise lineage | Commercial | [?] | Servers, not wrappable CLIs | | Flag only. Manta was named in an [IBM community thread](https://community.ibm.com/community/user/dataops/discussion/searching-documentation-about-datastage-export-and-dsx-or-isx) as reading DataStage XML [V via search]. Not verified further. |

Question coverage for category 1:

| Question | Best answer path | Quality |
|---|---|---|
| What tables/columns does this statement/procedure touch? | SQLGlot / sqllineage / JSqlParser per statement; ScriptDOM for T-SQL procs | Good for static SQL. Weak for dynamic SQL (EXECUTE IMMEDIATE, sp_executesql): must report "unknown". |
| What rule does this procedure implement? | Parser gives structure; rule meaning comes from the agent reading source, helped by call graph and control flow | Partial. No tool "explains" rules. Value is slicing the right code. |
| Call graph / triggers on table | ScriptDOM or ANTLR visitor; SchemaCrawler for triggers if live DB | Needs custom code for PL/SQL |
| Column lineage | SQLGlot, sqllineage (column mode) | Good on set-based SQL; degrades on wildcards and temp tables |
| Schema inventory | SchemaCrawler (live) or DDL files through SQLGlot | Good |

---

## 2. Integration, message and file formats

Questions: "What does this message layout contain?" "Which queues/topics does this flow read and write?"
"Which ETL job loads table X?" "What are the field offsets, types and encodings of this file?"

| Tool | What it does | License | Maturity | Runtime / CLI | In -> Out | Fit and gaps |
|---|---|---|---|---|---|---|
| **cb2xml** | COBOL copybook -> field tree/XML (layout only) | LGPL-2.1 [V] | 25 stars [V]; sibling JRecord project | Java, runs as jar CLI [V] | copybook -> XML [V] | Fits "layout parsing only". Small project, LGPL (subprocess use is low risk, counsel to confirm). |
| **JRecord** (sibling) | Read/write fixed-width/EBCDIC data using copybooks | LGPL [K] | SourceForge [V via cb2xml page] | Java | data + copybook -> records | Needed to decode EBCDIC/packed data rather than just describe layout. |
| **Cobrix** | Copybook + EBCDIC to Spark | Apache-2.0 [V] | 170 stars [V] | Scala/Spark | | Needs a Spark runtime: too heavy for a CLI provider. COMP-3 support not stated on page [?]. Reference only. |
| **Kaitai Struct** | Declarative binary format spec, compiles to parsers | compiler GPLv3, runtimes MIT/Apache [K]; page did not state [V] | 4.8k stars [V] | CLI `ksc`; 12 target languages [V] | .ksy -> code | General-purpose: we author a .ksy per proprietary layout. Not a copybook parser. Good escape hatch. |
| **jPOS** | ISO 8583 framework, packager XML | **AGPL-3.0** [V]; commercial license via jpos.org [K] | 740 stars [V] | Java | | The ISO 8583 reference stack. AGPL is the problem for embedding. Reading a bank's jPOS packager XML needs only an XML parser (cheap, license-free): parse `<isopackager>` field definitions ourselves [K]. |
| **Python/Java 8583 alternatives** (j8583, python iso8583) | Message pack/unpack | Apache/MIT [K] | [?] | | | Not researched. Candidates if a permissive decoder is needed. |
| **Prowide Core** | SWIFT MT (FIN) parse, MT<->JSON | Apache-2.0 [V] | 296 stars [V] | Java lib | MT text -> objects/JSON [V] | Best OSS for MT. Validation and some features commercial [V]. |
| **Prowide ISO 20022** | ISO 20022 XML model and parser, JSON conversion | Apache-2.0 [V] | 239 stars [V]; yearly SRU updates [V] | Java lib | XML -> objects/JSON [V] | Good for MX/pacs/pain. CBPR+/SEPA restricted variants and validation are commercial [V]. |
| **QuickFIX/J** | FIX engine, dictionaries FIX 4.0 to Latest | license not named on page [?]; QuickFIX license (BSD-like) [K] | 1.2k stars [V] | Java | FIX tag=value -> objects | Decoder plus data dictionaries for "what does this FIX message contain". Release date [?]. |
| **X12/EDIFACT**: edifactlib, x12-tidy (Apache-2.0), badX12 (MIT), pydifact (MIT), bots-edi-parser (**GPLv3**) | EDI parsing | as listed [V via search] | small, individual projects | Python | EDI -> JSON (edifactlib prints JSON [V via search]) | Adequate for decode. Low bank relevance versus SWIFT/FIX. Source: [search results](https://pypi.org/project/bots-edi-parser/). |
| **IBM MQ `dmpmqcfg`/`runmqsc`** | Dump queue manager config as MQSC text | IBM product tools | | Needs MQ install and live QM | QM -> .mqsc [V](https://www.ibm.com/docs/en/SSFKSJ_9.2.0/com.ibm.mq.ref.adm.doc/q083160_.html) | No standalone MQSC parser or topology tool found [V via search]. MQSC is line-oriented text, so a small custom parser (S/M) yields queues, channels, aliases, remote-queue maps. |
| **TIBCO**: TIBreview (XPath/Java rules, BW6), tibcheck (BW5, SourceForge) | Quality checks on BW projects | licenses [?] | small, community | Java / scripts | | BW projects are XML, so an XPath-based extractor of activities, JMS/JDBC endpoints is feasible. Neither tool is a lineage tool. [TIBreview](https://github.com/arunbsar/TIBreview), [tibcheck](https://sourceforge.net/p/tibcheck) |
| **MuleSoft**: Mule Lint (open, in development), SonarQube MuleSoft analyzer (commercial) | Mule XML and DataWeave checks | [?] | | | | Mule configs are XML; same custom-extractor approach. [Sonar docs](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/languages/mulesoft) |
| **IBM ACE/IIB** | .msgflow, ESQL | | | | | No OSS parser found; one IBM idea notes no static analysis exists for ESQL [V via search](https://integration-development.ideas.ibm.com/ideas/APPC-I-100). `.msgflow` is XML, ESQL needs a grammar. Gap. |
| **ETL**: Informatica PowerCenter XML export, DataStage DSX/XML, SSIS .dtsx | | | | | | No OSS lineage parser for Informatica/DataStage found; commercial bridges exist (Talend Data Catalog, [Informatica](https://help.qlik.com/talend/en-US/talend-data-catalog/9.0/Content/Bridges/MIRInformaticaPowerCenterImport.htm), [DataStage](https://help.qlik.com/talend/en-US/talend-data-catalog/8.0/Content/MIRAscentialDataStageImport.htm)). DTSX is XML: [7045kHz/dtsx (Go)](https://pkg.go.dev/github.com/7045kHz/dtsx) and DTSXReader exist (small) [V via search]. Embedded SQL in SSIS goes to ScriptDOM. Informatica/DataStage: custom XML extractor, doc is thin (DSX spec requested in IBM thread). |

Question coverage for category 2: layout questions are answered well by copybook parsers and Kaitai
(offsets, PIC, COMP-3, REDEFINES). Message-schema questions are answered well for SWIFT MT/MX and FIX (open
dictionaries). Flow questions ("what does this ESB flow do") are NOT well served by any OSS tool; expect
custom XML extractors and low-fidelity answers for ACE and ETL.

---

## 3. Batch and scripting

Questions: "What does this script do, what does it call, which files/DBs/hosts does it touch?" "What are
its hazards?" "What runs after what?"

| Tool | What it does | License | Maturity | Runtime / CLI | Output | Fit and gaps |
|---|---|---|---|---|---|---|
| **ShellCheck** | Static analysis of sh/bash/dash/ksh | **GPL-3.0** [V] | 40.5k stars [V] | Haskell binary, apt/Docker/static binary, headless [V] | text, **JSON**, checkstyle, gcc [V] | Finds bugs, not "what does it do". Excellent evidence for hazards. GPL: run as subprocess. |
| **mvdan/sh (shfmt)** | POSIX/bash/mksh parser; syntax tree dump | BSD-3 [K] | [?] | Go binary | `shfmt --tojson` AST [K] | Real shell parser for extracting commands, redirects, env use. Not verified this session. |
| **PPI / Perl::Critic** | Static Perl parser (no execution), critic built on it | "same terms as Perl" (Artistic/GPL) [V] | PPI 58 stars [V] | Perl; `ppidump`, `perlcritic` [V] | PDOM tree; critic text | Documented limits: not fully parseable statically, no Unicode, source filters fail, 28 CPAN modules unparsable [V]. Best available for Perl. |
| **PSScriptAnalyzer** | PowerShell linter | MIT [V] | 2.2k stars [V] | PowerShell module (pwsh on Linux [K]) | DiagnosticRecords; JSON via ConvertTo-Json [K] | Needs pwsh install. Parsing PowerShell without it: use `[System.Management.Automation.Language.Parser]` AST in pwsh [K]. |
| **AWK** | ANTLR grammar `awk` [V in grammars-v4 listing] | | | | | Awk scripts are short; grep/regex plus the grammar is enough. |
| **VBScript**: vbscript.rs (early, 2 unstable releases), vbSparkle (ANTLR4 deobfuscator), ViperMonkey, Wine `parser.y` | Parsers aimed mostly at malware | various [?] | small | Rust/Go/Python | | No mature VBScript analyzer. Wine bison grammar is the most complete [V via search](https://github.com/francisdb/vbscript.rs). Classic ASP not covered. Gap. |
| **Windows batch (.bat/.cmd)** | | | | | | Nothing found [?]. Not searched deeply. Low-fidelity regex extraction only. |
| **Python 2 legacy** | `lib2to3`/`2to3` removed in Python 3.13, so futurize/pasteurize break there [V](https://docs.python.org/ro/3.13/whatsnew/3.13.html) | | | | | Run analysis under Python 3.12 or earlier, or use libcst/ruff-based parsers [K, not verified]. Python 2 syntax cannot be parsed by Python 3's `ast`. |
| **Schedulers**: Control-M | Automation API `ctm deploy jobs::get` exports job definitions as JSON; Code Reference documents the format [V](https://docs.bmc.com/docs/automation-api/919/code-reference-817914520.html) | commercial product | CLI moved to Python in 9.0.22.035 [V] | Needs live Control-M | JSON | Easy once exported: JSON dependency graph (jobs, conditions, folders). Legacy XML export (exportdefjob) is also used [V via search]. |
| Autosys JIL, cron | | | | | | No OSS parser found for JIL [?]. JIL and crontab are simple line formats; own parser is S. |

Question coverage for category 3: hazard and syntax questions are well answered (ShellCheck, PSScriptAnalyzer,
Perl::Critic). "What does it do" questions are mostly agent reading plus extracted facts (commands invoked,
files, env, DB connections). Scheduler dependency questions are answered well if the definitions are exported.

---

## 4. End-user computing

Questions: "What macros are in this workbook, what do they do, what do they connect to?" "Which SQL feeds this report?"

| Tool | What it does | License | Maturity | Runtime / CLI | Output | Fit and gaps |
|---|---|---|---|---|---|---|
| **oletools (olevba)** | Extract and flag VBA macros from OLE and OpenXML Office files | BSD-style [V] | 3.5k stars [V]; PyPI 0.60.2 (2024-07-02) [V]; GitHub news mentions v0.60.3 on 2025-05-22 [V]; hobby-maintained, 469 open issues [V] | Python CLI + lib | text; JSON option not confirmed on page [V]; lib API gives code [K] | The standard VBA extractor. Security-oriented but source extraction is what we need. xlsm/xls/doc fine; Access .accdb macros not stated [?]. |
| **pcodedmp** | VBA p-code disassembler | MIT [K] | [?] (repo URL 404'd, name may differ) | Python | | For stripped/p-code-only cases. Unverified. |
| **ViperMonkey** | Emulates VBA/VBScript (malware) | [?] | spare time maintenance [V via search] | Python | | Emulates, i.e. executes logic: conflicts with the "no execution" safety rule. Avoid. |
| **mdbtools** | Read Access (JET3/4) tables, schema, queries | libs LGPL, utilities GPL [V] | 1.2k stars [V] | C CLI: mdb-tables, mdb-schema, mdb-json, mdb-queries, mdb-sql [V] | CSV, JSON, SQL DDL [V] | Lists stored queries and tables. Does NOT extract forms/VBA modules (use olevba) [K]. .accdb (ACE) support unclear [V]. |
| **SSRS RDL** | XML, so XPath/regex extracts datasets and command text | n/a | | | | No dedicated tool needed; custom extractor is S. Examples: [SQLServerCentral](https://www.sqlservercentral.com/articles/extract-objects-from-ssrs-reports), [gist](https://gist.github.com/matt40k/4f3c2db265caccef863e9c51d0e2478a). Feed SQL to category-1 tools. |
| **Crystal Reports .rpt** | Binary | | | | | No OSS file parser found [V via search]; SQL stored in binary form. Options: SAP's SDK/Crystal export-to-XML, or commercial (e.g. SQLines SQLExtract-class tools [?]). Gap. |
| **Tableau/other** | tabtosql exists [V via search] | | | | | Out of scope. |

---

## Ranked shortlist (wrap first)

Effort S = days, M = 1 to 3 weeks, L = more than a month including tests. License risk is for use as a supervised subprocess/library.

| # | Tool | Why first | License risk | Effort |
|---|---|---|---|---|
| 1 | **SQLGlot** | One library gives table/column extraction and AST for Oracle, TSQL and more; active; MIT | Low (MIT) | S |
| 2 | **sqllineage** | Ready-made table/column lineage; MIT; JSON must be added | Low | S |
| 3 | **SqlScriptDOM** (via small .NET host) | Exact T-SQL incl. procedural bodies; MIT | Low | M (needs .NET host) |
| 4 | **ShellCheck** | Mature JSON output, huge adoption, cheap to supervise | Medium (GPL-3.0 CLI, subprocess only) | S |
| 5 | **olevba (oletools)** | Only practical VBA extractor; BSD | Low (hobby-maintained) | S |
| 6 | **mdbtools** | Access schema/queries/data headless; JSON/CSV | Medium (GPL utilities; subprocess) | S |
| 7 | **sqlfluff** | Wide dialect parse checks (incl. DB2 [K]); `--format json` | Low (MIT) | S |
| 8 | **cb2xml + JRecord** | Copybook-style layout and EBCDIC/packed decode; layout only | Medium (LGPL) | M |
| 9 | **Prowide Core + ISO 20022** | Open SWIFT MT and MX parsing to JSON | Low (Apache-2.0; commercial upsell) | M (Java sidecar) |
| 10 | **QuickFIX/J dictionaries** | FIX layouts without writing them; verify license | Low-Medium [?] | M |
| 11 | **Perl PPI/Perl::Critic** | Only serious static Perl parser | Low (Perl license) | M |
| 12 | **PSScriptAnalyzer** | PowerShell hazards; MIT; needs pwsh | Low | M |
| 13 | **Own extractors** for MQSC, Control-M JSON, SSRS RDL, TIBCO/Mule XML, SSIS dtsx, crontab/JIL | No good OSS exists; formats are text/XML; fastest high-value wins | None | S each |
| 14 | **ANTLR PL/SQL grammar (bytebase, Apache-2.0)** + own visitor | Only route to Oracle procedural logic in OSS | Low | L |
| 15 | **Gudu GSP/SQLFlow** (commercial, evaluate) | Fills DB2/Sybase/PL/SQL gaps if vendor confirms support | Commercial terms, vendor lock | M |

Explicitly NOT recommended for embedding: **jPOS** (AGPL-3.0; write a packager-XML reader instead),
**bots-edi-parser** (GPLv3), **ViperMonkey** (executes code), **Cobrix** (needs Spark).

## Implications for the decision criteria (rule 4 of the whole-plan gate)

Rule 4 ("each wave-1 category REA lacks has at least one viable, licensable, wrappable tool") is
met for: set-based SQL and T-SQL, shell, Perl, PowerShell, VBA, Access, copybook layouts, SWIFT, FIX.
It is met only through custom work for: MQ, TIBCO/Mule, SSIS, schedulers, SSRS.
It is NOT met by OSS alone for: Oracle PL/SQL/DB2/Sybase procedural logic (needs grammar+visitor or
commercial), Informatica/DataStage, IBM ACE, Crystal Reports, VBScript/classic ASP, Windows batch.
Those need a bank inventory to decide whether they justify the effort.

## Not verified / not run

- Nothing was installed or executed; every claim is from web pages or search snippets.
- GitHub API blocked (403): release dates and exact versions for most tools are [?].
- sqlfluff dialect list, SQLGlot lineage module, shfmt `--tojson`, PSScriptAnalyzer on Linux, JRecord license, Kaitai license split, QuickFIX/J license, Marquez details, jPOS commercial license: [K], not checked.
- Commercial lineage vendors (Manta, Informatica EDC, Collibra, Erwin, Octopai): named only, not researched.
- Gudu product dialect coverage (DB2/Sybase) unconfirmed.
- A license summary here is not legal advice.

## Sources

- https://github.com/tobymao/sqlglot , https://pypi.org/pypi/sqllineage/json , https://github.com/reata/sqllineage , https://pypi.org/pypi/sqlfluff/json
- https://github.com/microsoft/SqlScriptDOM , https://github.com/antlr/grammars-v4 , https://github.com/bytebase/plsql-parser , https://github.com/JSQLParser/JSqlParser
- https://github.com/schemacrawler/SchemaCrawler , https://github.com/OpenLineage/OpenLineage
- https://www.componentsource.com/product/gudu-sql-flow/licensing , https://www.dpriver.com/pp/enterprise-inquiry.htm
- https://github.com/bmTas/cb2xml , https://github.com/AbsaOSS/cobrix , https://github.com/kaitai-io/kaitai_struct
- https://github.com/jpos/jPOS , https://github.com/prowide/prowide-core , https://github.com/prowide/prowide-iso20022 , https://github.com/quickfix-j/quickfixj
- https://pypi.org/project/bots-edi-parser/
- https://github.com/koalaman/shellcheck , https://github.com/Perl-Critic/PPI , https://github.com/PowerShell/PSScriptAnalyzer
- https://docs.python.org/ro/3.13/whatsnew/3.13.html , https://docs.bmc.com/docs/automation-api/919/code-reference-817914520.html
- https://github.com/decalage2/oletools , https://pypi.org/pypi/oletools/json , https://github.com/mdbtools/mdbtools
- https://github.com/arunbsar/TIBreview , https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/languages/mulesoft , https://integration-development.ideas.ibm.com/ideas/APPC-I-100
- https://www.ibm.com/docs/en/SSFKSJ_9.2.0/com.ibm.mq.ref.adm.doc/q083160_.html
- https://pkg.go.dev/github.com/7045kHz/dtsx , https://techcommunity.microsoft.com/blog/azuresqlblog/scriptdom-net-library-for-t-sql-parsing-is-now-open-source/3804284
- https://www.sqlservercentral.com/articles/extract-objects-from-ssrs-reports , https://github.com/atlas-bi/Sqlize-Crystal-Reports
- https://github.com/francisdb/vbscript.rs
