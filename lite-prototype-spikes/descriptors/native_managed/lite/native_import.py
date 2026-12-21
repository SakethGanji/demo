"""Supervised child: python -m lite.native_import <binary> <projdir>. Killable on timeout; leaves no half-written cache."""
import sys
from .native import import_main

if __name__ == "__main__":
    import_main(sys.argv[1], sys.argv[2])
