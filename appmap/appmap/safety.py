"""What must not be pressed automatically.

Judging by a control's name is a seat belt, not a sandbox: a button called
"Apply" can still destroy data. Use a disposable copy with fake data.
"""
from __future__ import annotations

import re

from .model import Element, Screen

RISKY = re.compile(
    r"\b("
    # destructive verbs, in any form
    r"(delet|remov|eras|purg|wip|revok|terminat|unsubscrib|uninstall)(e|es|ed|ing|s)?|"
    r"(destroy|send|kill|drop|clear|reset|format|discard|overwrit(e)?|revert)(s|ing)?|"
    r"sent|paid|pay(s|ing)?|"
    r"buy|purchase|order|checkout|charge|refund|transfer|withdraw|"
    r"submit|publish|post|print|deploy|approve|"
    r"quit|exit|sign ?out|log ?(out|off)|shut ?down|restart|"
    r"trash|don['’]?t save|without saving|replace|empty|move to|"
    r"end|run|execute|install|upload|share|"
    r"disconnect|disable|deactivate|unlink|cancel (subscription|account|order))\b",
    re.I,
)
AGREE = re.compile(r"^(ok|okay|yes|continue|confirm|proceed|apply|accept)\W*$", re.I)


def words(name: str) -> str:
    """"DeleteAll" and "delete_all" read as "Delete All"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", name).strip()


class Policy:
    """Subclass and override `reason_to_block` to apply your own rules."""

    allow_all = False   # press everything except what you deny yourself

    def __init__(self, deny: str | None = None):
        self.deny = re.compile(deny, re.I) if deny else None

    def denied(self, element: Element) -> bool:
        """Your own rules. Nothing overrides these."""
        return bool(self.deny and self.deny.search(element.name.strip()))

    def reason_to_block(self, screen: Screen, element: Element) -> str | None:
        name = words(element.name)
        if self.denied(element):
            return "denied by you"
        if self.allow_all:
            return None
        if element.role == "password":
            return "password field"
        if element.role == "listitem":
            return "risky name" if RISKY.search(name) else None
        if element.role == "textbox":
            return None  # typing alone commits nothing; the button that does is judged
        if not name:
            return "unnamed control"
        if RISKY.search(name):
            return "risky name"
        if AGREE.match(name) and any(RISKY.search(words(e.name)) for e in screen.elements
                                     if e.role in ("label", "window", "dialog")):
            return "confirms a risky question"
        return None
