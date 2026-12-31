"""Turn what was observed into a dependency manifest and a draft container.

A draft, from heuristics: it knows only about paths that were exercised, and
about the files named on the app's command line. Verify the result by replaying
recorded flows inside it.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Callable

BASE_IMAGE = "ubuntu:24.04"
DISPLAY_PACKAGES = ["xvfb", "xauth", "x11vnc", "novnc", "websockify", "dbus-x11", "at-spi2-core"]
VERIFY_PACKAGES = ["python3", "python3-gi", "gir1.2-atspi-2.0", "xdotool", "strace", "imagemagick"]


def package_of(path: str) -> str | None:
    """The Debian package that installed a file, if any."""
    if not shutil.which("dpkg"):
        return None
    # On merged-/usr systems dpkg may know a file by either name.
    real = os.path.realpath(path)
    for candidate in dict.fromkeys([real, path, real.removeprefix("/usr"), "/usr" + path]):
        found = subprocess.run(["dpkg", "-S", candidate], capture_output=True, text=True)
        if found.returncode == 0:
            return found.stdout.split(":")[0]
    return None


def manifest(edges: list[dict], argv: list[str],
             owner: Callable[[str], str | None] = package_of) -> dict:
    effects = [(kind, target) for edge in edges for kind, target in edge["effects"]]

    def targets(kind):
        return sorted({t for k, t in effects if k == kind})

    program = shutil.which(argv[0]) or argv[0]
    local = [a for a in dict.fromkeys([program, *argv[1:]])
             if os.path.isfile(a) and not os.path.abspath(a).startswith(("/usr/", "/bin/", "/sbin/"))]
    if len({os.path.basename(a) for a in local}) != len(local):
        raise ValueError(f"two files on the command line share a name: {local}")
    packages, unknown = set(), []
    for path in [*([] if program in local else [program]), *targets("exec")]:
        package = owner(path)
        if package:
            packages.add(package)
        else:
            unknown.append(path)
    for script in local:
        with open(script, errors="replace") as handle:
            source = handle.read()
        if script.endswith(".py"):
            packages.add("python3")
        for version in re.findall(r"""require_version\(\s*["']Gtk["']\s*,\s*["']([34])\.0""", source):
            packages.update(["python3-gi", f"gir1.2-gtk-{version}.0"])

    written = targets("file_write")
    in_home = sorted({"~/" + p[2:].split("/")[0] for p in written if p.startswith("~/") and "/" in p[2:]})
    connects = targets("connect")
    home_files = sorted(p for p in written if p.startswith("~/") and "/" not in p[2:]
                        and f"~/{p[2:]}" not in in_home)
    return {
        "command": [program if program in local else argv[0], *argv[1:]],
        "home_files": home_files,
        "packages": sorted(packages),
        "programs_started": targets("exec"),
        "unpackaged_programs": unknown,
        "local_files": local,
        "files_written": written,
        "files_deleted": targets("file_delete"),
        "state_directories": in_home,
        "writes_outside_home": [p for p in written if p.startswith("/") and not p.startswith("/tmp/")],
        "local_services": [c for c in connects if c.startswith(("127.", "::1", "[::1]"))],
        "external_endpoints": [c for c in connects if not c.startswith(("127.", "::1", "[::1]", "/"))],
        "unix_sockets": [c for c in connects if c.startswith("/")],
    }


def observed(edges: list[dict], argv: list[str]) -> dict:
    """What the exercised paths were seen to use, for a system with no container draft."""
    effects = [(kind, target) for edge in edges for kind, target in edge["effects"]]

    def targets(kind):
        return sorted({t for k, t in effects if k == kind})

    connects = targets("connect")
    return {
        "command": argv,
        "programs_started": targets("exec"),
        "files_written": targets("file_write"),
        "files_deleted": targets("file_delete"),
        "local_services": [c for c in connects if c.startswith(("127.", "[::1]"))],
        "external_endpoints": [c for c in connects if not c.startswith(("127.", "[::1]"))],
    }


def advice(found: dict) -> list[str]:
    notes = ["GUI app: run it in a Linux container with a virtual display, viewed through noVNC."]
    if found["state_directories"]:
        notes.append(f"Keep state on volumes: {', '.join(found['state_directories'])}.")
    if found["home_files"]:
        notes.append(f"Written directly in HOME, check whether it must persist (no volume is made): "
                     f"{', '.join(found['home_files'])}.")
    if found["writes_outside_home"]:
        notes.append(f"Writes outside HOME need volumes too: {', '.join(found['writes_outside_home'])}.")
    if found["local_services"]:
        notes.append(f"Expects services on this machine: {', '.join(found['local_services'])}. "
                     "Run them alongside, or point the app elsewhere.")
    if found["external_endpoints"]:
        notes.append(f"Needs network access to: {', '.join(found['external_endpoints'])}.")
    if found["unpackaged_programs"]:
        notes.append(f"Not from any package, copy by hand: {', '.join(found['unpackaged_programs'])}.")
    notes.append("Only exercised paths are covered, and imported or data files beside the app are not "
                 "detected. Check with `appmap verify` inside the container.")
    return notes


def dockerfile(found: dict) -> str:
    packages = " ".join(sorted(set(found["packages"] + DISPLAY_PACKAGES)))
    volumes = [p.replace("~", "/home/app", 1) for p in found["state_directories"]]
    install = "apt-get update && apt-get install -y --no-install-recommends"
    clean = "rm -rf /var/lib/apt/lists/*"
    lines = [
        "# Draft written by appmap. Review before use.",
        f"FROM {BASE_IMAGE} AS runtime",
        f"RUN {install} {packages} && {clean}",
        "RUN useradd --create-home app",
        "COPY --chmod=755 app/ /app/",
        "COPY --chmod=755 start.sh /start.sh",
    ]
    if volumes:
        quoted = " ".join(shlex.quote(v) for v in volumes)
        lines += [f"RUN mkdir -p {quoted} && chown -R app:app /home/app", f"VOLUME {json.dumps(volumes)}"]
    lines += [
        "USER app",
        "EXPOSE 6080",
        'CMD ["/start.sh"]',
        "",
        "# Build with --target verify to replay recorded flows inside the container.",
        "FROM runtime AS verify",
        "USER root",
        f"RUN {install} {' '.join(VERIFY_PACKAGES)} && {clean}",
        "USER app",
    ]
    return "\n".join(lines) + "\n"


def container_command(found: dict) -> list[str]:
    """The app's command as it must be inside the image."""
    return [f"/app/{os.path.basename(a)}" if a in found["local_files"] else a for a in found["command"]]


def start_script(found: dict) -> str:
    return "\n".join([
        "#!/bin/sh",
        "# The VNC server has no password: publish port 6080 on 127.0.0.1 only.",
        "export DISPLAY=:99",
        "Xvfb :99 -screen 0 1280x800x24 &",
        "sleep 1",
        "x11vnc -display :99 -localhost -forever -nopw -quiet &",
        "websockify --web /usr/share/novnc 6080 localhost:5900 &",
        f"exec dbus-run-session -- {shlex.join(container_command(found))}",
        "",
    ])


def write_bundle(edges: list[dict], argv: list[str], directory: str) -> dict:
    found = manifest(edges, argv)
    found["advice"] = advice(found)
    os.makedirs(os.path.join(directory, "app"), exist_ok=True)
    for path in found["local_files"]:
        shutil.copy(path, os.path.join(directory, "app"))
    for name, text in (("manifest.json", json.dumps(found, indent=2)), ("Dockerfile", dockerfile(found)),
                       ("start.sh", start_script(found))):
        with open(os.path.join(directory, name), "w") as handle:
            handle.write(text)
    return found
