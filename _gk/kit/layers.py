"""Layer surfaces: pill popups, bars, docks and desktop widgets on the wlr-layer-shell layers."""
from ..base import GLib, Gdk, Gtk, LayerShell, cairo, os


class _Layers:
    def popup_window(self, app, title, width, height):
        """A bar popup. On a layer-shell compositor it is a layer surface (no window management, no compositor
        animation), placed by the GUIKIT_ANCHOR_* environment popup.py sets (beside the bar, next to the pill that
        was clicked; centred near the top when launched directly), with a transparent full-screen scrim behind it
        so a click anywhere else closes it. Otherwise it is an ordinary window (app_id mango-popup)."""
        layer = LayerShell is not None and LayerShell.is_supported() and not os.environ.get("GUIKIT_NO_LAYER")
        if os.environ.get("GUIKIT_ANCHOR_SIDE"):                  # launched by waybar-popup: note how it was set up
            try:
                with open(os.path.expanduser("~/.cache/waybar-popup.log"), "a") as f:
                    f.write(f"  {title}: layer={layer} shell={LayerShell is not None} "
                            f"supported={LayerShell.is_supported() if LayerShell else None} attach={os.environ.get('GUIKIT_ATTACH')}\n")
            except OSError:
                pass
        win = self.window(app, title, width, height, show=not layer)
        win.set_default_size(width, 1 if height <= 0 else height)
        win.connect("key-press-event", lambda w, e: (w.close(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        win._gk_popup = True
        win._gk_req_w = width
        win._gk_layer = layer
        win.connect("delete-event", lambda w, _e: self._popup_close(w))
        if layer:
            self._layer_setup(win, title)
        else:
            state = {"focused": False}

            def active(w, _p):
                if w.is_active():
                    state["focused"] = True
                elif state["focused"]:
                    GLib.timeout_add(120, lambda: (w.close() if not w.is_active() else None, False)[1])
            win.connect("notify::is-active", active)
        return win

    def _layer_setup(self, win, title):
        LS = LayerShell
        env = os.environ.get
        display = Gdk.Display.get_default()
        mon = None
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            if m.get_geometry().x == int(env("GUIKIT_MON_X", "0")) and m.get_geometry().y == int(env("GUIKIT_MON_Y", "0")):
                mon = m
        mon = mon or display.get_monitor(0)
        geo = mon.get_geometry()

        scrim = Gtk.Window()                                 # behind the popup: any click on it closes the popup
        scrim.set_app_paintable(True)
        scrim.set_decorated(False)
        scrim.set_visual(scrim.get_screen().get_rgba_visual())
        LS.init_for_window(scrim)
        LS.set_namespace(scrim, "guikit-scrim")
        LS.set_layer(scrim, LS.Layer.OVERLAY)
        LS.set_monitor(scrim, mon)
        for edge in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(scrim, edge, True)
        LS.set_exclusive_zone(scrim, -1)

        def paint(_w, cr):
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0.004)               # never fully clear: a transparent pixel may not take clicks
            cr.paint()
            return True
        scrim.connect("draw", paint)
        scrim.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        scrim.connect("button-press-event", lambda *_: (win.close(), True)[1])
        scrim.show_all()

        win.set_visual(win.get_screen().get_rgba_visual())            # the rounded panel sits on a transparent surface
        win.set_app_paintable(True)
        win.get_style_context().add_class("gk-layer")
        LS.init_for_window(win)
        LS.set_namespace(win, "guikit-popup")
        LS.set_layer(win, LS.Layer.OVERLAY)
        LS.set_monitor(win, mon)
        LS.set_keyboard_mode(win, LS.KeyboardMode.EXCLUSIVE)
        LS.set_exclusive_zone(win, -1)                       # margins count from the screen edge, not from the bar's zone
        side = env("GUIKIT_ANCHOR_SIDE", "")
        off = int(env("GUIKIT_ANCHOR_OFF", "56"))
        pos = int(env("GUIKIT_ANCHOR_POS", "-1"))
        win._gk_place = lambda w, h: None
        if side == "left":
            LS.set_anchor(win, LS.Edge.LEFT, True)
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_margin(win, LS.Edge.LEFT, off)

            def place(w, h):
                LS.set_margin(win, LS.Edge.TOP, max(10, min(pos - h // 2, geo.height - h - 10)))
            win._gk_place = place
        elif side == "top":
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_anchor(win, LS.Edge.LEFT, True)
            LS.set_margin(win, LS.Edge.TOP, off)

            def place(w, h):
                LS.set_margin(win, LS.Edge.LEFT, max(10, min(pos - w // 2, geo.width - w - 10)))
            win._gk_place = place
        else:                                                # launched directly (a keybind): upper centre, launcher-like
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_margin(win, LS.Edge.TOP, int(geo.height * 0.12))
        win._gk_side = side
        attach = env("GUIKIT_ATTACH", "")
        if attach and side == attach:
            self._attach_setup(win, side, env("GUIKIT_ATTACH_COLOR", "1a110f"))

        def gone(_w):
            scrim.destroy()
        win.connect("destroy", gone)
        for sig in (15,):                                    # SIGTERM from popup.py: close with the fade
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda: (win.close(), False)[1])
        win.present_on_map = True

    def layer_window(self, app, title, layer="top", anchors=(), width=-1, height=-1, exclusive=False, keyboard=False,
                     monitor=None, margins=None, namespace=None):
        """A shell surface that is not a popup: a bar/dock (layer "top", anchored to an edge; exclusive=True reserves
        its space), a desktop widget (layer "background"/"bottom") or a full-screen cover ("overlay", all four anchors).
        anchors: any of "top" "bottom" "left" "right"; margins: {edge: px}; monitor: a Gdk.Monitor or an index.
        keyboard: False (none), True (on demand) or "exclusive". The panel sits on a transparent surface (gk-layer).
        Not mapped yet: show_all() it (run_app does). Without layer-shell (or with GUIKIT_NO_LAYER) it is an
        ordinary undecorated window of that size."""
        use = LayerShell is not None and LayerShell.is_supported() and not os.environ.get("GUIKIT_NO_LAYER")
        win = self.window(app, title, width, height, show=False)
        win._gk_layer = use
        if not use:
            return win
        LS = LayerShell
        win.set_visual(win.get_screen().get_rgba_visual())
        win.set_app_paintable(True)
        win.get_style_context().add_class("gk-layer")
        LS.init_for_window(win)
        LS.set_namespace(win, namespace or f"guikit-{GLib.get_prgname()}")
        LS.set_layer(win, {"background": LS.Layer.BACKGROUND, "bottom": LS.Layer.BOTTOM,
                           "top": LS.Layer.TOP, "overlay": LS.Layer.OVERLAY}[layer])
        if isinstance(monitor, int):
            monitor = Gdk.Display.get_default().get_monitor(monitor)
        if monitor is not None:
            LS.set_monitor(win, monitor)
        self.layer_place(win, anchors, margins)
        if exclusive is True:
            LS.auto_exclusive_zone_enable(win)
        else:
            LS.set_exclusive_zone(win, -1 if layer == "overlay" else int(exclusive or 0))
        modes = LS.KeyboardMode
        LS.set_keyboard_mode(win, modes.EXCLUSIVE if keyboard == "exclusive" else
                             getattr(modes, "ON_DEMAND", modes.NONE) if keyboard else modes.NONE)
        return win

    def layer_place(self, win, anchors=(), margins=None):
        """Move a kit.layer_window at run time (a desktop widget going to another corner): clears all four edges,
        then anchors `anchors` with `margins` ({edge: px}). Does nothing on the plain-window fallback."""
        if not getattr(win, "_gk_layer", False):
            return
        LS = LayerShell
        edges = {"top": LS.Edge.TOP, "bottom": LS.Edge.BOTTOM, "left": LS.Edge.LEFT, "right": LS.Edge.RIGHT}
        for e in edges.values():
            LS.set_anchor(win, e, False)
            LS.set_margin(win, e, 0)
        for a in anchors:
            LS.set_anchor(win, edges[a], True)
        for a, px in (margins or {}).items():
            LS.set_margin(win, edges[a], int(px))
