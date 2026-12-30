#!/usr/bin/env python3
"""Fake human reviewer for tests/demo: fake_reviewer.py UNIT REPO. Records the review as a commit authored by the reviewer."""
import os, subprocess, sys
unit, repo = sys.argv[1:3]
subprocess.run([os.environ.get("CONV_PYTHON", sys.executable), "-m", "lite", "conv_advance", "--repo", repo, "--unit", unit, "--to", "reviewed", "--reviewer", os.environ.get("FAKE_REVIEWER", "Pat Reviewer"),
                "--check", "all", "--push", "true", "--brief", "true"], check=True, cwd=repo, capture_output=True)
