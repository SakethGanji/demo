/* MSVC-ABI C++ (clang --target=*-windows-msvc, no RTTI, no CRT): ?monthlyFee@Checking@@... mangling */
struct Account { virtual int monthlyFee(long bal) const { return 500; } virtual int tier() const { return 0; } };
struct Checking : Account { int monthlyFee(long bal) const override { return bal < 150000 ? 800 : 0; } int tier() const override { return 1; } };
struct Savings : Account { int monthlyFee(long bal) const override { return bal < 50000 ? 300 : 0; } int tier() const override { return 2; } };
struct Premium : Checking { int monthlyFee(long bal) const override { return 1100 + (int)(bal / 100000) * 25; } };
extern "C" int quote(int kind, long bal) {
    Account a0; Checking c; Savings s; Premium p; Account *t[4] = {&a0, &c, &s, &p};
    return t[kind & 3]->monthlyFee(bal) + t[kind & 3]->tier();
}
extern "C" int mainCRTStartup() { return quote(3, 250000); }
