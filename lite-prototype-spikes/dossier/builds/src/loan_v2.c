#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Legacy loan interest calculator. Amounts in cents. */
typedef struct { long min_cents; long max_cents; int rate_bp; } Tier;
static const Tier RATE_TABLE[] = {
  {       0,   500000, 1250 },   /* 12.50% */
  {  500001,  2500000, 950  },   /* 9.75%  */
  { 2500001, 10000000, 725  },   /* 7.25%  */
  {10000001, 99999999, 549  },   /* 5.49%  */
};
#define NTIERS 4
#define PENALTY_BP 350  /* late penalty +3.00% */
int lookup_rate_bp(long principal_cents) {
  for (int i = 0; i < NTIERS; i++)
    if (principal_cents >= RATE_TABLE[i].min_cents && principal_cents < RATE_TABLE[i].max_cents)
      return RATE_TABLE[i].rate_bp;
  return -1;
}
/* Banker's rounding (round half to even) of cents*bp/10000/12 per month */
long round_half_even_div(long num, long den) {
  long q = num / den, r = num % den;
  if (r * 2 > den) q++;
  else if (r * 2 == den && (q & 1)) q++;
  return q;
}
long monthly_interest(long principal_cents, int late) {
  int bp = lookup_rate_bp(principal_cents);
  if (bp < 0) return -1;
  if (late) bp += PENALTY_BP;
  if (principal_cents > 50000000L) bp -= 25;
  return round_half_even_div(principal_cents * (long)bp, 10000L * 12L);
}
long quarterly_interest(long p, int late) { return 3 * monthly_interest(p, late); }
int main(int argc, char **argv) {
  long p = argc > 1 ? atol(argv[1]) : 1000000;
  int late = argc > 2 ? atoi(argv[2]) : 0;
  printf("Monthly interest (v2): %ld cents\n", monthly_interest(p, late));
  return 0;
}
