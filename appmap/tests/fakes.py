"""An in-memory app behind the Driver interface, so the crawler, recorder and
replay can be tested without a display."""
from appmap.drivers.base import Driver, DriverError
from appmap.model import CLICK, TYPE, Effect, Element, Screen
from appmap.tracing.base import Tracer

# screen -> (title, [(role, name, destination, effect)])
APP = {
    "home": ("Home", [("button", "Reports", "reports", None), ("button", "Delete all", "home", None)]),
    "reports": ("Reports", [("textbox", "Filter", "reports", None),
                            ("button", "Export", "reports", Effect("file_write", "~/out/report.csv")),
                            ("button", "Back", "home", None)]),
}


class FakeDriver(Driver):
    def __init__(self, app=None):
        self.app, self.here, self.pressed, self.pending = app or APP, None, [], []

    def launch(self, argv, env):
        self.here = next(iter(self.app))

    def snapshot(self):
        if self.here is None:
            raise DriverError("not running")
        title, controls = self.app[self.here]
        elements = [Element(0, "window", title, (), 0)]
        for index, (role, name, _, _) in enumerate(controls, 1):
            elements.append(Element(index, role, name, (index,), 1,
                                    actions=(TYPE,) if role == "textbox" else (CLICK,)))
        return Screen(title, elements)

    def act(self, element, action, text=""):
        _, _, destination, effect = self.app[self.here][1][element.id - 1]
        self.pressed.append(element.name)
        if effect:
            self.pending.append(effect)
        self.here = destination

    def close(self):
        self.here = None


class FakeTracer(Tracer):
    def __init__(self, driver):
        self.driver = driver

    def available(self):
        return True

    def wrap(self, argv):
        return argv

    def set_cwd(self, path):
        pass

    def mark(self):
        return len(self.driver.pending)

    def effects_since(self, mark):
        return self.driver.pending[mark:]
