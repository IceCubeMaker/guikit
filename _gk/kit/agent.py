"""Agent front ends: terminals, diffs, markdown, numbered lines."""
from ..base import GLib, Gdk, Gtk, Pango, gi, os
from ..tokens import DEFAULT_COLORS, load_ansi, mono_font


class _Agent:
    # ── terminals, diffs, markdown (agent front ends) ────────────────────
    def terminal(self, argv, cwd=None, env=None, on_exit=None, on_enter=None, on_activity=None, scrollback=20000, restart=True):
        """A real terminal (Vte) running argv in cwd, in the theme's ANSI colours and mono font. Nothing runs until
        .spawn(). env adds to the environment. Callbacks: on_exit(status), on_enter() when Enter is pressed (a prompt
        was sent; return True to hold the key back and send it later with .send_enter()), on_activity() at most
        twice a second while the output changes. With `restart`, Enter after the
        program exited starts it again. Ctrl+Shift+C / V copy / paste. Returns a box: .spawn(), .insert(text) (pasted,
        then focused), .feed(text) (shown, not sent), .term, .started, .dead, .pid. Without Vte it is an empty state."""
        try:
            gi.require_version("Vte", "2.91")
            from gi.repository import Vte
        except (ImportError, ValueError):
            box = self.empty("⌨", "No terminal here: this program was built without Vte")
            box.spawn = box.insert = box.feed = box.send_enter = lambda *_a: None
            box.term, box.started, box.dead, box.pid = None, False, True, None
            return box
        box = Gtk.Box()
        box.get_style_context().add_class("gk-terminal")
        term = Vte.Terminal()
        mono, size = mono_font()
        term.set_font(Pango.FontDescription(f"{mono} {size}"))
        term.set_scrollback_lines(scrollback)
        term.set_mouse_autohide(True)
        term.set_allow_hyperlink(True)
        box.pack_start(term, True, True, 0)
        box.pack_start(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=term.get_vadjustment()), False, False, 0)
        box.term, box.started, box.dead, box.pid = term, False, False, None
        last = [0]

        def rgba(role_or_hex):
            c = Gdk.RGBA()
            c.parse("#" + (self.c.get(role_or_hex) or role_or_hex))
            return c

        def recolor(_k=None):
            term.set_colors(rgba("fg"), rgba("bg"), [rgba(h) for h in load_ansi(self.c)])
        recolor()
        self.on_change(recolor, box)

        def spawned(_t, pid, err, *_a):
            box.pid = pid if pid and pid > 0 else None
            if box.pid is None:                          # could not start: Enter (with restart) tries again
                box.dead = True
                msg = err.message if err else "could not start"
                hint = " - press Enter to try again" if restart else ""
                term.feed(f"\r\n\x1b[2m[{os.path.basename(str(argv[0]))}: {msg}{hint}]\x1b[0m\r\n".encode())

        def spawn():
            box.dead, box.started = False, True
            envv = [f"{k}={v}" for k, v in {**os.environ, **(env or {})}.items()]
            term.spawn_async(Vte.PtyFlags.DEFAULT, str(cwd or os.getcwd()), [str(a) for a in argv], envv,
                             GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, spawned)

        def exited(_t, status):
            box.dead, box.pid = True, None
            hint = " - press Enter to start it again" if restart else ""
            term.feed(f"\r\n\x1b[2m[{os.path.basename(str(argv[0]))} exited ({status}){hint}]\x1b[0m\r\n".encode())
            if on_exit:
                on_exit(status)

        def key(_t, ev):
            enter = ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
            if box.dead and enter and restart:
                term.reset(True, True)
                spawn()
                return True
            cs = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
            if (ev.state & cs) == cs and ev.keyval in (Gdk.KEY_C, Gdk.KEY_c):
                term.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if (ev.state & cs) == cs and ev.keyval in (Gdk.KEY_V, Gdk.KEY_v):
                term.paste_clipboard()
                return True
            if enter and on_enter and not box.dead:
                return bool(on_enter())
            return False

        def changed(_t):
            now = GLib.get_monotonic_time()
            if on_activity and now - last[0] > 500000:
                last[0] = now
                on_activity()
        term.connect("child-exited", exited)
        term.connect("key-press-event", key)
        term.connect("contents-changed", changed)

        def insert(text):
            term.paste_text(text)
            term.grab_focus()
        box.spawn, box.insert = spawn, insert
        box.send_enter = lambda: term.feed_child(b"\r")
        box.feed = lambda text: term.feed(text.encode() if isinstance(text, str) else text)
        return box

    _ANSI_RE = None

    def diff_view(self, diff_text="", on_hunk=None, files=True):
        """A unified diff (git diff output) in the mono font: old / new line numbers in a dim gutter, added and removed
        lines tinted ok / error, hunk headers in info, one bold header per file (with +adds −dels when `files`).
        on_hunk(path, index, hunk_text) adds a small "Undo hunk" button to each hunk header.
        .set(diff_text), .files() -> [(path, adds, dels)], .scroll_to(path). Returns a scrolled window."""
        import re
        if type(self)._ANSI_RE is None:
            type(self)._ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_monospace(True)
        tv.set_left_margin(6)
        tv.set_right_margin(10)
        tv.set_wrap_mode(Gtk.WrapMode.CHAR if self.t["codeWrap"] else Gtk.WrapMode.NONE)
        tv.get_style_context().add_class("gk-diff")
        buf = tv.get_buffer()
        tags = {n: buf.create_tag(n) for n in ("add", "del", "hunk", "meta", "file", "gutter", "ctx")}
        st = {"files": [], "marks": {}, "text": ""}

        def rgba(role, a=1.0):
            r, g, b = self.rgb(role)
            return Gdk.RGBA(r, g, b, a)

        def paint(_k=None):
            tags["add"].set_property("foreground-rgba", rgba("ok"))
            tags["add"].set_property("paragraph-background-rgba", rgba("ok", 0.10))
            tags["del"].set_property("foreground-rgba", rgba("error"))
            tags["del"].set_property("paragraph-background-rgba", rgba("error", 0.10))
            tags["hunk"].set_property("foreground-rgba", rgba("info"))
            tags["hunk"].set_property("paragraph-background-rgba", rgba("info", 0.07))
            tags["meta"].set_property("foreground-rgba", rgba("dim"))
            tags["ctx"].set_property("foreground-rgba", rgba("sub"))
            tags["gutter"].set_property("foreground-rgba", rgba("dim", 0.75))
            tags["file"].set_property("foreground-rgba", rgba("fg"))
            tags["file"].set_property("weight", Pango.Weight.BOLD)
            tags["file"].set_property("paragraph-background-rgba", rgba("fg", 0.06))
            tags["file"].set_property("pixels-above-lines", 10)
            tags["file"].set_property("pixels-below-lines", 4)
        paint()
        self.on_change(paint, tv)

        def parse(text):
            """-> [(path, [lines of (kind, old_no, new_no, text)], adds, dels, hunks)]"""
            out, cur, old, new = [], None, 0, 0
            for line in type(self)._ANSI_RE.sub("", text).splitlines():
                if line.startswith("diff --git "):
                    m = re.match(r"diff --git a/(.*) b/(.*)", line)
                    cur = [m.group(2) if m else line[11:], [], 0, 0, []]
                    out.append(cur)
                    continue
                if cur is None:                      # a bare hunk list without "diff --git" headers
                    cur = ["", [], 0, 0, []]
                    out.append(cur)
                if line.startswith(("+++ ", "--- ")):
                    if line.startswith("+++ ") and not cur[0]:
                        cur[0] = line[4:].removeprefix("b/")
                    continue
                if line.startswith("@@"):
                    m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", line)
                    old, new = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
                    cur[4].append([line])
                    cur[1].append(("hunk", None, None, line))
                elif line.startswith("+"):
                    cur[1].append(("add", None, new, line))
                    cur[2] += 1
                    new += 1
                elif line.startswith("-"):
                    cur[1].append(("del", old, None, line))
                    cur[3] += 1
                    old += 1
                elif line.startswith(" "):
                    cur[1].append(("ctx", old, new, line))
                    old, new = old + 1, new + 1
                else:
                    if cur[1] and not line.startswith(("index ", "similarity ")):
                        cur[1].append(("meta", None, None, line))
                    elif line.startswith(("new file", "deleted file", "Binary", "rename ")):
                        cur[1].append(("meta", None, None, line))
                    continue
                if cur[4] and not line.startswith("@@"):
                    cur[4][-1].append(line)
            return out

        def hunk_button(path, idx, body):
            b = self.button("Undo hunk", lambda: on_hunk(path, idx, body), "sm ghost")
            b.set_tooltip_text("Revert just this part of the change")
            return b

        def set_(text):
            st["text"] = text or ""
            buf.set_text("")
            st["marks"].clear()
            parsed = parse(st["text"])
            st["files"] = [(p, a, d) for p, _l, a, d, _h in parsed]
            end = buf.get_end_iter
            if not parsed:
                buf.insert_with_tags(end(), "No changes\n", tags["meta"])
                return
            for path, lines, adds, dels, hunks in parsed:
                st["marks"][path] = buf.create_mark(None, end(), True)
                if files:
                    buf.insert_with_tags(end(), f" {path or '(diff)'}   +{adds} −{dels}\n", tags["file"])
                hi = -1
                for kind, o, n, line in lines:
                    gut = f"{'' if o is None else o:>5} {'' if n is None else n:>5}  "
                    if kind == "hunk":
                        hi += 1
                        buf.insert_with_tags(end(), " " * 13, tags["gutter"], tags["hunk"])
                        buf.insert_with_tags(end(), line + "  ", tags["hunk"])
                        if on_hunk and hi < len(hunks):
                            w = hunk_button(path, hi, "\n".join(hunks[hi]) + "\n")
                            tv.add_child_at_anchor(w, buf.create_child_anchor(end()))
                            w.show_all()
                        buf.insert_with_tags(end(), "\n", tags["hunk"])
                        continue
                    if kind == "meta":
                        buf.insert_with_tags(end(), " " * 13 + line + "\n", tags["meta"])
                        continue
                    buf.insert_with_tags(end(), gut, tags["gutter"], tags[kind])
                    buf.insert_with_tags(end(), line[1:] + "\n", tags[kind])

        def scroll_to(path):
            m = st["marks"].get(path)
            if m:
                tv.scroll_to_mark(m, 0.0, True, 0.0, 0.0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        sw.get_style_context().add_class("gk-diff-frame")
        sw.set, sw.files, sw.scroll_to, sw.view = set_, lambda: list(st["files"]), scroll_to, tv
        set_(diff_text)
        return sw

    def md_inline(self, text):
        """Pango markup for one line of markdown: `code`, **bold**, *em* / _em_, [links](url); the rest escaped."""
        import re
        teal = "#" + self.c.get("teal", DEFAULT_COLORS.get("teal", "94e2d5"))
        parts = re.split(r"(`[^`\n]+`)", text)
        out = []
        for i, seg in enumerate(parts):
            if i % 2:
                out.append(f'<span font_family="monospace" foreground="{teal}">{GLib.markup_escape_text(seg[1:-1])}</span>')
                continue
            s = GLib.markup_escape_text(seg)
            s = re.sub(r"\[([^\]\n]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
            s = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", s)
            s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
            s = re.sub(r"(?<![\w])_([^_\n]+)_(?![\w])", r"<i>\1</i>", s)
            out.append(s)
        return "".join(out)

    def markdown(self, text="", stream=False):
        """Rendered markdown for agent replies and summaries: # headings, paragraphs, - / 1. lists, > quotes, ``` fenced
        code (code_block), | tables | as mono text, and inline `code`, **bold**, *em*, [links](url). Text is selectable.
        .set(text) re-renders; .append(chunk) adds streamed text (rendering is batched per frame; an unclosed fence
        shows as code while it grows; `stream` is accepted but no longer changes anything). Returns a vertical box."""
        import re
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=max(4, self.token("gap") // 2))
        box.get_style_context().add_class("gk-markdown")
        st = {"text": text or "", "queued": False}

        def para(markup, cls="gk-body"):
            lb = self.label("", cls)
            lb.set_markup(markup)
            lb.set_line_wrap(True)
            lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_selectable(True)
            lb.set_can_focus(False)
            lb.set_xalign(0.0)
            return lb

        def blocks(src):
            lines, i, out = src.split("\n"), 0, []
            while i < len(lines):
                ln = lines[i]
                if ln.lstrip().startswith("```"):
                    body, i = [], i + 1
                    while i < len(lines) and not lines[i].lstrip().startswith("```"):
                        body.append(lines[i])
                        i += 1
                    out.append(("code", "\n".join(body)))
                    i += 1
                    continue
                m = re.match(r"^(#{1,6})\s+(.*)", ln)
                if m:
                    out.append(("h", (len(m.group(1)), m.group(2))))
                elif re.match(r"^\s*([-*+]|\d+[.)])\s+", ln):
                    items = []
                    while i < len(lines) and re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[i]):
                        mm = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)", lines[i])
                        items.append((len(mm.group(1)) // 2, "•" if mm.group(2) in "-*+" else mm.group(2), mm.group(3)))
                        i += 1
                    out.append(("list", items))
                    continue
                elif ln.startswith(">"):
                    q = []
                    while i < len(lines) and lines[i].startswith(">"):
                        q.append(lines[i].lstrip("> "))
                        i += 1
                    out.append(("quote", " ".join(q)))
                    continue
                elif ln.lstrip().startswith("|"):
                    t = []
                    while i < len(lines) and lines[i].lstrip().startswith("|"):
                        if not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):
                            t.append(lines[i].strip())
                        i += 1
                    out.append(("code", "\n".join(t)))
                    continue
                elif ln.strip():
                    p = [ln]
                    while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(#{1,6}\s|```|>|\s*([-*+]|\d+[.)])\s|\s*\|)", lines[i + 1]):
                        i += 1
                        p.append(lines[i])
                    out.append(("p", " ".join(s.strip() for s in p)))
                i += 1
            return out

        def render():
            st["queued"] = False
            for c in box.get_children():
                box.remove(c)
            for kind, val in blocks(st["text"]):
                if kind == "code":
                    w = self.code_block(val)
                    w.set_selectable(True)
                elif kind == "h":
                    lvl, t = val
                    w = para(self.md_inline(t), "gk-h2" if lvl <= 2 else "gk-body")
                    if lvl > 2:
                        w.set_markup(f"<b>{self.md_inline(t)}</b>")
                elif kind == "list":
                    w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    for depth, mark, t in val:
                        row = Gtk.Box(spacing=6)
                        row.set_margin_start(4 + depth * 16)
                        row.pack_start(self.label(mark, "gk-md-bullet"), False, False, 0)
                        row.pack_start(para(self.md_inline(t)), True, True, 0)
                        w.pack_start(row, False, False, 0)
                elif kind == "quote":
                    w = self.quote(val)
                else:
                    w = para(self.md_inline(val))
                box.pack_start(w, False, False, 0)
            box.show_all()
            return False

        def set_(t):
            st["text"] = t or ""
            render()

        def append(chunk):
            st["text"] += chunk
            if not st["queued"]:
                st["queued"] = True
                GLib.idle_add(render)
        box.set, box.append, box.text = set_, append, lambda: st["text"]
        self.on_change(lambda _k: render(), box)
        render()
        return box

    # ── status bits ──────────────────────────────────────────────────────
    LINE_STATES = {"running": "accent", "waiting": "warn", "done": "ok", "failed": "error", "skipped": "dim", "": "dim"}

    def lines(self, rows, on_pick=None):
        """Numbered, code-like lines: an automation (a trigger, then one agent per line), a pipeline, a step list.
        rows: [{"kw": "WHEN"|"RUN"|..., "text", "arg"? (quoted task, mono), "chips"? [(text, kind)], "trig"? bool, "state"? }]
        (state: running waiting done failed skipped). on_pick(i) when a line is clicked. .set_state(i, state), .set_rows(rows).
        Web twin: gk-lines in tools/guikit/web."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.get_style_context().add_class("gk-lines")
        st = {"rows": [], "nums": []}

        def build(rows):
            for c in box.get_children():
                box.remove(c)
            st["rows"], st["nums"] = list(rows), []
            for i, r in enumerate(rows):
                line = Gtk.Box(spacing=self.token("gap"))
                num = self.label(str(i + 1), "gk-mono gk-chip " + ("r-accent2" if r.get("trig") else ""), 0.5)
                num.set_size_request(30, -1)
                num.set_valign(Gtk.Align.START)
                st["nums"].append(num)
                body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                head = Gtk.Box(spacing=8)
                kw = self.label(r.get("kw", ""), "gk-mono gk-caption", 0)
                kw.get_style_context().add_class("gk-accent" if not r.get("trig") else "gk-link")
                head.pack_start(kw, False, False, 0)
                t = self.label(r.get("text", ""), "gk-body", 0)
                t.set_ellipsize(Pango.EllipsizeMode.END)
                head.pack_start(t, False, False, 0)
                for text, kind in r.get("chips") or []:
                    head.pack_start(self.chip(text, kind), False, False, 0)
                body.pack_start(head, False, False, 0)
                if r.get("arg"):
                    a = self.label(r["arg"], "gk-mono gk-dim", 0)
                    a.set_ellipsize(Pango.EllipsizeMode.END)
                    body.pack_start(a, False, False, 0)
                card = self.card(body)
                line.pack_start(num, False, False, 0)
                line.pack_start(card, True, True, 0)
                if on_pick:
                    ev = Gtk.EventBox()
                    ev.add(line)
                    ev.connect("button-release-event", lambda _w, _e, i=i: (on_pick(i), False)[1])
                    self.sfx_hover_press(ev, None, "Row")
                    box.pack_start(ev, False, False, 0)
                else:
                    box.pack_start(line, False, False, 0)
                set_state(i, r.get("state", ""))
            box.show_all()

        def set_state(i, state):
            if i >= len(st["nums"]):
                return
            ctx = st["nums"][i].get_style_context()
            for role in set(self.LINE_STATES.values()) | {"accent2"}:
                ctx.remove_class("r-" + role)
            role = self.LINE_STATES.get(state or "", "dim") if state else ("accent2" if st["rows"][i].get("trig") else None)
            if role:
                ctx.add_class("r-" + role)
        box.set_state, box.set_rows = set_state, build
        build(rows)
        return box
