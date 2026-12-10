# tests/__init__.py
# guikit.py imports PyGObject and cairo at module level, but everything tested
# here is pure Python. Install stub modules first so the suite runs anywhere --
# CI, a bare python, or the Nix sandbox -- without GTK, a display or girepository.
import sys
import types


class _Stub(types.ModuleType):
    """A module that fabricates any attribute on access (classes, functions)."""

    def __getattr__(self, name):
        value = type(name, (), {"__init__": lambda self, *a, **k: None})
        setattr(self, name, value)
        return value


def _install_stubs() -> None:
    gi = _Stub("gi")
    gi.require_version = lambda *a, **k: None
    repository = _Stub("gi.repository")
    for name in (
        "Gdk",
        "GdkPixbuf",
        "GLib",
        "Gtk",
        "Pango",
        "PangoCairo",
        "Gio",
        "GObject",
    ):
        setattr(repository, name, _Stub(f"gi.repository.{name}"))
    # The one GLib call the pure helpers make: guikit.esc() -> Pango markup.
    import html

    repository.GLib.markup_escape_text = html.escape
    gi.repository = repository
    sys.modules.setdefault("gi", gi)
    sys.modules.setdefault("gi.repository", repository)
    sys.modules.setdefault("cairo", _Stub("cairo"))


_install_stubs()
