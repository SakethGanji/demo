"""One running copy of the app in an isolated environment. The crawler, the
recorder and flow replay all act on the app through this, so safety and effect
tracing behave the same everywhere."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from dataclasses import dataclass, field

from .drivers.base import Driver, DriverError
from .identity import find
from .model import TYPE, Effect, Element, Screen, Target
from .safety import Policy
from .tracing.base import Tracer

# Only these reach the app. Anything else (tokens, database URLs, agent sockets)
# must be passed on purpose with --env.
PASSED_ON = {
    "PATH", "LANG", "LANGUAGE", "TZ", "TERM", "USER", "LOGNAME", "SHELL", "DISPLAY", "XAUTHORITY",
    "DBUS_SESSION_BUS_ADDRESS", "GDK_BACKEND", "XDG_DATA_DIRS", "XDG_CONFIG_DIRS",
}
# What Windows programs need to start at all. Matched ignoring case.
WINDOWS_PASSED_ON = {
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS", "PROGRAMDATA", "ALLUSERSPROFILE",
    "PUBLIC", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)",
    "COMMONPROGRAMW6432", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "COMPUTERNAME", "USERNAME", "USERDOMAIN",
}
OK, FAILED, EXITED, BLOCKED = "ok", "failed", "exited", "blocked"


def isolated_env(home: str, extra: tuple[str, ...] = ()) -> dict[str, str]:
    """A throwaway HOME and runtime directory, no credentials, no system bus."""
    if sys.platform == "win32":
        return _windows_env(home, extra)
    env = {k: v for k, v in os.environ.items() if k in PASSED_ON or k in extra or k.startswith("LC_")}
    env["HOME"] = home
    env["XDG_RUNTIME_DIR"] = os.path.join(home, ".runtime")
    os.makedirs(env["XDG_RUNTIME_DIR"], mode=0o700, exist_ok=True)
    env["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/nonexistent"
    # GSettings are stored by a background service outside HOME, so without
    # this a setting changed by one click survives a restart.
    env["GSETTINGS_BACKEND"] = "memory"
    # Keep file dialogs inside the app's own process, where we can see them.
    env["GTK_USE_PORTAL"] = "0"
    return env


def _windows_env(home: str, extra: tuple[str, ...]) -> dict[str, str]:
    """A throwaway profile, application data and temporary folder. The registry
    and the known folders that come from it are NOT isolated."""
    passed = WINDOWS_PASSED_ON | {name.upper() for name in extra}
    env = {k: v for k, v in os.environ.items() if k.upper() in passed}
    local = os.path.join(home, "AppData", "Local")
    drive, path = os.path.splitdrive(home)
    env.update(HOME=home, USERPROFILE=home, HOMEDRIVE=drive, HOMEPATH=path,
               APPDATA=os.path.join(home, "AppData", "Roaming"), LOCALAPPDATA=local,
               TEMP=os.path.join(local, "Temp"), TMP=os.path.join(local, "Temp"))
    for name in ("APPDATA", "TEMP"):
        os.makedirs(env[name], exist_ok=True)
    return env


@dataclass
class Outcome:
    status: str
    note: str = ""
    element: Element | None = None
    effects: list[Effect] = field(default_factory=list)


class Session:
    def __init__(self, driver: Driver, argv: list[str], tracer: Tracer | None = None,
                 policy: Policy | None = None, test_text: str = "test",
                 env: tuple[str, ...] = ()):
        self.driver, self.argv, self.tracer = driver, argv, tracer
        self.policy, self.test_text = policy or Policy(), test_text
        self.env = env   # names of extra variables to pass to the app
        self.screen: Screen | None = None   # None when unknown: restart before acting
        self.home: str | None = None

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *_) -> None:
        self.close()
        if self.tracer:
            self.tracer.close()

    def restart(self) -> Screen:
        self.close()
        self.home = tempfile.mkdtemp(prefix="appmap-home-")
        if self.tracer:
            self.tracer.set_cwd(self.home)
        argv = self.tracer.wrap(self.argv) if self.tracer else self.argv
        self.driver.launch(argv, isolated_env(self.home, self.env))
        self.screen = self.driver.snapshot()
        return self.screen

    def close(self) -> None:
        self.driver.close()
        self.screen = None
        if self.home:
            shutil.rmtree(self.home, ignore_errors=True)
            self.home = None

    def screenshot(self, path: str) -> bool:
        return self.driver.screenshot(path)

    def perform(self, target: Target, action: str, text: str | None = None,
                allow_risky: bool = False) -> Outcome:
        if self.screen is None:
            return Outcome(FAILED, "no known screen")
        element = find(self.screen, target)
        if element is None:
            return Outcome(FAILED, "control not found")
        # Checked here, at the moment of pressing: a changed record can put a
        # different name in the same place.
        reason = None
        if not allow_risky or self.policy.denied(element):
            reason = self.policy.reason_to_block(self.screen, element)
        if reason:
            return Outcome(BLOCKED, reason, element)
        mark = self.tracer.mark() if self.tracer else 0
        status, note = OK, ""
        try:
            self.driver.act(element, action, (self.test_text if text is None else text) if action == TYPE else "")
            self.screen = self.driver.snapshot()
        except DriverError as error:
            status, note = (FAILED, str(error)) if self.driver.alive() else (EXITED, "the app closed")
            self.screen = None
        return Outcome(status, note, element, self._effects(mark))

    def _effects(self, mark: int) -> list[Effect]:
        if not self.tracer:
            return []
        found = self.tracer.effects_since(mark)
        # Every restart has a new HOME; show it as ~ so runs compare.
        return [Effect(e.kind, e.target.replace(self.home, "~")) for e in found]
