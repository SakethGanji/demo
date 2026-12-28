#include <stdio.h>
#include <string.h>
int main(int argc, char**argv){ char b[64]; strcpy(b, "fixture build"); printf("hello %s %d\n", b, argc); for(int i=0;i<argc;i++) puts(argv[i]); return 0; }
