"""The Freefall driver. The protocol tests play the client over a real socket;
the integration tests need the built client (scripts/build_freefall.py)."""
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import unittest

from appmap.drivers import create
from appmap.drivers.base import DriverError
from appmap.drivers.freefall import (
    Brain,
    accept_key,
    build_screen,
    default_binary,
    proof,
    quote,
    without_window_buttons,
)
from appmap.model import CLICK, TYPE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakeClient:
    """The client side of the protocol, as clients/core does it."""

    def __init__(self, url, path="/v1/session"):
        port = int(url.split(":")[2].split("/")[0])
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.stream = self.sock.makefile("rb")
        self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.reply = b""
        while not self.reply.endswith(b"\r\n\r\n") and (line := self.stream.readline()):
            self.reply += line

    def write(self, payload, opcode=1):
        mask = b"\x01\x02\x03\x04"
        size = len(payload)
        head = bytes([0x80 | opcode])
        head += bytes([0x80 | size]) if size < 126 else bytes([0x80 | 126]) + struct.pack(">H", size)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def event(self, kind, data):
        self.write(json.dumps({"type": kind, "id": "e", "session": "s1", "ts": 1.0, "data": data}).encode())

    def read(self):
        first, size = self.stream.read(2)
        if size == 126:
            size = struct.unpack(">H", self.stream.read(2))[0]
        return json.loads(self.stream.read(size))

    def create(self, token, target="pid:7", mode="background", nonce="n" * 64):
        self.event("session.create", {"mode": mode, "modes": ["dry-run", mode], "target_app": target,
                                      "owner_nonce": nonce, "owner_proof": proof(token, "app", nonce)})

    def close(self):
        self.stream.close()
        self.sock.close()


class Protocol(unittest.TestCase):
    def setUp(self):
        self.brain = Brain("pid:7")
        self.addCleanup(self.brain.close)
        self.failure = None
        self.thread = threading.Thread(target=self.connect, daemon=True)
        self.thread.start()

    def connect(self):
        try:
            self.brain.connect(5)
        except DriverError as error:
            self.failure = error

    def client(self, **kwargs):
        client = FakeClient(self.brain.url, **kwargs)
        self.addCleanup(client.close)
        return client

    def session(self):
        client = self.client()
        client.create(self.brain.token)
        created = client.read()
        client.event("input.text.append", {"text": "appmap"})
        self.assertEqual(client.read()["type"], "task.updated")
        self.thread.join(5)
        self.assertIsNone(self.failure)
        return client, created

    def test_listens_on_loopback_and_derives_the_accept_key(self):
        self.assertTrue(self.brain.url.startswith("ws://127.0.0.1:"))
        self.assertEqual(self.brain.server.getsockname()[0], "127.0.0.1")
        self.assertEqual(accept_key("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_proof_matches_freefalls_vectors(self):
        # clients/core/src/owner.rs, PY_APP and PY_BRAIN
        token, nonce = "t" * 32, "n" * 32
        self.assertEqual(proof(token, "app", nonce),
                         "414478ee5e3b3849c5c20943ae231d5df63f434a806eda17eb925f534425b349")
        self.assertEqual(proof(token, "brain", nonce),
                         "7347298f512ba4252d77c5c7b308848cf08b82624d70ba197e0e83f342a32351")

    def test_only_the_client_holding_the_token_gets_a_session(self):
        for wrong in ({"token": "x" * 64}, {"target": "pid:8"}, {"mode": "drive"}):
            impostor = self.client()
            impostor.create(**{"token": self.brain.token, **wrong})
            self.assertEqual(impostor.stream.read(), b"", wrong)   # closed, told nothing
        self.assertNotIn(b"101", self.client(path="/v1/freefall-probe").reply)
        socket.create_connection(("127.0.0.1", int(self.brain.url.split(":")[2].split("/")[0]))).close()
        _, created = self.session()
        self.assertEqual(created["data"]["owner_proof"], proof(self.brain.token, "brain", "n" * 64))

    def test_tables_commands_queries_and_media(self):
        client, _ = self.session()
        go = {"n": 1, "role": "button", "title": "Go", "x": 0, "y": 0, "w": 10, "h": 10}
        client.write(struct.pack(">BdI", 1, 0.0, 1) + b"jpeg", opcode=2)
        client.event("ax.elements", {"table": "t1", "frame_seq": 1, "frame": [9, 9], "elements": [go]})
        self.assertEqual(self.brain.fresh_table(5), [go])
        self.assertEqual(self.brain.jpeg, b"jpeg")

        def answer():
            command = client.read()["data"]["cmds"][0]
            client.event("computer.command.results", {"results": [{"cmd_id": command["cmd_id"], "ok": True}]})
            query = client.read()["data"]["query_id"]
            client.event("ax.result", {"query_id": query, "elements": [go]})
        thread = threading.Thread(target=answer)
        thread.start()
        self.assertTrue(self.brain.command("press #1", 1, 5)["ok"])
        with self.assertRaises(DriverError):   # nothing read since the command yet
            self.brain.fresh_table(0.05)
        self.assertEqual(self.brain.query(5), [go])
        thread.join(5)
        client.write(struct.pack(">BdI", 1, 0.0, 2), opcode=2)
        client.event("ax.elements", {"table": "t1", "frame_seq": 2, "frame": [9, 9], "unchanged": True})
        self.assertEqual(self.brain.fresh_table(5), [go])

    def test_a_lost_client_is_an_error(self):
        client, _ = self.session()
        client.write(b"", opcode=8)
        with self.assertRaisesRegex(DriverError, "lost the Freefall client"):
            self.brain.fresh_table(5)


def row(role, title, y, x=0, **extra):
    return {"n": y, "role": role, **({"title": title} if title else {}), "x": x, "y": y, "w": 100, "h": 10, **extra}


class Screens(unittest.TestCase):
    def test_rows_take_their_text_and_come_out_in_reading_order(self):
        screen, sources = build_screen([row("button", "Back", 50), row("row", None, 0), row("row", None, 20),
                                        row("text", "Alice", 0, x=2), row("text", "Bob", 20, x=2),
                                        row("image", "icon", 30)], "People")
        self.assertEqual([(e.role, e.name, e.depth) for e in screen.elements],
                         [("window", "People", 0), ("listitem", "Alice", 1), ("label", "Alice", 2),
                          ("listitem", "Bob", 1), ("label", "Bob", 2), ("button", "Back", 1)])
        self.assertEqual(sources[5]["title"], "Back")

    def test_a_dialog_hides_the_window_under_it(self):
        screen, _ = build_screen([row("button", "Delete", 0), row("text", "Sure?", 10, dialog="Sure?"),
                                  row("button", "OK", 20, dialog="Sure?")])
        self.assertEqual([(e.role, e.name) for e in screen.elements],
                         [("dialog", "Sure?"), ("label", "Sure?"), ("button", "OK")])

    def test_actions_values_and_toggles(self):
        table = [row("field", "Server", 0, value="db"), row("password", None, 10),
                 row("button", "Off", 20, enabled=False), row("checkbox", "Mail", 30), row("combobox", "Kind", 40)]
        screen, _ = build_screen(table)
        self.assertEqual([(e.role, e.actions, e.value) for e in screen.elements[1:]],
                         [("textbox", (TYPE,), "db"), ("password", (TYPE,), ""), ("button", (), ""),
                          ("checkbox", (CLICK,), ""), ("group", (), "")])
        toggled, _ = build_screen(table, toggled=frozenset({("checkbox", "Mail", 0, 30)}))
        self.assertNotEqual(screen, toggled)

    def test_typed_text_is_quoted_for_the_line_parser(self):
        self.assertEqual(quote('a "b" \\ c\n'), '"a \\"b\\" \\\\ c\\n"')


class WindowButtons(unittest.TestCase):
    def test_title_bar_is_dropped_but_the_apps_own_close_stays(self):
        def item(role, title, y, ident=None):
            return {"role": role, "title": title, "x": 0, "y": y, **({"id": ident} if ident else {})}
        table = [item("button", "Minimize", 9), item("button", "Close", 9), item("menuitem", "System", 16),
                 item("button", "Close", 200, "42"), item("button", "Save", 240, "43")]
        self.assertEqual([i["title"] for i in without_window_buttons(table)], ["Close", "Save"])


class DriverBasics(unittest.TestCase):
    def test_registered_and_says_how_to_build_a_missing_client(self):
        driver = create("freefall")
        driver.binary = "/nonexistent/freefall"
        with self.assertRaisesRegex(DriverError, "build_freefall"):
            driver.launch(["true"], {})
        self.assertFalse(driver.alive())


ready = (sys.platform == "linux" and os.path.isfile(default_binary())
         and all(shutil.which(t) for t in ("xvfb-run", "dbus-run-session", "xdotool")))


@unittest.skipUnless(ready, "needs the built Freefall client, Xvfb, D-Bus and xdotool")
class RealClient(unittest.TestCase):
    def test_reads_types_and_presses_the_demo_app(self):
        script = """
import json, os, sys, tempfile
from appmap.drivers.freefall import FreefallDriver
driver = FreefallDriver()
home = tempfile.mkdtemp()
env = {**os.environ, "HOME": home, "GSETTINGS_BACKEND": "memory"}
driver.launch([sys.executable, os.path.abspath("demo_app/shop.py")], env)
def one(name):
    screen = driver.snapshot()
    return screen, next(e for e in screen.elements if e.name == name and e.actions)
driver.act(one("Settings")[1], "click")
driver.act(one("Server name")[1], "type", 'db "1"')
driver.act(one("Save")[1], "click")
screen = driver.snapshot()
print("TITLE", screen.title)
driver.close()
print("SAVED", json.load(open(os.path.join(home, ".shop", "settings.json")))["server"])
"""
        done = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "dbus-run-session", "--",
                               sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True,
                              timeout=120, env={**os.environ, "GDK_BACKEND": "x11"})
        out = done.stdout + done.stderr[-2000:]
        self.assertIn("TITLE Settings", out)
        self.assertIn('SAVED db "1"', out)


if __name__ == "__main__":
    unittest.main()
