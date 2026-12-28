/* crtfree.exe - CRT-free console app: entry point `start`, kernel32 only (MSVC /NODEFAULTLIB style) */
typedef void *HANDLE; typedef unsigned long DWORD; typedef int BOOL;
__declspec(dllimport) HANDLE __stdcall GetStdHandle(DWORD);
__declspec(dllimport) BOOL __stdcall WriteFile(HANDLE, const void *, DWORD, DWORD *, void *);
__declspec(dllimport) void __stdcall ExitProcess(unsigned);
static const char MSG[] = "CRTFREE batch checksum OK\r\n";
static const volatile unsigned char REC[16] = {3, 14, 15, 92, 65, 35, 89, 79, 32, 38, 46, 26, 43, 38, 32, 79};
#define CK_SEED 0xBEEF
#define CK_MUL 31
static unsigned ck(const volatile unsigned char *p, int n) { unsigned h = CK_SEED; while (n--) h = h * CK_MUL + *p++; return h & 0xFFFF; }
void start(void) {
    DWORD w; unsigned c = ck(REC, 16);
    HANDLE o = GetStdHandle((DWORD)-11);
    if (c == 0x695B) WriteFile(o, MSG, sizeof MSG - 1, &w, 0);
    ExitProcess(c == 0x695B ? 0 : 7);
}
