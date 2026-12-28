"""Session 2 fixtures, built at test time: big.c (320 generated functions + main; dynamic ELF, unstripped and stripped) and (if MinGW exists) a PE.
Usage: build.py OUTDIR"""
import subprocess, sys
from pathlib import Path


def source(n=320):
    L = ["#include <stdio.h>", "#include <stdlib.h>", "#include <string.h>", "struct pt { int x; int y; };", "int g_counter = 7;", "struct pt g_origin = {3, 4};"]
    for i in range(n):
        callee = f"fn_{i - 1}(a ^ {i})" if i else "a"
        L.append(f"__attribute__((noinline)) int fn_{i}(int a) {{ int r = {callee}; if (r % {i % 7 + 2} == 0) r += {i * 31 + 5}; "
                 f"for (int k = 0; k < (a & 3); k++) r = r * {i % 5 + 3} + k; return r + g_counter; }}")
    L += ["__attribute__((noinline)) int check_point(struct pt *p, int n) { return p->x * n + p->y + fn_3(n); }",
          "int main(int argc, char **argv) { struct pt p = {argc, 2}; printf(\"%d %d\\n\", fn_" + str(n - 1) + "(argc), check_point(&p, argc));" + " return strlen(argv[0]) > 100; }"]
    return "\n".join(L) + "\n"


def build(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    (out / "big.c").write_text(source())
    subprocess.run(["gcc", "-O1", "-fno-inline", "-o", str(out / "big"), str(out / "big.c")], check=True, capture_output=True)
    subprocess.run(["strip", "-o", str(out / "big_stripped"), str(out / "big")], check=True, capture_output=True)
    return out


if __name__ == "__main__":
    print(build(sys.argv[1]))
