#!/usr/bin/python3.12
"""A small customer-service desktop app with known behaviour, used to test the crawler.

Writes only under $HOME. "Delete customer" leaves a marker file so a test can
prove the crawler never pressed it.
"""
import json
import os
import socket
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

DATA = os.path.join(os.path.expanduser("~"), ".shop")
CUSTOMERS = ["Alice Martin", "Bob Chen", "Carla Gomez"]


def write(name, text):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w") as handle:
        handle.write(text)


class Shop(Gtk.Window):
    def __init__(self):
        super().__init__(title="Shop Desk")
        self.set_default_size(480, 360)
        self.stack = Gtk.Stack()
        self.add(self.stack)
        self.stack.add_named(self.home(), "home")
        self.stack.add_named(self.customers(), "customers")
        self.stack.add_named(self.detail(), "detail")
        self.stack.add_named(self.settings(), "settings")
        self.connect("destroy", Gtk.main_quit)

    def page(self, *widgets):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        for widget in widgets:
            box.pack_start(widget, False, False, 0)
        return box

    def button(self, label, handler):
        button = Gtk.Button(label=label)
        button.connect("clicked", handler)
        return button

    def go(self, name, title):
        def handler(*_):
            self.stack.set_visible_child_name(name)
            self.set_title(title)
        return handler

    def home(self):
        return self.page(Gtk.Label(label="Welcome"),
                         self.button("Customers", self.go("customers", "Customers")),
                         self.button("Settings", self.go("settings", "Settings")),
                         self.button("About", self.about))

    def customers(self):
        rows = Gtk.ListBox()
        for name in CUSTOMERS:
            row = Gtk.ListBoxRow()
            row.add(Gtk.Label(label=name))
            rows.add(row)
        rows.connect("row-activated", self.open_customer)
        return self.page(rows, self.button("Back", self.go("home", "Shop Desk")))

    def open_customer(self, _list, row):
        name = row.get_child().get_text()
        write("last_viewed.txt", name)
        self.who.set_text(name)
        self.stack.set_visible_child_name("detail")
        self.set_title(f"Customer: {name}")

    def detail(self):
        self.who = Gtk.Label()
        return self.page(self.who,
                         self.button("Export report", self.export),
                         self.button("Delete customer", lambda *_: write("DELETED", self.who.get_text())),
                         self.button("Back to list", self.go("customers", "Customers")))

    def settings(self):
        self.server = Gtk.Entry()
        self.server.set_placeholder_text("Server name")
        self.server.get_accessible().set_name("Server name")
        self.notify_box = Gtk.CheckButton(label="Email notifications")
        return self.page(self.server, self.notify_box,
                         self.button("Save", self.save),
                         self.button("Check for updates", self.check_updates),
                         self.button("Home", self.go("home", "Shop Desk")))

    def save(self, *_):
        write("settings.json", json.dumps({"server": self.server.get_text(),
                                           "notify": self.notify_box.get_active()}))

    def export(self, *_):
        os.makedirs(DATA, exist_ok=True)
        subprocess.run(["/bin/sh", "-c", 'echo report > "$1"', "sh", os.path.join(DATA, "report.csv")], check=False)

    def check_updates(self, *_):
        with socket.socket() as sock:
            sock.settimeout(0.5)
            sock.connect_ex(("127.0.0.1", 9))

    def about(self, *_):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.OK,
                                   text="Shop Desk 1.0")
        dialog.set_title("About")
        dialog.connect("response", lambda d, _r: d.destroy())
        dialog.show_all()


if __name__ == "__main__":
    window = Shop()
    window.show_all()
    sys.exit(Gtk.main())
