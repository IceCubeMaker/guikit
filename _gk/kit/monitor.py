"""Monitoring widgets: what a task manager or system panel is made of -- a table that updates in
place, inline cell bars, live sparklines, heatmaps, a split button, progress rows, a filter bar and
a tailing log view.  All cairo uses the palette, all sizes come from tokens."""
from ..base import GLib, Gtk, Pango, math


def _sortable(v):
    """Numbers sort numerically, everything else as text (so '3.2%' and 'foo' both work)."""
    try:
        return (0, float(str(v).rstrip("%")))
    except (TypeError, ValueError):
        return (1, str(v).lower())


class _Monitor:
    # ── live table ──────────────────────────────────────────────────────
    def datatable(self, columns, rows=(), numeric=(), on_select=None, on_sort=None):
        """A table that updates in place: columns = [(key, title)], rows = [{..., "id": k}].
        .upsert(row), .remove(id), .clear(), .sort(key, desc=False); clicking a header sorts.
        Numeric columns (by key) are right-aligned and sort numerically."""
        head = Gtk.Box(spacing=1)
        head.get_style_context().add_class("gk-dt-head")
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        lines, cells, vals, order = {}, {}, {}, []
        st = {"key": None, "desc": False}

        def arrange():
            ids = list(order)
            if st["key"]:
                ids.sort(key=lambda i: _sortable(vals[i].get(st["key"])), reverse=st["desc"])
            for pos, rid in enumerate(ids):
                body.reorder_child(lines[rid], pos)

        def toggle(key):
            st["desc"] = not st["desc"] if st["key"] == key else False
            st["key"] = key
            arrange()
            if on_sort:
                on_sort(key, st["desc"])

        for key, title in columns:
            b = Gtk.Button(label=title.upper())
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-dt-headcell")
            b.set_halign(Gtk.Align.END if key in numeric else Gtk.Align.START)
            b.connect("clicked", lambda _b, k=key: toggle(k))
            head.pack_start(b, True, True, 0)

        def upsert(row):
            rid = row["id"]
            if rid not in lines:
                line = Gtk.Box(spacing=8)
                line.get_style_context().add_class("gk-dt-row")
                cells[rid] = {}
                for key, _t in columns:
                    lb = self.label("", "gk-dt-cell num" if key in numeric else "gk-dt-cell",
                                    1.0 if key in numeric else 0.0)
                    lb.set_hexpand(True)
                    lb.set_ellipsize(Pango.EllipsizeMode.END)
                    cells[rid][key] = lb
                    line.pack_start(lb, True, True, 0)
                line.connect("button-press-event", lambda _w, _e, r=rid: (on_select and on_select(r), False)[1])
                lines[rid] = line
                order.append(rid)
                body.pack_start(line, False, False, 0)
                line.show_all()
            for key, _t in columns:
                if key in row:
                    cells[rid][key].set_text("" if row[key] is None else str(row[key]))
            vals[rid] = row
            arrange()

        def remove(rid):
            if rid in lines:
                body.remove(lines.pop(rid))
                cells.pop(rid, None)
                vals.pop(rid, None)
                order.remove(rid)

        def clear():
            for rid in list(order):
                remove(rid)
        for row in rows:
            upsert(row)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-datatable")
        box.pack_start(head, False, False, 0)
        box.pack_start(self.scrolled(body, 120, 400), True, True, 0)
        box.rows = body
        box.upsert, box.remove, box.clear = upsert, remove, clear
        box.sort = lambda key, desc=False: (st.update(key=key, desc=desc), arrange())
        return box

    # ── inline bar for a cell ───────────────────────────────────────────
    def cell_bar(self, value=0.0, kind="", width=64, height=12):
        """A tiny bar for a table cell (CPU / memory columns): 0..1, colour from `kind`; .set(v)."""
        area = Gtk.DrawingArea()
        area.set_size_request(width, height)
        area.set_valign(Gtk.Align.CENTER)
        role = {"": "accent", "ok": "ok", "warn": "warn", "bad": "error"}.get(kind, "accent")
        v = {"x": max(0.0, min(1.0, float(value)))}

        def draw(w, cr):
            a = w.get_allocation()
            r = a.height / 2
            cr.set_source_rgba(*self.rgb("fg"), 0.12)
            self._round_rect(cr, 0, 0, a.width, a.height, r)
            cr.fill()
            if v["x"] > 0:
                cr.set_source_rgb(*self.rgb(role))
                self._round_rect(cr, 0, 0, max(a.height, a.width * v["x"]), a.height, r)
                cr.fill()
            return False
        area.connect("draw", draw)
        area.set = lambda x: (v.update(x=max(0.0, min(1.0, float(x)))), area.queue_draw())
        return area

    # ── live charts ─────────────────────────────────────────────────────
    def live_spark(self, seconds=60, width=120, height=32, role="accent"):
        """A sparkline fed one sample at a time: .push(v) keeps the last `seconds` samples."""
        import collections
        buf = collections.deque(maxlen=max(2, int(seconds)))
        area = self.spark((), width, height, role)

        def push(v):
            buf.append(float(v))
            area.set(list(buf))
        area.push = push
        return area

    def heatmap(self, rows, cols, width=240, height=64):
        """A grid of cells coloured by value (per-core load, disk I/O): .set(r, c, v)."""
        area = Gtk.DrawingArea()
        area.set_size_request(width, height)
        vals = [[0.0] * cols for _ in range(rows)]

        def draw(w, cr):
            a = w.get_allocation()
            cw, ch = a.width / cols, a.height / rows
            r, g, b = self.rgb("accent")
            for y in range(rows):
                for x in range(cols):
                    v = max(0.0, min(1.0, vals[y][x]))
                    cr.set_source_rgba(r, g, b, 0.06 + 0.94 * v)
                    cr.rectangle(x * cw + 1, y * ch + 1, cw - 2, ch - 2)
                    cr.fill()
            return False
        area.connect("draw", draw)
        area.set = lambda r, c, v: (vals[r].__setitem__(c, float(v)), area.queue_draw())
        return area

    # ── actions ─────────────────────────────────────────────────────────
    def split_button(self, label, items, kind="primary", cb=None):
        """A main button with a menu of alternatives beside it (End task ▾): items = [(label, cb)]."""
        box = Gtk.Box()
        box.get_style_context().add_class("gk-split")
        box.pack_start(self.button(label, cb, kind), False, False, 0)
        pop = Gtk.Popover()
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for text, fn in items:
            col.pack_start(self.button(text, lambda _b=None, f=fn: (pop.popdown(), f()), "ghost"), False, False, 0)
        pop.add(col)
        mb = Gtk.MenuButton()
        mb.set_popover(pop)
        mb.set_relief(Gtk.ReliefStyle.NONE)
        mb.get_style_context().add_class("gk-split-arrow")
        box.pack_start(mb, False, False, 0)
        return box

    def progress_row(self, label, sub="", on_cancel=None):
        """A list row with a meter under its label: .set(value, label=None) (0..1)."""
        title = self.label(label, "gk-name")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.pack_start(title, False, False, 0)
        bar = self.meter(0.0)
        col.pack_start(bar, False, False, 0)
        row = Gtk.Box(spacing=8)
        row.get_style_context().add_class("gk-progress-row")
        row.pack_start(col, True, True, 0)
        if sub:
            col.pack_start(self.label(sub, "gk-sub"), False, False, 0)
        if on_cancel:
            row.pack_end(self.button("✕", lambda _b: on_cancel(), "ghost icon sm"), False, False, 0)
        row.set = lambda v, label=None: (bar.set(v), label is not None and title.set_text(label))
        return row

    def filter_bar(self, chips, active=(), on_change=None, search=None, on_search=None):
        """A strip of multi-select chips plus an optional search field. chips = [(key, label)];
        on_change(frozenset of active keys)."""
        box = Gtk.Box(spacing=6)
        box.get_style_context().add_class("gk-filterbar")
        chosen = set(active)

        def changed():
            if on_change:
                on_change(frozenset(chosen))

        def make(key, text):
            return self.toggle_chip(text, key in chosen, lambda on, k=key: (chosen.add(k) if on else chosen.discard(k), changed()))
        buttons = {k: make(k, t) for k, t in chips}
        for k, t in chips:
            box.pack_start(buttons[k], False, False, 0)
        if search:
            box.pack_start(self.search(search, on_search), False, False, 0)
        return box

    # ── log ─────────────────────────────────────────────────────────────
    def log_view(self, height=200, follow=True):
        """A tailing log: .append(line), .clear(); .follow (bool), .filter(text), .lines().
        Keeps the last 2000 lines; filtering re-renders without losing them."""
        buf = {"all": [], "filter": "", "follow": bool(follow)}
        view = Gtk.TextView()
        view.set_editable(False)
        view.set_cursor_visible(False)
        view.set_monospace(True)
        view.get_style_context().add_class("gk-log")
        tb = view.get_buffer()
        scroll = self.scrolled(view, 80, height)

        def show():
            text = "\n".join(buf["all"] if not buf["filter"] else
                             [l for l in buf["all"] if buf["filter"].lower() in l.lower()])
            tb.set_text(text)
            if buf["follow"]:
                tb.place_cursor(tb.get_end_iter())
                view.scroll_to_iter(tb.get_end_iter(), 0.0, False, 0.0, 0.0)

        def append(line):
            buf["all"].append(str(line).rstrip("\n"))
            del buf["all"][:-2000]
            tb.insert(tb.get_end_iter(), ("\n" if tb.get_char_count() else "") + str(line).rstrip("\n"))
            if buf["follow"]:
                tb.place_cursor(tb.get_end_iter())
                view.scroll_to_mark(tb.get_insert(), 0.0, False, 0.0, 0.0)

        scroll.append = append
        scroll.clear = lambda: (buf.update(all=[]), tb.set_text(""))[1]
        scroll.set_filter = lambda t: (buf.update(filter=t or ""), show())
        scroll.lines = lambda: list(buf["all"])
        scroll.follow = lambda on: buf.update(follow=bool(on))
        return scroll

    def tree_table(self, columns, rows=(), on_activate=None, height=360):
        """A virtualised table on Gtk.TreeView -- 100k rows stay smooth, unlike built widgets.
        columns = [title | (title, right_align)]; rows = [[cell, ...]] (strings). .set_rows(rows),
        .selected() -> row index or None."""
        titles = [c[0] if isinstance(c, tuple) else c for c in columns]
        right = [bool(c[1]) if isinstance(c, tuple) and len(c) > 1 else False for c in columns]
        store = Gtk.ListStore(*([str] * len(titles)))
        for r in rows:
            store.append([str(x) for x in r])
        view = Gtk.TreeView(model=store)
        view.get_style_context().add_class("gk-tree-table")
        for i, title in enumerate(titles):
            cell = Gtk.CellRendererText()
            cell.set_property("xalign", 1.0 if right[i] else 0.0)
            view.append_column(Gtk.TreeViewColumn(title, cell, text=i))
        if on_activate:
            view.connect("row-activated", lambda _v, path, _c: on_activate(int(path.to_string())))
        scroll = self.scrolled(view, 120, height)

        def set_rows(rs):
            store.clear()
            for r in rs:
                store.append([str(x) for x in r])
        scroll.set_rows = set_rows
        scroll.selected = lambda: (lambda m, p: int(p.to_string()) if p else None)(*view.get_selection().get_selected())
        scroll.view = view
        return scroll
