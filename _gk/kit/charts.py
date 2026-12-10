"""Small charts and status bits: calendars, image grids, status dots, diffstats, decision bars."""
from ..base import GdkPixbuf, Gtk, Pango, math


class _Charts:
    def calgrid(self, month, marks=None, today=None, selected=None, on_pick=None):
        """A month as a 7-column grid, Monday first (a calendar's month view).
        month "YYYY-MM"; marks {"YYYY-MM-DD": [{"label", "role"}]} (role: a palette role, up to 3 shown per day);
        today/selected "YYYY-MM-DD"; on_pick(date) when a day is clicked. .set_month(month, marks, selected).
        Web twin: gk.calgrid in tools/guikit/web."""
        import datetime as _dt
        grid = Gtk.Grid(column_homogeneous=True, row_spacing=4, column_spacing=4)
        grid.get_style_context().add_class("gk-calgrid")
        today = today or _dt.date.today().isoformat()

        def build(month, marks=None, selected=None):
            for c in grid.get_children():
                grid.remove(c)
            y, m = (int(x) for x in month.split("-")[:2])
            first = _dt.date(y, m, 1)
            start = first - _dt.timedelta(days=first.weekday())
            for i in range(7):
                grid.attach(self.label((start + _dt.timedelta(days=i)).strftime("%a"), "gk-caption gk-dim", 0.5), i, 0, 1, 1)
            for k in range(42):
                d = start + _dt.timedelta(days=k)
                if k == 35 and d.month != m:
                    break
                key = d.isoformat()
                cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                num = self.label(str(d.day), "gk-body" + (" gk-accent" if key == today else "") + ("" if d.month == m else " gk-dim"), 0)
                cell.pack_start(num, False, False, 0)
                ms = (marks or {}).get(key) or []
                for mk in ms[:3]:
                    c = self.chip(mk.get("label", ""), mk.get("role", "accent"))
                    c.set_ellipsize(Pango.EllipsizeMode.END)
                    c.set_max_width_chars(10)
                    c.set_halign(Gtk.Align.FILL)
                    cell.pack_start(c, False, False, 0)
                if len(ms) > 3:
                    cell.pack_start(self.label("+%d" % (len(ms) - 3), "gk-caption gk-dim", 0), False, False, 0)
                card = self.card(cell, clickable=bool(on_pick))
                card.inner.set_margin_start(6)
                card.inner.set_margin_end(6)
                card.inner.set_margin_top(4)
                card.inner.set_margin_bottom(4)
                card.set_size_request(-1, 64)
                if key == selected:
                    card.get_style_context().add_class("r-accent")
                    card.get_style_context().add_class("selected")
                if on_pick:
                    card.connect("button-release-event", lambda _w, _e, key=key: (on_pick(key), False)[1])
                grid.attach(card, k % 7, 1 + k // 7, 1, 1)
            grid.show_all()

        grid.set_month = build
        build(month, marks, selected)
        return grid

    def imagegrid(self, items, size=150, on_open=None):
        """Photos as square thumbnails in a flowing grid (a gallery).
        items: [{"path" (file) or "pixbuf", "label"?, "badge"? (e.g. "★")}]; on_open(i) when one is clicked.
        .set_items(items). Web twin: gk.imagegrid (+ gk.lightbox) in tools/guikit/web."""
        flow = Gtk.FlowBox(homogeneous=True, selection_mode=Gtk.SelectionMode.NONE, column_spacing=4, row_spacing=4,
                           min_children_per_line=2, max_children_per_line=12)
        flow.get_style_context().add_class("gk-imagegrid")

        def square(pb):
            w, h = pb.get_width(), pb.get_height()
            side = min(w, h)
            pb = pb.new_subpixbuf((w - side) // 2, (h - side) // 2, side, side)
            return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)

        def build(items):
            for c in flow.get_children():
                flow.remove(c)
            for i, it in enumerate(items):
                try:
                    pb = it.get("pixbuf") or GdkPixbuf.Pixbuf.new_from_file_at_scale(it["path"], size * 2, size * 2, True)
                    img = Gtk.Image.new_from_pixbuf(square(pb))
                except Exception:
                    img = Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DIALOG)
                    img.set_size_request(size, size)
                over = Gtk.Overlay()
                over.add(img)
                if it.get("badge"):
                    b = self.chip(it["badge"], "")
                    b.set_halign(Gtk.Align.END)
                    b.set_valign(Gtk.Align.START)
                    b.set_margin_top(4)
                    b.set_margin_end(4)
                    over.add_overlay(b)
                if it.get("label"):
                    over.set_tooltip_text(it["label"])
                ev = Gtk.EventBox()
                ev.add(over)
                if on_open:
                    ev.connect("button-release-event", lambda _w, _e, i=i: (on_open(i), False)[1])
                    self.hand(ev, "cardHandCursor")
                flow.add(ev)
            flow.show_all()

        flow.set_items = build
        build(items)
        return flow

    STATUS_ROLES = {"idle": "dim", "running": "accent", "waiting": "warn", "error": "error", "ok": "ok", "done": "ok", "review": "info"}

    def status_dot(self, state="idle", size=10):
        """A small round state light: idle (dim), running (accent, breathes), waiting (warn, blinks: it needs you),
        review (info), ok / done (ok), error. Motion follows `anims`. .set(state)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size + 6, size + 6)
        area.set_valign(Gtk.Align.CENTER)
        area.get_style_context().add_class("gk-status-dot")
        st = {"s": state, "tick": 0, "ph": 0.0, "last": 0}

        def draw(w, cr):
            a = w.get_allocation()
            role = self.STATUS_ROLES.get(st["s"], "dim")
            cx, cy, r = a.width / 2, a.height / 2, size / 2
            k = 1.0
            if st["s"] == "running":
                k = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(st["ph"] * 2 * math.pi / 1.6))
            elif st["s"] == "waiting":
                k = 1.0 if (st["ph"] % 1.0) < 0.6 else 0.25
            if st["s"] in ("running", "waiting"):
                cr.set_source_rgba(*self.rgb(role), 0.25 * k)
                cr.arc(cx, cy, r + 3 * k, 0, 2 * math.pi)
                cr.fill()
            cr.set_source_rgba(*self.rgb(role), max(0.35, k))
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.fill()
            return False

        def tick(w, clock):
            if st["s"] not in ("running", "waiting") or not self.t["anims"] or not w.get_mapped():
                st["tick"] = 0
                return False
            now = clock.get_frame_time()
            if now - st["last"] >= 66000:          # ~15 fps is plenty for a breathing dot
                st["ph"], st["last"] = now / 1e6, now
                w.queue_draw()
            return True

        def kick():
            if st["s"] in ("running", "waiting") and self.t["anims"] and not st["tick"]:
                st["tick"] = area.add_tick_callback(tick)

        def set_(s):
            st["s"] = s
            area.set_tooltip_text(s)
            kick()
            area.queue_draw()
        area.connect("draw", draw)
        area.connect("map", lambda _w: kick())
        area.set = set_
        area.set_tooltip_text(state)
        self.on_change(lambda _k: (kick(), area.queue_draw()), area)
        return area

    def diffstat(self, adds=0, dels=0, blocks=5):
        """+adds −dels with the little green / red block bar git uses. .set(adds, dels)."""
        box = Gtk.Box(spacing=6)
        box.get_style_context().add_class("gk-diffstat")
        la, ld = self.label("", "gk-diffstat-add gk-num"), self.label("", "gk-diffstat-del gk-num")
        bar = Gtk.DrawingArea()
        bar.set_size_request(blocks * 9, 10)
        bar.set_valign(Gtk.Align.CENTER)
        st = {"a": adds, "d": dels}

        def draw(_w, cr):
            a, d = st["a"], st["d"]
            tot = a + d
            na = round(blocks * a / tot) if tot else 0
            nd = min(blocks - na, round(blocks * d / tot)) if tot else 0
            if tot and a and not na:
                na = 1
            for i in range(blocks):
                role, al = ("ok", 1.0) if i < na else (("error", 1.0) if i < na + nd else ("fg", 0.12))
                cr.set_source_rgba(*self.rgb(role), al)
                cr.rectangle(i * 9, 1, 7, 8)
                cr.fill()
            return False
        bar.connect("draw", draw)

        def set_(a, d):
            st["a"], st["d"] = int(a or 0), int(d or 0)
            la.set_text(f"+{st['a']}")
            ld.set_text(f"−{st['d']}")
            bar.queue_draw()
        for w in (la, ld, bar):
            box.pack_start(w, False, False, 0)
        box.set = set_
        set_(adds, dels)
        self.on_change(lambda _k: bar.queue_draw(), box)
        return box

    def decision_bar(self, text, actions, reason=False):
        """A bar that asks for a decision: the question on the left, buttons on the right, optionally a reason field.
        actions: [(label, kind, cb)] with button kinds (one "primary"); cb(reason_text) when `reason`, else cb().
        .set_text(text), .busy(True) (disables the buttons, shows a spinner), .refuse() shakes it, .landed() flashes it,
        .reason (the entry or None)."""
        box = Gtk.Box(spacing=self.token("gap"))
        box.get_style_context().add_class("gk-decision")
        lb = self.label(text, "gk-body")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, True, True, 0)
        entry = self.field("", "Reason (optional, sent to the agent)") if reason else None
        if entry:
            entry.set_width_chars(16)
            box.pack_start(entry, False, False, 0)
        sp = self.spinner(False)
        sp.set_no_show_all(True)
        box.pack_start(sp, False, False, 0)
        btns = []
        for label, kind, cb in actions:
            b = self.button(label, (lambda c=cb: c(entry.get_text() if entry else None)) if reason else cb, kind)
            btns.append(b)
            box.pack_start(b, False, False, 0)

        def busy(on=True):
            for b in btns:
                b.set_sensitive(not on)
            (sp.show if on else sp.hide)()
            (sp.start if on else sp.stop)()
        box.set_text, box.busy, box.reason, box.buttons = lb.set_text, busy, entry, btns
        box.refuse, box.landed = (lambda: self.shake(box)), (lambda: self.flash(box, "ok"))
        return box
