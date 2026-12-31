#!/usr/bin/env python3
"""Show on CI what the crawl attributed to each action, and which sessions are left.

    python scripts/trace_effects.py map.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appmap.tracing import etw  # noqa: E402

with open(sys.argv[1], encoding="utf-8") as handle:
    for edge in json.load(handle)["edges"]:
        if edge["effects"]:
            print(edge["name"], "|", "; ".join(f"{k} {t}" for k, t in edge["effects"]))
print("sessions left running:", etw.sessions())
