"""Storage and dock tiles: slots, grids, flow pickers, drop zones, bars, radars, carousels."""
from ..base import GLib, Gdk, GdkPixbuf, Gtk, Pango, cairo, math, os
from ..proc import sh
from ..util import ease_back, ease_out, ease_out_q


class _Tiles:
    @staticmethod
    def _round_rect(cr, x, y, w, h, r):
        import math
        r = min(r, h / 2, w / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def quote(self, text, who=""):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.get_style_context().add_class("gk-quote")
        lb = self.label(text, "gk-body")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, False, False, 0)
        if who:
            box.pack_start(self.label("— " + who, "gk-caption"), False, False, 0)
        return box

    def fab(self, glyph="+", cb=None):
        """A round floating action button."""
        b = Gtk.Button(label=glyph)
        b.set_can_focus(False)
        b.get_style_context().add_class("gk-fab")
        if cb:
            b.connect("clicked", lambda _b: cb())
        return b

    def avatar_group(self, names, size=32):
        """Overlapping avatars."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-avatars")
        for n in names:
            box.pack_start(self.avatar(n, size), False, False, 0)
        return box

    def divider_label(self, text):
        """A hairline with small-caps text in the middle."""
        box = Gtk.Box(spacing=10)
        box.pack_start(self.divider(), True, True, 0)
        lb = self.label(text.upper(), "gk-divlabel", 0.5)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, False, False, 0)
        box.pack_start(self.divider(), True, True, 0)
        box.get_children()[0].set_valign(Gtk.Align.CENTER)
        box.get_children()[2].set_valign(Gtk.Align.CENTER)
        return box

    def selectable(self, child, selected=False, cb=None):
        """A card-like tile that shows a ring when selected (for choosing between presets, themes, ...). .select(bool)."""
        eb = Gtk.EventBox()
        eb.add(child)
        ctx = eb.get_style_context()
        ctx.add_class("gk-selectable")
        if selected:
            ctx.add_class("selected")
        eb.select = lambda v: (ctx.add_class if v else ctx.remove_class)("selected")
        if cb:
            eb.connect("button-release-event", lambda w, e: cb() if e.button == 1 else None)
        return eb

    # ── storage grids, drop zones, stat charts ───────────────────────────
    def slot(self, child=None, size=56, selected=False, cb=None, corners=None, tip=None):
        """A square storage / inventory slot (item boxes, hotbars, sprite pickers): `child` centred (an image, avatar,
        glyph label), up to four corner marks `corners={"tl": .., "tr": .., "bl": .., "br": ..}` (a str becomes a small
        label, `(text, "warn|accent")` a coloured one, or pass any widget such as kit.badge). Dashed when empty
        (child None). Click -> cb(); .select(bool); .drop(bool) lights it as a drop target."""
        ov = Gtk.Overlay()
        base = Gtk.Box()
        base.set_size_request(size, size)
        ov.add(base)
        if child is not None:
            child.set_halign(Gtk.Align.CENTER)
            child.set_valign(Gtk.Align.CENTER)
            ov.add_overlay(child)
        for pos, mark in (corners or {}).items():
            if mark in (None, ""):
                continue
            if not isinstance(mark, Gtk.Widget):
                text, cls = mark if isinstance(mark, tuple) else (mark, "")
                mark = self.label(str(text), "gk-slot-corner " + cls, 0.5)
            mark.set_halign(Gtk.Align.START if pos[1] == "l" else Gtk.Align.END)
            mark.set_valign(Gtk.Align.START if pos[0] == "t" else Gtk.Align.END)
            for side in ("start", "end", "top", "bottom"):
                getattr(mark, "set_margin_" + side)(3)
            ov.add_overlay(mark)
            ov.set_overlay_pass_through(mark, True)
        eb = Gtk.EventBox()
        eb.add(ov)
        ctx = eb.get_style_context()
        ctx.add_class("gk-slot")
        if child is None:
            ctx.add_class("empty")
        if selected:
            ctx.add_class("selected")
        eb.select = lambda v: (ctx.add_class if v else ctx.remove_class)("selected")
        eb.drop = lambda v: (ctx.add_class if v else ctx.remove_class)("drop")
        if tip:
            eb.set_tooltip_text(tip)
        if cb:
            eb.connect("button-release-event", lambda w, e: cb() if e.button == 1 else None)
            if child is not None:
                self.hand(eb, "rowHandCursor")
        return eb

    def slot_grid(self, slots, cols, spacing=None):
        """Lay slots (or any tiles) out `cols` wide, in reading order. Returns the Gtk.Grid."""
        sp = max(4, self.token("gap") // 2) if spacing is None else spacing
        g = Gtk.Grid(row_spacing=sp, column_spacing=sp)
        g.set_halign(Gtk.Align.CENTER)
        for i, w in enumerate(slots):
            g.attach(w, i % cols, i // cols, 1, 1)
        return g

    def flow(self, on_pick=None, per_line=30, homogeneous=True):
        """A wrapping, keyboard-navigable grid of tiles (Gtk.FlowBox, single selection) for pickers such as a dex or an
        icon set. Put kit.slot()s in it (with kit.slot_card for a caption): the selected child's slot gets the
        selection ring. on_pick(child) when the selection changes."""
        fb = Gtk.FlowBox()
        fb.get_style_context().add_class("gk-flow")
        fb.set_selection_mode(Gtk.SelectionMode.SINGLE)
        fb.set_homogeneous(homogeneous)
        fb.set_max_children_per_line(per_line)
        sp = max(4, self.token("gap") // 2)
        fb.set_row_spacing(sp)
        fb.set_column_spacing(sp)
        fb.set_valign(Gtk.Align.START)
        if on_pick:
            fb.connect("selected-children-changed", lambda w: [on_pick(c) for c in w.get_selected_children()[:1]])
        return fb

    def slot_card(self, slot, name="", dim=False):
        """A slot with a centred caption under it (a dex entry, a named item)."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        slot.set_halign(Gtk.Align.CENTER)                          # stays square in a wide flow cell
        col.pack_start(slot, False, False, 0)
        lb = self.label(name, "gk-slot-name" + (" dim" if dim else ""), 0.5)
        lb.set_max_width_chars(12)
        col.pack_start(lb, False, False, 0)
        col.slot, col.name = slot, lb
        return col

    def dock(self, style="pill", alpha=None, radius=None):
        """A taskbar / dock strip (a horizontal Box) for kit.layer_window bars: style "bar" (full width, top hairline) or
        "pill" (floating, rounded). alpha (0-100) / radius override panelAlpha / radius for this dock only (a bar's own
        settings), still in the theme's colours. Fill it with kit.dock_item, kit.dock_sep."""
        box = Gtk.Box(spacing=2)
        ctx = box.get_style_context()
        ctx.add_class("gk-dock")
        ctx.add_class(style)
        if alpha is not None or radius is not None:
            prov = Gtk.CssProvider()
            ctx.add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)

            def own(_k=None):
                css = ""
                if alpha is not None:
                    css += f"background-color: alpha(#{self.c['bg']}, {alpha / 100:.3f});"
                if radius is not None and style == "pill":
                    css += f"border-radius: {min(radius + 6, 99)}px;"
                prov.load_from_data(f".gk-dock {{ {css} }}".encode())
            own()
            self.on_change(own, box)
        return box

    def dock_sep(self):
        """The thin divider between groups in a dock (pinned apps | other open apps)."""
        sep = Gtk.Box()
        sep.get_style_context().add_class("gk-dock-sep")
        return sep

    def dock_item(self, icon, size=32, windows=0, cb=None, tip=None, focused=False, urgent=False, starting=False,
                  on_middle=None, on_menu=None):
        """An app button for a dock: the icon (a name or an absolute path) over one dot per open window (up to 3).
        focused: the dots stretch in the accent; urgent: error-coloured; no windows: the icon is dimmed;
        starting: the icon pulses until the app shows up. cb() on click, on_middle() on middle click,
        on_menu(event) on right click (e.g. kit.menu(items, event)). .drop(bool) lights it as a drop target."""
        btn = Gtk.Button()
        btn.set_can_focus(False)
        btn.set_relief(Gtk.ReliefStyle.NONE)
        ctx = btn.get_style_context()
        ctx.add_class("gk-dock-item")
        if icon and os.path.isabs(icon) and os.path.exists(icon):
            try:
                img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(icon, size, size, True))
            except GLib.Error:
                img = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
        else:
            img = Gtk.Image.new_from_icon_name(icon or "application-x-executable", Gtk.IconSize.DIALOG)
        img.set_pixel_size(size)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.pack_start(img, False, False, 0)
        dots = Gtk.Box(halign=Gtk.Align.CENTER)
        dots.get_style_context().add_class("gk-dock-dots")
        for _ in range(min(3, windows)):
            dots.pack_start(Gtk.Box(), False, False, 0)
        col.pack_start(dots, False, False, 0)
        btn.add(col)
        for on, cls in ((focused, "focused"), (urgent, "urgent"), (not windows, "dim"), (starting, "starting")):
            if on:
                ctx.add_class(cls)
        if tip:
            btn.set_tooltip_text(tip)
        if cb:
            btn.connect("clicked", lambda _b: cb())

        def press(_w, ev):
            if ev.type != Gdk.EventType.BUTTON_PRESS:
                return False
            if ev.button == 2 and on_middle:
                on_middle()
                return True
            if ev.button == 3 and on_menu:
                on_menu(ev)
                return True
            return False
        btn.connect("button-press-event", press)
        btn.drop = lambda v: (ctx.add_class if v else ctx.remove_class)("drop")
        return btn

    def dropzone(self, widget, on_drop, targets, action=None, on_hover=None):
        """Make `widget` accept drags of `targets` (a list of Gtk.TargetEntry): it lights up while something hovers over
        it and calls on_drop(data) when it lands. on_hover(bool) is told when a drag enters / leaves."""
        action = Gdk.DragAction.MOVE if action is None else action
        widget.drag_dest_set(Gtk.DestDefaults.ALL, targets, action)
        ctx = widget.get_style_context()
        ctx.add_class("gk-dropzone")

        def lit(v):
            (ctx.add_class if v else ctx.remove_class)("drop")
            if on_hover:
                on_hover(v)

        def motion(*_a):
            if not ctx.has_class("drop"):
                lit(True)
            return False
        widget.connect("drag-motion", motion)
        widget.connect("drag-leave", lambda *_a: lit(False))
        widget.connect("drag-data-received", lambda _w, _c, _x, _y, data, *_a: (lit(False), on_drop(data)))
        return widget

    def stat_bars(self, rows, top=1.0, auto=True, width=120):
        """Compact stat rows: label | bar | value | note. rows: [(label, value)], [(label, value, note)] or
        [(label, value, note, row_top)]; bars are value/top, coloured bad/warn/ok by how full they are when `auto`,
        accent otherwise. .set(rows)."""
        g = Gtk.Grid(column_spacing=10, row_spacing=5)

        def set_(rws):
            for c in g.get_children():
                g.remove(c)
            for i, r in enumerate(rws):
                lab, val = r[0], r[1]
                note = r[2] if len(r) > 2 else ""
                tp = r[3] if len(r) > 3 else top
                f = max(0.0, min(1.0, (val or 0) / tp)) if tp else 0.0
                g.attach(self.label(str(lab), "gk-statbar-label"), 0, i, 1, 1)
                grow = self.t["chartGrow"] and self.t["anims"]
                m = self.meter(0.0 if grow else f, ("ok" if f >= 0.66 else "warn" if f >= 0.4 else "bad") if auto else "")
                if grow:                                       # bars grow out one after another (chartGrow)
                    self.on_map(m, lambda m=m, f=f, i=i: GLib.timeout_add(int(self.ms(i * 45)), lambda: (
                        self.tween(m, 0.0, f, self.t["chartMs"], m.set_fraction, key="_gk_bar", ease=ease_out_q), False)[1]))
                m.set_size_request(width, -1)
                m.set_hexpand(True)
                m.set_valign(Gtk.Align.CENTER)
                g.attach(m, 1, i, 1, 1)
                g.attach(self.label(f"{val:g}" if isinstance(val, (int, float)) else str(val), "gk-statbar-val", 1.0), 2, i, 1, 1)
                if note not in (None, ""):
                    g.attach(self.label(str(note), "gk-statbar-note", 1.0), 3, i, 1, 1)
            g.show_all()
        set_(rows)
        g.set = set_
        return g

    def radar(self, values, labels, top=1.0, size=200, role="accent"):
        """A spider / radar chart (cairo, live colours): one axis per label, `values` scaled by `top`, a filled shape
        over three guide rings. Good for stat spreads (six stats, skill sets). .set(values, role=) morphs to the new shape;
        it grows out of the centre when first shown (chartGrow)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)
        grow = bool(self.t["chartGrow"] and self.t["anims"])
        st = {"v": list(values), "role": role, "k": 0.0 if grow else 1.0}
        if grow:
            self.on_map(area, lambda: self.tween(area, 0.0, 1.0, self.t["chartMs"], lambda v: (st.__setitem__("k", v), area.queue_draw()),
                                                 ease=ease_back(45), key="_gk_rg", min_dt=16))

        def pt(cx, cy, r, i, n):
            a = -math.pi / 2 + 2 * math.pi * i / n
            return cx + r * math.cos(a), cy + r * math.sin(a)

        def draw(w, cr):
            n = len(labels)
            if n < 3:
                return False
            a = w.get_allocation()
            fsz = max(9.0, size / 18)
            cx, cy = a.width / 2, a.height / 2
            r = min(a.width, a.height) / 2 - fsz * 2.6
            fg, col = self.rgb("fg"), self.rgb(st["role"])
            cr.set_line_width(1)
            for k in (1 / 3, 2 / 3, 1):
                for i in range(n + 1):
                    (cr.move_to if i == 0 else cr.line_to)(*pt(cx, cy, r * k, i % n, n))
                cr.set_source_rgba(*fg, 0.10 if k < 1 else 0.18)
                cr.stroke()
            for i in range(n):
                cr.move_to(cx, cy)
                cr.line_to(*pt(cx, cy, r, i, n))
            cr.set_source_rgba(*fg, 0.08)
            cr.stroke()
            vals = [st["k"] * max(0.0, min(1.0, (float(x or 0) / top) if top else 0.0)) for x in st["v"][:n]] + [0.0] * (n - len(st["v"]))
            for i in range(n + 1):
                (cr.move_to if i == 0 else cr.line_to)(*pt(cx, cy, r * max(vals[i % n], 0.02), i % n, n))
            cr.close_path()
            cr.set_source_rgba(*col, 0.28)
            cr.fill_preserve()
            cr.set_line_width(2)
            cr.set_line_join(1)
            cr.set_source_rgba(*col, 0.95)
            cr.stroke()
            for i in range(n):
                x, y = pt(cx, cy, r * max(vals[i], 0.02), i, n)
                cr.arc(x, y, 2.6, 0, 2 * math.pi)
                cr.fill()
            cr.select_font_face(self.font, 0, 1)
            cr.set_font_size(fsz)
            for i, lab in enumerate(labels):
                x, y = pt(cx, cy, r + fsz * 1.4, i, n)
                ext = cr.text_extents(str(lab))
                cr.set_source_rgba(*self.rgb("sub"), 1)
                cr.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
                cr.show_text(str(lab))
            return False
        area.connect("draw", draw)

        def set_(vals, role=None):
            if role:
                st["role"] = role
            old, new = list(st["v"]), [float(x or 0) for x in vals]
            if not (self.t["chartGrow"] and self.t["anims"]) or len(old) != len(new):
                st["v"] = new
                area.queue_draw()
                return

            def morph(v):
                st["v"] = [a + (b - a) * v for a, b in zip(old, new)]
                area.queue_draw()
            self.tween(area, 0.0, 1.0, self.t["chartMs"], morph, ease=ease_back(30), key="_gk_rm", min_dt=16)
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    def spotlight(self, child, size=220, role="accent", strength=1.0):
        """A hero picture: `child` (an image, portrait, big glyph) over a soft radial glow in a palette role, like a
        product shot. Glow strength follows the `glow` token, a soft floor shadow the `shadow` token. The glow swells in
        when shown (heroEnter) and an image child floats (heroFloat, CSS class gk-float). .look(role) recolours it."""
        import math
        ov = Gtk.Overlay()
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        ov.add(area)
        grow = bool(self.t["heroEnter"] and self.t["anims"])
        st = {"role": role, "k": 0.0 if grow else 1.0}
        if grow:
            self.on_map(area, lambda: self.tween(area, 0.0, 1.0, self.t["openMs"] * 1.4, lambda v: (st.__setitem__("k", v), area.queue_draw()),
                                                 ease=ease_back(50), key="_gk_sg", min_dt=16))
        if isinstance(child, Gtk.Image):
            child.get_style_context().add_class("gk-float")

        def draw(w, cr):
            import cairo
            a = w.get_allocation()
            sk = max(st["k"], 0.0)
            cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 * (0.55 + 0.45 * sk)
            if self.t["shadow"]:                                   # the floor the picture stands on
                fy, fw = a.height / 2 + min(a.width, a.height) * 0.36, min(a.width, a.height) * 0.26 * (0.6 + 0.4 * sk)
                cr.save()
                cr.translate(cx, fy)
                cr.scale(1.0, 0.22)
                sh = cairo.RadialGradient(0, 0, 0, 0, 0, fw)
                sh.add_color_stop_rgba(0, 0, 0, 0, 0.45 * self.t["shadow"] / 100 * min(sk, 1.0))
                sh.add_color_stop_rgba(1, 0, 0, 0, 0)
                cr.set_source(sh)
                cr.arc(0, 0, fw, 0, 2 * math.pi)
                cr.fill()
                cr.restore()
            c = self.rgb(st["role"])
            k = strength * (0.18 + 0.32 * self.t["glow"] / 100) * min(sk, 1.0)
            grad = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
            grad.add_color_stop_rgba(0, *c, k)
            grad.add_color_stop_rgba(0.55, *c, k * 0.35)
            grad.add_color_stop_rgba(1, *c, 0)
            cr.set_source(grad)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.fill()
            return False
        area.connect("draw", draw)
        child.set_halign(Gtk.Align.CENTER)
        child.set_valign(Gtk.Align.CENTER)
        ov.add_overlay(child)
        ov.set_halign(Gtk.Align.CENTER)

        def look(role):
            st["role"] = role
            area.queue_draw()
        ov.look = look
        self.on_change(lambda _k: area.queue_draw(), area)
        return ov

    def carousel(self, items, load, start=0, on_select=None, on_pick=None, card=(320, 180), spacing=235, gap=120,
                 sel_scale=1.3, keep=14, wrap=True):
        """A horizontal card carousel (the wallpaper picker): the selected card large in the middle, neighbours
        smaller, dimmed and fading out towards the edges; glides to the selection. load(item) -> GdkPixbuf or None
        runs on worker threads, only for cards near the selection (keep on each side). Scroll / click browse, a click
        on the selected card picks. on_select(i) after every move, on_pick(i). Returns the area with
        .move(delta, absolute=False) and .index(). Corners follow cardRadius, the shadow `shadow`, the border the
        accent role; without motion (anims off / lite) it jumps."""
        from concurrent.futures import ThreadPoolExecutor
        area = Gtk.DrawingArea()
        area.set_hexpand(True)
        area.set_vexpand(True)
        area.set_can_focus(True)
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        n = len(items)
        cw, ch = card
        st = {"sel": start, "pos": float(start), "last": None}
        tex, loading = {}, set()
        pool = ThreadPoolExecutor(max_workers=3)
        area.connect("destroy", lambda _w: pool.shutdown(wait=False, cancel_futures=True))

        def index():
            return st["sel"] % n if wrap else st["sel"]

        def bake(pb, f):
            """The picture cropped to the card at its largest drawn size, once (on the worker): painting a ready
            surface each frame instead of converting and scaling the pixbuf every time keeps the glide smooth."""
            w, h = max(1, round(cw * f)), max(1, round(ch * f))
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32 if pb.get_has_alpha() else cairo.FORMAT_RGB24, w, h)
            c = cairo.Context(surf)
            k = max(w / pb.get_width(), h / pb.get_height())
            c.translate(w / 2, h / 2)
            c.scale(k, k)
            Gdk.cairo_set_source_pixbuf(c, pb, -pb.get_width() / 2, -pb.get_height() / 2)
            c.get_source().set_filter(cairo.FILTER_GOOD)
            c.paint()
            surf.flush()
            return surf

        def fetch(i, f):
            try:
                pb = load(items[i])
                surf = bake(pb, f) if pb is not None else None
            except Exception:
                surf = None

            def done():
                loading.discard(i)
                if surf is not None:
                    tex[i] = surf
                    area.queue_draw()
                return False
            GLib.idle_add(done)

        def ensure():
            if not n:
                return
            want = {}
            for k in range(-keep, keep + 1):
                j = st["sel"] + k
                if wrap:
                    want.setdefault(j % n, abs(k))
                elif 0 <= j < n:
                    want.setdefault(j, abs(k))
            f = sel_scale * area.get_scale_factor()
            for i in sorted(want, key=want.get):
                if i not in tex and i not in loading:
                    loading.add(i)
                    pool.submit(fetch, i, f)
            for i in list(tex):
                far = min((i - st["sel"]) % n, (st["sel"] - i) % n) if wrap else abs(i - st["sel"])
                if far > keep + 10:
                    del tex[i]

        def move(delta, absolute=False):
            if not n:
                return
            sel = st["sel"]
            if absolute:
                new = delta % n if not wrap else sel - sel % n + delta % n
                if wrap and new - sel > n / 2:
                    new -= n
                elif wrap and sel - new > n / 2:
                    new += n
            else:
                new = sel + delta if wrap else max(0, min(n - 1, sel + delta))
            if new != sel:
                st["sel"] = new
                if not self.t["anims"] or self.lite():
                    st["pos"] = float(new)
                ensure()
                area.queue_draw()
                glide()
                if on_select:
                    on_select(index())

        def card_x(d, width):
            return width / 2 + d * spacing + (1 if d > 0 else -1 if d < 0 else 0) * min(abs(d), 1) * gap

        def tick(_w, clock):
            t = clock.get_frame_time()
            dt = 0.016 if st["last"] is None else min((t - st["last"]) / 1e6, 0.05)
            st["last"] = t
            diff = st["sel"] - st["pos"]
            if abs(diff) > 0.0005:
                st["pos"] += diff * min(1.0, dt * 11)
                if abs(st["sel"] - st["pos"]) < 0.0005:
                    st["pos"] = float(st["sel"])
                area.queue_draw()
                return GLib.SOURCE_CONTINUE
            st["tick"], st["last"] = 0, None              # settled: stop driving the frame clock until the next move
            return GLib.SOURCE_REMOVE

        def glide():
            if not st.get("tick"):
                st["tick"] = area.add_tick_callback(tick)

        def rounded(cr, x, y, w, h, r):
            r = min(r, w / 2, h / 2)
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()

        def draw(w, cr):
            if not n:
                return False
            a = w.get_allocation()
            pos, cy = st["pos"], a.height / 2
            rad = self.t["cardRadius"]
            lo, hi = int(pos // 1) - 5, int(pos // 1) + 7
            for i in sorted(range(lo, hi), key=lambda i: -abs(i - pos)):     # far first, selected last
                if not wrap and not 0 <= i < n:
                    continue
                d = i - pos
                ad = abs(d)
                if ad > 4.2:
                    continue
                near = max(0.0, 1.0 - ad)
                sc = 0.72 + (sel_scale - 0.72) * ease_out(near)
                alpha = max(0.0, min(1.0, 1.0 - 0.2 * ad)) * (1 - max(0.0, ad - 3.0))
                cr.save()
                cr.translate(card_x(d, a.width), cy)
                cr.scale(sc, sc)
                x0, y0 = -cw / 2, -ch / 2
                if near > 0.05 and self.t["shadow"]:                         # soft neutral shadow under the selection
                    for k in range(6, 0, -1):
                        rounded(cr, x0 - k * 2, y0 - k + 8, cw + k * 4, ch + k * 3, rad + k * 2)
                        cr.set_source_rgba(0, 0, 0, 0.05 * near * alpha * self.t["shadow"] / 100)
                        cr.fill()
                rounded(cr, x0, y0, cw, ch, rad)
                cr.save()
                cr.clip()
                surf = tex.get(i % n)
                if surf is None:
                    cr.set_source_rgba(*self.rgb("panel"), alpha)
                    cr.paint()
                else:
                    sw, sh = surf.get_width(), surf.get_height()
                    cr.save()
                    cr.scale(cw / sw, ch / sh)
                    cr.set_source_surface(surf, -sw / 2, -sh / 2)
                    cr.paint_with_alpha(alpha)
                    cr.restore()
                if near < 0.95:                                              # dim the ones in the background
                    cr.set_source_rgba(*self.rgb("bg"), 0.45 * (1 - near) * alpha)
                    cr.paint()
                cr.restore()
                rounded(cr, x0, y0, cw, ch, rad)
                cr.set_line_width((1.0 + near) / sc)
                cr.set_source_rgba(*self.rgb("accent" if near > 0.5 else "border"), (0.2 + 0.8 * near) * alpha)
                cr.stroke()
                cr.restore()
            return False
        area.connect("draw", draw)

        def click(w, e):
            w.grab_focus()
            pos = st["pos"]
            for i in range(int(pos // 1) - 5, int(pos // 1) + 7):
                d = i - pos
                half = cw * (sel_scale if abs(d) < 0.5 else 0.8) / 2
                if abs(e.x - card_x(d, w.get_allocated_width())) <= half:
                    if i == st["sel"]:
                        if on_pick:
                            on_pick(index())
                    else:
                        move(i % n if wrap else i, absolute=True)
                    return True
            return False
        area.connect("button-press-event", click)

        def scroll(_w, e):
            if e.direction == Gdk.ScrollDirection.SMOOTH:
                ok, dx, dy = e.get_scroll_deltas()
                v = dx + dy
                if abs(v) < 0.5:
                    return True
            else:
                v = 1 if e.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.RIGHT) else -1
            move(1 if v > 0 else -1)
            return True
        area.connect("scroll-event", scroll)
        area.move, area.index = move, index
        self.on_change(lambda _k: area.queue_draw(), area)
        ensure()
        def swiped(_g, dx, _dy):
            if abs(dx) > 40:
                area.move(-1 if dx > 0 else 1)
        Gtk.GestureDrag.new(area).connect("drag-end", swiped)
        return area
