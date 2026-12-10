#!/usr/bin/env python3
"""__NAME__: one-line description. Built on guikit (tools/guikit): never write GTK CSS or colours here."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "guikit"))      # in the store the two files sit side by side
sys.path.insert(0, here)
import guikit  # noqa: E402
from guikit import Gtk, GLib  # noqa: E402


class App:
    def __init__(self, app, kit):
        self.kit = kit
        win = self.win = kit.app_window(app, "__NAME__", 760, 560)          # popups from a bar pill: kit.popup_window(app, title, w, 0)
        kit.keys(win, {"esc": win.close, "ctrl+q": win.close})
        self.toast = kit.toast()

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.pack_start(kit.search("Search", on_change=self.filter), False, False, 0)
        self.list = kit.listbox(on_activate=self.activate)
        body.pack_start(kit.scrolled(self.list, 200, 420), True, True, 0)
        win.box.pack_start(kit.page(body), True, True, 0)
        win.box.pack_start(self.toast, False, False, 0)
        win.box.pack_start(kit.hints([("↵", "open"), ("esc", "close")]), False, False, 0)
        self.refresh()
        kit.open_anim(win)

    def refresh(self):
        k = self.kit
        rows = [k.list_row(k.avatar(n, 32), n, "an item", k.chip("ok", "ok")) for n in ("One", "Two", "Three")]
        k.fill(self.list, rows)

    def filter(self, text):
        pass

    def activate(self, row):
        self.toast.say("opened " + row.title.get_text())


def build(app):
    kit = guikit.Kit("__NAME__")        # window class / app id used by the compositor
    return App(app, kit).win


if __name__ == "__main__":
    guikit.run_app("local.__NAME__", build)
