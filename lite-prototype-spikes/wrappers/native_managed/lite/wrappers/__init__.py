"""Thin wrappers: each module declares Spec(s) and a parser; the framework (lite/wrapfw.py) does everything else."""
import os
from pathlib import Path
SPIKE = Path(os.environ.get("LITE_WRAP_HOME", "/home/user/spikes-wr"))     # where the spike installed its tools
VBIN = lambda n: os.environ.get("LITE_" + n.upper().replace("-", "_"), str(SPIKE / "venv" / "bin" / n))   # venv console scripts
