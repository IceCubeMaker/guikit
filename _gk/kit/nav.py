"""Navigation furniture: tabs, toolbars, settings groups and their rows."""

from ..base import Gdk, Gtk


class _Nav:
    def tabs(self, options, active, cb):
        """Underline tabs for switching pages. options: [(key, label)]; cb(key); .select(key) sets it silently.
        Tabs that come and go: .add(key, label, pos=None), .remove(key), .set_label(key, label); a count or state on
        a tab: .set_badge(key, text, kind="") (badge kinds; "" or None text hides it)."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-tabs")
        btns, badges, cur = {}, {}, [active]

        def select(key):
            cur[0] = key
            for k, b in btns.items():
                (
                    b.get_style_context().add_class
                    if k == key
                    else b.get_style_context().remove_class
                )("active")

        def add(key, label, pos=None):
            if key in btns:
                return btns[key]
            b = self.sfx_button(Gtk.Button(label=label), "Tab", None)
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-tab")
            b.connect("clicked", lambda _b, k=key: (select(k), cb(k)))
            b.connect("clicked", lambda w: self.ripple(w, "tabRipple"))
            btns[key] = b
            box.pack_start(b, False, False, 0)
            if pos is not None:
                box.reorder_child(b, pos)
            b.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
            b.connect("scroll-event", lambda _b, e: self._tab_wheel(btns, e))
            b.show_all()
            if key == cur[0]:
                select(key)
            return b

        def remove(key):
            b = btns.pop(key, None)
            badges.pop(key, None)
            if b:
                box.remove(b)

        def set_badge(key, text, kind=""):
            b = btns.get(key)
            if not b:
                return
            inner = b.get_child()
            if isinstance(
                inner, Gtk.Label
            ):  # first badge: the label moves into a box beside it
                b.remove(inner)
                box_ = Gtk.Box(spacing=0)
                box_.pack_start(inner, False, False, 0)
                b.add(box_)
                box_.show_all()
                inner = box_
            old = badges.pop(key, None)
            if old:
                inner.remove(old)
            if text not in (None, ""):
                bd = self.badge(text, kind)
                bd.get_style_context().add_class("gk-tab-badge")
                inner.pack_start(bd, False, False, 0)
                bd.show()
                badges[key] = bd

        for key, label in options:
            add(key, label)
        box.select, box.buttons, box.add_tab, box.remove_tab, box.set_badge = (
            select,
            btns,
            add,
            remove,
            set_badge,
        )

        def set_label(key, label):
            ch = btns[key].get_child() if key in btns else None
            if isinstance(ch, Gtk.Label):
                ch.set_text(label)
            elif ch is not None:
                ch.get_children()[0].set_text(label)

        box.set_label = set_label
        select(active)
        return box

    def _tab_wheel(self, btns, e):
        """Wheel over a tab bar: step to the next / previous tab (when the tabsWheel behaviour is on)."""
        if not self.t["tabsWheel"]:
            return False
        names = list(btns)
        cur = next(
            (
                i
                for i, k in enumerate(names)
                if btns[k].get_style_context().has_class("active")
            ),
            0,
        )
        ok, _dx, dy = e.get_scroll_deltas()
        down = dy > 0 if ok else e.direction == Gdk.ScrollDirection.DOWN
        nxt = max(0, min(len(names) - 1, cur + (1 if down else -1)))
        if nxt != cur:
            btns[names[nxt]].clicked()
        return True

    def toolbar(self, left=(), right=()):
        """A horizontal bar: `left` widgets packed from the start, `right` from the end."""
        box = Gtk.Box(spacing=6)
        box.get_style_context().add_class("gk-toolbar")
        for w in left:
            box.pack_start(w, False, False, 0)
        for w in reversed(list(right)):
            box.pack_end(w, False, False, 0)
        return box

    def group(self, title="", rows=()):
        """A rounded settings group: small caps title above, rows (setting()/any widget) divided by hairlines.
        .add_row(widget) appends one."""
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        if title:
            outer.pack_start(
                self.label(title.upper(), "gk-group-title"), False, False, 0
            )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.get_style_context().add_class("gk-group")
        outer.pack_start(card, False, False, 0)

        def add_row(w):
            w.get_style_context().add_class("gk-group-row")
            card.pack_start(w, False, False, 0)
            w.show_all()

        for r in rows:
            add_row(r)
        outer.add_row, outer.card = add_row, card
        return outer

    def setting(self, title, sub="", control=None, icon=None):
        """A settings line for group(): title (+ dim description) on the left, the control on the right."""
        if control is not None:
            control.set_valign(Gtk.Align.CENTER)
        box, box.title, box.sub = self._row_body(icon, title, sub, control, spacing=1)
        box.title.get_style_context().add_class("gk-name")
        return box
