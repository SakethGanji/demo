/* accts.exe - C++ virtual-dispatch accounts (Itanium mangling under mingw) */
#include <stdio.h>
#include <stdlib.h>
struct Account { virtual ~Account() {} virtual int monthlyFee(long bal) const { return 500; } virtual const char *kind() const { return "ACC"; } long bal; };
struct Checking : Account { int monthlyFee(long bal) const override { return bal < 150000 ? 800 : 0; } const char *kind() const override { return "CHK"; } };
struct Savings : Account { int monthlyFee(long bal) const override { return bal < 50000 ? 300 : 0; } const char *kind() const override { return "SAV"; } };
struct Premium : Checking { int monthlyFee(long bal) const override { return 1100 + (int)(bal / 100000) * 25; } const char *kind() const override { return "PRM"; } };
int main(int argc, char **argv) {
    if (argc < 3) { puts("usage: accts <C|S|P> <balance>"); return 64; }
    Account *a;
    switch (argv[1][0]) { case 'C': a = new Checking; break; case 'S': a = new Savings; break; case 'P': a = new Premium; break; default: puts("bad kind"); return 65; }
    long b = atol(argv[2]);
    printf("%s fee=%d\n", a->kind(), a->monthlyFee(b));
    delete a; return 0;
}
