"""The layout the split introduced: guikit.py is a facade over the _gk package and Kit is assembled
from one mixin per widget family.  These tests guard the seams -- a name that falls between two
modules, or a method defined in two mixins, is invisible in normal use until an app hits that path.
"""

import unittest

import guikit

FAMILIES = (
    "core",
    "motion",
    "window",
    "controls",
    "lists",
    "nav",
    "stat",
    "forms",
    "content",
    "agent",
    "charts",
    "graph",
    "flow",
    "tiles",
    "layers",
)


class KitAssemblyTest(unittest.TestCase):
    def test_kit_is_built_from_every_family(self):
        from _gk import kit as kit_pkg

        names = [c.__name__ for c in guikit.Kit.__mro__]
        self.assertEqual(names[0], "Kit")
        for family in FAMILIES:
            mod = __import__("_gk.kit." + family, fromlist=["x"])
            classes = [
                n
                for n in vars(mod)
                if n.startswith("_")
                and isinstance(getattr(mod, n), type)
                and getattr(mod, n).__module__ == mod.__name__
            ]
            self.assertTrue(classes, "%s defines no mixin" % family)
            for c in classes:
                self.assertIn(c, names, "%s.%s is not in Kit's MRO" % (family, c))
        self.assertTrue(kit_pkg.Kit is guikit.Kit)

    def test_no_method_is_defined_in_two_mixins(self):
        seen = {}
        for cls in guikit.Kit.__mro__[1:]:
            if cls is object:
                continue
            for name, value in vars(cls).items():
                if name.startswith("__"):
                    continue
                self.assertNotIn(
                    name,
                    seen,
                    "%s is defined in both %s and %s"
                    % (name, seen.get(name), cls.__name__),
                )
                seen[name] = cls.__name__

    def test_families_actually_carry_methods(self):
        own = {
            cls.__name__: {n for n in vars(cls) if not n.startswith("__")}
            for cls in guikit.Kit.__mro__[1:]
            if cls is not object
        }
        for cls, methods in own.items():
            self.assertTrue(methods, "%s is empty" % cls)


class FacadeTest(unittest.TestCase):
    """guikit.py copies the package into one flat namespace; these are the names apps import directly."""

    def test_flat_re_exports(self):
        for name in (
            "Kit",
            "bg",
            "sh",
            "watch",
            "stream",
            "jsonl_socket",
            "fuzzy",
            "human_size",
            "ago",
            "rgb",
            "contrast",
            "luminance",
            "highlight",
            "run_app",
            "popup_args",
            "list_themes",
            "apply_theme",
            "mango_conf",
            "sync_mango",
            "set_local",
            "load_tokens",
            "load_colors",
            "full_css",
            "css_for",
            "scope_css",
            "grade",
            "with_density",
            "ease_out",
            "ease_for",
            "DEFAULT_TOKENS",
            "DEFAULT_COLORS",
            "TOKEN_INFO",
            "TOKEN_HELP",
            "EXTRA_TOKENS",
            "BEHAVIOUR_TOKENS",
            "DESKTOP_TOKENS",
            "ELEMENT_ROLES",
            "CHIP_ROLES",
            "LOCAL_FILE",
            "THEME_DIR",
            "_json",
            "Gtk",
            "GLib",
            "Gdk",
            "Pango",
            "PangoCairo",
            "cairo",
            "LayerShell",
        ):
            self.assertTrue(hasattr(guikit, name), "guikit.%s is missing" % name)

    def test_kit_has_the_documented_surface(self):
        public = [n for n in dir(guikit.Kit) if not n.startswith("_")]
        self.assertGreater(len(public), 140)
        for name in (
            "button",
            "app_window",
            "layer_window",
            "carousel",
            "graph",
            "flowgraph",
            "markdown",
            "terminal",
            "diff_view",
            "slot_grid",
            "dock_item",
            "notification",
            "tween",
            "open_anim",
        ):
            self.assertIn(name, public)


if __name__ == "__main__":
    unittest.main()
