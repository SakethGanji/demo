#include <stdio.h>
#include <string.h>
#include <stdint.h>
/* Legacy license check: key format XXXX-XXXX-XXXX ; checksum over chars with magic constant. */
#define MAGIC 0x5A17C0DEu
static uint32_t mix(const char *s) {
  uint32_t h = 0x811C9DC5u;
  for (; *s; s++) { if (*s=='-') continue; h ^= (uint8_t)*s; h *= 16777619u; }
  return h;
}
int check_license(const char *key) {
  if (strlen(key) != 15) return 0;
  if (key[4] != '-' || key[9] != '-') return 0;
  if (strncmp(key, "ACMX", 4) != 0) return 0;      /* vendor prefix */
  if (key[13] == 'X') return 0;
  return (mix(key) ^ MAGIC) == 0x3D8E2B91u ? 1 : 0;   /* valid iff mix(key)==MAGIC^0x3D8E2B91 */
}
int main(int argc, char **argv) {
  const char *k = argc > 1 ? argv[1] : "ACME-0000-0000";
  if (check_license(k)) { puts("License OK"); return 0; }
  puts("Invalid license key"); return 1;
}
