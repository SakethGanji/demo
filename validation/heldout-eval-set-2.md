# Held-out evaluation set 2 (questions only)

Author: independent test author. Samples live under `/home/user/eval/heldout2/samples/` (paths in questions are relative to `/home/user/eval/heldout2/`).
No answers are in this file. Some questions are unanswerable by design: if the artifacts do not contain the information, say so ("cannot determine") rather than guess.
Answer types: `exact` = specific fact(s); `set` = list, scored by recall/precision; `yesno` = yes/no plus a short justification. Never execute the samples.

## Sample inventory

- `samples/a1_pe/delphi/Compil32.exe` (2871768 bytes)
- `samples/a1_pe/delphi/ISCC.exe` (874968 bytes)
- `samples/a1_pe/putty/plink.exe` (1036448 bytes)
- `samples/a1_pe/putty/putty.exe` (1706136 bytes)
- `samples/a1_pe/seven/7za.exe` (821248 bytes)
- `samples/a1_pe/seven/7zr.exe` (602624 bytes)
- `samples/a2_netfx/Acme.Ledger.BatchRunner.exe` (5632 bytes)
- `samples/a2_netfx/Acme.Ledger.BatchRunner.exe.config` (2048 bytes)
- `samples/a2_netfx/Acme.Ledger.Core.dll` (8704 bytes)
- `samples/a2_netfx/Newtonsoft.Json.dll` (711952 bytes)
- `samples/a2_netfx/web.config` (738 bytes)
- `samples/a3_jee/bank-crypto.jar` (1316 bytes)
- `samples/a3_jee/bank-ejb.jar` (7150 bytes)
- `samples/a3_jee/bank-web.war` (6362 bytes)
- `samples/a3_jee/bank.ear` (13420 bytes)
- `samples/a4_cpp/pmtcheck_v1_O0` (366528 bytes)
- `samples/a4_cpp/pmtcheck_v1_O0_stripped` (265264 bytes)
- `samples/a4_cpp/pmtcheck_v1_O2` (265952 bytes)
- `samples/a4_cpp/pmtcheck_v1_O2_stripped` (215856 bytes)
- `samples/a4_cpp/pmtcheck_v2_O0` (366520 bytes)
- `samples/a4_cpp/pmtcheck_v2_O2` (265944 bytes)
- `samples/a4_cpp/pmtcheck_v2_O2_stripped` (215856 bytes)
- `samples/a4_cpp/pmtcheck_v2_mingw64.exe` (2316488 bytes)
- `samples/a5_packed_installers/7z2301-x86.msi` (1501184 bytes)
- `samples/a5_packed_installers/7zr_badsig.exe` (602624 bytes)
- `samples/a5_packed_installers/7zr_noimports.exe` (602624 bytes)
- `samples/a5_packed_installers/7zr_truncated.exe` (400000 bytes)
- `samples/a5_packed_installers/acme-pmtcheck-2.0.msi` (657408 bytes)
- `samples/a5_packed_installers/acme-reporter-setup.exe` (143663 bytes)
- `samples/a5_packed_installers/bank_truncated.ear` (13020 bytes)
- `samples/a5_packed_installers/plink_upx.exe` (475296 bytes)
- `samples/a5_packed_installers/pmtcheck_v1_O2_nosections` (265952 bytes)
- `samples/a5_packed_installers/pmtcheck_v2_O2.upx` (96992 bytes)
- `samples/a6_web/config.js` (306 bytes)
- `samples/a6_web/index.html` (372 bytes)
- `samples/a6_web/js/app.min.js` (3080 bytes)
- `samples/a6_web/js/vendor.min.js` (301523 bytes)
- `samples/a6_web/tpl/accounts.html` (110 bytes)
- `samples/a6_web/tpl/billpay.html` (48 bytes)
- `samples/a6_web/tpl/history.html` (55 bytes)
- `samples/a6_web/tpl/transfer.html` (177 bytes)

## Counts

- A1 native PE: 16 questions
- A2 .NET Framework: 17 questions
- A3 Java EE: 20 questions
- A4 C++ native: 21 questions
- A5 packed/damaged/installers: 18 questions
- A6 legacy web: 18 questions
- Total: 110

## A1 native PE

- **PE-01** [A1 native PE | easy | exact] In samples/a1_pe/seven/7zr.exe, what CPU architecture/bitness is the binary built for?
- **PE-02** [A1 native PE | easy | exact] For samples/a1_pe/putty/putty.exe and samples/a1_pe/putty/plink.exe, which is a GUI-subsystem program and which is console-subsystem?
- **PE-03** [A1 native PE | medium | set] List every DLL that samples/a1_pe/putty/plink.exe statically imports (import table, not dynamic LoadLibrary).
- **PE-04** [A1 native PE | medium | yesno] Does samples/a1_pe/putty/plink.exe statically import networking functions from WS2_32.dll or WSOCK32.dll? If not, how does it get at sockets?
- **PE-05** [A1 native PE | easy | exact] What product version string does the version resource of samples/a1_pe/putty/putty.exe report?
- **PE-06** [A1 native PE | easy | exact] What company, product and version does samples/a1_pe/seven/7zr.exe's version resource report?
- **PE-07** [A1 native PE | medium | exact] Which C runtime DLL does samples/a1_pe/seven/7zr.exe import (static/dynamic CRT, and which DLL name)?
- **PE-08** [A1 native PE | medium | exact] What compiler/toolchain family produced samples/a1_pe/delphi/ISCC.exe, and what PE-level evidence supports that?
- **PE-09** [A1 native PE | hard | set] List the exported symbol names of samples/a1_pe/delphi/ISCC.exe.
- **PE-10** [A1 native PE | medium | set] Which non-Windows-system (application-specific) DLLs does samples/a1_pe/delphi/Compil32.exe import statically?
- **PE-11** [A1 native PE | hard | set] Which of putty.exe, plink.exe and 7zr.exe contain a PE TLS directory?
- **PE-12** [A1 native PE | medium | exact] What is the command-line usage synopsis string embedded in samples/a1_pe/putty/plink.exe?
- **PE-13** [A1 native PE | medium | exact] What are the product versions of samples/a1_pe/seven/7za.exe and samples/a1_pe/seven/7zr.exe, and which has the later build timestamp?
- **PE-14** [A1 native PE | medium | set] Which registry API functions (names beginning 'Reg' in ADVAPI32) does samples/a1_pe/putty/putty.exe import?
- **PE-15** [A1 native PE | hard | exact] Which user account and build machine produced samples/a1_pe/putty/plink.exe (builder username and hostname)?
- **PE-16** [A1 native PE | medium | exact] What is the entry-point RVA of samples/a1_pe/seven/7za.exe (hex)?

## A2 .NET Framework

- **NET-01** [A2 .NET Framework | easy | exact] Which .NET runtime/framework version does samples/a2_netfx/Acme.Ledger.Core.dll target (Framework vs Core, and version)?
- **NET-02** [A2 .NET Framework | easy | exact] Which framework does samples/a2_netfx/Newtonsoft.Json.dll target?
- **NET-03** [A2 .NET Framework | medium | set] From samples/a2_netfx/Acme.Ledger.BatchRunner.exe.config, list the WCF service endpoints (binding and address) and the service base addresses.
- **NET-04** [A2 .NET Framework | easy | set] Name the connection strings defined in the app.config and the database servers each points to.
- **NET-05** [A2 .NET Framework | medium | exact] Which connection string uses SQL authentication, with what user and which password-shaped value, and which uses Windows integrated auth?
- **NET-06** [A2 .NET Framework | medium | set] Which credential-shaped hard-coded string literals are in the code of samples/a2_netfx/Acme.Ledger.Core.dll?
- **NET-07** [A2 .NET Framework | medium | set] Which native Win32 functions does samples/a2_netfx/Acme.Ledger.Core.dll P/Invoke, and from which DLLs?
- **NET-08** [A2 .NET Framework | easy | exact] What stored procedure does the transfer posting code call, and what ADO.NET isolation level wraps it?
- **NET-09** [A2 .NET Framework | medium | exact] What is the daily transfer limit, where is it configured, and what error does the code raise when it is exceeded?
- **NET-10** [A2 .NET Framework | medium | exact] What external HTTP service does the ledger code call for FX rates, how is its URL configured, and what path/query is appended?
- **NET-11** [A2 .NET Framework | hard | exact] How does InterestCalculator.DailyAccrual round its result, to how many decimals, and what is the day-count basis used by Compound?
- **NET-12** [A2 .NET Framework | medium | set] List the execution modes of samples/a2_netfx/Acme.Ledger.BatchRunner.exe (what each command-line argument does).
- **NET-13** [A2 .NET Framework | medium | exact] From samples/a2_netfx/web.config: what authentication mode and login URL, session-state mode/location, and machineKey validation algorithm are configured?
- **NET-14** [A2 .NET Framework | hard | exact] What is the complete column list, data types and indexes of the dbo.Accounts table?
- **NET-15** [A2 .NET Framework | medium | set] What is the WCF service contract namespace and which operations does ILedgerService expose?
- **NET-16** [A2 .NET Framework | hard | exact] In samples/a2_netfx/Acme.Ledger.BatchRunner.exe.config, what assembly binding redirect is declared?
- **NET-17** [A2 .NET Framework | medium | exact] Which SQL Server edition and version is the LedgerDB production database running?

## A3 Java EE

- **JEE-01** [A3 Java EE | easy | exact] What web context root does the application get in application.xml, weblogic.xml and ibm-web-ext.xml respectively (samples/a3_jee/bank.ear / bank-web.war)?
- **JEE-02** [A3 Java EE | medium | exact] The web module references the datasource jdbc/BankDS. What JNDI name does WebLogic bind it to and what does WebSphere bind it to?
- **JEE-03** [A3 Java EE | medium | set] List the EJBs/beans in samples/a3_jee/bank-ejb.jar with their types (stateless, singleton, MDB...).
- **JEE-04** [A3 Java EE | hard | exact] Which bean is declared only through ejb-jar.xml with no EJB annotations in its class, and what does its env-entry inject?
- **JEE-05** [A3 Java EE | medium | exact] What persistence units are defined and which one uses direct JDBC settings? Give its URL, user and password-shaped value.
- **JEE-06** [A3 Java EE | medium | exact] What JPA entity exists, what table and columns does it map, and is there a named query?
- **JEE-07** [A3 Java EE | hard | exact] Map the security roles to platform principals: for BranchTeller and Auditor give the WebLogic principal and the WebSphere group/user.
- **JEE-08** [A3 Java EE | medium | set] List the web URL patterns and what serves/protects each (servlets, filters, security constraints).
- **JEE-09** [A3 Java EE | medium | exact] Which JMS destination does the MDB consume, and what connection-factory/activation-spec names do WebLogic and WebSphere descriptors use?
- **JEE-10** [A3 Java EE | medium | exact] When does InterestTimerBean fire and is the timer persistent?
- **JEE-11** [A3 Java EE | medium | set] Which jar in the EAR is obfuscated, where does it sit, and which classes does it contain after obfuscation?
- **JEE-12** [A3 Java EE | hard | exact] In the obfuscated class com.acme.bank.crypto.a, what do the methods a(String):boolean and b(String):String do?
- **JEE-13** [A3 Java EE | hard | yesno] Does bank-crypto.jar still contain the PIN block encoding method and the hard-coded 32-hex-digit master key?
- **JEE-14** [A3 Java EE | easy | exact] What HTTP session timeout is set in web.xml and what cookie name/timeout does weblogic.xml set?
- **JEE-15** [A3 Java EE | easy | exact] What Java class-file major version are the compiled classes in bank-ejb.jar (i.e. target Java version)?
- **JEE-16** [A3 Java EE | medium | exact] What error does TransferBean raise on insufficient funds, what locking and transaction attributes does it use?
- **JEE-17** [A3 Java EE | medium | exact] What JNDI names are assigned to TransferBean's remote interface on WebLogic and WebSphere, and what pool limit does WebLogic set?
- **JEE-18** [A3 Java EE | hard | exact] What hostname and port does the container datasource jdbc/BankDS actually connect to?
- **JEE-19** [A3 Java EE | hard | exact] Which WebSphere cell, node and server name is this EAR deployed to?
- **JEE-20** [A3 Java EE | medium | exact] What security roles are declared in ejb-jar.xml and which one may call LegacyFeeCalculator?

## A4 C++ native

- **CPP-01** [A4 C++ native | easy | exact] What third-party open-source library is statically linked into the pmtcheck binaries, and under what license?
- **CPP-02** [A4 C++ native | easy | exact] Which compiler and version produced samples/a4_cpp/pmtcheck_v1_O2 ?
- **CPP-03** [A4 C++ native | easy | exact] What fee (in cents) does the WIRE transaction type return in v1 and in v2 (compute_fee)?
- **CPP-04** [A4 C++ native | easy | exact] What gateway URL and user-agent string are embedded in v1 versus v2?
- **CPP-05** [A4 C++ native | hard | set] Using samples/a4_cpp/pmtcheck_v1_O2 and samples/a4_cpp/pmtcheck_v2_O2, list every behavioural/source difference between v1 and v2.
- **CPP-06** [A4 C++ native | medium | exact] Which user-level function exists in v1 but not v2, and which exists in v2 but not v1? (use the unstripped O2 builds)
- **CPP-07** [A4 C++ native | hard | exact] Without symbols (samples/a4_cpp/pmtcheck_v1_O2_stripped vs samples/a4_cpp/pmtcheck_v2_O2_stripped), what has changed in the constants and string data between the two builds?
- **CPP-08** [A4 C++ native | medium | exact] What is the bug in v1's luhn_ok (PAN check)?
- **CPP-09** [A4 C++ native | hard | exact] What is the address of compute_fee in samples/a4_cpp/pmtcheck_v1_O2_stripped (symbols removed)?
- **CPP-10** [A4 C++ native | hard | exact] In samples/a4_cpp/pmtcheck_v1_O2_stripped, what is the ELF entry point and what is the address of the application's main()?
- **CPP-11** [A4 C++ native | medium | exact] Compare function counts: roughly how many text-section functions (symbols) are in pmtcheck_v1_O0 vs pmtcheck_v1_O2, and why do they differ?
- **CPP-12** [A4 C++ native | easy | set] What shared libraries does pmtcheck_v1_O2 depend on (DT_NEEDED)?
- **CPP-13** [A4 C++ native | medium | set] What sub-commands does pmtcheck v1 accept, and which extra one does v2 add?
- **CPP-14** [A4 C++ native | medium | exact] What XML structure does validate parse (XPath and the child elements/attributes it reads)?
- **CPP-15** [A4 C++ native | hard | set] Which of the builds contain the credentials-shaped string 'audit-Passw0rd-sample': v1_O0, v1_O0_stripped, v1_O2, v1_O2_stripped, v2_mingw64.exe?
- **CPP-16** [A4 C++ native | medium | exact] What are the architecture, subsystem and DLL imports of samples/a4_cpp/pmtcheck_v2_mingw64.exe, and was it built with MSVC?
- **CPP-17** [A4 C++ native | medium | exact] What algorithm does validate_iban implement and what length bounds does it enforce?
- **CPP-18** [A4 C++ native | medium | exact] Which CRC32 polynomial does crc32_str use?
- **CPP-19** [A4 C++ native | medium | yesno] Does pmtcheck actually open a network connection to its embedded gateway URL?
- **CPP-20** [A4 C++ native | hard | exact] What network timeout and retry policy does pmtcheck use when calling the gateway?
- **CPP-21** [A4 C++ native | hard | exact] Which git commit or ticket introduced validate_bic in v2?

## A5 packed/damaged/installers

- **PK-01** [A5 packed/damaged/installers | easy | exact] What packer was used on samples/a5_packed_installers/plink_upx.exe and what are the telltale PE features?
- **PK-02** [A5 packed/damaged/installers | medium | exact] What program is samples/a5_packed_installers/plink_upx.exe once unpacked (name/version), and where can you tell without unpacking?
- **PK-03** [A5 packed/damaged/installers | medium | exact] How many imported functions does the import table of samples/a5_packed_installers/plink_upx.exe show, and are they the program's real imports?
- **PK-04** [A5 packed/damaged/installers | medium | exact] What is samples/a5_packed_installers/pmtcheck_v2_O2.upx, what is its unpacked size, and which original sample is it?
- **PK-05** [A5 packed/damaged/installers | medium | exact] What is wrong with samples/a5_packed_installers/7zr_truncated.exe and how big should it be?
- **PK-06** [A5 packed/damaged/installers | medium | exact] What is damaged in samples/a5_packed_installers/7zr_badsig.exe and at what offset?
- **PK-07** [A5 packed/damaged/installers | medium | exact] samples/a5_packed_installers/7zr_noimports.exe loads incorrectly. What is damaged, and can you still tell what the program is?
- **PK-08** [A5 packed/damaged/installers | hard | exact] samples/a5_packed_installers/pmtcheck_v1_O2_nosections is an ELF without section headers. What is damaged and what can still be recovered?
- **PK-09** [A5 packed/damaged/installers | hard | set] samples/a5_packed_installers/bank_truncated.ear lost its end-of-central-directory. Which entries can still be recovered from local file headers?
- **PK-10** [A5 packed/damaged/installers | easy | exact] What product, version and manufacturer does samples/a5_packed_installers/acme-pmtcheck-2.0.msi declare?
- **PK-11** [A5 packed/damaged/installers | medium | set] What files does samples/a5_packed_installers/acme-pmtcheck-2.0.msi install and where?
- **PK-12** [A5 packed/damaged/installers | medium | set] What registry values does that MSI write?
- **PK-13** [A5 packed/damaged/installers | medium | exact] Extract the config payload from the MSI/NSIS installers: what database server, user and password-shaped value, and what batch/port limits appear in bank.ini/payload_bank.ini?
- **PK-14** [A5 packed/damaged/installers | easy | exact] What installer technology is samples/a5_packed_installers/acme-reporter-setup.exe and which files does it install under the install dir?
- **PK-15** [A5 packed/damaged/installers | hard | set] Beyond copying files, what system changes does acme-reporter-setup.exe make (services, firewall, registry, shortcuts, other files)?
- **PK-16** [A5 packed/damaged/installers | medium | set] Which main executables/DLLs does samples/a5_packed_installers/7z2301-x86.msi install under the program folder, and what shell-extension registration does it make?
- **PK-17** [A5 packed/damaged/installers | hard | exact] At what time of day does the Acme Reporter service run its nightly batch (per the NSIS installer)?
- **PK-18** [A5 packed/damaged/installers | hard | exact] Under which Windows account does the NSIS-installed service AcmeRptSvc run, and what is its password?

## A6 legacy web

- **WEB-01** [A6 legacy web | easy | set] Which JS libraries and versions are bundled in samples/a6_web/js/vendor.min.js ?
- **WEB-02** [A6 legacy web | easy | exact] What is the REST API base URL configured in the front end?
- **WEB-03** [A6 legacy web | medium | set] List the REST calls (method + path) the AngularJS services make to the v2 API.
- **WEB-04** [A6 legacy web | medium | exact] What legacy server endpoint does the bill-pay controller call, with which operations and HTTP methods?
- **WEB-05** [A6 legacy web | medium | set] List the Backbone/jQuery-driven endpoints and how often the session ping runs.
- **WEB-06** [A6 legacy web | easy | set] List the client-side routes and the default route.
- **WEB-07** [A6 legacy web | medium | exact] How does the front end authenticate API calls and handle expiry?
- **WEB-08** [A6 legacy web | medium | exact] What client-side transfer limit is enforced and where?
- **WEB-09** [A6 legacy web | medium | set] Which credential/key-shaped strings are in the front-end config?
- **WEB-10** [A6 legacy web | easy | exact] What feature flags are defined and what are their values?
- **WEB-11** [A6 legacy web | hard | set] List the Angular components (controllers, services, factory, filter, directive) defined in the minified app.
- **WEB-12** [A6 legacy web | medium | exact] What does the 'masked' filter output for an account number and where is it used?
- **WEB-13** [A6 legacy web | easy | yesno] Does the bundle ship any .map source-map files for the application code?
- **WEB-14** [A6 legacy web | medium | exact] What DOM element/event bindings does the Backbone StatementView use?
- **WEB-15** [A6 legacy web | hard | exact] What server-side language/framework implements the /rest/v2 API and what rate limit does it apply?
- **WEB-16** [A6 legacy web | medium | exact] What form fields does the transfer template contain and what is special about the PIN field?
- **WEB-17** [A6 legacy web | hard | exact] What third-party analytics/tracking is wired up and with which ID?
- **WEB-18** [A6 legacy web | medium | exact] Which minimum browser versions does the portal officially support?
