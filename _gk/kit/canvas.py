"""The interaction layer every cairo canvas shares: pan, zoom, drag, hover tooltips, selection and
the keyboard.  A canvas only says what is where (hit/fit) and how to draw itself.

graph() and flowgraph() were each carrying their own copy of all of this (~80 lines apiece); the
only real differences are the wheel convention (graph zooms, flow pans) and the zoom limits, which
are constructor arguments here.
"""

from ..base import Gdk

_MASK = None


def _event_mask():
    """Built on first use: this module must import without a display (the headless tests stub Gdk)."""
    global _MASK
    if _MASK is None:
        _MASK = (
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.KEY_PRESS_MASK
        )
    return _MASK


class _Canvas:
    """Pan/zoom/drag/hover/selection for a Gtk.DrawingArea.

    `state` is the canvas' own dict; zoom, ox, oy, drag, hover and manual live in it (created if absent).
    `hit(x, y)` returns the key under the pointer or None; `fit()` puts the whole picture in view;
    `on_drag(key, wx, wy)` may return True to take a drag (graph pins nodes); `on_key(ev)` may return
    True for keys this canvas uses before the shared ones (f / Home fit, Escape clears, Enter activates).
    """

    def __init__(
        self,
        area,
        state,
        *,
        fit,
        hit,
        redraw,
        css_class,
        tooltip=None,
        on_pick=None,
        on_activate=None,
        on_drag=None,
        on_key=None,
        on_resize=None,
        min_zoom=0.25,
        max_zoom=3.0,
        pan_wheel=False,
    ):
        self.area, self.st = area, state
        self.fit, self.hit, self.redraw, self.tooltip = fit, hit, redraw, tooltip
        self.on_pick, self.on_activate = on_pick, on_activate
        self.on_drag, self.on_key, self.on_resize = on_drag, on_key, on_resize
        self.min_zoom, self.max_zoom, self.pan_wheel = min_zoom, max_zoom, pan_wheel
        for k, v in (
            ("zoom", 1.0),
            ("ox", 0.0),
            ("oy", 0.0),
            ("drag", None),
            ("hover", None),
            ("manual", False),
        ):
            state.setdefault(k, v)
        state.setdefault("sel", None)
        area.set_can_focus(True)
        area.get_style_context().add_class(css_class)
        area.add_events(_event_mask())

    # ---------------------------------------------------------------- geometry
    def to_screen(self, x, y):
        return x * self.st["zoom"] + self.st["ox"], y * self.st["zoom"] + self.st["oy"]

    def to_world(self, x, y):
        return (x - self.st["ox"]) / self.st["zoom"], (y - self.st["oy"]) / self.st[
            "zoom"
        ]

    def zoom_at(self, px, py, factor):
        """Zoom by `factor` keeping the point under (px, py) where it is."""
        wx, wy = self.to_world(px, py)
        z = max(self.min_zoom, min(self.max_zoom, self.st["zoom"] * factor))
        self.st.update(manual=True, zoom=z, ox=px - wx * z, oy=py - wy * z)
        self.redraw()

    def pan(self, dx, dy):
        self.st.update(manual=True, ox=self.st["ox"] + dx, oy=self.st["oy"] + dy)
        self.redraw()

    # ---------------------------------------------------------------- events
    def bind(self):
        """Connect the interaction signals; the canvas still connects its own "draw"."""
        a = self.area
        a.connect("button-press-event", self._press)
        a.connect("button-release-event", self._release)
        a.connect("motion-notify-event", self._motion)
        a.connect("scroll-event", self._scroll)
        a.connect("key-press-event", self._key)
        if self.on_resize:
            a.connect("size-allocate", lambda _w, _a: self.on_resize())
        return self

    def _press(self, _w, ev):
        self.area.grab_focus()
        k = self.hit(ev.x, ev.y)
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            if k and self.on_activate:
                self.on_activate(k)
            return True
        self.st["drag"] = {
            "key": k,
            "x": ev.x,
            "y": ev.y,
            "ox": self.st["ox"],
            "oy": self.st["oy"],
            "moved": False,
        }
        return True

    def _motion(self, _w, ev):
        d = self.st["drag"]
        if d:
            if abs(ev.x - d["x"]) + abs(ev.y - d["y"]) > 4:
                d["moved"] = True
            if d["moved"]:
                if (
                    d["key"] is not None
                    and self.on_drag
                    and self.on_drag(d["key"], *self.to_world(ev.x, ev.y))
                ):
                    return True
                self.pan(
                    d["ox"] + ev.x - d["x"] - self.st["ox"],
                    d["oy"] + ev.y - d["y"] - self.st["oy"],
                )
            return True
        k = self.hit(ev.x, ev.y)
        if k != self.st["hover"]:
            self.st["hover"] = k
            self.area.set_tooltip_text(self.tooltip(k) if self.tooltip else None)
            self.redraw()
        return False

    def _release(self, _w, _ev):
        d, self.st["drag"] = self.st["drag"], None
        if d and not d["moved"] and self.on_pick:
            self.on_pick(d["key"])
        return True

    def _scroll(self, _w, ev):
        ok, dx, dy = ev.get_scroll_deltas()
        if not ok:
            dx = 0.0
            dy = (
                1.0
                if ev.direction == Gdk.ScrollDirection.DOWN
                else -1.0
                if ev.direction == Gdk.ScrollDirection.UP
                else 0.0
            )
        if not dy and not dx:
            return False
        if self.pan_wheel and not ev.state & Gdk.ModifierType.CONTROL_MASK:
            if ev.state & Gdk.ModifierType.SHIFT_MASK:
                dx, dy = dy, 0.0
            self.pan(-dx * 60, -dy * 60)
            return True
        if dy:
            self.zoom_at(ev.x, ev.y, 0.9 if dy > 0 else 1.1)
        return True

    def _key(self, _w, ev):
        if self.on_key and self.on_key(ev):
            return True
        kv = ev.keyval
        if kv in (Gdk.KEY_f, Gdk.KEY_F, Gdk.KEY_Home):
            self.fit()
            return True
        if kv == Gdk.KEY_Escape and self.st.get("sel"):
            self.on_pick(None)
            return True
        if (
            kv in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
            and self.st.get("sel")
            and self.on_activate
        ):
            self.on_activate(self.st["sel"])
            return True
        return False
