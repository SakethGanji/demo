/* teller.exe - Win32 GUI (WinMain + WndProc), classic message-loop app */
#include <windows.h>
#define ID_CALC 1001
#define ID_QUIT 1002
#define OVERDRAFT_LIMIT 25000
#define SECRET_PIN_HASH 0x1F2E3D4C
static char g_title[] = "Acme Teller Console";
static unsigned hash_pin(const char *s) { unsigned h = 5381; while (*s) h = h * 33 + (unsigned char)*s++; return h; }
static int approve(long bal, long amt) {
    if (amt <= 0) return 0;
    if (bal - amt < -OVERDRAFT_LIMIT) return 0;
    return 1;
}
LRESULT CALLBACK WndProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE:
        CreateWindowA("BUTTON", "Calculate", WS_CHILD | WS_VISIBLE, 10, 10, 90, 24, h, (HMENU)ID_CALC, NULL, NULL);
        CreateWindowA("BUTTON", "Quit", WS_CHILD | WS_VISIBLE, 110, 10, 90, 24, h, (HMENU)ID_QUIT, NULL, NULL);
        return 0;
    case WM_COMMAND:
        if (LOWORD(w) == ID_CALC) {
            if (hash_pin("4711") == SECRET_PIN_HASH) MessageBoxA(h, "PIN ok", g_title, MB_OK);
            else MessageBoxA(h, approve(1000, 30000) ? "approved" : "declined: over overdraft limit", g_title, MB_OK);
        } else if (LOWORD(w) == ID_QUIT) PostQuitMessage(0);
        return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcA(h, m, w, l);
}
int WINAPI WinMain(HINSTANCE hi, HINSTANCE hp, LPSTR cmd, int show) {
    WNDCLASSA wc = {0}; MSG msg; HWND w;
    wc.lpfnWndProc = WndProc; wc.hInstance = hi; wc.lpszClassName = "TellerWnd"; wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    RegisterClassA(&wc);
    w = CreateWindowA("TellerWnd", g_title, WS_OVERLAPPEDWINDOW, 100, 100, 320, 120, NULL, NULL, hi, NULL);
    ShowWindow(w, show);
    while (GetMessageA(&msg, NULL, 0, 0) > 0) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    return (int)msg.wParam;
}
