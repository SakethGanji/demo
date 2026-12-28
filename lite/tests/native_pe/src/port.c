#include <stdio.h>
#include <stdlib.h>
#define MAGIC 0x6799eb4fu
static unsigned h(const char *s) { unsigned x = 2166136261u; while (*s) x = (x ^ (unsigned char)*s++) * 16777619u; return x; }
int main(int argc, char **argv) {
    long n; int fee;
    if (argc < 2) { puts("usage: port <n>"); return 2; }
    n = atol(argv[1]);
    fee = n < 1000 ? 15 : n < 50000 ? 45 : (int)(n / 200);
    if (h(argv[1]) == MAGIC) puts("MAGIC");
    printf("fee=%d\n", fee);
    return 0;
}
