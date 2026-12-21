/* ratelib.dll - legacy stdcall DLL with .def exports (one ordinal-only) */
#include <windows.h>
static const int RATE_BPS[5] = {450, 475, 510, 560, 625};
int __stdcall GetRateBps(int term_years) { if (term_years < 1 || term_years > 5) return -1; return RATE_BPS[term_years - 1]; }
long __stdcall CalcInterest(long principal, int term_years) { int r = GetRateBps(term_years); return r < 0 ? -1 : principal * r * term_years / 10000; }
const char * __stdcall LibVersion(void) { return "RATELIB 2.0.7"; }
int __stdcall HiddenAudit(int x) { return x ^ 0x00A5A5A5; }
BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) { return TRUE; }
