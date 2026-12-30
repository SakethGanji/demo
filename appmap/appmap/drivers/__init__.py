"""Drivers, by name. Add a platform by registering it here, or pass
"your.module:YourDriver" to --driver without touching this package."""
from __future__ import annotations

from ..plugins import load
from .base import Driver, DriverError

DRIVERS = {"atspi": "appmap.drivers.atspi:AtspiDriver",
           "freefall": "appmap.drivers.freefall:FreefallDriver"}

__all__ = ["DRIVERS", "Driver", "DriverError", "create"]


def create(name: str = "atspi") -> Driver:
    return load(name, DRIVERS, "driver")()
