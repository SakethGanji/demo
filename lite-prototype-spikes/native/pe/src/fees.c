/* fees.exe - 1998-style Win32 console fee scheduler (reads registry, uses kernel32/advapi32/msvcrt) */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { long lo; long hi; int bps; } FeeTier;
static const FeeTier FEE_TABLE[4] = {
    {0, 100000, 125}, {100001, 500000, 95}, {500001, 2000000, 60}, {2000001, 0x7fffffff, 35}
};
#define LATE_DAYS 30
#define LATE_FLAT 2500
#define LICENSE_MAGIC 0x5A17C0DE
static const char BANNER[] = "FEESCHED v3.2 (c) Acme Bank 1998";
static const char REGKEY[] = "SOFTWARE\\AcmeBank\\Fees";

int fee_bps(long amount) {
    int i;
    for (i = 0; i < 4; i++)
        if (amount >= FEE_TABLE[i].lo && amount <= FEE_TABLE[i].hi) return FEE_TABLE[i].bps;
    return -1;
}
long calc_fee(long amount, int days) {
    int bps = fee_bps(amount);
    long fee;
    if (bps < 0) return -1;
    fee = amount * bps / 10000;
    if (days > LATE_DAYS) fee += LATE_FLAT;
    return fee;
}
static int check_license(unsigned long key) { return key == LICENSE_MAGIC; }

int main(int argc, char **argv) {
    HKEY k; DWORD lic = 0, sz = sizeof lic; SYSTEMTIME st; long amount, fee;
    if (argc < 3) { printf("Usage: fees <amount> <days>\n"); return 64; }
    amount = atol(argv[1]);
    if (amount <= 0) { printf("bad amount\n"); return 65; }
    if (RegOpenKeyExA(HKEY_LOCAL_MACHINE, REGKEY, 0, KEY_READ, &k) == ERROR_SUCCESS) {
        RegQueryValueExA(k, "License", NULL, NULL, (LPBYTE)&lic, &sz);
        RegCloseKey(k);
    }
    GetSystemTime(&st);
    fee = calc_fee(amount, atoi(argv[2]));
    printf("%s\nyear=%d licensed=%d fee=%ld\n", BANNER, st.wYear, check_license(lic), fee);
    return 0;
}
