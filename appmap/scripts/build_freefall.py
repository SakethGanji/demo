#!/usr/bin/env python3
"""Fetch Freefall at the pinned commit and build its client, unmodified.

Needs git and a Rust toolchain (cargo, Rust 1.85 or newer).
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from appmap.drivers.freefall import BUILD_DIR, PINNED_COMMIT  # noqa: E402

UPSTREAM = "https://github.com/walidboulanouar/freefall"


def run(*argv: str, cwd: Path) -> str:
    print("+", *argv, flush=True)
    return subprocess.run(argv, cwd=cwd, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


def fetch(directory: Path, source: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    if not (directory / ".git").is_dir():
        if any(directory.iterdir()):
            raise SystemExit(f"error: {directory} is not empty and is not a checkout")
        run("git", "init", "--quiet", cwd=directory)
    run("git", "fetch", "--quiet", "--depth", "1", source, PINNED_COMMIT, cwd=directory)
    run("git", "checkout", "--quiet", "--detach", PINNED_COMMIT, cwd=directory)
    head = run("git", "rev-parse", "HEAD", cwd=directory)
    changed = run("git", "status", "--porcelain", cwd=directory)
    if head != PINNED_COMMIT or changed:
        raise SystemExit(f"error: {directory} is not a clean checkout of {PINNED_COMMIT}:\n{changed}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=BUILD_DIR, help="where to check out and build")
    parser.add_argument("--source", default=UPSTREAM, help="repository to fetch from (a mirror or local clone)")
    args = parser.parse_args()
    directory = args.dir.resolve()
    package = "freefall-windows" if sys.platform == "win32" else "freefall-linux"
    try:
        source = str(Path(args.source).resolve()) if Path(args.source).exists() else args.source
        fetch(directory, source)
        clients = directory / "clients"
        subprocess.run(["cargo", "build", "--locked", "--release", "-p", package,
                        "--target-dir", str(clients / "target")], cwd=clients, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}")
        return 1
    binary = clients / "target" / "release" / (package + (".exe" if sys.platform == "win32" else ""))
    print(f"built {binary}\nsha256 {hashlib.sha256(binary.read_bytes()).hexdigest()}")
    if directory != BUILD_DIR.resolve():
        print(f"set APPMAP_FREEFALL_BIN={binary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
