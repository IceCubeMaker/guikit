"""The basic control set: buttons, labels, fields, headers, rows, lists, search, chips."""
from ..base import GLib, GdkPixbuf, Gdk, Gtk, Pango, os
from ..proc import sh
from ..css.base import CHIP_ROLES
from ..util import accel, esc


class _Controls:
    def button(self, label, cb=None, kind=""):
        b = Gtk.Button(label=label)
        b.set_can_focus(getattr(self, "_pad", False))   # mouse-first, except in a pad_ui window (A presses it)
        ctx = b.get_style_context()
        ctx.add_class("gk-button")
        for k in kind.split():
            ctx.add_class(k)
        self.sfx_button(b)
        self.hand(b, "btnHandCursor")
        b.connect("clicked", self.ripple)
        if cb:
            last = [0.0]

            def clicked(_b):
                import time
                gap = self.t["btnDebounce"]
                if gap:
                    now = time.monotonic() * 1000
                    if now - last[0] < gap:
                        return
                    last[0] = now
                cb()
            b.connect("clicked", clicked)
        return b

    def label(self, text="", cls="", xalign=0.0, markup=False):
        lb = Gtk.Label(xalign=xalign)
        (lb.set_markup if markup else lb.set_text)(text)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE if ("gk-title" in cls or len(text) <= 3) else Pango.EllipsizeMode.END)
        for k in cls.split():
            lb.get_style_context().add_class(k)
        return lb

    def chip(self, text, kind=""):
        """A pill label. kind: '', ok, warn, bad, info, off, or any palette role in CHIP_ROLES ("peach", "teal", ...)."""
        kind = " ".join("r-" + k if k in CHIP_ROLES else k for k in kind.split())
        lb = self.label(text, "gk-chip " + kind, 0.5)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        lb.set_valign(Gtk.Align.CENTER)
        return lb

    def section(self, text):
        return self.label(text.upper() if self.t["sectionCaps"] else text, "gk-section")

    def slider(self, lo, hi, value, cb, step=1, marks=None):
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        s.set_draw_value(False)
        s.set_value(value)
        s.set_hexpand(True)
        if marks:
            for m in marks:
                if isinstance(m, (tuple, list)):
                    s.add_mark(m[0], Gtk.PositionType.BOTTOM, esc(str(m[1])) if m[1] is not None else None)
                else:
                    s.add_mark(m, Gtk.PositionType.BOTTOM, None)
        s.hid = s.connect("value-changed", lambda w: (self.sfx("Slide", w) if w.has_focus() else None, cb(w.get_value())))
        s.connect("scroll-event", self._slider_wheel)
        return s

    def date_picker(self, date=None, cb=None):
        """A styled month calendar with a Today link; prev/next month (and the year menu) are Gtk.Calendar's own.
        .get_date() returns datetime.date; .set_date(d)."""
        import datetime
        today = datetime.date.today()
        date = date or today
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.token("gap"))
        box.get_style_context().add_class("gk-calendar")
        today_btn = self.button("Today", None, "ghost")
        today_btn.set_halign(Gtk.Align.END)
        today_btn.get_style_context().add_class("gk-calendar-today")
        cal = Gtk.Calendar()
        cal.get_style_context().add_class("gk-calendar-grid")

        def get_date():
            y, m, d = cal.get_date()
            return datetime.date(y, m + 1, d)

        def set_date(d, notify=False):
            cal.handler_block_by_func(day_selected)     # moving the selection is not a click
            cal.select_month(d.month - 1, d.year)
            cal.select_day(d.day)
            cal.handler_unblock_by_func(day_selected)
            if notify and cb:
                cb(d)

        def day_selected(_cal):
            if cb:
                cb(get_date())

        cal.connect("day-selected", day_selected)
        today_btn.connect("clicked", lambda _b: set_date(today, notify=True))
        set_date(date)
        box.pack_start(today_btn, False, False, 0)
        box.pack_start(cal, True, True, 0)
        box.get_date, box.set_date = get_date, set_date
        return box

    def _slider_wheel(self, w, e):
        if self.t["sliderWheel"]:
            return False
        sw = w.get_ancestor(Gtk.ScrolledWindow)
        if sw is not None:
            Gtk.propagate_event(sw, e)       # off: the wheel scrolls the page instead of moving the slider
        return True

    def switch(self, active, cb):
        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda w, _p: (self.sfx("Toggle", w), self.ripple(w, "toggleRipple"), cb(w.get_active())))
        return sw

    def toast(self):
        """A one-line status label at the bottom of a window; call .say(text, kind) on it."""
        lb = self.label("", "gk-toast")

        def say(text, kind=""):
            ctx = lb.get_style_context()
            for k in ("bad", "busy"):
                ctx.remove_class(k)
            if kind:
                ctx.add_class(kind)
            lb.set_text(text)
            lb.set_visible(bool(text))
            self._autohide(lb, text, "toastHideS", say)
        lb.say = say
        lb.set_no_show_all(True)
        return lb

    def scrolled(self, child, min_h=300, max_h=520):
        """A vertical scroller that is as tall as its content, up to max_h (then it scrolls)."""
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(min_h)
        sw.set_max_content_height(max_h)
        sw.set_propagate_natural_height(True)
        sw.set_kinetic_scrolling(bool(self.t["kineticScroll"]))
        sw.add(child)
        return sw

    def split(self, a, b, pos=280, vertical=False):
        """A styled Gtk.Paned. Returns the paned."""
        p = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL)
        p.get_style_context().add_class("gk-split")
        p.set_wide_handle(False)                                 # a hairline; the grab area stays wider than it looks
        p.pack1(a, False, False)
        p.pack2(b, True, True)
        p.set_position(pos)
        return p

    def header(self, title, sub="", *right):
        """The standard window header: title (+ dim subtitle) on the left, actions on the right, then a divider."""
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        row = Gtk.Box(spacing=8)
        row.get_style_context().add_class("gk-header")
        row.pack_start(self.label(title, "gk-title"), False, False, 0)
        sl = self.label(sub, "gk-header-sub")
        sl.set_valign(Gtk.Align.END)
        sl.set_margin_bottom(3)
        sl.set_margin_start(4)
        row.pack_start(sl, True, True, 0)
        wrap.sub = sl
        for w in reversed(right):
            row.pack_end(w, False, False, 0)
        wrap.pack_start(row, False, False, 0)
        div = Gtk.Box()
        div.get_style_context().add_class("gk-divider")
        wrap.pack_start(div, False, False, 0)
        wrap.divider = div
        return wrap

    def empty(self, icon, text):
        """A centred empty state: big dim glyph and one line of explanation."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_top(36)
        box.set_margin_bottom(36)
        box.pack_start(self.label(icon, "gk-empty-icon", 0.5), False, False, 0)
        box.pack_start(self.label(text, "gk-empty", 0.5), False, False, 0)
        return box

    def _row_body(self, icon=None, title="", sub="", right=None, markup=False, spacing=0):
        """The inside of row(), list_row() and setting(): an icon, a column with the title and its dim
        subtitle, and an optional widget on the right. Returns (box, title label, sub label)."""
        box = Gtk.Box(spacing=self.t["gap"])
        if icon is not None:
            box.pack_start(icon, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
        col.set_valign(Gtk.Align.CENTER)
        title_lb = self.label(title, markup=markup)
        sub_lb = self.label(sub, "gk-sub")
        col.pack_start(title_lb, False, False, 0)
        if sub:
            col.pack_start(sub_lb, False, False, 0)
        box.pack_start(col, True, True, 0)
        if right is not None:
            box.pack_end(right, False, False, 0)
        return box, title_lb, sub_lb

    def row(self, icon=None, title="", sub="", right=None, sound=True):
        """A list row: icon, title (+ dim subtitle) and an optional widget on the right."""
        eb = Gtk.EventBox()
        eb.get_style_context().add_class("gk-row")
        self.sfx_hover_press(eb, "Pick" if sound else None, "Row")
        self.hand(eb, "rowHandCursor")
        self.row_enter(eb)
        box, eb.title, eb.sub = self._row_body(icon, title, sub, right)
        eb.add(box)
        eb.show_all()
        return eb

    # ── v2 widgets ───────────────────────────────────────────────────────
    def app_window(self, app, title, width, height, app_id=None, *right):
        """A full application window: solid, rounded, undecorated, with its own draggable title bar
        (title on the left, `right` widgets then a close button). `win.box` is the panel; content goes
        below `win.titlebar`. Double-click the bar to maximise."""
        win = Gtk.ApplicationWindow(application=app)
        win.get_style_context().add_class("guikit")
        win.set_title(title)
        win.set_decorated(False)
        win.set_default_size(width, height)
        win.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.box.get_style_context().add_class("gk-panel")
        win.add(win.box)
        bar = Gtk.EventBox()
        row = Gtk.Box(spacing=6)
        row.get_style_context().add_class("gk-titlebar")
        bar.add(row)
        win.title_label = self.label(title, "gk-title")
        row.pack_start(win.title_label, False, False, 0)
        win.title_sub = self.label("", "gk-header-sub")
        win.title_sub.set_valign(Gtk.Align.END)
        win.title_sub.set_margin_bottom(3)
        win.title_sub.set_margin_start(6)
        if self.t["titleAlign"]:                           # centred: title + subtitle in the middle, buttons on the right
            mid = Gtk.Box()
            row.remove(win.title_label)                    # out of the row first: a widget with a parent can't be packed
            mid.pack_start(win.title_label, False, False, 0)
            mid.pack_start(win.title_sub, False, False, 0)
            row.set_center_widget(mid)
            row.pack_start(Gtk.Box(), True, True, 0)
        else:
            row.pack_start(win.title_sub, True, True, 0)
        win.connect_after("delete-event", lambda w, _e: self._close_anim(w))
        win.connect_after("key-press-event", lambda w, e: (w.close(), True)[1] if e.keyval == Gdk.KEY_Escape and self.t["windowEsc"] else False)
        close = self.button("✕", win.close, "ghost icon danger")
        for w in right:
            row.pack_start(w, False, False, 0)
        row.pack_start(close, False, False, 0)

        def press(w, e):
            if e.button == 1 and e.type == Gdk.EventType._2BUTTON_PRESS:
                win.unmaximize() if win.is_maximized() else win.maximize()
            elif e.button == 1 and e.type == Gdk.EventType.BUTTON_PRESS:
                win.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
            return False
        bar.connect("button-press-event", press)
        win.titlebar = bar
        win.box.pack_start(bar, False, False, 0)
        win.show_all()
        return win

    def keys(self, win, table):
        """Shortcuts: {"ctrl+f": fn, "esc": fn, ...}. fn() returning False lets the key through
        (typing in an entry etc.); anything else swallows it."""
        parsed = [(accel(k), fn) for k, fn in table.items()]

        def on_key(w, e):
            mods = e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.MOD1_MASK
                              | Gdk.ModifierType.SUPER_MASK)
            kv = Gdk.keyval_to_lower(e.keyval)
            for (k, m), fn in parsed:
                if kv == Gdk.keyval_to_lower(k) and mods == m:
                    return fn() is not False
            return False
        win.connect("key-press-event", on_key)

    def pad_ui(self, win):
        """Make a window controller-navigable even when Steam started it (a Big Picture tile): while it
        is open, gamepad-nav keeps turning the pad into keys (D-pad arrows, A Enter, B Esc, X Tab, Y Space)
        instead of treating it as a game. Marks $XDG_RUNTIME_DIR/gamepad-nav-ui/<pid>; gone on destroy."""
        self._pad = True                        # buttons made from now on take focus
        win.get_style_context().add_class("gk-pad")  # a clear focus ring, readable across a room
        run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        marker = os.path.join(run, "gamepad-nav-ui", str(os.getpid()))
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
        except OSError:
            return

        def drop(*_):
            try:
                os.remove(marker)
            except OSError:
                pass
        win.connect("destroy", drop)

        # D-pad up/down always moves between controls: a focused dropdown or stepper would otherwise
        # take them as "change the value", so walking down a settings page changed every value on the way.
        # Values change with A instead: it opens a dropdown (GTK opens one only on Space / Alt+Down), and
        # left/right leave a stepper's text field for its - / + buttons instead of moving the cursor.
        moves = {Gdk.KEY_Up: Gtk.DirectionType.UP, Gdk.KEY_Down: Gtk.DirectionType.DOWN,
                 Gdk.KEY_Left: Gtk.DirectionType.LEFT, Gdk.KEY_Right: Gtk.DirectionType.RIGHT}

        def owner(w):
            node = w.get_focus()
            while node is not None and node is not w:
                if isinstance(node, (Gtk.ComboBox, Gtk.SpinButton, Gtk.Entry, Gtk.Scale)):
                    return node
                node = node.get_parent()
            return None

        def on_key(w, e):
            ctl = owner(w)
            if ctl is None:
                return False
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(ctl, Gtk.ComboBox):
                ctl.popup()
                return True
            if e.keyval in (Gdk.KEY_Left, Gdk.KEY_Right) and not isinstance(ctl, (Gtk.Entry, Gtk.SpinButton)):
                return False
            if e.keyval in moves:
                w.child_focus(moves[e.keyval])
                return True
            return False
        win.connect("key-press-event", on_key)

    def search(self, placeholder="Search", on_change=None, on_activate=None, glyph="⌕"):
        """A pill-shaped search field (Gtk.SearchEntry: its own magnifier, clear button and Esc). `.entry` is the
        widget; `glyph` still adds a leading label instead of the stock magnifier when one is passed."""
        box = Gtk.Box(spacing=8)
        box.get_style_context().add_class("gk-search")
        if glyph and glyph != "⌕":
            box.pack_start(self.label(glyph, "gk-dim", 0.5), False, False, 0)
        e = Gtk.SearchEntry()
        e.set_placeholder_text(placeholder)
        e.set_hexpand(True)
        box.pack_start(e, True, True, 0)
        box.entry = e
        self.sfx_entry(e)
        ctx = box.get_style_context()
        e.connect("focus-in-event", lambda *_: (ctx.add_class("focused"), False)[1])
        e.connect("focus-out-event", lambda *_: (ctx.remove_class("focused"), False)[1])
        if on_change:
            e.connect("changed", lambda w: on_change(w.get_text()))
        if on_activate:
            e.connect("activate", lambda w: on_activate(w.get_text()))
        return box

    def segmented(self, options, active, cb):
        """A pill of mutually exclusive buttons. options: [(key, label)]; cb(key). .select(key) sets it silently."""
        box = Gtk.Box(spacing=2)
        box.get_style_context().add_class("gk-seg")
        btns = {}

        def select(key):
            for k, b in btns.items():
                (b.get_style_context().add_class if k == key else b.get_style_context().remove_class)("active")
        for key, label in options:
            b = self.sfx_button(Gtk.Button(label=label), "Tab", None)
            b.set_can_focus(False)
            b.connect("clicked", lambda _b, k=key: (select(k), cb(k)))
            b.connect("clicked", lambda w: self.ripple(w, "tabRipple"))
            btns[key] = b
            box.pack_start(b, False, False, 0)
        box.select = select
        select(active)
        return box

    def kbd(self, text):
        return self.label(text, "gk-kbd", 0.5)

    def hints(self, pairs):
        """A footer line of key hints: [("↵", "open"), ("^F", "find")]. Returns the footer box."""
        box = Gtk.Box(spacing=14)
        box.get_style_context().add_class("gk-footer")
        for k, lab in pairs:
            item = Gtk.Box(spacing=6)
            item.pack_start(self.kbd(k), False, False, 0)
            item.pack_start(self.label(lab, "gk-dim"), False, False, 0)
            box.pack_start(item, False, False, 0)
        box.right = self.label("", "gk-dim", 1.0)
        box.pack_end(box.right, True, True, 0)
        return box

    def card(self, child=None, clickable=False):
        eb = Gtk.EventBox()
        ctx = eb.get_style_context()
        ctx.add_class("gk-card")
        if clickable:
            ctx.add_class("clickable")
            self.sfx_hover_press(eb, "Card", None)
            self.hand(eb, "cardHandCursor")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)       # EventBox ignores CSS padding, so pad with margins
        for side, m in (("start", 16), ("end", 16), ("top", 13), ("bottom", 13)):
            getattr(inner, "set_margin_" + side)(m)
        eb.add(inner)
        eb.inner = inner
        self.row_enter(eb, "cardEnter", "cardEnterMs")
        if child is not None:
            inner.pack_start(child, True, True, 0)
        return eb

    def banner(self, text="", kind=""):
        """An inline message box (kind: '', ok, warn, bad). .say(text, kind) updates it; empty hides it."""
        lb = self.label("", "gk-banner")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)

        def say(t, k=""):
            ctx = lb.get_style_context()
            for c in ("ok", "warn", "bad"):
                ctx.remove_class(c)
            if k:
                ctx.add_class(k)
            lb.set_text(t)
            lb.set_visible(bool(t))
        lb.say = lambda t, k="": (say(t, k), self.sfx({"ok": "Ok", "bad": "Bad"}[k], lb) if t and k in ("ok", "bad") else None,
                                  self.banner_motion(lb, k) if t else None, self._autohide(lb, t, "bannerHideS", say))
        lb.set_no_show_all(True)
        say(text, kind)
        return lb

    def spinner(self, active=True):
        sp = Gtk.Spinner()
        sp.set_size_request(16, 16)
        sp.set_valign(Gtk.Align.CENTER)
        if active:
            sp.start()
        return sp

    def divider(self, vertical=False):
        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL)
        return sep

    def sidebar(self, entries, on_pick, follow_focus=False):
        """A rounded side list. entries: [(key, glyph, label)] or ("--", section title). on_pick(key).
        .current(key) marks the active entry; .focus(key) moves keyboard focus to one. Entries take focus
        (arrows / Tab) and Enter or Space picks; follow_focus=True picks as soon as an entry gets focus
        (controller UIs, like Big Picture's menus). Returns the box (put it in a scroller if it can grow)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-side")
        rows = {}
        for ent in entries:
            if ent[0] == "--":
                box.pack_start(self.section(ent[1]), False, False, 0)
                continue
            key, glyph, label = ent
            gl = self.label(glyph, "gk-accent", 0.5)
            gl.set_size_request(22, -1)
            r = self.row(gl, label, sound=False)
            inner = r.get_child()      # an EventBox ignores CSS padding, so the entry height comes from the child's margins
            inner.set_margin_top(self.t["sideItemPad"])
            inner.set_margin_bottom(self.t["sideItemPad"])
            inner.set_margin_start(12)
            inner.set_margin_end(12)
            self.sfx_hover_press(r, "Nav", None)
            r.connect("button-release-event", lambda w, e, k=key: on_pick(k) if e.button == 1 else None)
            r.set_can_focus(True)
            r.connect("key-press-event", lambda w, e, k=key: (on_pick(k), True)[1]
                      if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) else False)
            if follow_focus:
                r.connect("focus-in-event", lambda w, e, k=key: (on_pick(k), False)[1])
            rows[key] = r
            box.pack_start(r, False, False, 0)

        def current(key):
            for k, r in rows.items():
                (r.get_style_context().add_class if k == key else r.get_style_context().remove_class)("current")

        def focus(key):
            if key in rows:
                rows[key].grab_focus()
        box.current, box.focus, box.rows = current, focus, rows
        return box

    def crumbs(self, on_go):
        """A breadcrumb bar for a filesystem path: .set_path(path); on_go(path) when a part is clicked.
        Long paths collapse their leading parts into '…'."""
        box = Gtk.Box(spacing=0)

        def set_path(path, home=os.path.expanduser("~")):
            for c in box.get_children():
                box.remove(c)
            parts, acc = [], ""
            if path == home or path.startswith(home + os.sep):
                parts.append(("~", home))
                acc = home
                rest = path[len(home):].strip(os.sep)
            else:
                parts.append(("/", os.sep))
                rest = path.strip(os.sep)
            for seg in filter(None, rest.split(os.sep)):
                acc = os.path.join(acc or os.sep, seg)
                parts.append((seg, acc))
            if len(parts) > 5:
                parts = parts[:1] + [("…", parts[-4][1])] + parts[-3:]
            for i, (name, full) in enumerate(parts):
                b = Gtk.Button(label=name)
                b.set_can_focus(False)
                b.get_style_context().add_class("gk-crumb")
                if i == len(parts) - 1:
                    b.get_style_context().add_class("last")
                b.connect("clicked", lambda _b, p=full: on_go(p))
                box.pack_start(b, False, False, 0)
                if i < len(parts) - 1:
                    box.pack_start(self.label("›", "gk-crumb-sep", 0.5), False, False, 0)
            box.show_all()
        box.set_path = set_path
        return box

    def icon(self, name, size=None, fallback="text-x-generic"):
        """A themed icon image at the iconSize token (or `size`)."""
        img = Gtk.Image()
        theme = Gtk.IconTheme.get_default()
        img.set_from_icon_name(name if theme.has_icon(name) else fallback, Gtk.IconSize.DIALOG)
        img.set_pixel_size(size or self.t["iconSize"])
        return img

    def svg(self, path, size=None):
        """An image file rendered crisp at `size`: SVG goes through the vector loader, so it scales cleanly
        (falls back to a missing-image icon when the file cannot be read)."""
        size = int(size or self.t["iconSize"] * 2)
        img = Gtk.Image()
        try:
            img.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(path, size, size))
        except (GLib.Error, OSError):
            img.set_from_icon_name("image-missing", Gtk.IconSize.DIALOG)
        img.set_pixel_size(size)
        return img

    def dot(self, source, size=None):
        """A Graphviz diagram: `source` is DOT, laid out by `dot -Tsvg` and drawn crisp at `size`.
        For graphs too big to hand-lay-out (flowgraph) -- call graphs, dependency trees."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "g.dot"), os.path.join(d, "g.svg")
            with open(src, "w") as f:
                f.write(source)
            code, _ = sh("dot", "-Tsvg", "-o", out, src)
            if code == 0 and os.path.exists(out):
                img = self.svg(out, size)
                if img.get_pixbuf() is not None:            # not the fallback icon
                    return img
        return self.label("diagram unavailable", "gk-dim")

    def barcode(self, data, kind="code128", width=240):
        """A 1-D barcode (python-barcode: code128, ean13, ...) as a crisp image; the plain data without it."""
        import tempfile
        try:
            import barcode as bc
            from barcode.writer import SVGWriter
            svg = bc.get_barcode_class(kind)(str(data), writer=SVGWriter()).render()
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "b.svg")
                with open(path, "wb") as f:
                    f.write(svg.getvalue() if hasattr(svg, "getvalue") else svg)
                return self.svg(path, width)
        except Exception:                                   # no python-barcode / unknown symbology
            return self.label(str(data), "gk-mono")

    def file_icon(self, name, is_dir=False, size=None, gicon=None):
        """An Image for a file or folder from its content type (no I/O on the file itself)."""
        import mimetypes
        from gi.repository import Gio
        if gicon is None:
            if is_dir:
                gicon = Gio.ThemedIcon.new_from_names(["folder", "inode-directory"])
            else:
                ctype = Gio.content_type_guess(name, None)[0] or "application/octet-stream"
                gicon = Gio.content_type_get_icon(ctype)
        img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG)
        img.set_pixel_size(size or self.t["iconSize"])
        return img

    def listbox(self, multiple=False, on_activate=None):
        """A Gtk.ListBox with kit styling and keyboard navigation; rows come from list_row()."""
        lb = Gtk.ListBox()
        lb.set_selection_mode(Gtk.SelectionMode.MULTIPLE if multiple else Gtk.SelectionMode.SINGLE)
        lb.set_activate_on_single_click(bool(self.t["rowSingleClick"]))
        lb.connect("row-selected", lambda w, r: self.sfx("Pick", w) if r is not None and w.has_focus() else None)
        if on_activate:
            lb.connect("row-activated", lambda w, r: on_activate(r))
        return lb

    def list_row(self, icon=None, title="", sub="", right=None, markup=False):
        """A Gtk.ListBoxRow built like row(): .title / .sub labels, `.cols` box for extra right-hand columns."""
        r = Gtk.ListBoxRow()
        r.get_style_context().add_class("gk-row")
        self.sfx_hover_press(r, None, "Row")
        self.row_enter(r)
        box, r.title, r.sub = self._row_body(icon, title, sub, right, markup=markup)
        r.title.get_style_context().add_class("gk-name")
        r.add(box)
        r.cols = box
        r.show_all()
        return r
