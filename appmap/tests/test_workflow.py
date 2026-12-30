"""Crawl, record, verify, query and containerize, against the fake driver."""
import copy
import os
import tempfile
import unittest

from appmap import containerize, query, report
from appmap.drivers import DriverError, create
from appmap.explorer import Explorer
from appmap.flows import Flow, replay
from appmap.match import ExactMatcher
from appmap.model import CLICK, Effect, Element, Screen
from appmap.recorder import record
from appmap.safety import Policy
from appmap.session import Session
from appmap.store import Store
from tests.fakes import APP, FakeDriver, FakeTracer


class Workflow(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.dir.cleanup)

    def session(self, app=None):
        driver = FakeDriver(app)
        return Session(driver, ["fake"], FakeTracer(driver))

    def record(self, *answers):
        replies = iter(answers)
        with self.session() as session:
            return record(session, Store(self.dir.name), "export", lambda _: next(replies), lambda _: None)

    def test_crawl_maps_screens_and_never_presses_risky_controls(self):
        session, store = self.session(), Store(self.dir.name)
        result = Explorer(session, store).run()
        self.assertEqual(sorted(s["title"] for s in store.screens()), ["Home", "Reports"])
        self.assertEqual(result.replay_failures, 0)
        self.assertNotIn("Delete all", session.driver.pressed)
        with open(report.export(store)) as handle:
            self.assertIn("file_write: `~/out/report.csv`", handle.read())

    def test_record_then_verify(self):
        flow = self.record("1", "2", "q")          # Reports, then Export
        self.assertEqual([s.label for s in flow.steps], ["Reports", "Export"])
        loaded = Flow.load(flow.save(self.dir.name))
        self.assertEqual(loaded, flow)
        with self.session() as session:
            self.assertEqual(replay(session, loaded), [])

    def test_verify_notices_a_lost_effect(self):
        flow = self.record("1", "2", "q")
        broken = copy.deepcopy(APP)
        broken["reports"][1][1] = ("button", "Export", "reports", None)
        with self.session(broken) as session:
            self.assertEqual(replay(session, flow),
                             ["step 2 (click 'Export'): missing file_write ~/out/report.csv"])

    def test_risky_step_needs_confirmation_and_permission(self):
        self.assertEqual(self.record("2", "no", "q").steps, [])
        flow = self.record("2", "yes", "q")
        with self.session() as session:
            self.assertIn("blocked", replay(session, flow)[0])
            self.assertNotIn("Delete all", session.driver.pressed)
            self.assertEqual(replay(session, flow, allow_risky=True), [])

    def test_verify_notices_changed_text(self):
        app = copy.deepcopy(APP)
        app["reports"][1].append(("label", "Total 10", "reports", None))
        with self.session(app) as session:
            replies = iter(["1", "q"])
            flow = record(session, Store(self.dir.name), "totals", lambda _: next(replies), lambda _: None)
        app["reports"][1][-1] = ("label", "ERROR: database unavailable", "reports", None)
        with self.session(app) as session:
            self.assertIn("ERROR", replay(session, flow)[0])

    def test_deny_wins_over_a_confirmed_risky_step(self):
        flow = self.record("2", "yes", "q")
        with self.session() as session:
            session.policy = Policy("delete")
            self.assertIn("denied by you", replay(session, flow, allow_risky=True)[0])
            self.assertEqual(session.driver.pressed, [])

    def test_bad_flow_name_fails_before_recording(self):
        with self.session() as session, self.assertRaises(ValueError):
            record(session, Store(self.dir.name), "my flow", lambda _: "q", lambda _: None)

    def test_map_survives_an_app_that_will_not_start(self):
        store = Store(self.dir.name)
        Explorer(self.session(), store).run()
        broken = self.session()
        broken.driver.launch = lambda *_: (_ for _ in ()).throw(DriverError("no such app"))
        with self.assertRaises(DriverError):
            Explorer(broken, store).run()
        self.assertEqual(len(store.screens()), 2)

    def test_route_and_search(self):
        store = Store(self.dir.name)
        Explorer(self.session(), store).run()
        path = query.route(store.screens(), store.edges(), "report")
        self.assertEqual([e["name"] for e in path], ["Reports"])
        self.assertIsNone(query.route(store.screens(), store.edges(), "nowhere"))
        self.assertIn(("Reports", "Export"), query.search(store.screens(), "expo"))

    def test_store_refuses_a_database_it_did_not_make(self):
        with open(os.path.join(self.dir.name, "map.db"), "w"):
            pass
        with self.assertRaises(ValueError):
            Store(self.dir.name)

    def test_plugins_can_live_outside_the_package(self):
        self.assertIsInstance(create("tests.fakes:FakeDriver"), FakeDriver)
        with self.assertRaises(ValueError):
            create("nope")


# The same window before and after opening a menu.
class MenuDriver(FakeDriver):
    STATES = {"closed": [("menu", "File", "open", 1), ("button", "Help", "closed", 1)],
              "open": [("menu", "File", "closed", 1), ("menuitem", "About", "about", 2),
                       ("menuitem", "Delete all", "open", 2), ("button", "Help", "open", 1)],
              "about": [("button", "Close", "closed", 1)]}

    def __init__(self):
        super().__init__(self.STATES)

    def snapshot(self):
        title = "About" if self.here == "about" else "Editor"
        elements = [Element(0, "window", title, (), 0)]
        elements += [Element(i, role, name, (i,), depth, actions=(CLICK,))
                     for i, (role, name, _, depth) in enumerate(self.app[self.here], 1)]
        return Screen(title, elements)

    def act(self, element, action, text=""):
        self.pressed.append(element.name)
        self.here = self.app[self.here][element.id - 1][2]


class NearDuplicates(unittest.TestCase):
    def crawl(self, **options):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
            driver, store = MenuDriver(), Store(directory, **options)
            result = Explorer(Session(driver, ["fake"]), store).run()
            self.assertEqual(result.replay_failures, 0)
            self.assertNotIn("Delete all", driver.pressed)
            report.export(store)
            return driver, store.screens(), store.edges()

    def test_menu_state_is_merged_but_its_controls_are_still_tried(self):
        driver, screens, edges = self.crawl()
        self.assertEqual([s["title"] for s in screens], ["Editor", "About"])
        self.assertIn("About", driver.pressed)
        self.assertEqual(driver.pressed.count("Help"), 1)   # not again from the menu state
        self.assertIn(("Editor", "About"), query.search(screens, "about"))
        self.assertEqual([e["name"] for e in query.route(screens, edges, "About")], ["File", "About"])
        self.assertIn("blocked", [e["status"] for e in edges if e["name"] == "Delete all"])

    def test_exact_matcher_keeps_states_apart(self):
        self.assertEqual(len(self.crawl(matcher=ExactMatcher())[1]), 3)


class Containerize(unittest.TestCase):
    def test_manifest_and_dockerfile(self):
        edges = [{"effects": [["file_write", "~/.shop/settings.json"], ["connect", "127.0.0.1:9"],
                              ["connect", "10.0.0.5:5432"], [*vars(Effect("exec", "/bin/sh")).values()]]}]
        found = containerize.manifest(edges, ["/usr/bin/mousepad"], owner=lambda p: os.path.basename(p))
        self.assertEqual(found["state_directories"], ["~/.shop"])
        self.assertEqual(found["local_services"], ["127.0.0.1:9"])
        self.assertEqual(found["external_endpoints"], ["10.0.0.5:5432"])
        self.assertEqual(found["packages"], ["mousepad", "sh"])
        text = containerize.dockerfile(found)
        self.assertIn('VOLUME ["/home/app/.shop"]', text)
        self.assertIn("AS verify", text)


if __name__ == "__main__":
    unittest.main()
