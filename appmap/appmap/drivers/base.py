"""What a driver must do. One driver per platform; nothing above this is OS specific."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..model import Element, Screen


class DriverError(RuntimeError):
    pass


class Driver(ABC):
    @abstractmethod
    def launch(self, argv: list[str], env: dict[str, str]) -> None:
        """Start the app and return once its window is readable."""

    @abstractmethod
    def snapshot(self) -> Screen:
        """The visible UI of the frontmost window of the app, after it has settled."""

    @abstractmethod
    def act(self, element: Element, action: str, text: str = "") -> None:
        """Perform "click" or "type" on an element from the latest snapshot.
        Raise DriverError if the element is gone or changed."""

    @abstractmethod
    def close(self) -> None:
        """Stop only the processes this driver started."""

    def alive(self) -> bool:
        """Is the app still running?"""
        return True

    def screenshot(self, path: str) -> bool:
        return False
