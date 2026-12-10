"""The environment every other module assumes: the GTK/GLib/cairo stack this library is built on,
this install's paths, and the layer-shell preload dance.

Stdlib + PyGObject + cairo only.  Nothing in here knows about tokens or widgets.
"""

import colorsys
import json
import math
import os
import sys
import traceback

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

try:  # popups are layer surfaces when the compositor has wlr-layer-shell
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell as LayerShell  # noqa: E402

    os.environ.pop(
        "LD_PRELOAD", None
    )  # it only had to be preloaded for this process, not for what we spawn
except (ValueError, ImportError):
    LayerShell = None

# The install directory: guikit.py, themes/ and this package sit together.  When running from
# a checkout that is the repo root; installed by the NixOS config it is share/gui-apps.
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# GUIKIT_THEME_DIR: apps with no home of their own (the login greeter)
THEME_DIR = os.environ.get("GUIKIT_THEME_DIR") or os.path.expanduser("~/.config/theme")

# directory names a recursive watch never descends into
WATCH_SKIP = {
    ".git",
    "node_modules",
    "result",
    "__pycache__",
    ".direnv",
    "target",
    ".venv",
    ".cache",
}
