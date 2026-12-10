"""Window surfaces: plain windows, their open/close motion, the accent hairline."""
from ..base import GLib, Gtk, cairo, math, os
from ..util import ease_for, ease_out, ease_out_q, rgb


class _Window:
    def open_pose(self, box, v, tokens=None):
        """Put `box` where the open motion has it at progress v (0 = start pose, 1 = rest): margins per openStyle / openRise."""
        t = tokens or self.t
        rise, style = t["openRise"], int(t["openStyle"])
        d = max(0, int(rise * (1 - v)))
        top = bottom = start = end = 0
        if style == 0:
            top = d
        elif style == 2:
            top = bottom = start = end = d
        elif style == 3:
            start = d * 2
        elif style == 4:
            top = bottom = d
        elif style == 5:
            top, start = d, d
        elif style == 6:
            top = bottom = d // 3
            start = end = d * 2
        elif style == 7:
            top = bottom = start = end = d * 2
        elif style == 8:
            top, end = d, d
        for setter, val in ((box.set_margin_top, top), (box.set_margin_bottom, bottom), (box.set_margin_start, start), (box.set_margin_end, end)):
            setter(val)

    def open_anim(self, win):
        """The shared open motion (openStyle token: rise / fade / grow / slide ...), easing from openEase."""
        t = self.t
        self.sfx("Open", win)
        if getattr(win, "_gk_popup", False):
            return self._popup_open(win)
        if not t["openAnim"]:
            return

        lite = self.lite()      # a struggling screen gets a plain fade: moving the margins re-lays-out the whole window every frame

        def apply(v):
            if not lite:
                self.open_pose(win.box, v)
            win.set_opacity(max(0.0, min(1.0, v * 1.4)))
        win.set_opacity(0.0)
        self.tween(win, 0.0, 1.0, t["openMs"] * (0.6 if lite else 1), apply, ease=ease_for(t),
                   done=lambda: self.open_pose(win.box, 1.0))

    def _attach_setup(self, win, side, color):
        """Caelestia-style drawer: the popup is flush against the bar in the bar's colour, with concave flares where
        it meets the bar, and grows out of the bar edge (a clip that opens) instead of fading in."""
        r = int(self.t["radius"])
        color = color.lstrip("#")
        rgb = tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))
        win._gk_attach = side
        win._gk_reveal = 0.0
        win.box.get_style_context().add_class("gk-attach-" + side)
        if side == "top":
            win.box.set_margin_start(r)
            win.box.set_margin_end(r)
        else:
            win.box.set_margin_top(r)
            win.box.set_margin_bottom(r)

        def fillet(cr, rr):                       # the flare at the top-left of a drawer hanging from a top bar
            cr.move_to(0, 0)
            cr.line_to(rr, 0)
            cr.line_to(rr, rr)
            cr.arc_negative(0, rr, rr, 0, -math.pi / 2)
            cr.close_path()
            cr.fill()

        def draw(w, cr):
            ww, hh, v = w.get_allocated_width(), w.get_allocated_height(), w._gk_reveal
            if side == "top":
                cr.rectangle(0, 0, ww, max(1, hh * v))
            else:
                cr.rectangle(0, 0, max(1, ww * v), hh)
            cr.clip()
            cr.set_source_rgb(*rgb)
            ms = []
            if side == "top":
                ms = [cairo.Matrix(1, 0, 0, 1, 0, 0), cairo.Matrix(-1, 0, 0, 1, ww, 0)]
            else:
                ms = [cairo.Matrix(0, 1, 1, 0, 0, 0), cairo.Matrix(0, -1, 1, 0, 0, hh)]
            for m in ms:
                cr.save()
                cr.transform(m)
                fillet(cr, r)
                cr.restore()
            return False                          # carry on: the children draw inside the clip
        win.connect("draw", draw)

    @staticmethod
    def _plog(text):
        if os.environ.get("GUIKIT_ANCHOR_SIDE"):
            try:
                with open(os.path.expanduser("~/.cache/waybar-popup.log"), "a") as f:
                    f.write(text + "\n")
            except OSError:
                pass

    def _popup_open(self, win):
        """Bar popups: a short fade plus a slide out of the bar's side. A layer popup is placed beside the clicked
        pill once its size is known (still invisible), then fades in."""
        win.set_opacity(0.0)
        side = getattr(win, "_gk_side", "")
        t = {"openRise": 18, "openStyle": 3 if side == "left" else 0}

        def start():
            if getattr(win, "_gk_started", False) or getattr(win, "_gk_closing", False):
                return False                                    # already shown, or closed before it ever appeared
            win._gk_started = True
            if getattr(win, "_gk_attach", None):                # grow out of the bar
                win.set_opacity(1.0)
                if not self.t["anims"]:
                    win._gk_reveal = 1.0
                    win.queue_draw()
                    return False
                self.tween(win, 0.0, 1.0, 230, lambda v: (setattr(win, "_gk_reveal", v), win.queue_draw()),
                           ease=lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3, key="_gk_rv")
                return False
            if not self.t["anims"]:
                win.set_opacity(1.0)
                return False
            self.tween(win, 0.0, 1.0, 170, lambda v: (win.set_opacity(v), self.open_pose(win.box, v, t)),
                       done=lambda: self.open_pose(win.box, 1.0, t), ease=lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3)
            return False
        if not getattr(win, "_gk_layer", False):
            return start()

        # Place the surface before it is first mapped, from the size the content asks for: a layer surface that is
        # moved after it appears makes the compositor animate the move (the popup would travel across the screen).
        win.box.show_all()
        left = getattr(win, "_gk_side", "") == "left"
        w0 = max(win._gk_req_w, win.box.get_preferred_width()[0])           # the width this popup will have, fixed here:
        h0 = win.box.get_preferred_height_for_width(w0)[1]                   # a surface whose size changes after it maps
        win.set_default_size(w0, h0 if left else 1)                          # is moved by the compositor (it would travel)
        win.set_size_request(w0, h0 if left else -1)
        win._gk_placed = (w0, h0)
        win._gk_place(w0, h0)
        self._plog(f"  placed for {w0}x{h0} pos={os.environ.get('GUIKIT_ANCHOR_POS')}")

        def allocated(w, rect):                              # the real size can differ a little: nudge only if it does
            if rect.width > 1 and rect.height > 1:
                pw, ph = getattr(w, "_gk_placed", (0, 0))
                if abs(rect.width - pw) > 2 or (left and abs(rect.height - ph) > 2):
                    self._plog(f"  moved: {pw}x{ph} -> allocated={rect.width}x{rect.height}")
                    w._gk_placed = (rect.width, rect.height)
                    w._gk_place(rect.width, rect.height)
            if not getattr(w, "_gk_armed", False) and rect.width > 1 and rect.height > 1:
                w._gk_armed = True
                GLib.timeout_add(60, start)
        win.connect("size-allocate", allocated)
        GLib.timeout_add(500, start)                        # never stay invisible

    def _popup_close(self, win):
        """Quick fade-out for a popup; returns True when it took over the close."""
        if getattr(win, "_gk_closing", False):
            return True
        if not self.t["anims"]:
            return False
        win._gk_closing = True
        if not getattr(win, "_gk_started", False) and getattr(win, "_gk_layer", False):
            win.destroy()                                       # never shown: nothing to fade out, and no frames to run a fade on
            return True
        if getattr(win, "_gk_attach", None):                    # fold back into the bar
            self.tween(win, getattr(win, "_gk_reveal", 1.0), 0.0, 170, lambda v: (setattr(win, "_gk_reveal", v), win.queue_draw()),
                       done=win.destroy, key="_gk_rv", ease=lambda x: x * x)
            return True
        self.tween(win, 1.0, 0.0, 110, lambda v: win.set_opacity(v), done=win.destroy, key="_gk_cl")
        return True

    def leave(self, win, box, done):
        """Run the close motion (closeStyle / closeMs) on `win`, moving `box`, then call done(). False when closeAnim is off."""
        t = self.t
        if not (t["closeAnim"] and t["anims"] and t["closeMs"] > 0):
            return False
        style = int(t["closeStyle"])

        lite = self.lite()

        def apply(v):          # 1 -> 0
            win.set_opacity(max(0.0, min(1.0, v * 1.3)))
            if lite:
                return
            d = int(70 * (1 - v))
            for setter, val in ((box.set_margin_top, d if style == 1 else int(120 * (1 - v)) if style == 2 else 0),
                                (box.set_margin_bottom, d if style == 1 else 0),
                                (box.set_margin_start, d if style == 1 else int(260 * (1 - v)) if style == 3 else 0),
                                (box.set_margin_end, d if style == 1 else 0)):
                setter(val)

        def finish():
            for m in (box.set_margin_top, box.set_margin_bottom, box.set_margin_start, box.set_margin_end):
                m(0)
            done()
        self.tween(win, 1.0, 0.0, t["closeMs"], apply, done=finish, key="_gk_close", ease=ease_out_q if style else ease_out)
        return True

    def hairline(self):
        """The accent line that draws itself on open (kept under the header of windows that want the flourish)."""
        h = Gtk.Box()
        h.get_style_context().add_class("gk-hair")
        h.set_size_request(-1, 1)
        h.set_margin_start(self.t["pad"])
        h.set_margin_end(self.t["pad"])
        return h

    def reveal_hairline(self, h):
        """The accent hairline draws itself out from the centre."""
        pad = self.t["pad"]
        w = max(h.get_toplevel().get_allocated_width() - 2 * pad, 1) if h.get_toplevel() else 400

        def apply(v):
            m = int(pad + (w / 2) * (1 - v))
            h.set_margin_start(m)
            h.set_margin_end(m)
        if self.t["hairline"]:
            self.tween(h, 0.0, 1.0, self.t["hairlineMs"], apply)
        else:
            h.set_opacity(0)
