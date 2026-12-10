"""List views and what opens off them: trees, menus, dialogs, pickers, form rows."""
from ..base import GLib, Gdk, Gtk, Pango


class _Lists:
    def tree(self, nodes, cb=None, on_activate=None):
        """An expandable tree. nodes: [(key, label, [children...]) or (key, label)], or (key, label, children, right)
        with a widget shown at the row's right end (status dots, chips, costs). cb(key) on select, on_activate(key) on
        double-click / Enter. .select(key), .expand(key), .collapse(key); live data: .update(key, label=, right=)
        changes one row in place, .set_nodes(nodes) swaps the whole tree but keeps what is open and selected
        (without replaying the row entrance)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-tree")
        state = {"expanded": set(), "selected": None, "rows": {}, "widgets": [], "labels": {}, "rights": {}, "quiet": False}
        nodes = list(nodes)

        over = {}                                    # update()s since the last set_nodes(): key -> {"label", "right"}

        def parts(item):
            key, label = item[0], item[1]
            o = over.get(key, {})
            return (key, o.get("label", label), (item[2] if len(item) > 2 else None) or [],
                    o.get("right", item[3] if len(item) > 3 else None))

        def toggle(key):
            if key in state["expanded"]:
                state["expanded"].discard(key)
            else:
                state["expanded"].add(key)
            render()

        def expand(key, do=True):
            if do:
                state["expanded"].add(key)
            else:
                state["expanded"].discard(key)
            render()

        def select(key):
            prev = state["selected"]
            if prev is not None and prev in state["rows"]:
                state["rows"][prev].get_style_context().remove_class("selected")
            state["selected"] = key
            if key in state["rows"]:
                state["rows"][key].get_style_context().add_class("selected")
            if cb:
                cb(key)

        def make_row(key, label, depth, has_children, right=None):
            row = Gtk.EventBox()
            row.get_style_context().add_class("gk-row")
            row.get_style_context().add_class("gk-tree-row")
            row.set_can_focus(True)
            row.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
            if not state["quiet"]:
                self.row_enter(row)
            hbox = Gtk.Box(spacing=self.token("gap") // 2)
            pad = self.token("rowPad") // 2 + 2                  # an EventBox ignores CSS padding
            hbox.set_margin_top(pad)
            hbox.set_margin_bottom(pad)
            hbox.set_margin_start(8)
            hbox.set_margin_end(8)
            row.add(hbox)
            if depth:
                indent = Gtk.Box()
                indent.set_size_request(depth * (self.token("gap") + 6), -1)
                indent.get_style_context().add_class("gk-tree-indent")
                hbox.pack_start(indent, False, False, 0)
            chevron = self.label("▸" if key not in state["expanded"] else "▾", "gk-tree-chevron", 0.5)
            chevron.set_size_request(16, -1)
            if has_children:
                if key in state["expanded"]:
                    chevron.get_style_context().add_class("expanded")
            else:
                chevron.set_text("")
            hbox.pack_start(chevron, False, False, 0)
            lb = self.label(label)
            hbox.pack_start(lb, True, True, 0)
            holder = Gtk.Box()
            hbox.pack_end(holder, False, False, 0)
            if right is not None:
                if right.get_parent():
                    right.get_parent().remove(right)
                holder.pack_start(right, False, False, 0)
            state["labels"][key], state["rights"][key] = lb, holder
            row.connect("button-press-event", lambda _w, e, k=key: on_press(e, k, has_children))
            row.connect("key-press-event", lambda _w, e, k=key: on_key(e, k))
            state["rows"][key] = row
            return row

        def on_press(e, key, has_children):
            if e.type == Gdk.EventType._2BUTTON_PRESS:
                if on_activate:
                    on_activate(key)
                return False
            select(key)
            if has_children:
                toggle(key)
            return False

        def on_key(e, key):
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                select(key)
                if on_activate:
                    on_activate(key)
                return True
            if e.keyval == Gdk.KEY_space:
                toggle(key)
                return True
            if e.keyval == Gdk.KEY_Right:
                expand(key, True)
                return True
            if e.keyval == Gdk.KEY_Left:
                expand(key, False)
                return True
            return False

        def render():
            for holder in state["rights"].values():  # keep the callers' right-hand widgets alive: removing a row destroys its children
                for c in holder.get_children():
                    holder.remove(c)
            for w in state["widgets"]:
                box.remove(w)
            state["widgets"].clear()
            state["rows"].clear()
            state["labels"].clear()
            state["rights"].clear()

            def walk(items, depth):
                for item in items:
                    key, label, children, right = parts(item)
                    has_children = bool(children)
                    row = make_row(key, label, depth, has_children, right)
                    box.pack_start(row, False, False, 0)
                    state["widgets"].append(row)
                    if has_children and key in state["expanded"]:
                        walk(children, depth + 1)

            walk(nodes, 0)
            box.show_all()
            if state["selected"] in state["rows"]:
                state["rows"][state["selected"]].get_style_context().add_class("selected")

        def select_fn(key):
            if key not in state["rows"]:
                def find_path(items, target):
                    for item in items:
                        k, _lb, children, _r = parts(item)
                        if k == target:
                            return [k]
                        if children:
                            sub = find_path(children, target)
                            if sub:
                                return [k] + sub
                    return []

                path = find_path(nodes, key)
                for k in path[:-1]:
                    state["expanded"].add(k)
                render()
            select(key)

        def update(key, label=None, right=None):
            if label is not None:
                over.setdefault(key, {})["label"] = label
            if right is not None:
                over.setdefault(key, {})["right"] = right
            if label is not None and key in state["labels"]:
                state["labels"][key].set_text(label)
            if right is not None and key in state["rights"]:
                holder = state["rights"][key]
                for c in holder.get_children():
                    holder.remove(c)
                if right.get_parent():
                    right.get_parent().remove(right)
                holder.pack_start(right, False, False, 0)
                holder.show_all()

        def set_nodes(new):
            nodes[:] = list(new)
            over.clear()
            state["quiet"] = True
            render()
            state["quiet"] = False

        render()
        box.select = select_fn
        box.expand = lambda key: expand(key, True)
        box.collapse = lambda key: expand(key, False)
        box.update, box.set_nodes = update, set_nodes
        return box

    def fill(self, listbox, rows, chunk=40, done=None):
        """Replace a listbox's rows without freezing the UI: the first `chunk` at once, the rest on idle.
        A later fill() cancels an unfinished one."""
        listbox._gk_fill = getattr(listbox, "_gk_fill", 0) + 1
        mine = listbox._gk_fill
        for c in listbox.get_children():
            listbox.remove(c)
        it = iter(rows)

        def pump():
            if listbox._gk_fill != mine:
                return False
            for _ in range(chunk):
                r = next(it, None)
                if r is None:
                    listbox.show_all()
                    if done:
                        done()
                    return False
                listbox.add(r)
            listbox.show_all()
            return True
        if pump():
            GLib.idle_add(pump, priority=GLib.PRIORITY_LOW)

    def menu(self, items, event=None, widget=None):
        """A context menu. items: [(label, fn)] / [(label, fn, enabled)] / None for a separator.
        fn may be a list of items instead: that entry opens a submenu (nest as deep as needed).
        Pops at the pointer for `event`, else under `widget`."""
        def fill(m, items):
            for it in items:
                if it is None:
                    m.append(Gtk.SeparatorMenuItem())
                    continue
                mi = Gtk.MenuItem(label=it[0])
                if isinstance(it[1], (list, tuple)):
                    sub = Gtk.Menu()
                    fill(sub, it[1])
                    mi.set_submenu(sub)
                else:
                    mi.connect("activate", lambda _m, fn=it[1]: (self.sfx("Menu", top), fn()))
                if len(it) > 2 and not it[2]:
                    mi.set_sensitive(False)
                m.append(mi)
        top = Gtk.Menu()
        fill(top, items)
        top.show_all()
        self.sfx("Popup", widget)
        if event is not None:
            top.popup_at_pointer(event)
        else:
            top.popup_at_widget(widget, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        return top

    def dialog(self, parent, title, body=None, content=None, buttons=(("OK", "primary", True),), width=380):
        """A modal sheet in kit style. buttons: [(label, kind, response)]. Returns a Gtk.Window with
        .box; call win.run(cb) to wait: cb(response). Esc answers None."""
        self.sfx("Popup", parent)
        win = Gtk.Window()
        win.get_style_context().add_class("guikit")
        win.set_decorated(False)
        win.set_modal(True)
        win.set_resizable(False)
        win.set_transient_for(parent)
        win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        win.set_skip_taskbar_hint(True)
        win.set_default_size(width, 1)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class("gk-dialog")
        win.add(outer)
        pad = self.t["pad"]
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("start", "end", "top", "bottom"):
            getattr(inner, "set_margin_" + side)(pad)
        outer.pack_start(inner, True, True, 0)
        inner.pack_start(self.label(title, "gk-title"), False, False, 0)
        if body:
            lb = self.label(body, "gk-sub")
            lb.set_line_wrap(True)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_max_width_chars(48)
            inner.pack_start(lb, False, False, 0)
        if content is not None:
            inner.pack_start(content, False, False, 0)
        row = Gtk.Box(spacing=8)
        row.set_halign(Gtk.Align.END)
        row.set_margin_top(6)
        state = {"cb": None, "done": False}

        def answer(resp):
            if state["done"]:
                return
            state["done"] = True
            win.destroy()
            if state["cb"]:
                state["cb"](resp)
        win.answer = answer
        for label, kind, resp in buttons:
            row.pack_start(self.button(label, lambda r=resp: answer(r), kind), False, False, 0)
        inner.pack_start(row, False, False, 0)
        win.connect("key-press-event", lambda w, e: (answer(None), True)[1] if e.keyval == Gdk.KEY_Escape else False)

        def run(cb):
            state["cb"] = cb
            win.show_all()
            win.present()
        win.run = run
        win.box = inner
        return win

    def confirm(self, parent, title, body, cb, ok="OK", danger=False):
        """Ask yes/no; cb() only if confirmed."""
        d = self.dialog(parent, title, body, buttons=(("Cancel", "", False), (ok, "danger" if danger else "primary", True)))
        d.run(lambda r: cb() if r else None)

    def ask(self, parent, title, cb, text="", body=None, ok="OK", placeholder="", select_stem=True):
        """Ask for one line of text; cb(text) on OK/Enter (never with an empty string)."""
        e = Gtk.Entry()
        e.set_text(text)
        e.set_placeholder_text(placeholder)
        e.get_style_context().add_class("gk-field")
        d = self.dialog(parent, title, body, content=e, buttons=(("Cancel", "", None), (ok, "primary", "ok")))
        e.connect("activate", lambda _e: d.answer("ok"))

        def fin(resp):
            if resp == "ok" and e.get_text().strip():
                cb(e.get_text().strip())
        d.run(fin)
        e.grab_focus()
        stem = text.rfind(".")
        e.select_region(0, stem if (select_stem and stem > 0) else -1)
        return d

    # ── v3 widgets: forms, groups, stats, tabs, meters ───────────────────
    def field(self, text="", placeholder="", on_change=None, on_activate=None, password=False, purpose=None):
        """A rounded text field (the form kind, not the big launcher entry). Returns the Gtk.Entry."""
        e = Gtk.Entry()
        e.set_text(text)
        e.set_placeholder_text(placeholder)
        e.set_visibility(not password)
        e.get_style_context().add_class("gk-field")
        if purpose:                                  # tell the on-screen keyboard which layout to show
            ip, ih = Gtk.InputPurpose, Gtk.InputHints
            e.set_input_purpose({"number": ip.NUMBER, "digits": ip.DIGITS, "phone": ip.PHONE, "email": ip.EMAIL,
                                 "url": ip.URL, "name": ip.NAME, "password": ip.PASSWORD,
                                 "pin": ip.PIN}.get(purpose, ip.FREE_FORM))
            hints = {"number": ih.DIGITS_ONLY | ih.NO_AUTOCOMPLETION, "digits": ih.DIGITS_ONLY,
                     "phone": ih.NO_AUTOCOMPLETION, "email": ih.NO_AUTOCOMPLETION | ih.LOWERCASE,
                     "url": ih.NO_AUTOCOMPLETION | ih.NO_SPELLCHECK, "pin": ih.DIGITS_ONLY,
                     "password": ih.NO_AUTOCOMPLETION | ih.NO_SPELLCHECK}.get(purpose, ih.NONE)
            e.set_input_hints(hints)
        self.sfx_entry(e)
        if self.t["fieldClear"]:
            e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "edit-clear-symbolic")
            e.connect("icon-press", lambda w, _pos, _ev: w.set_text(""))
        if on_change:
            e.connect("changed", lambda w: on_change(w.get_text()))
        if on_activate:
            e.connect("activate", lambda w: on_activate(w.get_text()))
        return e

    def form_row(self, label, widget, hint=""):
        """A labelled form control stacked vertically: small bold label, the control, optional hint below."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.pack_start(self.label(label, "gk-formlabel"), False, False, 0)
        box.pack_start(widget, False, False, 0)
        if hint:
            box.pack_start(self.label(hint, "gk-hint"), False, False, 0)
        return box

    def dropdown(self, options, active, cb):
        """A styled combo. options: [(key, label)]; cb(key)."""
        cb_ = Gtk.ComboBoxText()
        keys = [k for k, _ in options]
        for _k, lab in options:
            cb_.append_text(lab)
        if active in keys:
            cb_.set_active(keys.index(active))
        cb_.connect("changed", lambda w: cb(keys[w.get_active()]) if w.get_active() >= 0 else None)
        cb_.set_valign(Gtk.Align.CENTER)
        return cb_

    def picker(self, items, active=None, cb=None, title="", placeholder="Search"):
        """A searchable choice for long lists (models, folders, agents): a combo-style button showing the choice; it opens
        a popover with a search field and grouped rows. items: [{"key", "label", "sub"?, "badge"?, "badge_kind"?,
        "group"?}] (rows keep this order; a new group starts a section). Every typed word must match label, sub or group;
        Enter picks the first row, Esc closes. cb(key). .set_items(items), .select(key) (silent), .key, .popover, .search.
        Web twin: gk.picker() in tools/guikit/web."""
        st = {"items": list(items), "key": active}
        btn = Gtk.Button()
        btn.get_style_context().add_class("combo")
        btn.get_style_context().add_class("gk-picker")
        inner = Gtk.Box(spacing=8)
        lab = self.label("", "gk-body", 0)
        lab.set_ellipsize(Pango.EllipsizeMode.END)
        inner.pack_start(lab, True, True, 0)
        inner.pack_end(self.label("▾", "gk-dim", 0.5), False, False, 0)
        btn.add(inner)
        pop = Gtk.Popover.new(btn)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.token("gap") // 2 or 6)
        box.set_border_width(8)
        if title:
            box.pack_start(self.label(title, "gk-h2", 0), False, False, 0)
        srch = self.search(placeholder)
        lst = Gtk.ListBox()
        lst.set_selection_mode(Gtk.SelectionMode.NONE)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(320)
        sw.set_min_content_width(380)
        sw.add(lst)
        box.pack_start(srch, False, False, 0)
        box.pack_start(sw, True, True, 0)
        pop.add(box)

        def label_for(k):
            it = next((i for i in st["items"] if i["key"] == k), None)
            return it["label"] if it else (str(k) if k else "—")

        def refill(q=""):
            for c in lst.get_children():
                lst.remove(c)
            words, group, shown = q.lower().split(), None, 0
            for it in st["items"]:
                hay = f"{it['label']} {it.get('sub', '')} {it.get('group', '')}".lower()
                if not all(w in hay for w in words):
                    continue
                if it.get("group") and it["group"] != group:
                    group = it["group"]
                    hr = Gtk.ListBoxRow()
                    hr.set_activatable(False)
                    hr.add(self.section(group))
                    lst.add(hr)
                right = self.chip(it["badge"], it.get("badge_kind", "")) if it.get("badge") else None
                r = self.list_row(None, it["label"], it.get("sub", ""), right)
                r.key = it["key"]
                if it["key"] == st["key"]:
                    r.get_style_context().add_class("selected")
                lst.add(r)
                shown += 1
                if shown >= 400:
                    break
            lst.show_all()

        def pick(k, emit=True):
            st["key"] = k
            btn.key = k
            lab.set_text(label_for(k))
            if emit:
                pop.popdown()
                self.sfx("Click", btn)
                if cb:
                    cb(k)

        def first():
            for r in lst.get_children():
                if hasattr(r, "key"):
                    return pick(r.key)

        def open_(*_):
            srch.entry.set_text("")
            refill("")
            pop.show_all()
            pop.popup()
            srch.entry.grab_focus()
        lst.connect("row-activated", lambda _l, r: hasattr(r, "key") and pick(r.key))
        srch.entry.connect("changed", lambda e: refill(e.get_text()))
        srch.entry.connect("activate", lambda _e: first())
        btn.connect("clicked", open_)

        def set_items(xs):
            st["items"] = list(xs)
            lab.set_text(label_for(st["key"]))
        btn.set_items, btn.select = set_items, lambda k: pick(k, emit=False)
        btn.popover, btn.search = pop, srch
        pick(active, emit=False)
        return btn

    def command_palette(self, commands, parent=None, placeholder="Type a command"):
        """A launcher: fuzzy-filter `commands` = [(label, cb)] or [(label, hint, cb)]; Enter runs the top
        match. Returns the popover; .open_() shows it and focuses the field."""
        from ..util import fuzzy
        pop = Gtk.Popover.new(parent) if parent is not None else Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        entry = Gtk.Entry()
        entry.set_placeholder_text(placeholder)
        lst = Gtk.ListBox()
        lst.get_style_context().add_class("gk-palette")
        st = {"m": []}

        def refill(text):
            for r in lst.get_children():
                lst.remove(r)
            st["m"] = sorted(((fuzzy(text, c[0]), i) for i, c in enumerate(commands) if fuzzy(text, c[0])),
                             key=lambda x: -x[0][0]) if text else [(None, i) for i in range(len(commands))]
            for _sc, i in st["m"][:8]:
                c = commands[i]
                lst.add(self.list_row(None, c[0], c[1] if len(c) == 3 else ""))
            lst.show_all()

        def run():
            if st["m"]:
                c = commands[st["m"][0][1]]
                pop.popdown()
                (c[2] if len(c) == 3 else c[1])()
        entry.connect("changed", lambda w: refill(w.get_text()))
        entry.connect("activate", lambda _w: run())
        box.pack_start(entry, False, False, 0)
        box.pack_start(lst, False, False, 0)
        pop.add(box)
        refill("")
        pop.open_ = lambda: (pop.popup(), entry.grab_focus())
        return pop
