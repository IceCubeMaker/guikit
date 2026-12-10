"""Dashboard and data display: stat tiles, meters, rings, sparklines, avatars, QR, glass panes."""
from ..base import GLib, Gdk, GdkPixbuf, Gtk, Pango, PangoCairo, cairo, math
from ..proc import sh


class _Stat:
    def stat(self, label, value="", sub="", kind="", progress=None):
        """A dashboard tile in a card: small caps label, big number, dim sub line, and with `progress` (0..1) a meter
        under it. .set(value, sub, progress). Whole numbers count up when it first shows and roll on .set (countUp)."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.pack_start(self.label(label.upper(), "gk-stat-label"), False, False, 0)
        roll = str(value).lstrip("-").isdigit() and self.t["countUp"] and self.t["anims"]
        col.value = self.label("0" if roll else str(value),"gk-stat-value " + ("gk-" + kind if kind else ""))
        col.pack_start(col.value, False, False, 0)
        col.subl = self.label(sub, "gk-caption")
        col.pack_start(col.subl, False, False, 0)
        bar = None
        if progress is not None:
            grow = self.t["chartGrow"] and self.t["anims"]
            bar = self.meter(0.0 if grow else progress, {"bad": "bad"}.get(kind, kind if kind in ("ok", "warn") else ""))
            bar.set_margin_top(6)
            col.pack_start(bar, False, False, 0)
            if grow:
                self.on_map(bar, lambda: self.tween(bar, 0.0, max(0.0, min(1.0, progress)), self.t["chartMs"], bar.set_fraction, key="_gk_bar"))
        if roll:
            self.on_map(col.value, lambda: self.count_to(col.value, value))

        def set_(v, s=None, p=None):
            self.count_to(col.value, v)
            if s is not None:
                col.subl.set_text(s)
            if p is not None and bar is not None:
                bar.set(p)
        col.set = set_
        card = self.card(col)
        card.set, card.value = set_, col.value
        return card

    def meter(self, value=0.0, kind="", thick=False):
        """A thin progress bar (0..1). kind: '', ok, warn, bad. .set(v) updates; auto-colours via .auto(v)."""
        pb = Gtk.ProgressBar()
        pb.set_fraction(max(0.0, min(1.0, value)))
        ctx = pb.get_style_context()
        if kind:
            ctx.add_class(kind)
        if thick:
            ctx.add_class("thick")

        def set_(v, k=None):
            v = max(0.0, min(1.0, v))
            ms = self.tok(pb, "barAnimMs")
            if ms and self.t["anims"]:
                self.tween(pb, pb.get_fraction(), v, ms, pb.set_fraction, key="_gk_bar")
            else:
                pb.set_fraction(v)
            if k is not None:
                for c in ("ok", "warn", "bad"):
                    ctx.remove_class(c)
                if k:
                    ctx.add_class(k)
        pb.set = set_
        pb.auto = lambda v, warn=0.7, bad=0.9: set_(v, "bad" if v >= bad else "warn" if v >= warn else "")
        return pb

    def ring(self, value=0.0, size=64, label="", kind=""):
        """A circular gauge drawn with cairo in palette colours, with `label` centred. .set(v, label)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_valign(Gtk.Align.CENTER)
        st = {"v": value, "label": label}
        role = {"": "accent", "ok": "ok", "warn": "warn", "bad": "error"}.get(kind, "accent")

        def draw(w, cr):
            a = w.get_allocation()
            cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 - 5
            cr.set_line_width(6)
            cr.set_line_cap(1)
            cr.set_source_rgba(*self.rgb("fg"), 0.11)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.stroke()
            if st["v"] > 0.002:
                cr.set_source_rgb(*self.rgb(role))
                cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(st["v"], 1.0))
                cr.stroke()
            if st["label"]:
                cr.set_source_rgb(*self.rgb("fg"))
                cr.select_font_face(self.font, 0, 1)
                cr.set_font_size(r * 0.55)
                ext = cr.text_extents(st["label"])
                cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy - ext.height / 2 - ext.y_bearing)
                cr.show_text(st["label"])
            return False
        area.connect("draw", draw)

        def set_(v, lab=None):
            st["v"] = v
            if lab is not None:
                st["label"] = lab
            area.queue_draw()
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    def spark(self, values=(), width=120, height=32, role="accent"):
        """A filled sparkline in palette colours. .set(values)."""
        area = Gtk.DrawingArea()
        area.set_size_request(width, height)
        area.set_valign(Gtk.Align.CENTER)
        st = {"v": list(values)}

        def draw(w, cr):
            v = st["v"]
            a = w.get_allocation()
            if len(v) < 2:
                return False
            lo, hi = min(v), max(v)
            span = (hi - lo) or 1.0
            pts = [(i * a.width / (len(v) - 1), a.height - 3 - (x - lo) / span * (a.height - 6)) for i, x in enumerate(v)]
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.set_source_rgb(*self.rgb(role))
            cr.set_line_width(2)
            cr.set_line_join(1)
            cr.stroke_preserve()
            cr.line_to(a.width, a.height)
            cr.line_to(0, a.height)
            cr.close_path()
            cr.set_source_rgba(*self.rgb(role), 0.16)
            cr.fill()
            return False
        area.connect("draw", draw)

        def set_(vals):
            st["v"] = list(vals)
            area.queue_draw()
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    AVATAR_ROLES = ["accent", "link", "teal", "ok", "warn", "peach", "match", "info"]

    def avatar(self, text, size=36, role=None, glyph=None):
        """A round monogram (or an emoji `glyph`). Colour is picked from the palette by hashing `text` unless
        `role` is given. `.look(role=, glyph=)` changes it afterwards."""
        roles = self.AVATAR_ROLES
        state = {"role": role or roles[sum(map(ord, text)) % len(roles)], "glyph": glyph}
        lb = self.label(glyph or (text.strip()[:1] or "?").upper(), "gk-avatar", 0.5)
        lb.set_size_request(size, size)
        lb.set_valign(Gtk.Align.CENTER)
        lb.set_halign(Gtk.Align.CENTER)
        prov = Gtk.CssProvider()

        def paint(_k=None):
            fs = size * (0.5 if state["glyph"] else 0.42)
            prov.load_from_data(f".gk-avatar {{ background: #{self.c.get(state['role'], '888888')}; font-size: {fs}px; }}".encode())

        def look(role=None, glyph=None):
            if role:
                state["role"] = role
            if glyph is not None:
                state["glyph"] = glyph or None
                lb.set_text(glyph or (text.strip()[:1] or "?").upper())
            paint()
        paint()
        lb.look = look
        lb.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.on_change(paint, lb)
        return lb

    def portrait(self, name, size=160, role=None, glyph=None, image=None):
        """A big round avatar drawn with cairo: a photo (`image` path), an emoji `glyph` or a monogram on a palette colour.
        It takes `size` x `size` and draws smaller (so the layout never moves) until focused: `.set_focus(0..1)` grows
        it, lights a ring and a glow; `.set_focus(v, animate=True)` eases there. `.enter(delay_ms)` plays the entrance,
        `.pulse()` the "chosen" bump, `.look(role=, glyph=, image=)` changes what it shows (image "" = no photo)."""
        roles = self.AVATAR_ROLES
        st = {"role": role or roles[sum(map(ord, name)) % len(roles)], "glyph": glyph or None, "pb": None,
              "focus": 0.0, "enter": 1.0, "pulse": 0.0, "img": None, "name": name}
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)

        def load(path):
            st["pb"] = st["img"] = None
            if path:
                try:
                    st["pb"] = GdkPixbuf.Pixbuf.new_from_file(path)
                except (GLib.Error, OSError):
                    pass
        load(image)

        def draw(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            cx, cy = ww / 2, hh / 2
            f, e = st["focus"], st["enter"]
            k = (0.88 + 0.12 * f) * (0.92 + 0.08 * e) * (1 + 0.04 * st["pulse"])
            half = min(ww, hh) / 2
            rad = half * 0.70 * k
            alpha = (0.55 + 0.45 * f) * e
            ar, ag, ab = self.rgb("accent")
            if f > 0.01:                                         # one thin ring, nothing else
                cr.set_source_rgba(ar, ag, ab, f * e)
                cr.set_line_width(3)
                cr.arc(cx, cy, rad + 8, 0, 6.2832)
                cr.stroke()
            cr.set_source_rgba(0, 0, 0, 0.18 * alpha)            # soft contact shadow
            cr.arc(cx, cy + rad * 0.05, rad * 1.01, 0, 6.2832)
            cr.fill()
            cr.push_group()
            cr.arc(cx, cy, rad, 0, 6.2832)
            cr.clip()
            pb = st["pb"]
            r, g, b = self.rgb(st["role"])
            if pb is None or pb.get_has_alpha():                 # artwork with a see-through background sits on the colour
                lin = cairo.LinearGradient(cx, cy - rad, cx, cy + rad)
                lin.add_color_stop_rgb(0, min(1, r * 1.12 + 0.04), min(1, g * 1.12 + 0.04), min(1, b * 1.12 + 0.04))
                lin.add_color_stop_rgb(1, r * 0.82, g * 0.82, b * 0.82)
                cr.set_source(lin)
                cr.paint()
            if pb is not None:
                d = max(1, int(rad * 2))
                if st["img"] is None or st["img"][0] != d:
                    c = (max if not pb.get_has_alpha() else min)(d / pb.get_width(), d / pb.get_height())
                    sc = pb.scale_simple(max(1, int(pb.get_width() * c)), max(1, int(pb.get_height() * c)),
                                         GdkPixbuf.InterpType.BILINEAR)
                    st["img"] = (d, sc)
                sc = st["img"][1]
                Gdk.cairo_set_source_pixbuf(cr, sc, cx - sc.get_width() / 2, cy - sc.get_height() / 2)
                cr.paint()
            else:
                text = st["glyph"] or (st["name"].strip()[:1] or "?").upper()
                lay = PangoCairo.create_layout(cr)
                fd = Pango.FontDescription("Sans %s" % ("" if st["glyph"] else "Bold "))
                fd.set_absolute_size(rad * (1.05 if st["glyph"] else 0.95) * Pango.SCALE)
                lay.set_font_description(fd)
                lay.set_text(text, -1)
                tw, th = lay.get_pixel_size()
                if st["glyph"]:
                    cr.set_source_rgb(1, 1, 1)
                else:
                    cr.set_source_rgb(*self.rgb("onAccent"))
                cr.move_to(cx - tw / 2, cy - th / 2)
                PangoCairo.show_layout(cr, lay)
            cr.pop_group_to_source()
            cr.paint_with_alpha(alpha)
            return False
        area.connect("draw", draw)

        def set_focus(v, animate=False):
            if animate:
                def step(x):
                    st["focus"] = x
                    area.queue_draw()
                self.tween(area, st["focus"], v, 240, step, key="_gk_pf")
            else:
                st["focus"] = v
                area.queue_draw()

        def enter(delay=0):
            st["enter"] = 0.0
            area.queue_draw()

            def go():
                def step(x):
                    st["enter"] = x
                    area.queue_draw()
                self.tween(area, 0.0, 1.0, 360, step, key="_gk_pe")
                return False
            GLib.timeout_add(int(self.ms(delay)) + 1, go)

        def pulse():
            def step(x):
                st["pulse"] = math.sin(x * 3.14159)
                area.queue_draw()
            self.tween(area, 0.0, 1.0, 380, step, key="_gk_pp", ease=lambda x: x)

        def look(role=None, glyph=None, image=None):
            if role:
                st["role"] = role
            if glyph is not None:
                st["glyph"] = glyph or None
            if image is not None:
                load(image)
            area.queue_draw()
        def set_name_text(text):                                 # the monogram follows the name
            st["name"] = text
            area.queue_draw()
        area.set_focus, area.enter, area.pulse, area.look, area.set_name_text = set_focus, enter, pulse, look, set_name_text
        self.on_change(lambda _k=None: area.queue_draw(), area)
        return area

    def photo(self, path, size=160):
        """A photo thumbnail honouring EXIF orientation (Pillow), scaled to fit `size`; plain pixbuf without it."""
        try:
            import io
            from PIL import Image, ImageOps
            im = ImageOps.exif_transpose(Image.open(path))
            im.thumbnail((size, size))
            buf = io.BytesIO()
            im.convert("RGBA").save(buf, "PNG")
            loader = GdkPixbuf.PixbufLoader()
            loader.write(buf.getvalue())
            loader.close()
            img = Gtk.Image.new_from_pixbuf(loader.get_pixbuf())
            img.set_pixel_size(size)
            return img
        except Exception:
            return self.svg(path, size)

    def qr(self, text, size=260):
        """A QR code for `text` (needs the python `segno` package; without it a text note). Dark modules on whichever of
        bg/fg is lighter, so a phone camera reads it in any theme."""
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)
        state = {"rows": None}

        def set_text(t):
            try:
                import segno
                state["rows"] = [list(r) for r in segno.make(t, error="m", micro=False).matrix]
            except Exception:                                   # no segno, or the text does not fit
                state["rows"] = None
            area.queue_draw()

        def draw(w, cr):
            rows = state["rows"]
            ww = w.get_allocated_width()
            lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            a, b = self.rgb("bg"), self.rgb("fg")
            light, dark = (a, b) if lum(a) > lum(b) else (b, a)
            r = 18

            def rounded(inset=0.0):
                cr.new_sub_path()
                cr.arc(r, r, r - inset, 3.1416, 4.7124)
                cr.arc(ww - r, r, r - inset, 4.7124, 0)
                cr.arc(ww - r, ww - r, r - inset, 0, 1.5708)
                cr.arc(r, ww - r, r - inset, 1.5708, 3.1416)
                cr.close_path()
            if not rows:                                         # no segno / text too long: a quiet placeholder, not a blank tile
                fg = self.rgb("fg")
                rounded(0.5)
                cr.set_source_rgba(*fg, 0.04)
                cr.fill_preserve()
                cr.set_source_rgba(*fg, 0.18)
                cr.set_line_width(1)
                cr.set_dash([4, 4])
                cr.stroke()
                cr.set_dash([])
                cr.set_source_rgba(*self.rgb("dim"), 1)
                cr.select_font_face("sans", 0, 1)
                cr.set_font_size(max(11, ww * 0.12))
                ext = cr.text_extents("QR")
                cr.move_to((ww - ext.width) / 2 - ext.x_bearing, (ww - ext.height) / 2 - ext.y_bearing)
                cr.show_text("QR")
                return False
            cr.set_source_rgb(*light)
            rounded()
            cr.fill()
            n = len(rows) + 4                                    # quiet zone of two modules
            m = ww / n
            cr.set_source_rgb(*dark)
            for y, row in enumerate(rows):
                for x, v in enumerate(row):
                    if v:
                        cr.rectangle((x + 2) * m, (y + 2) * m, m + 0.5, m + 0.5)
            cr.fill()
            return False
        area.connect("draw", draw)
        area.set_text = set_text
        set_text(text)
        self.on_change(lambda _k=None: area.queue_draw(), area)
        return area

    def _glass_redraw(self):
        for w in list(getattr(self, "_glass_widgets", [])):
            try:
                w.queue_draw()
            except Exception:                                    # destroyed
                self._glass_widgets.remove(w)

    def glass(self, widget, radius=22, strong=False):
        """Make `widget` (any container) a frosted-glass pane: the blurred wallpaper of the nearest `backdrop()` shows
        through, under a tint, a soft top light and a hairline edge. A `accent` style class on it lights an accent ring (a
        cursor). Without a backdrop it is a plain translucent panel. Returns the widget."""
        if not hasattr(self, "_glass_widgets"):
            self._glass_widgets = []
        self._glass_widgets.append(widget)
        widget.connect("destroy", lambda w: w in self._glass_widgets and self._glass_widgets.remove(w))
        widget.get_style_context().add_class("gk-glass")

        def pane(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            if ww < 4 or hh < 4:
                return False
            rad = min(radius, ww / 2, hh / 2)
            self._round_rect(cr, 0, 0, ww, hh, rad)
            cr.save()
            cr.clip_preserve()
            src = getattr(self, "_glass_src", None)
            pos = w.translate_coordinates(src, 0, 0) if src is not None and src.get_realized() else None
            if pos is not None and self.t.get("glass", 40) > 0:
                bl = src.blurred(src.get_allocated_width(), src.get_allocated_height())
                cr.set_source_surface(bl, -pos[0], -pos[1])
                cr.paint()
            r, g, b = self.rgb("panel")
            tint = self.t.get("glass", 40) / 100 * (1.3 if strong else 1.0)
            cr.set_source_rgba(r, g, b, min(0.92, tint if pos is not None else 0.7))
            cr.paint()
            lit = w.get_style_context().has_class("accent")
            if lit:
                ar, ag, ab = self.rgb("accent")
                cr.set_source_rgba(ar, ag, ab, 0.16)
                cr.paint()
            lg = cairo.LinearGradient(0, 0, 0, hh)                # soft light from above
            lg.add_color_stop_rgba(0, 1, 1, 1, 0.10 * self.t.get("gloss", 60) / 60)
            lg.add_color_stop_rgba(0.45, 1, 1, 1, 0.0)
            cr.set_source(lg)
            cr.paint()
            cr.restore()
            cr.set_line_width(1.5 if lit else 1.0)                # hairline edge
            if lit:
                cr.set_source_rgba(*self.rgb("accent"), 0.9)
            else:
                cr.set_source_rgba(1, 1, 1, 0.16)
            self._round_rect(cr, 0, 0, ww, hh, rad)
            cr.stroke()
            return False
        widget.connect("draw", pane)
        return widget

    def pane(self, child, pad=24, radius=26, strong=False):
        """A padded glass panel around `child`."""
        box = Gtk.Box()
        for side in ("start", "end", "top", "bottom"):
            getattr(box, "set_margin_" + side)(pad)
        box.pack_start(child, True, True, 0)
        outer = Gtk.Box()
        outer.pack_start(box, True, True, 0)
        return self.glass(outer, radius, strong)

    def backdrop(self, path, dim=0.5, glow=False):
        """A full-size picture behind a window's content (put it in a Gtk.Overlay): scaled to cover, centred, under a
        scrim of the panel colour (`dim` 0-1) so text stays readable. No path, or an unreadable file: the plain panel.
        `.set_image(path, fade=True)` swaps the picture (crossfading when `fade`).
        glow=True adds soft coloured light that drifts slowly; `.aim(x, y, role)` glides the main light to a spot
        (fractions of the area) in a palette colour. The flattened picture is cached, the light drawn at low
        resolution, so the animation stays cheap on a CPU-rendered surface."""
        area = Gtk.DrawingArea()
        state = {"pb": None, "path": None, "prev": None, "mix": 1.0, "x": 0.5, "y": 0.5, "c": None, "t": 0.0, "last": 0}
        cache = {}
        self._glass_src = area

        def flat(ww, hh):
            """The picture covering the area, under the scrim, as one surface."""
            if cache.get("size") != (ww, hh):
                cache.clear()
                cache["size"] = (ww, hh)
                pb = state["pb"]
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ww, hh)
                c = cairo.Context(surf)
                if pb is not None:
                    k = max(ww / pb.get_width(), hh / pb.get_height())
                    img = pb.scale_simple(max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k)),
                                          GdkPixbuf.InterpType.BILINEAR)
                    Gdk.cairo_set_source_pixbuf(c, img, (ww - img.get_width()) / 2, (hh - img.get_height()) / 2)
                    c.paint()
                r, g, b = self.rgb("bg")
                c.set_source_rgba(r, g, b, dim if pb is not None else 1.0)
                c.paint()
                cache["flat"] = surf
            return cache["flat"]

        def blurred(ww, hh):
            """The picture, heavily blurred, covering the area: what a frosted panel shows through itself."""
            if cache.get("bsize") != (ww, hh):
                cache["bsize"] = (ww, hh)
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ww, hh)
                c = cairo.Context(surf)
                pb = state["pb"]
                if pb is not None:
                    k = max(ww / pb.get_width(), hh / pb.get_height())
                    f = 14                                                # blur radius: shrink 14x, scale back up smooth
                    sw, sh = max(1, int(pb.get_width() * k / f)), max(1, int(pb.get_height() * k / f))
                    small = pb.scale_simple(sw, sh, GdkPixbuf.InterpType.HYPER)
                    c.translate((ww - sw * f) / 2, (hh - sh * f) / 2)
                    c.scale(f, f)
                    Gdk.cairo_set_source_pixbuf(c, small, 0, 0)
                    c.get_source().set_filter(cairo.FILTER_BILINEAR)
                    c.paint()
                    c.identity_matrix()
                r, g, b = self.rgb("bg")
                c.set_source_rgba(r, g, b, dim * 0.7 if pb is not None else 1.0)
                c.paint()
                cache["blur"] = surf
            return cache["blur"]
        area.blurred = blurred

        def set_image(path, fade=False):
            if path == state["path"] and state["pb"] is not None:
                return
            state["prev"] = cache.get("flat") if fade else None
            state["path"] = path
            try:
                state["pb"] = GdkPixbuf.Pixbuf.new_from_file(path) if path else None
            except (GLib.Error, OSError):
                state["pb"] = None
            cache.pop("size", None)
            cache.pop("bsize", None)
            self._glass_redraw()
            if state["prev"] is not None:
                state["mix"] = 0.0

                def step(v):
                    state["mix"] = v
                    area.queue_draw()
                self.tween(area, 0.0, 1.0, 420, step, key="_gk_bd")
            else:
                state["mix"] = 1.0
            area.queue_draw()

        def draw_glow(cr, ww, hh):
            sc = 8                                                # drawn at 1/8 size, scaled up smooth
            sw, sh = max(1, ww // sc), max(1, hh // sc)
            if cache.get("gsize") != (sw, sh):
                cache["gsize"] = (sw, sh)
                cache["gsurf"] = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
            surf = cache["gsurf"]
            c = cairo.Context(surf)
            c.set_operator(cairo.OPERATOR_CLEAR)
            c.paint()
            c.set_operator(cairo.OPERATOR_OVER)
            r, g, b = state["c"] or self.rgb("accent")
            t, big = state["t"], max(sw, sh)
            for bx, by, rad, a, col in (
                    (state["x"], state["y"], 0.62, 0.30, (r, g, b)),
                    (0.5 + 0.30 * math.sin(t * 0.21), 0.55 + 0.20 * math.cos(t * 0.17), 0.55, 0.12, (r, g, b)),
                    (0.5 + 0.35 * math.cos(t * 0.13 + 1.0), 0.25 + 0.20 * math.sin(t * 0.19), 0.45, 0.10, self.rgb("accent2"))):
                gr = cairo.RadialGradient(bx * sw, by * sh, 0, bx * sw, by * sh, rad * big)
                gr.add_color_stop_rgba(0, col[0], col[1], col[2], a)
                gr.add_color_stop_rgba(1, col[0], col[1], col[2], 0.0)
                c.set_source(gr)
                c.paint()
            cr.save()
            cr.scale(ww / sw, hh / sh)
            cr.set_source_surface(surf, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_BILINEAR)
            cr.paint()
            cr.restore()

        def draw(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            cur = flat(ww, hh)
            prev = state["prev"] if state["mix"] < 1.0 else None
            if prev is not None:
                cr.set_source_surface(prev, 0, 0)
                cr.paint()
            cr.set_source_surface(cur, 0, 0)
            cr.paint_with_alpha(state["mix"] if prev is not None else 1.0)
            if glow:
                draw_glow(cr, ww, hh)
            return False
        area.connect("draw", draw)
        area.connect("style-updated", lambda *a: (cache.pop("size", None), cache.pop("bsize", None), area.queue_draw()))
        self.on_change(lambda _k=None: (cache.pop("size", None), cache.pop("bsize", None), area.queue_draw(), self._glass_redraw()), area)

        if glow:
            def tick(w, clock):
                now = clock.get_frame_time()
                if now - state["last"] > 40000:                   # 25 fps is plenty for a slow glow
                    state["last"] = now
                    state["t"] = now / 1e6
                    area.queue_draw()
                return True
            area.add_tick_callback(tick)

            def aim(x, y, role):
                x0, y0, c0, c1 = state["x"], state["y"], state["c"] or self.rgb("accent"), self.rgb(role)

                def step(v):
                    state["x"], state["y"] = x0 + (x - x0) * v, y0 + (y - y0) * v
                    state["c"] = tuple(a + (b - a) * v for a, b in zip(c0, c1))
                self.tween(area, 0.0, 1.0, 520, step, key="_gk_am")
            area.aim = aim
        area.set_image = set_image
        set_image(path)
        return area

    def badge(self, text, kind=""):
        lb = self.label(str(text), "gk-badge " + kind, 0.5)
        lb.set_valign(Gtk.Align.CENTER)
        return lb

    def skeleton(self, width=160, height=14):
        """A pulsing placeholder bar for content that is still loading."""
        b = Gtk.Box()
        b.get_style_context().add_class("gk-skeleton")
        b.set_size_request(width, height)
        b.set_halign(Gtk.Align.START)
        t0 = [None]

        def tick(w, clock):
            import math
            now = clock.get_frame_time()
            t0[0] = now if t0[0] is None else t0[0]
            w.set_opacity(0.55 + 0.45 * math.sin((now - t0[0]) / 1e6 * 3.0) ** 2)
            return True
        if self.t["animSpeed"] > 0:
            b.add_tick_callback(tick)
        return b
