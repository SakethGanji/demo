#!/usr/bin/env python3
"""Run a command in CI and repeat the end of its output as an annotation, so the
result can be read without downloading the job log.

    python scripts/ci_step.py "title" -- command ...
"""
from __future__ import annotations

import subprocess
import sys
import tempfile

LIMIT = 3800   # GitHub cuts long annotations
TIMEOUT = 900   # seconds, per step


def main() -> int:
    title, command = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            code = process.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:   # report what was said before GitHub kills the job
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
            process.kill()
            process.wait()
            code = 124
        output.seek(0)
        said = output.read().decode(errors="replace")
    print(said, flush=True)
    text = said.strip() or "(no output)"
    lines = text.splitlines()
    failed = [f"{line} -> " + next((later for later in lines[i + 3:] if later and not later.startswith((" ", "Trace"))
                                    and ("Error" in later or "Exception" in later)), "")
              for i, line in enumerate(lines) if line.startswith(("ERROR: ", "FAIL: "))]
    if failed:
        text = "\n".join([line[:220] for line in failed] + [lines[-1]])
    if len(text) > LIMIT:
        text = "...\n" + text[-LIMIT:]
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    level = "error" if code else "notice"
    print(f"::{level} title={title} (exit {code})::{text}")
    return code


if __name__ == "__main__":
    sys.exit(main())
