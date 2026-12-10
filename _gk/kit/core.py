"""Kit's identity and live theme plumbing: load the theme, build the CSS, watch it, re-apply."""
from ..base import GLib, Gdk, Gtk, THEME_DIR, os, traceback
from ..css import full_css
from ..css.element import load_element_colors
from ..tokens import (DEFAULT_COLORS, DEFAULT_TOKENS, DENSITY_KEYS, LOCAL_FILE, _json, _mtime, base_font,
                           load_colors, load_tokens)
from ..util import contrast, grade, luminance, rgb


class _Core:
    """Per-program handle on the shared style: tokens, palette, live reload and animation helpers."""

    def __init__(self, app_class):
        Gdk.set_program_class(app_class)
        GLib.set_prgname(app_class)
        self.t = load_tokens()
        self.c = grade(load_colors(), self.t)
        self.ec = load_element_colors()
        self.font = self._font()
        self.sig = self._sig()
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.listeners = []
        self.sfx_scope = None       # fn(widget) -> tokens for widgets that should sound under other tokens (ui-studio's preview)
        self._sfx_procs, self._sfx_last = [], {}
        self._enter_n, self._enter_reset = 0, 0
        self._lite_until, self._ft_last, self._late = 0, 0, []
        import weakref
        self._stacks = weakref.WeakSet()
        self._apply()
        GLib.timeout_add(700, self._watch)

    # ── tokens / palette ─────────────────────────────────────────────────
    @staticmethod
    def _font():
        """The UI font: a live "font" edit in ui.local.json (ui-studio), else the installed theme's."""
        live = _json(LOCAL_FILE).get("font")
        return live if isinstance(live, str) and live else base_font()

    def _sig(self):
        return tuple(_mtime(os.path.join(THEME_DIR, n)) for n in ("tui.json", "ui.json", "ui.local.json", "colors.json", "ui-colors.json"))

    def _apply(self):
        self.provider.load_from_data(full_css(self.c, self.t, self.font, self.ec).encode())
        st = Gtk.Settings.get_default()
        if not hasattr(self, "_sys_icons"):
            self._sys_icons = st.get_property("gtk-icon-theme-name")
        live_icons = _json(LOCAL_FILE).get("iconTheme")      # ui-studio's live pick; without one the system's theme applies again
        want = live_icons if isinstance(live_icons, str) and live_icons else self._sys_icons
        if st.get_property("gtk-icon-theme-name") != want:
            st.set_property("gtk-icon-theme-name", want)
        for name, val in (("gtk-tooltip-timeout", int(self.t["tooltipDelay"])), ("gtk-overlay-scrolling", bool(self.t["overlayScroll"])),
                          ("gtk-visible-focus", ("automatic", "always", "never")[int(self.t["focusVisible"]) % 3])):
            try:
                st.set_property(name, val)
            except (TypeError, ValueError):
                pass    # an older GTK without the setting: the behaviour stays at its default

    def _watch(self):
        # Any exception escaping here would make GLib drop this timeout and end live reload for good.
        try:
            s = self._sig()
            if s != self.sig:
                self.sig = s
                self.t, self.font = load_tokens(), self._font()
                self.c = grade(load_colors(), self.t)
                self.ec = load_element_colors()
                self._apply()
                for st in list(self._stacks):
                    self.apply_stack(st)
                for fn in list(self.listeners):
                    try:
                        fn(self)
                    except Exception:  # noqa: BLE001 - one broken listener must not stop the others
                        traceback.print_exc()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        return True

    def on_change(self, fn, widget=None):
        """Call fn(kit) whenever palette or tokens changed on disk (apps redraw custom drawing here).
        With a `widget` the listener goes away when that widget is destroyed (otherwise it, and all it holds, lives forever)."""
        self.listeners.append(fn)
        if widget is not None:
            widget.connect("destroy", lambda _w: fn in self.listeners and self.listeners.remove(fn))

    def token(self, name):
        v = self.t.get(name, DEFAULT_TOKENS.get(name))
        return max(0, round(v * self.t.get("density", 100) / 100)) if name in DENSITY_KEYS else v

    def rgb(self, role):
        return rgb(self.c.get(role, DEFAULT_COLORS.get(role, "ffffff")))

    def readable(self, backdrop, prefer="fg", ratio=4.5, roles=("fg", "bg", "onAccent", "sub")):
        """Text over a picture (wallpaper, cover art): the role to draw in on a backdrop of relative luminance
        `backdrop` (guikit.luminance of the sampled pixels). `prefer` if it reaches the WCAG `ratio` there, else
        whichever of `roles` contrasts most. Returns (role, shadow_role): the shadow is the role at the other end."""
        lums = {r: luminance(self.rgb(r)) for r in dict.fromkeys((prefer,) + tuple(roles))}
        best = prefer if contrast(lums[prefer], backdrop) >= ratio else max(lums, key=lambda r: contrast(lums[r], backdrop))
        shadow = max(lums, key=lambda r: contrast(lums[r], lums[best]))
        return best, shadow

    # ── juice: tokens per widget, ripple, entrances, banner motion, page transitions ─────────
    def tok(self, widget, name):
        """A token as the widget sees it: ui-studio's preview widgets read the edited tokens, everything else the live ones."""
        t = self.sfx_scope(widget) if widget is not None and self.sfx_scope else None
        return (t or self.t)[name]
