"""Mobile / touch widgets: breakpoints, a bottom tab bar, bottom sheets, swipe actions and swipe
back, pull-to-refresh, a pager with dots, snackbars, long press and larger hit targets.

Everything is built on Gtk gestures (GestureDrag / GestureSwipe / GestureLongPress) and Revealers,
so there is no dependency beyond GTK itself.  Sizes come from the touchSize / pullThreshold tokens.
"""
from ..base import GLib, Gdk, Gtk, Pango


class _Mobile:
    # ── layout ──────────────────────────────────────────────────────────
    def responsive(self, wide, narrow, at=None):
        """Two layouts in a Gtk.Stack: `narrow` below `at` px of width (default: breakpointCompact), `wide` above."""
        at = at or self.t["breakpointCompact"]
        stack = Gtk.Stack()
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.add_named(wide, "wide")
        stack.add_named(narrow, "narrow")

        def resized(_w, alloc):
            stack.set_visible_child_name("wide" if alloc.width >= at else "narrow")
        stack.connect("size-allocate", resized)
        stack.narrow = lambda: stack.set_visible_child_name("narrow")
        return stack

    def bottom_nav(self, items, active=0, cb=None, on_reselect=None):
        """A touch tab bar: items = [(icon, label)] or [(icon, label, badge)]. .select(i) updates it silently,
        .set_badge(i, text); on_reselect(i) fires when the already-active item is tapped (scroll to top)."""
        cur = [active]
        badges = {}
        bar = Gtk.Box(homogeneous=True)
        bar.get_style_context().add_class("gk-bottomnav")
        bar.set_margin_bottom(self.t["safeBottom"])       # the gesture bar / rounded corner inset
        btns = {}

        def select(i):
            for k, b in btns.items():
                b.get_style_context().add_class("active") if k == i else b.get_style_context().remove_class("active")
        for i, (icon, label) in enumerate(items):
            b = Gtk.Button()
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-bottomnav-item")
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_valign(Gtk.Align.CENTER)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
            img.set_pixel_size(22)
            ov = Gtk.Overlay()
            ov.add(img)
            badge = self.label(str(item[2]) if len(item) > 2 and item[2] else "", "gk-nav-badge")
            badge.set_halign(Gtk.Align.END)
            badge.set_valign(Gtk.Align.START)
            badge.set_no_show_all(True)
            ov.add_overlay(badge)
            col.pack_start(ov, False, False, 0)
            col.pack_start(self.label(label, "gk-caption", 0.5), False, False, 0)
            b.add(col)
            def clicked(_b, k=i):
                if k == cur[0] and on_reselect:
                    on_reselect(k)
                else:
                    select(k)
                    cur[0] = k
                    if cb:
                        cb(k)
            b.connect("clicked", clicked)
            btns[i] = b
            badges[i] = badge
            bar.pack_start(b, True, True, 0)
        def set_badge(i, text):
            b = badges.get(i)
            if b is not None:
                b.set_text(str(text or ""))
                b.set_visible(bool(text))
        bar.select = select
        bar.set_badge = set_badge
        for i, item in enumerate(items):
            if len(item) > 2 and item[2]:
                set_badge(i, item[2])
        select(active)
        return bar

    # ── overlays ────────────────────────────────────────────────────────
    def sheet(self, parent, content, on_close=None):
        """A bottom sheet inside a Gtk.Overlay (`parent`): .open(), .close(); drag the handle down to close."""
        sheet = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sheet.get_style_context().add_class("gk-sheet")
        handle = Gtk.Box()
        handle.set_valign(Gtk.Align.CENTER)
        handle.get_style_context().add_class("gk-sheet-handle")
        head = Gtk.Box()
        head.set_size_request(-1, self.t["touchSize"] // 2)
        head.pack_start(handle, False, False, 0)
        head.set_halign(Gtk.Align.CENTER)
        sheet.pack_start(head, False, False, 0)
        sheet.pack_start(content, True, True, 0)
        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        rev.set_valign(Gtk.Align.END)
        rev.add(sheet)

        def close(*_a):
            rev.set_reveal_child(False)
            if on_close:
                on_close()
        drag = Gtk.GestureDrag.new(rev)
        drag.connect("drag-end", lambda _g, _x, dy: dy > 40 and close())
        scrim = Gtk.EventBox()
        scrim.get_style_context().add_class("gk-scrim")
        scrim.connect("button-press-event", lambda *_: (close(), True)[1])

        def open_():
            scrim.show()
            rev.set_reveal_child(True)
        rev.open = open_
        rev.close = close
        parent.add_overlay(scrim)
        scrim.hide()
        parent.add_overlay(rev)
        rev.show_all()
        return rev

    def snackbar(self, text="", action=None, seconds=None):
        """A floating bar at the bottom: .show(text, action=None) -- action = (label, cb).
        Hides itself after `seconds` (default: the snackbarMs token)."""
        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        rev.set_valign(Gtk.Align.END)
        rev.set_halign(Gtk.Align.CENTER)
        bar = Gtk.Box(spacing=12)
        bar.get_style_context().add_class("gk-snackbar")
        lb = self.label(text, "gk-body")
        bar.pack_start(lb, True, True, 0)
        btn = self.button("", None, "ghost sm")
        bar.pack_end(btn, False, False, 0)
        rev.add(bar)
        st = {"tid": 0, "cb": None}

        def hide():
            st["tid"] = 0
            rev.set_reveal_child(False)
            return False

        def show(t, act=None):
            lb.set_text(t)
            st["cb"] = act[1] if act else None
            btn.set_visible(bool(act))
            if act:
                btn.set_label(act[0])
            rev.set_reveal_child(True)
            if st["tid"]:
                GLib.source_remove(st["tid"])
            st["tid"] = GLib.timeout_add(seconds or self.t["snackbarMs"], hide)
        btn.connect("clicked", lambda _b: (st["cb"] and st["cb"](), hide()))
        rev.show_text = show
        rev.hide_now = hide
        return rev

    # ── paging ──────────────────────────────────────────────────────────
    def pager(self, pages, active=0, cb=None):
        """Swipeable pages with dots: .go(i) (cb(i) on change), swipe or click a dot."""
        stack = Gtk.Stack()
        stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        for i, page in enumerate(pages):
            stack.add_named(page, str(i))
        dots = Gtk.Box(spacing=6)
        dots.set_halign(Gtk.Align.CENTER)
        dots.get_style_context().add_class("gk-pager")
        st = {"i": active}

        def go(i, notify=True):
            i = max(0, min(len(pages) - 1, i))
            st["i"] = i
            stack.set_visible_child_name(str(i))
            for k, d in enumerate(dot_list):
                d.get_style_context().add_class("on") if k == i else d.get_style_context().remove_class("on")
            if notify and cb:
                cb(i)

        dot_list = []
        for i in range(len(pages)):
            d = Gtk.EventBox()
            d.set_size_request(8, 8)                        # an empty event box allocates nothing
            d.get_style_context().add_class("gk-pager-dot")
            d.connect("button-press-event", lambda _w, _e, k=i: (go(k), True)[1])
            dot_list.append(d)
            dots.pack_start(d, False, False, 0)
        swipe = Gtk.GestureDrag.new(stack)
        swipe.connect("drag-end", lambda _g, dx, _dy: go(st["i"] + (-1 if dx > 40 else 1 if dx < -40 else 0)))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(stack, True, True, 0)
        box.pack_start(dots, False, False, 0)
        box.go = go
        go(active, notify=False)
        return box

    # ── gestures ────────────────────────────────────────────────────────
    def swipe_row(self, row, label, cb, kind="danger"):
        """A list row with a swipe action: swipe left (or right for touch) to reveal `label`; cb() runs it."""
        box = Gtk.Box()
        box.get_style_context().add_class("gk-swipe-row")
        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_LEFT)
        act = self.button(label, lambda _b: (rev.set_reveal_child(False), cb()), kind)
        act.get_style_context().add_class("gk-swipe-action")
        rev.add(act)
        box.pack_start(row, True, True, 0)
        box.pack_start(rev, False, False, 0)
        drag = Gtk.GestureDrag.new(row)
        drag.connect("drag-end", lambda _g, dx, _dy: rev.set_reveal_child(dx < -30))
        row.add_events(0)
        return box

    def swipe_back(self, win, cb):
        """Edge swipe from the left closes a view: cb() when the swipe starts in the first 30 px."""
        st = {"x0": None}

        def begin(g, x, y):
            st["x0"] = x
        swipe = Gtk.GestureSwipe.new(win)
        swipe.connect("drag-begin", lambda g, x, y: begin(g, x, y))
        swipe.connect("swipe", lambda _g, dx, dy: (dx > 80 and st["x0"] is not None and st["x0"] < 30) and cb())
        return swipe

    def pull_refresh(self, scrolled, cb, label="Refresh"):
        """Call cb() when the list is pulled down past the pullThreshold token while at the top."""
        adj = scrolled.get_vadjustment()
        st = {"y0": None}

        def begin(_g, _x, y):
            st["y0"] = y if adj is not None and adj.get_value() <= adj.get_lower() + 1 else None

        def end(_g, _dx, dy):
            if st["y0"] is not None and dy > self.t["pullThreshold"]:
                cb()
            st["y0"] = None
        drag = Gtk.GestureDrag.new(scrolled)
        drag.connect("drag-begin", begin)
        drag.connect("drag-end", end)
        return drag

    def long_press(self, w, cb, ms=500):
        """Call cb(x, y) when `w` is pressed and held for `ms` (a timer, not GestureLongPress: that one
        exposes no delay). Moving or releasing cancels it."""
        st = {"tid": 0, "x": 0, "y": 0}

        def cancel(*_a):
            if st["tid"]:
                GLib.source_remove(st["tid"])
                st["tid"] = 0

        def fire():
            st["tid"] = 0
            cb(st["x"], st["y"])
            return False

        def press(_w, ev):
            st["x"], st["y"] = ev.x, ev.y
            cancel()
            st["tid"] = GLib.timeout_add(ms, fire)
            return False
        w.add_events(w.get_events() | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                     | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        w.connect("button-press-event", press)
        w.connect("button-release-event", cancel)
        w.connect("motion-notify-event", cancel)
        w.connect("leave-notify-event", cancel)
        return w

    def hit_slop(self, w, px=None):
        """Give a small control a bigger touch target without changing its look (padding around it)."""
        eb = Gtk.EventBox()
        eb.set_visible_window(False)
        eb.set_border_width(int(px if px is not None else max(0, (self.t["touchSize"] - 24) // 2)))
        eb.add(w)
        eb.connect("button-press-event", lambda _e, ev: (w.emit("button-press-event", ev), True)[1])
        return eb

    # ── size classes & safe areas ───────────────────────────────────────
    def size_class(self, width):
        """'compact', 'medium' or 'expanded' for a window width, using the breakpoint tokens."""
        if width < self.t["breakpointCompact"]:
            return "compact"
        return "medium" if width < self.t["breakpointMedium"] else "expanded"

    def adaptive(self, compact, medium=None, expanded=None):
        """A Gtk.Stack showing the layout for the window's size class. Missing sizes fall back to the
        nearest one (expanded -> medium -> compact), so a phone gets `compact` and a desktop `expanded`."""
        stack = Gtk.Stack()
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stacks = {"compact": compact, "medium": medium or compact, "expanded": expanded or medium or compact}
        for name, w in stacks.items():
            stack.add_named(w, name)

        def resized(_w, alloc):
            stack.set_visible_child_name(self.size_class(alloc.width))
        stack.connect("size-allocate", resized)
        stack.current = lambda: stack.get_visible_child_name()
        return stack

    def safe_area(self, w, top=True, bottom=True):
        """Add the safeTop / safeBottom token margins to a widget (a window's content, a nav bar):
        notch / status bar at the top, the gesture bar at the bottom. Follows live token edits."""
        def apply():
            if top:
                w.set_margin_top(self.t["safeTop"])
            if bottom:
                w.set_margin_bottom(self.t["safeBottom"])
        self.on_change(lambda _k: apply(), w)
        apply()
        return w

    def keep_visible(self, scrolled, widget=None):
        """Keep a field in view when the window shrinks under the on-screen keyboard: scrolls `widget`
        (and the focused child, if `widget` is None) into view on resize and on focus."""
        view = scrolled.get_child()

        def reveal():
            adj = scrolled.get_vadjustment()
            target = widget or view.get_focus_child() if hasattr(view, "get_focus_child") else widget
            if adj is None or target is None or view is None:
                return False
            pos = target.translate_coordinates(view, 0, 0)
            if pos is None:
                return False
            y, h = pos[1], target.get_allocated_height()
            top, page = adj.get_value(), scrolled.get_allocated_height()
            if y < top:
                adj.set_value(max(adj.get_lower(), y - 8))
            elif y + h > top + page:
                adj.set_value(min(adj.get_upper() - adj.get_page_size(), y + h - page + 8))
            return False

        scrolled.connect("size-allocate", lambda *_: GLib.idle_add(reveal))
        if widget is not None:
            widget.connect("focus-in-event", lambda *_: (GLib.idle_add(reveal), False)[1])
        return scrolled

    # ── navigation ──────────────────────────────────────────────────────
    def appbar(self, title, back=None, actions=(), sub=""):
        """A mobile top bar: an optional back button (`back` is its callback), the title (+ dim `sub`)
        and action widgets on the right. Adds the top safe area itself; .set_title(t)."""
        bar = Gtk.Box(spacing=8)
        bar.get_style_context().add_class("gk-appbar")
        bar.set_margin_top(self.t["safeTop"])
        if back is not None:
            b = self.button("‹", back, "ghost icon")
            b.get_style_context().add_class("gk-appbar-back")
            bar.pack_start(b, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.set_valign(Gtk.Align.CENTER)
        t = self.label(title, "gk-appbar-title")
        t.set_ellipsize(Pango.EllipsizeMode.END)
        col.pack_start(t, False, False, 0)
        if sub:
            s = self.label(sub, "gk-sub")
            s.set_ellipsize(Pango.EllipsizeMode.END)
            col.pack_start(s, False, False, 0)
        bar.pack_start(col, True, True, 0)
        for w in actions:
            bar.pack_end(w, False, False, 0)
        bar.set_title = t.set_text
        return bar

    def action_sheet(self, parent, items, on_pick=None, title=""):
        """A tappable list that pops out of `parent` (the mobile context menu): items = [(label, cb)] or
        [(label, icon, cb)]; on_pick(label) is called too. Returns the Gtk.Popover."""
        pop = Gtk.Popover.new(parent)
        pop.get_style_context().add_class("gk-action-sheet")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        if title:
            col.pack_start(self.label(title, "gk-caption"), False, False, 0)
        for item in items:
            label, icon, cb = item if len(item) == 3 else (item[0], None, item[1])
            row = Gtk.Button()
            row.set_relief(Gtk.ReliefStyle.NONE)
            row.set_can_focus(False)
            row.get_style_context().add_class("gk-action-row")
            inner = Gtk.Box(spacing=12)
            if icon:
                inner.pack_start(self.icon(icon), False, False, 0)
            inner.pack_start(self.label(label, "gk-body"), True, True, 0)
            row.add(inner)
            row.connect("clicked", lambda _b, c=cb, l=label: (pop.popdown(), c(), on_pick and on_pick(l)))
            col.pack_start(row, False, False, 0)
        pop.add(col)
        return pop

    def long_press_menu(self, w, items, on_pick=None):
        """Touch's right-click: long-press `w` to open its action sheet (items as in action_sheet)."""
        pop = self.action_sheet(w, items, on_pick)
        self.long_press(w, lambda _x, _y: pop.popup())
        return w

    # ── touch input ─────────────────────────────────────────────────────
    def time_picker(self, hour=None, minute=None, cb=None, step=5):
        """An hour:minute picker (24 h) with touch-sized steppers. .get_time() -> (h, m), .set_time(h, m);
        cb(h, m) on every change."""
        import datetime
        now = datetime.datetime.now()
        hs = Gtk.SpinButton.new_with_range(0, 23, 1)
        ms = Gtk.SpinButton.new_with_range(0, 59, step)
        for sp in (hs, ms):
            sp.set_size_request(96, self.t["touchSize"] + 8)
            sp.get_style_context().add_class("gk-time")
        hs.set_value(now.hour if hour is None else hour)
        ms.set_value(now.minute if minute is None else minute)
        box = Gtk.Box(spacing=6)
        box.set_halign(Gtk.Align.CENTER)
        box.get_style_context().add_class("gk-timepicker")
        for w in (hs, self.label(":", "gk-h2"), ms):
            box.pack_start(w, False, False, 0)

        def fire(*_a):
            if cb:
                cb(int(hs.get_value()), int(ms.get_value()))
        hs.connect("value-changed", fire)
        ms.connect("value-changed", fire)
        box.get_time = lambda: (int(hs.get_value()), int(ms.get_value()))
        box.set_time = lambda h, m: (hs.set_value(h), ms.set_value(m))
        return box

    def number_pad(self, on_digit, on_back=None, on_clear=None):
        """A touch number pad: 1-9, C, 0 and backspace. on_digit('7'), on_back(), on_clear()."""
        grid = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True, row_homogeneous=True)
        grid.get_style_context().add_class("gk-numpad")

        def key(label, fn, kind=""):
            b = self.button(label, lambda _b: fn(), "gk-numpad-key " + kind)
            b.set_size_request(-1, self.t["touchSize"] + 8)
            return b
        cells = [(d, lambda d=d: on_digit(d)) for d in "123456789"]
        cells += [("C", lambda: (on_clear and on_clear())), ("0", lambda: on_digit("0")),
                  ("←", lambda: (on_back and on_back()))]
        for i, (label, fn) in enumerate(cells):
            grid.attach(key(label, fn, "ghost" if label in "C⌫" else ""), i % 3, i // 3, 1, 1)
        return grid

    def pin_field(self, length=4, on_done=None, on_change=None):
        """A PIN display: `length` dots that fill as digits arrive -- feed it from number_pad() or the
        keyboard. .push(d), .backspace(), .clear(), .value(); on_done(pin) when it is full."""
        box = Gtk.Box(spacing=10)
        box.set_halign(Gtk.Align.CENTER)
        box.get_style_context().add_class("gk-pin")
        box.set_can_focus(True)
        dots = []
        for _ in range(length):
            d = Gtk.EventBox()
            d.set_size_request(14, 14)
            d.get_style_context().add_class("gk-pin-dot")
            dots.append(d)
            box.pack_start(d, False, False, 0)
        st = {"v": ""}

        def paint():
            for i, d in enumerate(dots):
                d.get_style_context().add_class("on") if i < len(st["v"]) else d.get_style_context().remove_class("on")

        def push(ch):
            if ch and ch.isdigit() and len(st["v"]) < length:
                st["v"] += ch
                paint()
                if on_change:
                    on_change(st["v"])
                if len(st["v"]) == length and on_done:
                    on_done(st["v"])

        def backspace():
            st["v"] = st["v"][:-1]
            paint()

        def clear():
            st["v"] = ""
            paint()

        def keys(_w, ev):
            name = Gdk.keyval_name(ev.keyval) or ""
            if name in tuple("0123456789"):
                push(name)
            elif name == "BackSpace":
                backspace()
            elif name in ("Return", "KP_Enter") and len(st["v"]) == length and on_done:
                on_done(st["v"])
            else:
                return False
            return True
        box.connect("button-press-event", lambda *_: (box.grab_focus(), False)[1])
        box.connect("key-press-event", keys)
        box.push, box.backspace, box.clear = push, backspace, clear
        box.value = lambda: st["v"]
        return box

    # ── long lists ──────────────────────────────────────────────────────
    def paged_list(self, count, factory, page_size=50, height=320, on_page=None):
        """A long list shown one page at a time: factory(i) builds row i, so 100k rows cost one page.
        Prev/Next plus a "1-50 of 10,000" range. .set_count(n), .show_page(i), .page()."""
        import math
        st = {"page": 0, "count": int(count)}
        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroll = self.scrolled(rows, 80, height)
        info = self.label("", "gk-caption")
        prev = self.button("‹", None, "ghost sm")
        nxt = self.button("›", None, "ghost sm")
        bar = Gtk.Box(spacing=8)
        bar.set_valign(Gtk.Align.CENTER)
        bar.pack_start(prev, False, False, 0)
        bar.pack_start(info, True, True, 0)
        bar.pack_end(nxt, False, False, 0)

        def pages():
            return max(1, math.ceil(st["count"] / page_size))

        def show(page, notify=True):
            st["page"] = max(0, min(pages() - 1, int(page)))
            for w in rows.get_children():
                rows.remove(w)
            first = st["page"] * page_size
            last = min(st["count"], first + page_size)
            for i in range(first, last):
                rows.pack_start(factory(i), False, False, 0)
            rows.show_all()
            info.set_text(f"{first + 1:,}–{last:,} of {st['count']:,}")
            prev.set_sensitive(st["page"] > 0)
            nxt.set_sensitive(st["page"] < pages() - 1)
            if notify and on_page:
                on_page(st["page"])

        prev.connect("clicked", lambda _b: show(st["page"] - 1))
        nxt.connect("clicked", lambda _b: show(st["page"] + 1))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(scroll, True, True, 0)
        box.pack_start(bar, False, False, 0)
        box.set_count = lambda n: (st.update(count=int(n)), show(0))
        box.show_page = show
        box.page = lambda: st["page"]
        box.rows, box.info = rows, info
        show(0, notify=False)
        return box

    # ── grouped lists ───────────────────────────────────────────────────
    def section_list(self, sections):
        """A grouped list with headers, the mobile settings idiom: sections = [(title, [row, ...])]."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.get_style_context().add_class("gk-section-list")
        for title, rows in sections:
            if title:
                head = self.section(title)
                head.set_margin_top(10)
                col.pack_start(head, False, False, 0)
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            group.get_style_context().add_class("gk-section-group")
            for r in rows:
                group.pack_start(r, False, False, 0)
            col.pack_start(group, False, False, 0)
        return col

    # ── images ──────────────────────────────────────────────────────────
    def image_viewer(self, path=None, size=360):
        """A photo you can scroll/pinch to zoom and drag to pan; double-click resets. .set(path)."""
        from ..base import GdkPixbuf
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.get_style_context().add_class("gk-imageview")
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK
                        | Gdk.EventMask.BUTTON_RELEASE_MASK)
        st = {"pb": None, "z": 1.0, "ox": 0.0, "oy": 0.0, "drag": None, "fit": 1.0}

        def load(p):
            st["pb"] = None
            if p:
                try:
                    st["pb"] = GdkPixbuf.Pixbuf.new_from_file(p)
                except Exception:
                    st["pb"] = None
            st.update(z=1.0, ox=0.0, oy=0.0)
            area.queue_draw()

        def draw(w, cr):
            a = w.get_allocation()
            cr.set_source_rgba(*self.rgb("fg"), 0.05)
            cr.rectangle(0, 0, a.width, a.height)
            cr.fill()
            pb = st["pb"]
            if pb is None:
                return False
            fit = min(a.width / pb.get_width(), a.height / pb.get_height())
            st["fit"] = fit
            s = fit * st["z"]
            w_ = pb.get_width() * s
            h_ = pb.get_height() * s
            cr.save()
            cr.translate((a.width - w_) / 2 + st["ox"], (a.height - h_) / 2 + st["oy"])
            cr.scale(s, s)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.get_source().set_filter(1)          # bilinear: smooth when zoomed in
            cr.paint()
            cr.restore()
            return False

        def press(_w, ev):
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                st.update(z=1.0, ox=0.0, oy=0.0)
                area.queue_draw()
                return True
            st["drag"] = (ev.x, ev.y, st["ox"], st["oy"])
            return True

        def motion(_w, ev):
            d = st["drag"]
            if d:
                st["ox"], st["oy"] = d[2] + ev.x - d[0], d[3] + ev.y - d[1]
                area.queue_draw()
            return bool(d)

        def release(*_a):
            st["drag"] = None
            return True

        def scroll(_w, ev):
            ok, _dx, dy = ev.get_scroll_deltas()
            if not ok:
                dy = 1 if ev.direction == Gdk.ScrollDirection.DOWN else -1
            st["z"] = max(1.0, min(8.0, st["z"] * (0.9 if dy > 0 else 1.1)))
            area.queue_draw()
            return True
        area.connect("draw", draw)
        area.connect("button-press-event", press)
        area.connect("motion-notify-event", motion)
        area.connect("button-release-event", release)
        area.connect("scroll-event", scroll)
        area.set = load
        load(path)
        return area

    # ── keyboard ────────────────────────────────────────────────────────
    def shortcuts(self, parent, groups, title="Shortcuts"):
        """A Gtk.ShortcutsWindow listing the app's keys: groups = [(group, [(accel, what)])]."""
        win = Gtk.ShortcutsWindow(transient_for=parent, modal=True)
        win.set_title(title)
        section = Gtk.ShortcutsSection()
        for group, items in groups:
            g = Gtk.ShortcutsGroup(title=group)
            for accel, what in items:
                g.add(Gtk.ShortcutsShortcut(accelerator=accel, title=what))
            section.add(g)
        win.add(section)                                  # ShortcutsWindow is a container of sections
        win.show_all()
        return win

    def mobile_shell(self, items, pages, active=0, on_page=None):
        """The phone app shell: a bottom nav over swipeable pages, kept in sync. .go(i), .nav, .pager.
        items as in bottom_nav, pages as in pager."""
        nav = self.bottom_nav(items, active, lambda i: go(i))
        pg = self.pager(pages, active, lambda i: (nav.select(i), on_page and on_page(i)))

        def go(i):
            pg.go(i)
            nav.select(i)
            if on_page:
                on_page(i)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(pg, True, True, 0)
        box.pack_start(nav, False, False, 0)
        box.nav, box.pager, box.go = nav, pg, go
        return box

    def back_action(self, win, cb):
        """One back action: Escape and a left-edge swipe both call cb()."""
        self.keys(win, {"esc": cb})
        self.swipe_back(win, cb)
        return win

    def selection_mode(self, listbox, on_change=None):
        """Long-press a row to start selecting; further taps toggle rows instead of opening them.
        on_change(set of rows). Returns the listbox with .selected(), .exit()."""
        st = {"on": False, "sel": set()}

        def paint():
            for r in listbox.get_children():
                r.get_style_context().add_class("selected") if r in st["sel"] else r.get_style_context().remove_class("selected")
            if on_change:
                on_change(set(st["sel"]))

        def toggle(row):
            st["sel"].discard(row) if row in st["sel"] else st["sel"].add(row)
            paint()

        def hold(_x, y):
            row = listbox.get_row_at_y(int(y))
            if row is not None:
                st["on"] = True
                toggle(row)

        def press(_w, ev):
            if not st["on"]:
                return False
            row = listbox.get_row_at_y(int(ev.y))
            if row is not None:
                toggle(row)
                return True
            return False
        self.long_press(listbox, hold)
        listbox.connect("button-press-event", press)
        listbox.selected_rows = lambda: set(st["sel"])

        def exit_():
            st["on"] = False
            st["sel"].clear()
            paint()
        listbox.exit_selection = exit_
        return listbox
