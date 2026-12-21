#include <stdio.h>
#include <string.h>
#include <ctype.h>
/* Fixed-width 80-byte customer record:
   0-9 acct id (digits), 10-39 name, 40-47 DOB YYYYMMDD, 48-59 balance (12 digits, cents, implied 2 dec),
   60 sign ('+' or '-' or 'C' for credit/'D' for debit), 61 status ('A','C','F'), 62-79 filler */
typedef struct { char acct[11]; char name[31]; int dob; long balance; char status; } Rec;
static int is_digits(const char *s, int n){ for(int i=0;i<n;i++) if(!isdigit((unsigned char)s[i])) return 0; return 1; }
int parse_record(const char *line, Rec *out) {
  if (strlen(line) < 81) return -1;
  if (!is_digits(line, 10)) return -2;
  if (!is_digits(line+40, 8)) return -3;
  if (!is_digits(line+48, 12)) return -4;
  memcpy(out->acct, line, 10); out->acct[10]=0;
  memcpy(out->name, line+10, 30); out->name[30]=0;
  for (int i=29;i>=0 && out->name[i]==' ';i--) out->name[i]=0;
  out->dob = 0; for(int i=0;i<8;i++) out->dob = out->dob*10 + (line[40+i]-'0');
  out->balance = 0; for(int i=0;i<12;i++) out->balance = out->balance*10 + (line[48+i]-'0');
  char s = line[60];
  if (s=='-' || s=='D') out->balance = -out->balance; else if (s!='+' && s!='C') return -7;
  out->status = line[61];
  if (out->status!='A' && out->status!='C' && out->status!='F' && out->status!='P') return -6;
  return 0;
}
int main(void){
  char buf[256]; Rec r; int n=0;
  while (fgets(buf,sizeof buf,stdin)) {
    buf[strcspn(buf,"\r\n")]=0;
    int rc = parse_record(buf,&r);
    if (rc) { fprintf(stderr,"bad record rc=%d\n",rc); continue; }
    printf("%s|%s|%d|%ld|%c\n", r.acct, r.name, r.dob, r.balance, r.status); n++;
  }
  return n>0?0:1;
}
