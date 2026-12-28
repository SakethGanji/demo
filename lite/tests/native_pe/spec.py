"""Question set + scoring checks for the PE spike. Written from pe/GROUND_TRUTH.md BEFORE the first Lite/REA run on PE code questions.
A check is a list of 'all of' groups; each group is a tuple of alternatives ('any of', case-insensitive substring of the tool output text).
Alternatives cover decimal/hex renderings because decompilers print constants either way. forbid = substrings that must NOT appear."""
import os
B = os.environ.get("LITE_PE_BIN", "/home/user/demo/lite-prototype-spikes/native/pe/bin/")   # built PE test binaries (4.8 MB): referenced, not copied
if not B.endswith("/"):
    B += "/"

def hexdec(n):
    return (hex(n), str(n), f"0x{n:08x}", f"0x{n:x}".upper().replace("0X", "0x"))

# id -> dict(bin, desc, checks, forbid)
Q = {
 "S1_sections_fees32": dict(bin="fees32_O2_stripped.exe", desc="section table (names) vs objdump", sections=True),
 "S1_sections_teller64": dict(bin="teller64_O2_stripped.exe", desc="section table vs objdump", sections=True),
 "S1_sections_ratelib32": dict(bin="ratelib32.dll", desc="section table vs objdump", sections=True),
 "S1_sections_clang": dict(bin="crtfree_clang_msvc64.exe", desc="section table vs objdump", sections=True),
 "S2_imports_fees32": dict(bin="fees32_O2_stripped.exe", desc="imports: advapi32 reg*, GetSystemTime, msvcrt",
        checks=[("RegOpenKeyExA",), ("RegQueryValueExA",), ("RegCloseKey",), ("GetSystemTime",), ("msvcrt.dll",), ("advapi32",)]),
 "S2_imports_teller64": dict(bin="teller64_O2_stripped.exe", desc="imports user32 GUI API",
        checks=[(f,) for f in ("RegisterClassA", "CreateWindowExA", "MessageBoxA", "GetMessageA", "DispatchMessageA", "PostQuitMessage", "DefWindowProcA")]),
 "S2_imports_crtfree": dict(bin="crtfree64_O2_stripped.exe", desc="CRT-free: kernel32 only (3 funcs)",
        checks=[("GetStdHandle",), ("WriteFile",), ("ExitProcess",), ("kernel32",)], forbid=["msvcrt", "user32", "advapi32"]),
 "S2_imports_clang": dict(bin="crtfree_clang_msvc64.exe", desc="clang/lld-link CRT-free: kernel32 only",
        checks=[("GetStdHandle",), ("WriteFile",), ("ExitProcess",), ("kernel32",)], forbid=["msvcrt", "user32", "advapi32"]),
 "S2_imports_iscc": dict(bin="ISCC.exe", desc="Delphi console exe: kernel32,user32,version,netapi32,oleaut32",
        checks=[("kernel32",), ("user32",), ("version.dll",), ("netapi32",), ("oleaut32",)]),
 "S3_exports_ratelib32": dict(bin="ratelib32.dll", desc="exports: 3 names + unnamed ordinal 7",
        checks=[("GetRateBps",), ("CalcInterest",), ("LibVersion",), ("ratelib",)], ordinal7=True),
 "S3_exports_ratelib64": dict(bin="ratelib64.dll", desc="exports 64-bit", checks=[("GetRateBps",), ("CalcInterest",), ("LibVersion",)], ordinal7=True),
 "S4_version_fees32": dict(bin="fees32_O2_stripped.exe", desc="version info strings",
        checks=[("Acme Bank Ltd",), ("Fee Scheduler",), ("3.2.1.0",), ("Copyright (c) Acme Bank 1998",), ("Acme Fee Scheduler",), ("fees.exe",)]),
 "S4_version_ratelib": dict(bin="ratelib32.dll", desc="version info strings",
        checks=[("Acme Bank Ltd",), ("Rate Library",), ("2.0.7.0",), ("ratelib.dll",), ("Acme Rate Library",)]),
 "S4_version_iscc": dict(bin="ISCC.exe", desc="Delphi exe version info", checks=[("Inno Setup",)]),
 "S5_resources_fees32": dict(bin="fees32_O2_stripped.exe", desc="RCDATA + string table content",
        checks=[("FEECFG-V3;TIERS=4;LATE=30",), ("Fee schedule loaded",), ("License check failed",)]),
 "S6_authenticode_signed": dict(bin="fees64_signed.exe", desc="Authenticode present", signed=True),
 "S6_authenticode_unsigned": dict(bin="fees64_O2_stripped.exe", desc="Authenticode absent", signed=False),
 "S7_packed_upx": dict(bin="fees32_upx.exe", desc="UPX flagged as packed", packed=True),
 "S7_packed_negative": dict(bin="fees32_O2_stripped.exe", desc="plain exe not flagged packed", packed=False),
 "S8_dotnet": dict(bin="Humanizer_dotnet.dll", desc=".NET detected and routed to managed tools", dotnet=True),
 "S9_delphi": dict(bin="ISCC.exe", desc="Delphi identified", checks=[("delphi", "embarcadero", "borland")]),
 "C1_tiers_fees32_O0": dict(bin="fees32_O0.exe", desc="fee tiers 125/95/60/35 + bounds", checks=[("100000", "100001"), ("500000", "500001"), ("2000000", "2000001"), ("125",), ("95",), ("60",), ("35",)]),
 "C1_tiers_fees32_O2": dict(bin="fees32_O2_stripped.exe", desc="fee tiers (stripped -O2)", checks=[("100000", "100001"), ("500000", "500001"), ("2000000", "2000001"), ("125",), ("95",), ("60",), ("35",)]),
 "C1_tiers_fees64_O2": dict(bin="fees64_O2_stripped.exe", desc="fee tiers (64-bit stripped -O2)", checks=[("100000", "100001"), ("500000", "500001"), ("2000000", "2000001"), ("125",), ("95",), ("60",), ("35",)]),
 "C2_license_fees32_O0": dict(bin="fees32_O0.exe", desc="find 0x5A17C0DE + containing fn", checks=[("5a17c0de", "1511243998")], fn=True),
 "C2_license_fees32_O2": dict(bin="fees32_O2_stripped.exe", desc="find 0x5A17C0DE (inlined)", checks=[("5a17c0de", "1511243998")], fn=True),
 "C2_license_fees64_O2": dict(bin="fees64_O2_stripped.exe", desc="find 0x5A17C0DE 64-bit", checks=[("5a17c0de", "1511243998")], fn=True),
 "C3_main_fees32_O0": dict(bin="fees32_O0.exe", desc="decompile main: usage + exit 64/65", checks=[("Usage: fees <amount> <days>",), ("64", "0x40"), ("65", "0x41"), ("bad amount",)]),
 "C3_main_fees32_O2": dict(bin="fees32_O2_stripped.exe", desc="stripped main found: usage + exit 64/65", checks=[("Usage: fees <amount> <days>",), ("64", "0x40"), ("65", "0x41"), ("bad amount",)]),
 "C3_main_fees64_O2": dict(bin="fees64_O2_stripped.exe", desc="stripped x64 main found", checks=[("Usage: fees <amount> <days>",), ("64", "0x40"), ("65", "0x41"), ("bad amount",)]),
 "C4_calcfee_fees32_O2": dict(bin="fees32_O2_stripped.exe", desc="calc_fee body: >30 adds 2500, /10000", checks=[("2500", "0x9c4"), ("30", "0x1e"), ("10000", "0x2710")]),
 "C4_calcfee_fees64_O2": dict(bin="fees64_O2_stripped.exe", desc="calc_fee body 64-bit", checks=[("2500", "0x9c4"), ("30", "0x1e"), ("10000", "0x2710")]),
 "T1_wndproc_O0": dict(bin="teller32_O0.exe", desc="WndProc via string 'Calculate' referrer; ids 1001/1002", checks=[("CreateWindowExA",), ("1001", "0x3e9"), ("1002", "0x3ea"), ("Quit",)]),
 "T1_wndproc_O2": dict(bin="teller64_O2_stripped.exe", desc="WndProc (stripped O2) via strings", checks=[("CreateWindowExA",), ("1001", "0x3e9"), ("1002", "0x3ea")]),
 "T2_overdraft_O0": dict(bin="teller32_O0.exe", desc="approve(): 25000 limit", checks=[("25000", "0x61a8", "-0x61a8", "0xffff9e58")]),
 "T3_strings_O2": dict(bin="teller64_O2_stripped.exe", desc="strings: declined: over overdraft limit, Acme Teller Console, TellerWnd",
        checks=[("declined: over overdraft limit",), ("Acme Teller Console",), ("TellerWnd",)]),
 "R1_table_ratelib32": dict(bin="ratelib32.dll", desc="rate table 450..625", checks=[("450",), ("475",), ("510",), ("560",), ("625",)]),
 "R2_export_decompile": dict(bin="ratelib32.dll", desc="decompile export GetRateBps by name (stripped dll)", checks=[("5",), ("-1", "0xffffffff", "4294967295")]),
 "R3_ordinal7": dict(bin="ratelib32.dll", desc="ordinal-only export HiddenAudit: xor 0xA5A5A5", checks=[("a5a5a5", "10855845")]),
 "R4_libversion": dict(bin="ratelib64.dll", desc="LibVersion string", checks=[("RATELIB 2.0.7",)]),
 "K1_crtfree_entry": dict(bin="crtfree64_O2_stripped.exe", desc="entry fn: seed 0xBEEF, mul 31, expect 0x695B", checks=[("beef", "48879", "-0x4111", "-16657"), ("31", "0x1f"), ("695b", "27995")]),
 "K2_crtfree_clang": dict(bin="crtfree_clang_msvc64.exe", desc="clang/lld CRT-free entry", checks=[("beef", "48879", "-0x4111", "-16657"), ("31", "0x1f"), ("695b", "27995")]),
 "A1_ambiguous": dict(bin="accts64_O0.exe", desc="bare monthlyFee -> explicit ambiguity listing Account/Checking/Savings/Premium", ambiguous=True),
 "A2_premium": dict(bin="accts64_O0.exe", desc="Premium::monthlyFee resolves + 1100 / 100000 / 25", checks=[("1100", "0x44c"), ("100000", "0x186a0"), ("25", "0x19")]),
 "A3_checking": dict(bin="accts64_O0.exe", desc="Checking::monthlyFee 150000/800", checks=[("150000", "0x249f0", "149999", "0x249ef"), ("800", "0x320")]),
 "A4_notfound": dict(bin="accts64_O0.exe", desc="Foo::monthlyFee -> clean not-found", notfound=True),
 "A5_stripped_vslot": dict(bin="accts64_O2_stripped.exe", desc="vtable-slot code (not a Ghidra function): decompile reaches 800 (Checking rule)", checks=[("800", "0x320")]),
 "A6_msvc64": dict(bin="accts_msvc64.exe", desc="MSVC-ABI build: find 150000/149999, decompile reaches 800", checks=[("800", "0x320")]),
}

# checker rule (applies identically to Lite and REA): every purely numeric alternative also matches its hex rendering (0x7d for 125, 0x186a0 for 100000)
def expand(alts):
    out = list(alts)
    for a in alts:
        if a.isdigit():
            out += [hex(int(a)), f"{int(a):08x}"[-8:] if int(a) > 0xffff else hex(int(a))]
    return tuple(out)
