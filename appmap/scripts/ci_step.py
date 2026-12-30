#!/usr/bin/env python3
"""Run a command in CI and repeat the end of its output as an annotation, so the
result can be read without downloading the job log.

    python scripts/ci_step.py "title" -- command ...
"""
from __future__ import annotations

import subprocess
import sys

LIMIT = 3800   # GitHub cuts long annotations


def main() -> int:
    title, command = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    print(done.stdout, flush=True)
    text = done.stdout.strip() or "(no output)"
    lines = text.splitlines()
    failed = [f"{line} -> " + next((later for later in lines[i + 3:] if later and not later.startswith((" ", "Trace"))
                                    and ("Error" in later or "Exception" in later)), "")
              for i, line in enumerate(lines) if line.startswith(("ERROR: ", "FAIL: "))]
    if failed:
        text = "\n".join([line[:220] for line in failed] + [lines[-1]])
    if len(text) > LIMIT:
        text = "...\n" + text[-LIMIT:]
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    level = "error" if done.returncode else "notice"
    print(f"::{level} title={title} (exit {done.returncode})::{text}")
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
