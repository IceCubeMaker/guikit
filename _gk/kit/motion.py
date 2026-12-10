"""Motion primitives: tweens, openings, cascades, ripples, counts, sound effects."""
from ..base import GLib, Gdk, Gtk, math
from ..tokens import SFX_QUIET, sfx_file
from ..util import ease_bounce, ease_elastic, ease_out, ease_out_q


class _Motion:
    def ripple(self, w, token="btnRipple"):
        """A burst of accent colour from the widget (strength from `token`, shape from btnRippleStyle): ring, flash, double ring or glow."""
        strength = self.tok(w, token)
        if not strength or not self.t["anims"] or self.lite():
            return
        prov = getattr(w, "_gk_rpv", None)
        if prov is None:
            prov = w._gk_rpv = Gtk.CssProvider()
            w.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        ac, style, k = self.c["accent"], int(self.tok(w, "btnRippleStyle")), strength / 100

        def paint(v):
            fade = 1 - v
            if style == 1:        # flash: the whole widget lights up and fades
                css = f"* {{ background-image: none; background-color: alpha(#{ac}, {k * 0.55 * fade:.3f}); }}"
            elif style == 2:      # double ring
                css = (f"* {{ box-shadow: 0 0 0 {v * 12:.1f}px alpha(#{ac}, {k * 0.45 * fade:.3f}), "
                       f"0 0 0 {max(v - 0.2, 0) * 24:.1f}px alpha(#{ac}, {k * 0.3 * max(1 - v * 1.2, 0):.3f}); }}")
            elif style == 3:      # glow burst
                css = f"* {{ box-shadow: 0 0 {v * 26:.1f}px {v * 6:.1f}px alpha(#{ac}, {k * 0.7 * fade:.3f}); }}"
            else:
                css = f"* {{ box-shadow: 0 0 0 {v * 14:.1f}px alpha(#{ac}, {k * 0.5 * fade:.3f}); }}"
            prov.load_from_data(css.encode())
        self.tween(w, 0.0, 1.0, max(self.tok(w, "popMs"), 60) * 3, paint, done=lambda: prov.load_from_data(b""), key="_gk_rp", min_dt=32)

    @staticmethod
    def _rest_margins(w):
        """The (top, start, end) margins a motion moves w away from and back to: the app's own, saved while any motion
        runs, so a motion that starts mid-way through another one doesn't take the shifted margins for the rest pose."""
        m = getattr(w, "_gk_m0", None)
        if m is None:
            m = w._gk_m0 = (w.get_margin_top(), w.get_margin_start(), w.get_margin_end())
        return m

    @staticmethod
    def _restore_margins(w, m0):
        w.set_margin_top(m0[0])
        w.set_margin_start(m0[1])
        w.set_margin_end(m0[2])
        w._gk_m0 = None

    def row_enter(self, w, style_key="rowEnter", ms_key="rowEnterMs"):
        """Make a freshly built row / card arrive with the entrance style, one after another (the first 24 of a burst)."""
        style = int(self.t[style_key])
        if not style or not self.t["anims"] or self.t[ms_key] <= 0:
            return
        idx = self._enter_n
        self._enter_n += 1
        if self._enter_reset:
            GLib.source_remove(self._enter_reset)
        self._enter_reset = GLib.timeout_add(120, lambda: (setattr(self, "_enter_n", 0), setattr(self, "_enter_reset", 0), False)[2])
        if idx >= 24:
            return
        delay = int(idx * self.ms(self.t["staggerMs"]))
        w.set_opacity(0.0)
        ease = ease_elastic if style in (4, 6) else ease_out
        lite = self.lite()

        def start():
            m0 = self._rest_margins(w)

            def apply(v):
                w.set_opacity(max(0.0, min(1.0, v * 1.5)))
                if lite:
                    return
                d = max(0, int(16 * (1 - v)))
                if style in (2, 4, 6):
                    w.set_margin_start(m0[1] + d)
                if style in (3, 6):
                    w.set_margin_top(m0[0] + d)
                if style == 5:
                    w.set_margin_start(m0[1] + d * 3)
                    w.set_margin_end(m0[2] + d * 3)
            self.tween(w, 0.0, 1.0, self.t[ms_key], apply, ease=ease, key="_gk_re",
                       done=lambda: (self._restore_margins(w, m0), w.set_opacity(1.0)))
            return False
        hid = []
        hid.append(w.connect("map", lambda _w: (w.disconnect(hid[0]), GLib.timeout_add(delay, start))[0] and None))

    def banner_motion(self, lb, kind):
        """Animate a banner that was just shown (bannerAnim), wobble it for errors (bannerShake) and pulse warnings (bannerPulse)."""
        style = int(self.tok(lb, "bannerAnim"))
        lite = self.lite()
        moving = (self.t["anims"] and style) or (kind == "bad" and self.t["anims"] and not lite and self.tok(lb, "bannerShake"))
        m0 = self._rest_margins(lb) if moving else None     # the app's own margins (habitsui pads its banner): back to them, not 0
        if self.t["anims"] and style:
            ease = {3: ease_elastic, 4: ease_bounce}.get(style, ease_out)
            ms = self.tok(lb, "fadeMs" if style in (1, 5) else "slideMs")

            def apply(v):
                lb.set_opacity(max(0.0, min(1.0, v * 1.4)))
                if lite:
                    return
                lb.set_margin_top(m0[0] + (0 if style in (1, 5) else max(0, int((24 if style == 4 else 14) * (1 - v)))))
                if style == 5:
                    d = max(0, int(40 * (1 - v)))
                    lb.set_margin_start(m0[1] + d)
                    lb.set_margin_end(m0[2] + d)
            self.tween(lb, 0.0, 1.0, ms, apply, ease=ease, key="_gk_bm",
                       done=lambda: (self._restore_margins(lb, m0), lb.set_opacity(1.0)))
        if kind == "bad" and self.t["anims"] and not lite and self.tok(lb, "bannerShake"):
            def shake(v):
                off = 10 * math.exp(-4 * v) * math.sin(v * 6 * math.pi)
                lb.set_margin_start(m0[1] + max(0, int(off)))
                lb.set_margin_end(m0[2] + max(0, int(-off)))
            self.tween(lb, 0.0, 1.0, 520, shake, done=lambda: self._restore_margins(lb, m0), ease=lambda x: x, key="_gk_bs")
        if kind in ("warn", "bad") and self.t["anims"] and not lite and self.tok(lb, "bannerPulse"):
            prov = getattr(lb, "_gk_pulse", None)
            if prov is None:
                prov = lb._gk_pulse = Gtk.CssProvider()
                lb.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            col = self.c["error" if kind == "bad" else "warn"]
            self.tween(lb, 0.0, 1.0, 1300, lambda v: prov.load_from_data(
                f"* {{ box-shadow: 0 0 {4 + 14 * math.sin(v * 3 * math.pi) ** 2:.1f}px alpha(#{col}, {0.75 * math.sin(v * 3 * math.pi) ** 2:.3f}); }}".encode()),
                done=lambda: prov.load_from_data(b""), ease=lambda x: x, key="_gk_bp", min_dt=40)

    def stagger(self, widgets, style=None):
        """Bring freshly built pieces (the children of a detail panel) in one after another: fade, rise or slide in,
        per the staggerIn / staggerInMs / staggerMs tokens. Pass a container to animate its children."""
        if isinstance(widgets, Gtk.Container):
            widgets = widgets.get_children()
        style = int(self.t["staggerIn"]) if style is None else style
        dur = self.t["staggerInMs"]
        if not style or not self.t["anims"] or self.ms(dur) <= 0:
            return
        lite = self.lite()
        step = self.ms(max(self.t["staggerMs"], 18) * 1.6)
        for i, w in enumerate(widgets[:14]):
            w.set_opacity(0.0)
            m0 = self._rest_margins(w)

            def apply(v, w=w, m0=m0):
                w.set_opacity(max(0.0, min(1.0, v * 1.3)))
                if lite or style == 1:
                    return
                d = int(14 * (1 - v))
                if style == 2:
                    w.set_margin_top(m0[0] + d)
                else:
                    w.set_margin_start(m0[1] + d * 2)

            def start(w=w, m0=m0, apply=apply):
                self.tween(w, 0.0, 1.0, dur, apply, key="_gk_st",
                           done=lambda: (w.set_opacity(1.0), self._restore_margins(w, m0)))
                return False
            GLib.timeout_add(int(i * step), start) if i else start()

    def swapper(self):
        """A holder for paged content (a storage box, a page of results): `.put(widget, direction)` slides the new
        content in from the right (+1) or the left (-1), crossfades for 0, per the swapSlide / slideMs tokens. The old
        child is dropped once the move is over."""
        st = Gtk.Stack()
        st.set_hhomogeneous(False)
        st.set_vhomogeneous(False)
        st.set_interpolate_size(True)
        n = [0]

        def put(widget, direction=0):
            old = st.get_visible_child()
            n[0] += 1
            widget.show_all()
            st.add_named(widget, f"p{n[0]}")
            ms = int(self.ms(self.t["slideMs"])) if self.t["swapSlide"] and old is not None and not self.lite() else 0
            T = Gtk.StackTransitionType
            st.set_transition_type(T.NONE if not ms else T.SLIDE_LEFT if direction > 0 else T.SLIDE_RIGHT if direction < 0 else T.CROSSFADE)
            st.set_transition_duration(ms)
            st.set_visible_child(widget)
            if old is not None:
                GLib.timeout_add(ms + 40, lambda: (old.get_parent() is st and st.remove(old), False)[1])
        st.put = put
        return st

    def shake(self, w):
        """Wobble a widget sideways (a refused action, a wrong answer). shakeOnError token."""
        if not (self.t["anims"] and self.t["shakeOnError"]) or self.lite():
            return
        m0 = self._rest_margins(w)

        def apply(v):
            off = int(9 * math.exp(-4 * v) * math.sin(v * 6 * math.pi))
            w.set_margin_start(m0[1] + max(0, off))
            w.set_margin_end(m0[2] + max(0, -off))
        self.tween(w, 0.0, 1.0, 480, apply, ease=lambda x: x, key="_gk_sh", done=lambda: self._restore_margins(w, m0))

    def flash(self, w, role="ok"):
        """A glow in a palette role that swells and fades on the widget: something just landed here (flashMs token)."""
        if not self.t["anims"] or self.t["flashMs"] <= 0:
            return
        prov = getattr(w, "_gk_flp", None)      # not "_gk_fl": that attribute is the tween's generation counter below
        if prov is None:
            prov = w._gk_flp = Gtk.CssProvider()
            w.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 3)
        col = self.c.get(role, self.c["accent"])

        def paint(v):
            k = math.sin(min(v * 1.6, 1.0) * math.pi / 2) * (1 - v) ** 0.7
            prov.load_from_data((f"* {{ background-color: alpha(#{col}, {0.28 * k:.3f}); border-color: alpha(#{col}, {0.9 * k:.3f}); "
                                 f"box-shadow: 0 0 0 {2 + 5 * v:.1f}px alpha(#{col}, {0.4 * k:.3f}), 0 0 {18 * k:.1f}px alpha(#{col}, {0.5 * k:.3f}); }}").encode())
        self.tween(w, 0.0, 1.0, self.t["flashMs"], paint, ease=lambda x: x, key="_gk_fl", min_dt=30,
                   done=lambda: prov.load_from_data(b""))

    def count_to(self, label, value, fmt="{:d}"):
        """Roll a label's number to `value` (countUp / countMs tokens); text that is not a whole number is just set."""
        import re
        try:
            new = int(value)
            old = int(re.sub(r"[^\d-]", "", label.get_text()) or 0)
        except (TypeError, ValueError):
            label.set_text(str(value))
            return
        if not self.t["countUp"] or not self.t["anims"] or old == new or self.ms(self.t["countMs"]) <= 0:
            label.set_text(fmt.format(new))
            return
        self.tween(label, float(old), float(new), self.t["countMs"], lambda v: label.set_text(fmt.format(int(round(v)))),
                   ease=ease_out_q, key="_gk_cu", min_dt=24)

    def _close_anim(self, win):
        """Fade/move the window out before it goes (closeAnim). Apps that handle delete-event themselves never get here."""
        if getattr(win, "_gk_closing", False):
            return False
        win._gk_closing = self.leave(win, win.box, win.destroy)
        return win._gk_closing

    def stack(self):
        """A Gtk.Stack that follows the pageTransition / pageMs tokens, live."""
        st = Gtk.Stack()
        self.apply_stack(st)
        self._stacks.add(st)
        return st

    def apply_stack(self, stack, tokens=None):
        """Give a Gtk.Stack the page-change transition and length chosen in the tokens."""
        t = tokens or self.t
        names = ("NONE", "CROSSFADE", "SLIDE_LEFT_RIGHT", "SLIDE_UP_DOWN", "OVER_UP", "OVER_DOWN", "OVER_LEFT", "OVER_RIGHT", "UNDER_UP",
                 "UNDER_DOWN", "UNDER_LEFT", "UNDER_RIGHT", "SLIDE_LEFT", "SLIDE_RIGHT", "SLIDE_UP", "SLIDE_DOWN")
        stack.set_transition_type(getattr(Gtk.StackTransitionType, names[int(t["pageTransition"]) % 16]))
        stack.set_transition_duration(int(0 if not t["anims"] or t["animSpeed"] <= 0 else t["pageMs"] * 100.0 / t["animSpeed"]))

    # ── sound ────────────────────────────────────────────────────────────
    def sfx(self, event, widget=None, tokens=None, force=False):
        """Play a short UI sound ('Click', 'Hover', 'Toggle', 'Open', 'Ok', 'Bad') if the sfx token is on.
        force ignores the on/off switches (ui-studio's Play buttons); tokens overrides the kit's own."""
        import subprocess
        import time
        t = tokens or (self.sfx_scope(widget) if widget is not None and self.sfx_scope else None) or self.t
        if not force and (not t.get("sfx") or (event in SFX_QUIET and not t.get("sfxHover"))):
            return
        now = time.monotonic()
        if now - self._sfx_last.get(event, 0) < 0.04:
            return
        self._sfx_last[event] = now
        self._sfx_procs = [p for p in self._sfx_procs if p.poll() is None]
        if len(self._sfx_procs) >= 6:
            return
        try:
            path = sfx_file(event, t)
            if path:
                self._sfx_procs.append(subprocess.Popen(["pw-play", path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                        stderr=subprocess.DEVNULL))
        except (OSError, ValueError):
            pass    # no sound is never worth a crash

    def sfx_button(self, b, click="Click", hover="Hover"):
        """Give a widget its press (and optional hover) sound; buttons are Click/Hover, tab and segmented buttons pick an item."""
        b.connect("clicked", lambda w: self.sfx(click, w))
        if hover:
            b.connect("enter-notify-event", lambda w, _e: (self.sfx(hover, w), False)[1])
        return b

    def _autohide(self, lb, text, token, say):
        """Clear a banner / status line by itself after the `token` behaviour's seconds (0 = never)."""
        lb._hide_id = getattr(lb, "_hide_id", 0) + 1
        n, mine = int(self.t[token]), lb._hide_id
        if n and text:
            GLib.timeout_add_seconds(n, lambda: (say("", "") if lb._hide_id == mine else None, False)[1])

    def hand(self, w, token):
        """Pointer cursor over w while the behaviour token `token` is on (checked on every entry, so it is live)."""
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

        def enter(x, _e):
            win = x.get_window()
            if win is not None and self.t[token]:
                win.set_cursor(Gdk.Cursor.new_from_name(x.get_display(), "pointer"))
            return False
        w.connect("enter-notify-event", enter)
        w.connect("leave-notify-event", lambda x, _e: (x.get_window().set_cursor(None) if x.get_window() is not None else None, False)[1])
        return w

    def _select_all(self, e):
        if self.t["fieldSelectAll"]:
            GLib.idle_add(lambda: (e.select_region(0, -1), False)[1])

    def sfx_entry(self, e):
        e.connect("focus-in-event", lambda w, _e: (self.sfx("Focus", w), self._select_all(w), False)[2])
        e.connect("changed", lambda w: self.sfx("Type", w) if w.has_focus() else None)
        return e

    def sfx_hover_press(self, w, press, hover):
        """The same for an EventBox / ListBoxRow, which have no 'clicked' signal."""
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        if hover:
            w.connect("enter-notify-event", lambda x, _e: (self.sfx(hover, x), False)[1])
        if press:
            w.connect("button-press-event", lambda x, _e: (self.sfx(press, x), False)[1])
        return w

    # ── motion ───────────────────────────────────────────────────────────
    def ms(self, base):
        """A duration in ms scaled by the animSpeed token (0 = instant)."""
        sp = self.t["animSpeed"]
        return 0 if sp <= 0 or not self.t["anims"] else base * 100.0 / sp

    def lite(self):
        """True when the costly motions (layout changes, ripples, glows) should be skipped: always (motionBudget 'Never'), or
        automatically for a few seconds after frames were seen to run late (motionBudget 'Auto')."""
        mode = int(self.t["motionBudget"])
        return mode == 2 or (mode == 0 and GLib.get_monotonic_time() < self._lite_until)

    def _frame_seen(self, now_us):
        """Called for every animation frame: three late frames (> 45 ms) within half a second switch lite mode on for 4 s."""
        last, self._ft_last = self._ft_last, now_us
        if not last or now_us - last < 45000:
            return
        self._late = [t for t in self._late if now_us - t < 500000] + [now_us]
        if len(self._late) >= 3:
            self._lite_until = now_us + 4000000

    def tween(self, widget, frm, to, ms, apply, done=None, ease=ease_out, key="_gk_tw", min_dt=0):
        """Run apply(value) from frm to to on the widget's frame clock; a new tween on the same widget
        and key replaces the previous one (give independent animations on one widget their own `key`).
        min_dt (ms) skips frames that come sooner than that after the last apply: for costly updates such as a CSS reload."""
        ms = self.ms(ms)
        tid = getattr(widget, key, 0) + 1
        setattr(widget, key, tid)
        if ms <= 0:
            apply(to)
            if done:
                done()
            return
        t0, last = [None], [-1e9]

        def tick(w, clock):
            if getattr(widget, key, 0) != tid:
                return False
            now = clock.get_frame_time()
            self._frame_seen(now)
            t0[0] = now if t0[0] is None else t0[0]
            x = min(1.0, (now - t0[0]) / (ms * 1000.0))
            if x >= 1.0 or not min_dt or (now - last[0]) >= min_dt * 1000:
                last[0] = now
                apply(frm + (to - frm) * ease(x))
            if x >= 1.0:
                if done:
                    done()
                return False
            return True
        widget.add_tick_callback(tick)

    def on_map(self, w, fn):
        """Run fn() once, the first time `w` is shown on screen (entrance motion that must not play while hidden)."""
        if w.get_mapped():
            GLib.idle_add(lambda: (fn(), False)[1])
            return
        hid = []
        hid.append(w.connect("map", lambda _w: (w.disconnect(hid[0]), GLib.idle_add(lambda: (fn(), False)[1]))[0] and None))

    def fade(self, widget, frm, to, ms=180, done=None):
        self.tween(widget, frm, to, ms, widget.set_opacity, done)

    def cascade(self, store, items, on_first=None, step=None, lead=10):
        """Append `items` to a Gtk.ListStore one after another on the frame clock (the first `lead`, then rest)."""
        step = self.ms(self.t["cascadeMs"] if step is None else step)
        key = getattr(store, "_gk_fill", 0) + 1
        store._gk_fill = key
        if step <= 0 or len(items) < 2:
            for it in items:
                store.append(it)
            if on_first and items:
                on_first()
            return
        n, t0 = [0], [None]
        holder = getattr(store, "_gk_widget", None)

        def add_until(want):
            while n[0] < min(want, len(items)):
                store.append(items[n[0]])
                if n[0] == 0 and on_first:
                    on_first()
                n[0] += 1

        if holder is None:
            add_until(len(items))
            return

        def tick(w, clock):
            if store._gk_fill != key:
                return False
            now = clock.get_frame_time()
            t0[0] = now if t0[0] is None else t0[0]
            want = int((now - t0[0]) / (step * 1000.0)) + 1
            add_until(len(items) if want >= lead else want)
            return n[0] < len(items)
        holder.add_tick_callback(tick)

    # ── widgets ──────────────────────────────────────────────────────────
    def window(self, app, title, width, height, app_id=None, show=True):
        """An undecorated, solid window; `win.box` is the panel everything goes into. show=False: not mapped yet
        (a layer-shell surface has to be set up first; run_app shows it afterwards)."""
        win = Gtk.ApplicationWindow(application=app)
        win.get_style_context().add_class("guikit")
        win.set_title(title)
        win.set_decorated(False)
        win.set_default_size(width, height)
        win.set_skip_taskbar_hint(True)
        win.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.box.get_style_context().add_class("gk-panel")
        win.add(win.box)
        if show:
            win.show_all()
        return win
