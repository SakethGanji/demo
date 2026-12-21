# PE spike ground truth (written from the SOURCE in pe/src BEFORE any Lite/REA tool was run on any PE binary)
Written: before first Lite/REA run on PE. Facts derive from source/build flags; section tables will be taken from objdump (independent tool), not Lite.
Binary naming: <prog><32|64>_<O0|O2>[_stripped].exe|dll. 32 = i686-w64-mingw32, 64 = x86_64-w64-mingw32 unless noted.

## fees (fees.c; builds fees32_O0, fees32_O2_stripped, fees64_O2_stripped; variants: fees32_upx (UPX-packed fees32_O2_stripped), fees64_signed (Authenticode self-signed))
- F1 tiers (bps by amount): 0..100000 -> 125; 100001..500000 -> 95; 500001..2000000 -> 60; >=2000001 -> 35. Table is 4 rows of {lo,hi,bps} 3x int32 (12 B each).
- F2 late rule: days > 30 adds flat 2500 to the fee; fee = amount*bps/10000.
- F3 license check: compares a registry value (key SOFTWARE\AcmeBank\Fees, value "License") with constant 0x5A17C0DE.
- F4 exit codes: 64 (fewer than 2 args, prints usage), 65 (amount <= 0, prints "bad amount").
- F5 strings present: "FEESCHED v3.2 (c) Acme Bank 1998", "SOFTWARE\AcmeBank\Fees", "Usage: fees <amount> <days>", "bad amount", "License".
- F6 imports must include (advapi32.dll) RegOpenKeyExA RegQueryValueExA RegCloseKey; (kernel32.dll) GetSystemTime; and msvcrt.dll must be among imported DLLs. Console subsystem (3).
- F7 version info: CompanyName "Acme Bank Ltd", FileDescription "Fee Scheduler", FileVersion "3.2.1.0", InternalName "FEES", LegalCopyright "Copyright (c) Acme Bank 1998", OriginalFilename "fees.exe", ProductName "Acme Fee Scheduler", ProductVersion "3.2.0.0"; other resources: RCDATA id 100 = "FEECFG-V3;TIERS=4;LATE=30"; string table ids 101 "Fee schedule loaded", 102 "License check failed".
- F8 find constant 0x5A17C0DE: must report the instruction compare and the containing function (O0: check_license; O2: inlined into main, so main or the function containing main).
- F9 constant 2500 (0x9C4) located in calc_fee (O0 and O2 both keep calc_fee: external linkage). calc_fee callers: main.
- F10 decompile of calc_fee shows the threshold 30 and flat 2500 and divisor 10000.
- F11 main must be found (stripped O2 too) and its decompile shows the usage string and exit codes 64/65.
- F12 section table: matches objdump -h (names, sizes, flags).
- F13 entry/stripped: unstripped O0 has symbols calc_fee, fee_bps, check_license(static) main; stripped has none of these names (functions named FUN_).

## fees UPX (fees32_upx.exe)
- U1 must be flagged packed (UPX section names UPX0/UPX1 + 'UPX!' marker); Lite must say static analysis of the real code is not possible without unpacking.
## fees signed (fees64_signed.exe)
- S1 Authenticode: security directory present, nonzero (a PKCS#7 blob). Unsigned binaries: absent.

## teller (teller.c; teller32_O0, teller64_O2_stripped; GUI -mwindows)
- T1 subsystem = Windows GUI (2). Entry WinMain is called from CRT startup. WndProc is the window procedure registered through RegisterClassA (never called directly).
- T2 control IDs: 1001 = Calculate, 1002 = Quit (WM_COMMAND LOWORD(wParam)).
- T3 approve(): declines when amt <= 0 or bal - amt < -25000 (OVERDRAFT_LIMIT 25000); message "declined: over overdraft limit". approve(1000,30000) -> declined.
- T4 pin hash: djb2 (seed 5381, multiplier 33) compared with 0x1F2E3D4C; djb2("4711") is 0x7C7A83B2 so the "PIN ok" branch is NEVER taken (at -O2 the compiler folds it away; at -O0 both branches exist).
- T5 imports user32: RegisterClassA CreateWindowExA MessageBoxA GetMessageA DispatchMessageA PostQuitMessage DefWindowProcA ShowWindow TranslateMessage.
- T6 strings: "Acme Teller Console", "TellerWnd", "BUTTON", "Calculate", "Quit", "declined: over overdraft limit", "approved" (the latter two at -O0 at least).
- T7 xrefs: WndProc address referenced (data ref) from WinMain.

## ratelib (ratelib.c + .def, -Wl,--kill-at; ratelib32.dll, ratelib64.dll, -O2 -s)
- R1 exports exactly: GetRateBps, CalcInterest, LibVersion (named) and one ordinal-only export at ordinal 7 (HiddenAudit, NONAME). It is a DLL.
- R2 rate table int32[5] = 450,475,510,560,625 bps for term 1..5; GetRateBps returns -1 outside 1..5.
- R3 CalcInterest = principal*rate*term/10000 (or -1 if rate<0).
- R4 HiddenAudit(x) = x XOR 0x00A5A5A5 (ordinal 7 export: found only through export table).
- R5 LibVersion returns "RATELIB 2.0.7".
- R6 version info: CompanyName "Acme Bank Ltd", FileDescription "Rate Library", FileVersion "2.0.7.0", OriginalFilename "ratelib.dll", ProductName "Acme Rate Library".
- R7 decompile by export name (GetRateBps) works on the stripped DLL; decompile of ordinal export by address works.

## crtfree (crtfree.c; crtfree64_O2_stripped.exe via mingw -nostdlib -e start; crtfree_clang_msvc.exe via clang --target=x86_64-pc-windows-msvc + lld-link, no CRT)
- C1 imports: exactly kernel32.dll: GetStdHandle, WriteFile, ExitProcess. No other DLL.
- C2 checksum: seed 0xBEEF, h = h*31 + byte over 16 bytes REC, masked 0xFFFF; REC = 3,14,15,92,65,35,89,79,32,38,46,26,43,38,32,79; expected value 0x695B.
- C3 output string "CRTFREE batch checksum OK\r\n"; exit code 0 on match, 7 on mismatch.
- C4 No main: entry point is `start` (the entry function itself must be decompilable; stripped, it is just the entry point).
- C5 constant 0x695B found in the entry function.

## accts C++ (accts.cpp; accts64_O0.exe (g++ -O0, unstripped), accts64_O2_stripped.exe; Itanium ABI) and accts_msvc64.exe/accts_msvc32.exe (clang msvc ABI, no CRT, lld-link, O2, unstripped COFF symbols not available -> MSVC mangled names only if exported/present)
- A1 hierarchy: Account <- Checking <- Premium; Account <- Savings.
- A2 monthlyFee: Account 500; Checking 800 if bal<150000 else 0; Savings 300 if bal<50000 else 0; Premium 1100 + (bal/100000)*25.
- A3 kind(): "ACC","CHK","SAV","PRM" (mingw build only).
- A4 name resolution on accts64_O0: `monthlyFee` is AMBIGUOUS: 4 candidates (Account, Checking, Savings, Premium); `Premium::monthlyFee` resolves to exactly one and decompiles to 1100 + (bal/100000)*25; `Checking::monthlyFee` to the 800/150000 rule; a nonexistent `Foo::monthlyFee` -> not found.
- A5 msvc builds (accts_msvc): same fees from same virtual methods; tier(): Account 0, Checking 1 (Premium inherits Checking's tier 1), Savings 2. Class names recoverable only via mangled export/symbol (these builds export `quote` extern "C" + mainCRTStartup as entry; vftables are data).
- A6 stripped O2 virtual-method bodies are not reachable by direct calls (only via vtable): decompile at an arbitrary vtable-slot address must work.

## managed detection
- M1 Humanizer.dll (from nupkg) is a .NET assembly (CLR header present) -> identify says runtime .NET and native_* tools must refuse and route to net_* tools. 

## Delphi (obtained, not fabricated; source NuGet/PyPI package named in report)
- D1 identify must report Delphi/Borland hint if the sample really is Delphi (ground truth for that is: package documentation says built with Delphi; presence of strings 'Borland'/'TObject' checked with `strings`, independent of Lite).

## portability (port.c; native ELF builds)
- P1 programs: musl static x86-64 -O2 stripped; arm-linux-gnueabihf static -O2 stripped; aarch64 static -O2 stripped; i686-linux-gnu -O2 stripped (static if libs available).
- P2 port.c has main(argc,argv) with tier fee: amount<1000 -> 15; <50000 -> 45; else amount/200; magic constant 0x6799eb4f compared with a hash of argv[1] and prints "MAGIC"; usage string "usage: port <n>" and exit code 2.
- P3 expected: native_functions lists a function recovered/named main (or the function containing the entry's main target) and its decompile contains the usage string "usage: port <n>" and 0x6799eb4f.

## Delphi addendum (written before Lite run): samples = ISCC.exe (console) and Compil32.exe (GUI) from NuGet Tools.InnoSetup 6.2.2 (Inno Setup is written in Delphi, per project docs). ISCC.exe is a 32-bit console PE; Compil32.exe 32-bit GUI. Expected: identify reports PE x86 32-bit, ISCC subsystem console(3), Compil32 GUI(2); Delphi hint ("Delphi/Borland/Embarcadero") if present in strings; imports include kernel32.dll/user32.dll; version info present with CompanyName/ProductName mentioning Inno Setup/Jordan Russell/Martijn Laan (exact strings checked with objdump/strings, independent of Lite). VB6: NOT obtained.

## GT revision log (post-hoc, honest)
- r1 (after first Lite run): crtfree K1/K2 expected seed 0xBEEF in the entry function, but the compiler folded the whole checksum at -O2 (GT error: I did not predict constant folding; same effect as the ELF eval A3). Source changed to `volatile` input so the loop survives; binaries rebuilt; the expectations in C2/C3 are unchanged. The first-run FAILs are kept in the report as 'GT flaw, tool output was faithful'.
- r1: `main` in 32-bit mingw -O0 is symbol `_main` (COFF underscore decoration); the unmodified `native_decompile main` failed with symbol_not_found: a real PE gap, fixed in the spike (resolve tries `_name` and `_name@N`).
