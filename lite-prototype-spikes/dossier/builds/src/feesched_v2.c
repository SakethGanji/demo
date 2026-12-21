/* feesched: monthly account fee schedule with tiered caps and business-day arithmetic */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FREE_TXNS 10
#define PER_TXN_CENTS 50
#define TXN_FEE_CAP_CENTS 1575
#define MAINT_TIER1_LIMIT 100000
#define MAINT_TIER2_LIMIT 500000
#define MAINT_TIER1_FEE 1295
#define MAINT_TIER2_FEE 695
#define PAPER_STMT_FEE 300
#define LATE_GRACE_BDAYS 3
#define TOTAL_FEE_CEILING 3500

struct date { int y, m, d; };
static const int HOL[5][2] = {{1,1},{6,19},{7,4},{11,11},{12,25}};
static const int MDAYS[12] = {31,28,31,30,31,30,31,31,30,31,30,31};

static int is_leap(int y) { return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0; }
static int days_in_month(int y, int m) { return (m == 2 && is_leap(y)) ? 29 : MDAYS[m-1]; }
/* 0=Sunday */
static int dow(struct date t) {
    static const int k[12] = {0,3,2,5,0,3,5,1,4,6,2,4};
    int y = t.y - (t.m < 3);
    return (y + y/4 - y/100 + y/400 + k[t.m-1] + t.d) % 7;
}
static int is_holiday(struct date t) {
    for (int i = 0; i < 5; i++) if (HOL[i][0] == t.m && HOL[i][1] == t.d) return 1;
    return 0;
}
static int is_bday(struct date t) { int w = dow(t); return w != 0 && w != 6 && !is_holiday(t); }
static struct date next_day(struct date t) {
    if (++t.d > days_in_month(t.y, t.m)) { t.d = 1; if (++t.m > 12) { t.m = 1; t.y++; } }
    return t;
}
static struct date add_bdays(struct date t, int n) {
    while (n > 0) { t = next_day(t); if (is_bday(t)) n--; }
    return t;
}
static struct date last_bday_of_month(int y, int m) {
    struct date t = { y, m, days_in_month(y, m) };
    while (!is_bday(t)) t.d--;
    return t;
}
static int maint_fee(long bal) {
    if (bal < MAINT_TIER1_LIMIT) return MAINT_TIER1_FEE;
    if (bal < MAINT_TIER2_LIMIT) return MAINT_TIER2_FEE;
    if (bal < 1000000) return 295;
    return 0;
}
static int txn_fee(int n) {
    int extra = n - FREE_TXNS;
    if (extra <= 0) return 0;
    long f = (long)extra * PER_TXN_CENTS;
    return f > TXN_FEE_CAP_CENTS ? TXN_FEE_CAP_CENTS : (int)f;
}
int main(int argc, char **argv) {
    if (argc != 5) { fprintf(stderr, "usage: feesched YYYY-MM-DD balance_cents txn_count paper(0/1)\n"); return 64; }
    struct date t;
    if (sscanf(argv[1], "%d-%d-%d", &t.y, &t.m, &t.d) != 3 || t.m < 1 || t.m > 12 || t.d < 1 || t.d > days_in_month(t.y, t.m)) {
        fprintf(stderr, "bad date\n"); return 65;
    }
    long bal = atol(argv[2]); int n = atoi(argv[3]); int paper = atoi(argv[4]);
    struct date charge = last_bday_of_month(t.y, t.m);
    struct date late = add_bdays(t, LATE_GRACE_BDAYS);
    int total = maint_fee(bal) + txn_fee(n) + (paper ? PAPER_STMT_FEE : 0);
    if (total > TOTAL_FEE_CEILING) total = TOTAL_FEE_CEILING;
    printf("charge_date=%04d-%02d-%02d\n", charge.y, charge.m, charge.d);
    printf("late_cutoff=%04d-%02d-%02d\n", late.y, late.m, late.d);
    printf("maint=%d txn=%d total=%d\n", maint_fee(bal), txn_fee(n), total);
    return 0;
}
