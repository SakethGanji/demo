#!/usr/bin/env python3
"""Diagnose "no window appeared" on Windows: start the app with the normal and the
isolated environment, then report when a window shows up, or why it did not.

    python scripts/probe_windows.py command ...
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appmap.drivers.freefall import FreefallDriver, _win32_windows  # noqa: E402
from appmap.session import isolated_env  # noqa: E402


def probe(label: str, argv: list[str], env: dict[str, str], cwd: str) -> None:
    with tempfile.TemporaryFile() as output:
        started = time.monotonic()
        app = subprocess.Popen(argv, env=env, cwd=cwd, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        windows = []
        while time.monotonic() - started < 90 and app.poll() is None and not windows:
            windows = _win32_windows(app.pid)
            time.sleep(0.5)
        print(f"{label}: after {time.monotonic() - started:.1f}s pid={app.pid} exit={app.poll()} windows={windows}")
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(app.pid)], capture_output=True, check=False)
        app.wait(timeout=20)
        output.seek(0)
        print(f"{label} output: {output.read().decode(errors='replace')[-1200:]!r}")


def main() -> None:
    argv = [os.path.abspath(a) if os.path.isfile(a) else a for a in sys.argv[1:]]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        probe("normal env", argv, dict(os.environ), home)
        probe("isolated env", argv, isolated_env(home), home)
        probe("isolated, same profile again", argv, isolated_env(home), home)
    # Fresh profiles, to see what makes the isolated start slow.
    cache = os.path.join(tempfile.gettempdir(), "appmap-probe-module-cache")
    for label, extra, more in (("+ PSModulePath", ("PSModulePath",), {}),
                               ("+ module cache kept, run 1", (), {"PSModuleAnalysisCachePath": cache}),
                               ("+ module cache kept, run 2", (), {"PSModuleAnalysisCachePath": cache}),
                               ("+ PROCESSOR_IDENTIFIER etc", ("PSModulePath", "PROCESSOR_IDENTIFIER",
                                "PROCESSOR_LEVEL", "PROCESSOR_REVISION", "DriverData", "LOGONSERVER"), {})):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
            probe(label, argv, {**isolated_env(home, extra), **more}, home)
    # The whole launch: the app, then Freefall's client and its first read.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        driver = FreefallDriver()
        started = time.monotonic()
        driver.launch(argv, isolated_env(home))
        print(f"driver launch: {time.monotonic() - started:.1f}s")
        started = time.monotonic()
        driver.snapshot()
        print(f"snapshot: {time.monotonic() - started:.1f}s")
        driver.close()


if __name__ == "__main__":
    main()
