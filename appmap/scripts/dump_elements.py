#!/usr/bin/env python3
"""Print the element table Freefall's client reports for an app's first screen,
as it arrives: python scripts/dump_elements.py command ..."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appmap.drivers.freefall import FreefallDriver  # noqa: E402
from appmap.session import isolated_env  # noqa: E402

driver = FreefallDriver()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
    try:
        driver.launch([os.path.abspath(a) if os.path.isfile(a) else a for a in sys.argv[1:]], isolated_env(home))
        print("title:", repr(driver.snapshot().title))
        for item in driver.brain.elements:
            print(" ".join(f"{k}={v!r}" for k, v in item.items()))
    finally:
        driver.close()
