"""What the crawler refuses to press.

Judging by a control's name is a seat belt, not a sandbox: a button called
"Apply" can still destroy data. Crawl only a disposable copy with fake data.
"""
from __future__ import annotations

import re

from .model import Element, Screen

RISKY = re.compile(
    r"\b(delete|remove|erase|destroy|purge|wipe|drop|clear|reset|format|uninstall|"
    r"pay|buy|purchase|order|checkout|charge|refund|transfer|withdraw|"
    r"send|submit|publish|post|print|deploy|approve|"
    r"quit|exit|sign ?out|log ?out|shut ?down|restart|"
    r"trash|discard|don['’]?t save|without saving|replace|overwrite|revert|empty|move to|"
    r"unsubscribe|revoke|terminate|kill|end|run|execute|install|upload|share|"
    r"disconnect|disable|deactivate|unlink|cancel (subscription|account|order))\b",
    re.I,
)
AGREE = re.compile(r"^(ok|okay|yes|continue|confirm|proceed|apply|accept)\W*$", re.I)


def reason_to_block(screen: Screen, element: Element, extra: re.Pattern | None = None) -> str | None:
    if element.role == "password":
        return "password field"
    name = element.name.strip()
    if extra and extra.search(name):
        return "denied by you"
    if element.role == "listitem":
        return "risky name" if RISKY.search(name) else None
    if element.role == "textbox":
        return None  # typing alone commits nothing; the button that does is judged
    if not name:
        return "unnamed control"
    if RISKY.search(name):
        return "risky name"
    if AGREE.match(name) and any(RISKY.search(e.name) for e in screen.elements if e.role in ("label", "window", "dialog")):
        return "confirms a risky question"
    return None
