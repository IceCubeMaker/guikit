"""Form controls: checkboxes, radios, steppers, text areas, sliders, tag fields, colour pickers."""
from ..base import Gdk, Gtk, colorsys
from ..util import rgb


class _Forms:
    def tip(self, widget, text):
        widget.set_tooltip_text(text)
        return widget

    def page(self, widget, pad=None):
        """Wrap a content widget with the standard window padding."""
        pad = self.t["pad"] if pad is None else pad
        for side in ("start", "end"):
            getattr(widget, "set_margin_" + side)(pad)
        widget.set_margin_top(8)
        widget.set_margin_bottom(max(pad - 8, 8))
        return widget

    # ── v4 widgets ───────────────────────────────────────────────────────
    def checkbox(self, label="", active=False, cb=None):
        """A labelled check box. cb(active)."""
        c = Gtk.CheckButton()
        c.set_active(active)
        if label:
            c.add(self.label(label, "gk-check-label"))
        if cb:
            c.connect("toggled", lambda w: cb(w.get_active()))
        return c

    def radio_group(self, options, active, cb, horizontal=False):
        """Radio buttons. options: [(key, label)]; cb(key). .select(key) sets silently."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL,
                      spacing=self.t["gap"] if horizontal else 6)
        btns, first, quiet = {}, None, [False]
        for key, lab in options:
            r = Gtk.RadioButton.new_from_widget(first) if first else Gtk.RadioButton()
            first = first or r
            r.add(self.label(lab, "gk-check-label"))
            r.set_active(key == active)
            r.connect("toggled", lambda w, k=key: cb(k) if w.get_active() and not quiet[0] else None)
            btns[key] = r
            box.pack_start(r, False, False, 0)

        def select(key):
            quiet[0] = True
            btns[key].set_active(True)
            quiet[0] = False
        box.select, box.buttons = select, btns
        return box

    def spin(self, lo, hi, value, cb, step=1, width=5):
        """A − [value] + stepper. cb(value). .set(v) updates silently. The text is editable."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-spin")
        state = {"v": value, "mute": False}
        e = Gtk.Entry()
        e.set_width_chars(width)
        e.set_alignment(0.5)
        e.set_has_frame(False)

        def put(v, fire=True):
            v = max(lo, min(hi, v))
            if isinstance(step, int) and float(v).is_integer():
                v = int(v)
            state["v"] = v
            state["mute"] = True
            e.set_text(str(v))
            state["mute"] = False
            if fire:
                cb(v)

        def typed(w):
            if state["mute"]:
                return
            try:
                v = float(w.get_text())
            except ValueError:
                return
            state["v"] = max(lo, min(hi, int(v) if isinstance(step, int) else v))
            cb(state["v"])
        e.connect("changed", typed)
        e.connect("activate", lambda w: put(state["v"], False))
        e.connect("focus-out-event", lambda w, ev: (put(state["v"], False), False)[1])
        box.pack_start(self.button("−", lambda: put(state["v"] - step), "icon"), False, False, 0)
        box.pack_start(e, True, True, 0)
        box.pack_start(self.button("+", lambda: put(state["v"] + step), "icon"), False, False, 0)
        put(value, False)
        box.set = lambda v: put(v, False)
        box.entry = e
        box.set_valign(Gtk.Align.CENTER)
        return box

    def textarea(self, text="", placeholder="", height=90, on_change=None):
        """A multi-line text input in the field style. .get() / .set(text)."""
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_left_margin(4)
        tv.set_right_margin(4)
        buf = tv.get_buffer()
        buf.set_text(text)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(height)
        sw.add(tv)
        sw.get_style_context().add_class("gk-textarea")
        tv.connect("focus-in-event", lambda *a: (sw.get_style_context().add_class("focused"), False)[1])
        tv.connect("focus-out-event", lambda *a: (sw.get_style_context().remove_class("focused"), False)[1])
        if on_change:
            buf.connect("changed", lambda b: on_change(self._buf_text(b)))
        sw.get = lambda: self._buf_text(buf)
        sw.set = buf.set_text
        sw.view = tv
        return sw

    @staticmethod
    def _buf_text(b):
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False)

    def slider_value(self, lo, hi, value, cb, step=1, fmt="{:g}", width=190):
        """A slider with its value shown to the right. .set(v) updates silently."""
        box = Gtk.Box(spacing=10)
        val = self.label(fmt.format(value), "gk-dim gk-num", 1.0)
        val.set_width_chars(max(len(fmt.format(hi)), 3))
        sl = self.slider(lo, hi, value, lambda v: (val.set_text(fmt.format(v)), cb(v)), step)
        sl.set_size_request(width, -1)
        box.pack_start(sl, True, True, 0)
        box.pack_start(val, False, False, 0)

        def set_(v):
            sl.handler_block(sl.hid)
            sl.set_value(v)
            sl.handler_unblock(sl.hid)
            val.set_text(fmt.format(v))
        box.set, box.scale, box.value = set_, sl, val
        return box

    def toggle_chip(self, text, active=False, cb=None):
        """A filter chip that toggles. cb(active). .set_active(bool) works too."""
        b = Gtk.ToggleButton(label=text)
        b.set_can_focus(False)
        ctx = b.get_style_context()
        ctx.add_class("gk-togglechip")

        def sync(w):
            (ctx.add_class if w.get_active() else ctx.remove_class)("active")
            if cb:
                cb(w.get_active())
        b.set_active(active)
        b.connect("toggled", sync)
        if active:
            ctx.add_class("active")
        return b

    def tag_field(self, tags=(), cb=None, placeholder="Add tag"):
        """A box of removable chips plus an inline entry. cb(list) on change. .get_tags()."""
        box = Gtk.Box(spacing=8)
        box.get_style_context().add_class("gk-tagfield")
        chips_box = Gtk.Box(spacing=6)
        entry = Gtk.Entry()
        entry.set_placeholder_text(placeholder)
        entry.set_has_frame(False)
        entry.set_hexpand(True)
        state = {"tags": list(tags), "mute": False}

        def fire():
            if not state["mute"] and cb:
                cb(list(state["tags"]))

        def add_tag(txt):
            txt = txt.strip().strip(",")
            if not txt or txt in state["tags"]:
                return
            state["tags"].append(txt)
            fire()
            rebuild()

        def remove_tag(i):
            del state["tags"][i]
            fire()
            rebuild()

        def rebuild():
            state["mute"] = True
            for c in list(chips_box.get_children()):
                chips_box.remove(c)
            for i, tag in enumerate(state["tags"]):
                chip_box = Gtk.Box(spacing=0)
                chip_box.get_style_context().add_class("gk-chip")
                lbl = self.label(tag)
                lbl.set_valign(Gtk.Align.CENTER)
                chip_box.pack_start(lbl, False, False, 0)
                rm = self.button("✕", lambda i=i: remove_tag(i), "ghost icon sm")
                rm.set_valign(Gtk.Align.CENTER)
                chip_box.pack_start(rm, False, False, 0)
                chips_box.pack_start(chip_box, False, False, 0)
            box.show_all()
            state["mute"] = False

        def on_activate(e):
            add_tag(e.get_text())
            e.set_text("")

        def on_changed(e):
            txt = e.get_text()
            if "," in txt:
                for part in txt.split(","):
                    add_tag(part)
                e.set_text("")

        def on_key(_w, e):
            if e.keyval == Gdk.KEY_BackSpace and not entry.get_text() and state["tags"]:
                remove_tag(len(state["tags"]) - 1)
                return True
            return False

        entry.connect("activate", on_activate)
        entry.connect("changed", on_changed)
        entry.connect("key-press-event", on_key)
        box.pack_start(chips_box, False, False, 0)
        box.pack_start(entry, True, True, 0)
        box.get_tags = lambda: list(state["tags"])
        rebuild()
        return box

    def color_swatch(self, hexstr, cb, big=False):
        """A colour button: a swatch that opens a popover with hue / saturation / value sliders and a hex field.
        cb(hex6). .set(hex6) updates silently."""
        import colorsys
        btn = Gtk.Button()
        btn.set_can_focus(False)
        ctx = btn.get_style_context()
        ctx.add_class("gk-swatch")
        if big:
            ctx.add_class("big")
        st = {"hex": hexstr.lstrip("#"), "mute": False}
        prov = Gtk.CssProvider()
        ctx.add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

        def paint():
            prov.load_from_data(("button { background-color: #%s; }" % st["hex"]).encode())
        pop = Gtk.Popover.new(btn)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.get_style_context().add_class("gk-colorpop")
        sliders = {}
        hexf = self.field(st["hex"])
        hexf.set_max_length(7)
        hexf.set_width_chars(8)

        def hsv():
            r, g_, b = rgb(st["hex"])
            return colorsys.rgb_to_hsv(r, g_, b)

        def commit(fire=True):
            r, g_, b = colorsys.hsv_to_rgb(sliders["h"].get_value() / 360, sliders["s"].get_value() / 100, sliders["v"].get_value() / 100)
            st["hex"] = "%02x%02x%02x" % (round(r * 255), round(g_ * 255), round(b * 255))
            st["mute"] = True
            hexf.set_text(st["hex"])
            st["mute"] = False
            paint()
            if fire:
                cb(st["hex"])

        for key, lab, hi in (("h", "Hue", 360), ("s", "Saturation", 100), ("v", "Brightness", 100)):
            sl = self.slider(0, hi, 0, lambda v: None)
            sl.set_size_request(210, -1)
            sl.handler_block(sl.hid)
            sl.connect("value-changed", lambda w: None if st["mute"] else commit())
            sliders[key] = sl
            body.pack_start(self.form_row(lab, sl), False, False, 0)

        def load(hx):
            st["hex"] = hx.lstrip("#")
            h, s_, v = hsv()
            st["mute"] = True
            sliders["h"].set_value(h * 360)
            sliders["s"].set_value(s_ * 100)
            sliders["v"].set_value(v * 100)
            hexf.set_text(st["hex"])
            st["mute"] = False
            paint()

        def typed(t):
            t = t.lstrip("#")
            if st["mute"] or len(t) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in t):
                return
            load(t)
            cb(st["hex"])
        hexf.connect("changed", lambda w: typed(w.get_text()))
        body.pack_start(self.form_row("Hex", hexf), False, False, 0)
        body.show_all()
        pop.add(body)
        btn.connect("clicked", lambda b: pop.popup())
        load(st["hex"])
        btn.set = load
        btn.get_hex = lambda: st["hex"]
        return btn

    def form(self, fields, on_submit=None, submit="Save"):
        """A form with inline validation: fields = [(label, widget, check=None, hint="")], where
        check(value) returns an error text or None. .values(), .validate() -> bool, .submit()."""
        rows = []
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.t["gap"])

        def value(w):
            for getter in ("get_text", "get_value", "get_active"):
                if hasattr(w, getter):
                    try:
                        return getattr(w, getter)()
                    except Exception:                               # wrong kind of widget for that getter
                        pass
            return None
        for spec in fields:
            label, widget = spec[0], spec[1]
            check = spec[2] if len(spec) > 2 else None
            hint = spec[3] if len(spec) > 3 else ""
            row = self.form_row(label, widget, hint)
            err = self.label("", "gk-hint bad")
            err.set_no_show_all(True)
            box.pack_start(row, False, False, 0)
            box.pack_start(err, False, False, 0)
            rows.append((label, widget, row, err, check))

        def validate():
            ok = True
            for label, widget, row, err, check in rows:
                msg = check(value(widget)) if check else None
                ctx = row.get_style_context()
                if msg:
                    ctx.add_class("bad")
                    err.set_text(msg)
                    err.show()
                    ok = False
                else:
                    ctx.remove_class("bad")
                    err.hide()
            return ok

        def submit_form():
            if validate() and on_submit:
                on_submit(box.values())
        box.values = lambda: {l: value(w) for l, w, _r, _e, _c in rows}
        box.validate, box.submit = validate, submit_form
        box.pack_start(self.button(submit, lambda _b: submit_form(), "primary"), False, False, 0)
        return box
