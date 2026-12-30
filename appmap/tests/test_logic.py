"""Screen matching and safety rules. No display needed."""
import unittest

from appmap.identity import find, fingerprint, key
from appmap.match import ExactMatcher, Matcher
from appmap.model import Element, Screen
from appmap.safety import Policy


def screen(title, *rows):
    items = [Element(0, "window", title, (), 0)]
    for index, (role, name) in enumerate(rows, 1):
        items.append(Element(index, role, name, (index,), 1, actions=("click",) if role != "label" else ()))
    return Screen(title, items)


class AllowAll(unittest.TestCase):
    def test_everything_but_your_own_deny_list(self):
        policy = Policy("payroll")
        policy.allow_all = True
        for name, blocked in (("Delete customer", None), ("", None), ("Run payroll", "denied by you")):
            element = Element(0, "button", name, (), 0, actions=("click",))
            self.assertEqual(policy.reason_to_block(Screen("t", [element]), element), blocked)


class Identity(unittest.TestCase):
    def test_two_records_are_one_screen(self):
        a = screen("Customer: Alice", ("label", "Alice"), ("button", "Back"))
        b = screen("Customer: Bob", ("label", "Bob"), ("button", "Back"))
        self.assertEqual(fingerprint(a), fingerprint(b))

    def test_list_length_does_not_matter(self):
        a = screen("Customers", ("listitem", "Alice"), ("button", "Back"))
        b = screen("Customers", ("listitem", "Bob"), ("listitem", "Carla"), ("button", "Back"))
        self.assertEqual(fingerprint(a), fingerprint(b))

    def test_different_buttons_are_different_screens(self):
        self.assertNotEqual(fingerprint(screen("Main", ("button", "Save"))),
                            fingerprint(screen("Main", ("button", "Open"))))

    def test_duplicate_names_are_told_apart(self):
        s = screen("Main", ("button", "Edit"), ("button", "Edit"))
        second = s.elements[2]
        self.assertEqual(find(s, key(s, second)), second)


def menu(*items):
    bar = screen("Editor", ("menu", "File"), ("button", "Find"))
    bar.elements[2:2] = [Element(10 + i, "menuitem", name, (1, i), 2, actions=("click",))
                         for i, name in enumerate(items)]
    return bar


class Matching(unittest.TestCase):
    def test_open_menu_is_the_same_screen(self):
        self.assertNotEqual(fingerprint(menu()), fingerprint(menu("New", "Open")))
        self.assertEqual(Matcher().similarity(menu(), menu("New", "Open")), 1.0)

    def test_modified_marker_is_ignored(self):
        self.assertEqual(Matcher().similarity(screen("Doc 1"), screen("*Doc 1")), 1.0)

    def test_different_windows_and_pages_stay_apart(self):
        rows = [("button", n) for n in "ABCD"]
        self.assertEqual(Matcher().similarity(screen("Open", *rows), screen("Save As", *rows)), 0.0)
        other = screen("App", ("button", "A"), ("button", "B"), ("button", "X"), ("button", "Y"))
        self.assertLess(Matcher().similarity(screen("App", *rows), other), 0.9)

    def test_threshold(self):
        many = [("button", f"b{c}") for c in "abcdefghijklmnopqrst"]
        score = Matcher().similarity(screen("App", *many), screen("App", *many, ("button", "extra")))
        self.assertTrue(0.9 < score < 1)
        self.assertEqual(ExactMatcher().similarity(menu(), menu("New")), 0.0)
        with self.assertRaises(ValueError):
            Matcher(0)


class Safety(unittest.TestCase):
    def blocked(self, name, *context, role="button"):
        s = screen("Window", (role, name), *context)
        return Policy().reason_to_block(s, s.elements[1])

    def test_risky_and_unnamed_controls_are_blocked(self):
        for name in ("Delete customer", "Send", "Pay now", "Sign out", "Quit", "", "Move to Trash",
                     "Deletes", "Deleting", "DeleteAll", "delete_all", "Sends", "Log off", "Discard",
                     "Don't Save", "Close without Saving", "Replace", "Revoke", "Run", "Install"):
            self.assertIsNotNone(self.blocked(name), name)

    def test_ordinary_controls_are_allowed(self):
        for name in ("Customers", "Settings", "Back", "Save", "OK"):
            self.assertIsNone(self.blocked(name), name)

    def test_ok_under_a_risky_question_is_blocked(self):
        self.assertIsNotNone(self.blocked("OK", ("label", "Delete this file?")))


if __name__ == "__main__":
    unittest.main()
