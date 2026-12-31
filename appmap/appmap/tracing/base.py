from __future__ import annotations

from abc import ABC, abstractmethod

from ..model import Effect


class Tracer(ABC):
    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def wrap(self, argv: list[str]) -> list[str]:
        """The command that runs `argv` under observation, keeping its PID."""

    @abstractmethod
    def set_cwd(self, path: str) -> None:
        """Where the next app starts, for resolving its relative paths."""

    @abstractmethod
    def mark(self) -> int:
        """A position in the record."""

    @abstractmethod
    def effects_since(self, mark: int) -> list[Effect]: ...

    def close(self) -> None:  # noqa: B027
        """Release whatever the tracer holds. Optional."""
