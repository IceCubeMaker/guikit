"""Content blocks: accordions, ratings, tables, timelines, notices, notifications, OSD."""
from ..base import GLib, GdkPixbuf, Gtk, Pango, math, os


class _Content:
    def accordion(self, title, child, open_=False):
        """A collapsible section: click the title to fold. .toggle(bool)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-accordion")
        head = Gtk.Button()
        head.set_can_focus(False)
        head.get_style_context().add_class("gk-accordion-head")
        hb = Gtk.Box(spacing=8)
        hb.pack_start(self.label(title, "gk-name"), True, True, 0)
        arrow = self.label("▾" if open_ else "▸", "gk-dim", 0.5)
        hb.pack_end(arrow, False, False, 0)
        head.add(hb)
        body = Gtk.Box()
        body.get_style_context().add_class("gk-accordion-body")
        body.pack_start(child, True, True, 0)
        box.pack_start(head, False, False, 0)
        revealer = Gtk.Revealer()
        revealer.set_transition_duration(int(self.ms(self.t["slideMs"] * 0.6)))
        revealer.add(body)
        revealer.set_reveal_child(open_)
        box.pack_start(revealer, False, False, 0)

        def toggle(v=None):
            v = (not revealer.get_reveal_child()) if v is None else v
            revealer.set_reveal_child(v)
            arrow.set_text("▾" if v else "▸")
        head.connect("clicked", lambda b: toggle())
        box.toggle = toggle
        box.show_all()
        return box

    def stepper(self, steps, current=0):
        """A wizard progress line: numbered dots joined by lines. .set(index)."""
        box = Gtk.Box(spacing=8)
        dots, labs, lines = [], [], []

        def set_(cur):
            for i, (d, lb) in enumerate(zip(dots, labs)):
                dctx, lctx = d.get_style_context(), lb.get_style_context()
                for c in ("done", "current"):
                    dctx.remove_class(c)
                    lctx.remove_class(c)
                if i < cur:
                    dctx.add_class("done")
                    d.set_text("✓")
                else:
                    d.set_text(str(i + 1))
                    if i == cur:
                        dctx.add_class("current")
                        lctx.add_class("current")
            for i, ln in enumerate(lines):
                (ln.get_style_context().add_class if i < cur else ln.get_style_context().remove_class)("done")
        for i, name in enumerate(steps):
            d = self.label(str(i + 1), "gk-step", 0.5)
            d.set_valign(Gtk.Align.CENTER)
            lb = self.label(name, "gk-step-label")
            dots.append(d)
            labs.append(lb)
            box.pack_start(d, False, False, 0)
            box.pack_start(lb, False, False, 0)
            if i < len(steps) - 1:
                ln = Gtk.Box()
                ln.get_style_context().add_class("gk-step-line")
                ln.set_valign(Gtk.Align.CENTER)
                ln.set_size_request(28, 2)
                lines.append(ln)
                box.pack_start(ln, True, True, 0)
        box.set = set_
        set_(current)
        return box

    def rating(self, value=0, cb=None, n=5):
        """Star rating. cb(value). .set(v) silently."""
        box = Gtk.Box(spacing=0)
        stars = []

        def paint(v):
            for i, s_ in enumerate(stars):
                (s_.get_style_context().add_class if i < v else s_.get_style_context().remove_class)("on")
        for i in range(n):
            b = Gtk.Button(label="★")
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-star")
            b.connect("clicked", lambda _b, i=i: (paint(i + 1), cb(i + 1) if cb else None))
            stars.append(b)
            box.pack_start(b, False, False, 0)
        paint(value)
        box.set = paint
        return box

    def pagination(self, pages, current, cb):
        """‹ 1 2 3 › page buttons. cb(page index from 1). .set(n) silently."""
        box = Gtk.Box(spacing=2)
        btns = {}
        st = {"cur": current}

        def mark(n):
            st["cur"] = n
            for k, b in btns.items():
                (b.get_style_context().add_class if k == n else b.get_style_context().remove_class)("active")

        def go(n):
            n = max(1, min(pages, n))
            mark(n)
            cb(n)
        for lab, fn in (("‹", lambda: go(st["cur"] - 1)),):
            b = Gtk.Button(label=lab)
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-page")
            b.connect("clicked", lambda _b, fn=fn: fn())
            box.pack_start(b, False, False, 0)
        for n in range(1, pages + 1):
            b = Gtk.Button(label=str(n))
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-page")
            b.connect("clicked", lambda _b, n=n: go(n))
            btns[n] = b
            box.pack_start(b, False, False, 0)
        nb = Gtk.Button(label="›")
        nb.set_can_focus(False)
        nb.get_style_context().add_class("gk-page")
        nb.connect("clicked", lambda _b: go(st["cur"] + 1))
        box.pack_start(nb, False, False, 0)
        mark(current)
        box.set = mark
        return box

    def kv(self, pairs):
        """Key / value list: dim keys left, values right. pairs: [(key, value)] (value str or widget)."""
        g = Gtk.Grid(column_spacing=self.t["pad"], row_spacing=6)
        for i, (k, v) in enumerate(pairs):
            g.attach(self.label(k, "gk-kv-key"), 0, i, 1, 1)
            w = v if isinstance(v, Gtk.Widget) else self.label(str(v), "gk-kv-val")
            w.set_halign(Gtk.Align.START)
            g.attach(w, 1, i, 1, 1)
        return g

    def table(self, columns, rows, numeric=()):
        """A simple data table: header row + zebra rows. columns: [str]; rows: [[cell]]; numeric: column indexes right-aligned."""
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class("gk-table")
        g = Gtk.Grid()
        for c, name in enumerate(columns):
            h = self.label(name.upper(), "gk-table-head", 1.0 if c in numeric else 0.0)
            h.set_hexpand(True)
            g.attach(h, c, 0, 1, 1)
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                w = cell if isinstance(cell, Gtk.Widget) else self.label(str(cell), "gk-table-cell" + (" num" if c in numeric else "") + (" alt" if r % 2 else ""),
                                                                           1.0 if c in numeric else 0.0)
                if isinstance(cell, Gtk.Widget):
                    w.get_style_context().add_class("gk-table-cell")
                g.attach(w, c, r + 1, 1, 1)
        outer.pack_start(g, False, False, 0)
        return outer

    def bar_chart(self, values, labels=(), height=120, width=320, role="accent"):
        """Vertical bars (cairo, redrawn live). .set(values)."""
        da = Gtk.DrawingArea()
        da.set_size_request(width, height)
        st = {"v": list(values)}

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            vs = st["v"]
            if not vs:
                return False
            top = max(max(vs), 1e-9)
            lab_h = 16 if labels else 0
            n = len(vs)
            gap = 8
            bw = max((W - gap * (n - 1)) / n, 2)
            r, g_, b = self.rgb(role)
            fr, fg_, fb = self.rgb("fg")
            for i, v in enumerate(vs):
                h = (H - lab_h - 4) * v / top
                x = i * (bw + gap)
                y = H - lab_h - h
                rad = min(bw / 2, self.t["rowRadius"] / 2, 8)
                cr.new_sub_path()
                cr.arc(x + bw - rad, y + rad, rad, -math.pi / 2, 0)
                cr.line_to(x + bw, H - lab_h)
                cr.line_to(x, H - lab_h)
                cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
                cr.close_path()
                cr.set_source_rgba(r, g_, b, 0.45 + 0.55 * v / top)
                cr.fill()
                if labels and i < len(labels):
                    cr.set_source_rgba(fr, fg_, fb, 0.55)
                    cr.set_font_size(10)
                    ext = cr.text_extents(str(labels[i]))
                    cr.move_to(x + (bw - ext.width) / 2, H - 3)
                    cr.show_text(str(labels[i]))
            return False
        da.connect("draw", draw)
        da.set = lambda v: (st.update(v=list(v)), da.queue_draw())
        return da

    def timeline(self, events):
        """Vertical timeline. events: [(when, title, detail)]."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for i, ev in enumerate(events):
            when, title = ev[0], ev[1]
            detail = ev[2] if len(ev) > 2 else ""
            row = Gtk.Box(spacing=12)
            rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            dot = Gtk.Box()
            dot.get_style_context().add_class("gk-timeline-dot")
            dot.set_halign(Gtk.Align.CENTER)
            dot.set_margin_top(5)
            rail.pack_start(dot, False, False, 0)
            if i < len(events) - 1:
                ln = Gtk.Box()
                ln.get_style_context().add_class("gk-timeline-line")
                ln.set_halign(Gtk.Align.CENTER)
                rail.pack_start(ln, True, True, 2)
            row.pack_start(rail, False, False, 0)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            col.set_margin_bottom(10)
            col.pack_start(self.label(when, "gk-caption"), False, False, 0)
            col.pack_start(self.label(title, "gk-name"), False, False, 0)
            if detail:
                col.pack_start(self.label(detail, "gk-sub"), False, False, 0)
            row.pack_start(col, True, True, 0)
            box.pack_start(row, False, False, 0)
        return box

    def notice(self, title, body="", kind="", on_close=None):
        """A toast-card with a coloured edge (kind: '', ok, warn, bad) and an optional close button."""
        row = Gtk.Box(spacing=10)
        row.get_style_context().add_class("gk-notice")
        if kind:
            row.get_style_context().add_class(kind)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.pack_start(self.label(title, "gk-notice-title"), False, False, 0)
        if body:
            lb = self.label(body, "gk-sub")
            lb.set_line_wrap(True)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            col.pack_start(lb, False, False, 0)
        row.pack_start(col, True, True, 0)
        if on_close:
            row.pack_end(self.button("✕", lambda: (on_close(), row.destroy()), "ghost icon sm"), False, False, 0)
        return row

    def notification(self, summary, body="", app="", icon=None, urgency=1, actions=(), on_action=None, on_close=None,
                     progress=None, markup=True, width=380):
        """A desktop notification card (guikit-notifd's popups, also fine inline): icon (a GdkPixbuf, an absolute
        path or an icon name), app name, summary, body (Pango markup; falls back to plain text when it does not
        parse), action buttons [(key, label)] -> on_action(key), progress 0..1 (the `value` hint). urgency 0 low
        (dimmed), 1 normal, 2 critical (error edge). A click on the card calls on_close() (dismiss); .ttl holds
        nothing: timing is the caller's. Returns a Gtk.EventBox."""
        eb = Gtk.EventBox()
        eb.set_size_request(width, -1)
        ctx = eb.get_style_context()
        ctx.add_class("gk-notif")
        ctx.add_class({0: "low", 2: "critical"}.get(urgency, "normal"))
        row = Gtk.Box(spacing=12)
        if icon is not None and icon != "":
            size = 44
            img = None
            try:
                if isinstance(icon, GdkPixbuf.Pixbuf):
                    pb = icon
                elif isinstance(icon, str) and os.path.isabs(icon):
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon, size, size, True)
                else:
                    pb = None
                    img = self.icon(str(icon), size, "dialog-information")
                if pb is not None:
                    if max(pb.get_width(), pb.get_height()) > size:
                        k = size / max(pb.get_width(), pb.get_height())
                        pb = pb.scale_simple(max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k)),
                                             GdkPixbuf.InterpType.BILINEAR)
                    img = Gtk.Image.new_from_pixbuf(pb)
            except (GLib.Error, ValueError):
                img = None
            if img is not None:
                img.set_valign(Gtk.Align.START)
                img.get_style_context().add_class("gk-notif-icon")
                row.pack_start(img, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        if app:
            col.pack_start(self.label(app, "gk-notif-app"), False, False, 0)
        sm = self.label(summary or app or "", "gk-notif-summary")
        sm.set_line_wrap(True)
        sm.set_ellipsize(Pango.EllipsizeMode.NONE)
        col.pack_start(sm, False, False, 0)
        if body:
            lb = self.label("", "gk-notif-body")
            ok = False
            if markup:
                try:
                    Pango.parse_markup(body, -1, "\0")
                    lb.set_markup(body)
                    ok = True
                except GLib.Error:
                    pass
            if not ok:
                lb.set_text(body)
            lb.set_line_wrap(True)
            lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_lines(6)
            col.pack_start(lb, False, False, 0)
        if progress is not None:
            col.pack_start(self.meter(progress), False, False, 4)
        acts = [(k, lbl) for k, lbl in actions if k != "default"]
        if acts:
            bar = Gtk.Box(spacing=6)
            bar.set_margin_top(6)
            for k, lbl in acts[:3]:
                bar.pack_start(self.button(lbl or k, lambda k=k: on_action and on_action(k), "tonal sm"), True, True, 0)
            col.pack_start(bar, False, False, 0)
        row.pack_start(col, True, True, 0)
        for side, px in (("top", 12), ("bottom", 12), ("start", 14), ("end", 14)):    # an EventBox ignores CSS padding
            getattr(row, "set_margin_" + side)(px)
        eb.add(row)
        default = any(k == "default" for k, _l in actions)

        def click(_w, ev):
            if ev.button == 1 and default and on_action:
                on_action("default")
            elif ev.button in (1, 3) and on_close:
                on_close()
            return True
        eb.connect("button-release-event", click)
        self.hand(eb, "rowHandCursor")
        return eb

    def osd(self, icon="audio-volume-high-symbolic", value=0.0, text=None):
        """An on-screen display pill (volume, brightness): icon, level bar, value. .set(icon, value, text=None,
        muted=False) updates it in place (text defaults to the percentage)."""
        box = Gtk.Box(spacing=12)
        ctx = box.get_style_context()
        ctx.add_class("gk-osd")
        img = Gtk.Image()
        img.get_style_context().add_class("gk-osd-icon")
        bar = self.meter(value)
        bar.set_valign(Gtk.Align.CENTER)
        val = self.label("", "gk-osd-value", 1.0)
        box.pack_start(img, False, False, 0)
        box.pack_start(bar, True, True, 0)
        box.pack_start(val, False, False, 0)

        def set_(icon, value, text=None, muted=False):
            img.set_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            img.set_pixel_size(22)
            v = max(0.0, min(1.0, value))
            bar.set(v)
            val.set_text(text if text is not None else f"{round(v * 100)}%")
            (ctx.add_class if muted else ctx.remove_class)("muted")
        box.set = set_
        set_(icon, value, text)
        return box

    def link(self, text, cb=None):
        """An inline text link button."""
        b = Gtk.Button(label=text)
        b.set_can_focus(False)
        b.get_style_context().add_class("gk-link")
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_halign(Gtk.Align.START)
        if cb:
            b.connect("clicked", lambda _b: cb())
        return b

    def bubble(self, child=None, mine=False):
        """A chat message: a soft rounded box (your own messages tinted with the accent, `.error` class for failed
        ones). Content goes in `.inner` (a vertical box); returns the box."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        b.get_style_context().add_class("gk-bubble")
        if mine:
            b.get_style_context().add_class("mine")
        b.inner = b
        if child is not None:
            b.pack_start(child, False, False, 0)
        self.row_enter(b, "rowEnter", "rowEnterMs")
        return b

    def code_block(self, text, lang=None):
        """A monospace block. Pass `lang` ('python', 'bash', ...) to highlight it with Pygments in palette
        colours; without Pygments (or a language) it is plain escaped text."""
        lb = self.label("", "gk-code", markup=True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        lb.set_line_wrap(bool(self.t["codeWrap"]))
        lb.set_selectable(bool(self.t["codeSelectable"]))
        lb.set_can_focus(False)
        lb.set_markup(self._mark(text, lang))
        lb.select_region(0, 0)
        return lb

    def _mark(self, text, lang=None):
        """Pango markup for code: escaped, and coloured from the palette when Pygments knows the language."""
        plain = GLib.markup_escape_text(text)
        if not lang:
            return plain
        try:
            from pygments import lex
            from pygments.lexers import get_lexer_by_name
            from pygments.token import Comment, Keyword, Name, Number, Operator, String
        except ImportError:
            return plain
        try:
            tokens = lex(text, get_lexer_by_name(lang))
        except Exception:                                  # unknown language: plain
            return plain
        roles = ((Comment, "dim"), (Keyword, "accent"), (String, "ok"), (Number, "peach"),
                 (Name.Function, "link"), (Name.Class, "teal"), (Name.Decorator, "peach"),
                 (Name.Builtin, "info"), (Operator, "sub"))
        out = []
        for ttype, val in tokens:
            role = next((r for t, r in roles if ttype in t), None)
            esc_val = GLib.markup_escape_text(val)
            out.append(f'<span foreground="#{self.c[role]}">{esc_val}</span>' if role else esc_val)
        return "".join(out)

    def kanban(self, columns, on_move=None):
        """A board of columns of cards: columns = [(title, [(key, card)])]. Drag a card to another column
        (or call .move(key, col)); on_move(key, from_col, to_col)."""
        from ..base import Gdk
        board = Gtk.Box(spacing=10, homogeneous=True)
        board.get_style_context().add_class("gk-kanban")
        bodies, where, cards = [], {}, {}

        def move(key, to):
            if key not in cards or to == where.get(key):
                return
            widget = cards[key]
            src = where.get(key)
            parent = widget.get_parent()
            if parent is not None:
                parent.remove(widget)
            bodies[to].pack_start(widget, False, False, 0)
            where[key] = to
            if on_move:
                on_move(key, src, to)

        for ci, (title, items) in enumerate(columns):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            col.get_style_context().add_class("gk-kanban-col")
            head = self.label(title.upper(), "gk-section")
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            body.get_style_context().add_class("gk-kanban-body")
            body.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/plain", 0, 0)], Gdk.DragAction.MOVE)
            body.connect("drag-data-received", lambda _w, _c, _x, _y, data, _i, _t, to=ci: move(data.get_text(), to))
            for key, card in items:
                eb = Gtk.EventBox()
                eb.get_style_context().add_class("gk-kanban-card")
                eb.add(card)
                eb.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [Gtk.TargetEntry.new("text/plain", 0, 0)],
                                   Gdk.DragAction.MOVE)
                eb.connect("drag-data-get", lambda _w, _c, data, _i, _t, k=key: data.set_text(str(k)))
                cards[key] = eb
                where[key] = ci
                body.pack_start(eb, False, False, 0)
            col.pack_start(head, False, False, 0)
            col.pack_start(body, True, True, 0)
            bodies.append(body)
            board.pack_start(col, True, True, 0)
        board.move = move
        board.card = lambda key: cards.get(key)
        return board
