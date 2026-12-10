#!/usr/bin/env python3
"""guikit-gallery: every guikit widget on one screen. The living reference (and visual test) for the library:
copy from here when building a new GUI. Tabs: Overview, Forms, Lists, Feedback, More, Agents."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guikit  # noqa: E402
from guikit import Gtk, GLib, GdkPixbuf  # noqa: E402


def vbox(spacing=14):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)


def hbox(spacing=10):
    return Gtk.Box(spacing=spacing)


def sized(w, width):
    w.set_size_request(width, -1)
    w.set_hexpand(False)
    return w


def build(app):
    kit = guikit.Kit("guikit-gallery")
    win = kit.app_window(app, "guikit", 980, 760)
    win.title_sub.set_text("every widget, in the live theme")
    win.connect("key-press-event", lambda w, e: (w.close(), True)[1] if e.keyval == guikit.Gdk.KEY_Escape else False)
    stack = Gtk.Stack()
    stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    stack.set_transition_duration(int(kit.ms(160)))

    # ── overview ─────────────────────────────────────────────────────────
    ov = vbox(18)
    tiles = hbox(12)
    for lab, val, sub, kind in (("CPU", "37%", "8 cores", ""), ("Memory", "11.4 GB", "of 32 GB", "ok"),
                                ("Disk", "92%", "almost full", "warn"), ("Errors", "3", "last hour", "bad")):
        s = kit.stat(lab, val, sub, kind)
        s.set_hexpand(True)
        tiles.pack_start(s, True, True, 0)
    ov.pack_start(tiles, False, False, 0)
    row2 = hbox(12)
    c1 = vbox(8)
    c1.pack_start(kit.label("Load", "gk-h2"), False, False, 0)
    c1.pack_start(kit.spark([3, 5, 4, 8, 6, 9, 7, 11, 8, 12, 10, 14], 300, 48), False, False, 0)
    m = kit.meter(0.42)
    c1.pack_start(m, False, False, 4)
    m2 = kit.meter(0.78, "warn")
    c1.pack_start(m2, False, False, 0)
    m3 = kit.meter(0.95, "bad", thick=True)
    c1.pack_start(m3, False, False, 0)
    row2.pack_start(kit.card(c1), True, True, 0)
    c2 = hbox(18)
    for v, lab, k in ((0.72, "72", ""), (0.45, "45", "ok"), (0.9, "90", "bad")):
        c2.pack_start(kit.ring(v, 84, lab, k), False, False, 0)
    row2.pack_start(kit.card(c2), False, False, 0)
    ov.pack_start(row2, False, False, 0)
    people = hbox(10)
    for n in ("Ada", "Linus", "Grace", "Ken", "Margaret", "Dennis"):
        people.pack_start(kit.avatar(n, 40), False, False, 0)
    people.pack_start(kit.avatar("Game", 40, "teal", "🎮"), False, False, 0)      # emoji glyph; .look(role=, glyph=) restyles
    people.pack_start(kit.badge("12"), False, False, 8)
    people.pack_start(kit.badge("!", "bad"), False, False, 0)
    for txt, k in (("accent", ""), ("ok", "ok"), ("warn", "warn"), ("error", "bad"), ("info", "info"), ("off", "off")):
        people.pack_start(kit.chip(txt, k), False, False, 0)
    ov.pack_start(people, False, False, 0)
    big = hbox(18)                                    # portrait: photo/emoji/monogram, .set_focus(0-1, animate=True) lights the ring
    for n, (nm, role, g, f) in enumerate((("Ada", "accent", "🐱", 1.0), ("Linus", "teal", "🚀", 0.0))):
        big.pack_start(kit.portrait(nm, 110, role, g), False, False, 0)
        big.get_children()[-1].set_focus(f)
    big.pack_start(kit.qr("https://example.com", 110), False, False, 0)         # qr(text): needs python segno
    ov.pack_start(big, False, False, 0)
    ov.pack_start(kit.pane(kit.label("pane(): frosted glass over a backdrop() picture", "gk-body"), 14, 18), False, False, 0)
    typ = vbox(2)
    typ.pack_start(kit.label("Display 23", "gk-display"), False, False, 0)
    typ.pack_start(kit.label("Heading one", "gk-h1"), False, False, 0)
    typ.pack_start(kit.label("Heading two", "gk-h2"), False, False, 0)
    typ.pack_start(kit.label("Body text reads in the secondary colour and wraps nicely.", "gk-body"), False, False, 0)
    typ.pack_start(kit.label("Caption / dim helper text", "gk-caption"), False, False, 0)
    ov.pack_start(typ, False, False, 0)
    sk = vbox(6)
    for w in (220, 160, 190):
        sk.pack_start(kit.skeleton(w), False, False, 0)
    ov.pack_start(kit.card(sk), False, False, 0)
    stack.add_titled(kit.page(ov), "ov", "Overview")

    # ── forms ────────────────────────────────────────────────────────────
    fm = vbox(16)
    fm.pack_start(kit.search("Search settings"), False, False, 0)
    fm.pack_start(kit.form_row("Device name", kit.field("franzlaptop"), "Shown on the network."), False, False, 0)
    pw = kit.field("", "Password", password=True)
    fm.pack_start(kit.form_row("Password", pw), False, False, 0)
    btns = hbox(8)
    btns.pack_start(kit.button("Primary", None, "primary"), False, False, 0)
    btns.pack_start(kit.button("Default"), False, False, 0)
    btns.pack_start(kit.button("Tonal", None, "tonal"), False, False, 0)
    btns.pack_start(kit.button("Ghost", None, "ghost"), False, False, 0)
    btns.pack_start(kit.button("Danger", None, "danger"), False, False, 0)
    dis = kit.button("Disabled")
    dis.set_sensitive(False)
    btns.pack_start(dis, False, False, 0)
    fm.pack_start(btns, False, False, 0)
    fm.pack_start(kit.segmented([("a", "Daily"), ("b", "Weekly"), ("c", "Monthly")], "a", lambda k: None), False, False, 0)
    grp = kit.group("Settings", [
        kit.setting("Dark mode", "Follows the wallpaper palette", kit.switch(True, lambda v: None)),
        kit.setting("Volume", "Output level", sized(kit.slider(0, 100, 60, lambda v: None), 180)),
        kit.setting("Output device", "Where sound plays", kit.dropdown([("a", "Speakers"), ("b", "Headphones")], "a", lambda k: None)),
        kit.setting("Model", "kit.picker: searchable, grouped, with badges (long lists)", kit.picker(
            [{"key": "opencode/big-pickle", "label": "opencode/big-pickle", "group": "Free", "badge": "free", "badge_kind": "ok"},
             {"key": "openrouter/google/gemma-4-31b-it:free", "label": "openrouter/google/gemma-4-31b-it:free", "sub": "OpenRouter",
              "group": "Free", "badge": "free", "badge_kind": "ok"},
             {"key": "google/gemini-3.5-flash-lite", "label": "google/gemini-3.5-flash-lite", "group": "Free tier", "badge": "key"},
             {"key": "opencode/claude-sonnet-5-5", "label": "opencode/claude-sonnet-5-5", "group": "Paid", "badge": "paid", "badge_kind": "off"}],
            "opencode/big-pickle", lambda k: None, title="Model")),
        kit.setting("Notifications", "", Gtk.CheckButton()),
    ])
    fm.pack_start(grp, False, False, 0)
    stack.add_titled(kit.page(fm), "fm", "Forms")

    # ── lists ────────────────────────────────────────────────────────────
    ls = hbox(14)
    side = kit.sidebar([("--", "Places"), ("home", "⌂", "Home"), ("doc", "▤", "Documents"), ("--", "Devices"), ("disk", "⛁", "Disk")],
                       lambda k: side.current(k))
    side.current("home")
    side.set_size_request(190, -1)
    ls.pack_start(side, False, False, 0)
    col = vbox(8)
    col.pack_start(kit.crumbs(lambda p: None), False, False, 0)
    col.get_children()[0].set_path(os.path.expanduser("~/Projects/demo"))
    lb = kit.listbox()
    rows = []
    for i, (t_, s_) in enumerate((("Alpha", "first entry"), ("Bravo", "second entry"), ("Charlie", "third entry"), ("Delta", "fourth"))):
        right = kit.chip("new", "ok") if i == 1 else kit.button("⋯", None, "ghost icon")
        rows.append(kit.list_row(kit.avatar(t_, 32), t_, s_, right))
    kit.fill(lb, rows)
    lb.select_row(rows[0])
    col.pack_start(kit.scrolled(lb, 120, 260), False, False, 0)
    col.pack_start(kit.section("Cards"), False, False, 0)
    cards = hbox(10)
    for t_ in ("One", "Two", "Three"):
        cc = vbox(2)
        cc.pack_start(kit.label(t_, "gk-h2"), False, False, 0)
        cc.pack_start(kit.label("A clickable card", "gk-caption"), False, False, 0)
        cards.pack_start(kit.card(cc, clickable=True), True, True, 0)
    col.pack_start(cards, False, False, 0)
    col.pack_start(kit.empty("☕", "Nothing here yet"), False, False, 0)
    ls.pack_start(col, True, True, 0)
    stack.add_titled(kit.page(ls), "ls", "Lists")

    # ── feedback ─────────────────────────────────────────────────────────
    fb = vbox(14)
    for kind, txt in (("", "Heads up: this is informational."), ("ok", "Saved. Everything is in sync."),
                      ("warn", "Careful: this will restart the service."), ("bad", "Failed: the device is not reachable.")):
        fb.pack_start(kit.banner(txt, kind), False, False, 0)
    dl = hbox(10)
    dl.pack_start(kit.button("Confirm dialog", lambda: kit.confirm(win, "Delete 3 files?", "They go to the trash.", lambda: None, "Delete", True)), False, False, 0)
    dl.pack_start(kit.button("Ask dialog", lambda: kit.ask(win, "Rename", lambda t: None, "notes.txt", ok="Rename")), False, False, 0)
    dl.pack_start(kit.button("Menu", None, "tonal"), False, False, 0)
    dl.get_children()[2].connect("clicked", lambda b: kit.menu([("Open", lambda: None), ("Rename", lambda: None), None, ("Delete", lambda: None, False)], widget=b))
    dl.pack_start(kit.spinner(), False, False, 0)
    fb.pack_start(dl, False, False, 0)
    toast = kit.toast()
    toast.say("A toast line: working…", "busy")
    fb.pack_start(toast, False, False, 0)
    tabs = kit.tabs([("a", "Overview"), ("b", "Activity"), ("c", "Settings")], "a", lambda k: None)
    fb.pack_start(tabs, False, False, 0)
    hv = kit.tip(kit.button("Hover me", None, "ghost"), "A tooltip in the same style")
    hv.set_halign(Gtk.Align.START)
    fb.pack_start(hv, False, False, 0)
    stack.add_titled(kit.page(fb), "fb", "Feedback")

    # ── more: inputs, data, navigation ───────────────────────────────────
    mo = vbox(16)
    mo.pack_start(kit.stepper(["Account", "Network", "Review"], 1), False, False, 0)
    row = hbox(18)
    row.pack_start(kit.checkbox("Check box", True), False, False, 0)
    row.pack_start(kit.radio_group([("a", "Radio A"), ("b", "Radio B")], "a", lambda k: None, True), False, False, 0)
    row.pack_start(kit.spin(0, 100, 42, lambda v: None), False, False, 0)
    row.pack_start(kit.rating(3), False, False, 0)
    row.pack_start(kit.color_swatch("cba6f7", lambda h: None), False, False, 0)
    row.pack_start(kit.fab("+"), False, False, 0)
    mo.pack_start(row, False, False, 0)
    chips = hbox(6)
    for t_, a in (("Music", True), ("Video", False), ("Docs", True), ("Games", False)):
        chips.pack_start(kit.toggle_chip(t_, a), False, False, 0)
    chips.pack_start(kit.link("a link", None), False, False, 10)
    chips.pack_start(kit.avatar_group(["Ada", "Linus", "Grace", "Ken"]), False, False, 10)
    mo.pack_start(chips, False, False, 0)
    mo.pack_start(kit.form_row("Slider with value", kit.slider_value(0, 100, 35, lambda v: None, fmt="{:.0f}%", width=260)), False, False, 0)
    mo.pack_start(kit.form_row("Notes", kit.textarea("", "Write something…", 70)), False, False, 0)
    mo.pack_start(kit.divider_label("Data"), False, False, 0)
    two = hbox(14)
    two.pack_start(kit.table(["Name", "Size", "Age"], [["notes.txt", "4 KB", "2d"], ["photo.png", "1.2 MB", "5h"], ["backup.tar", "88 MB", "3w"]], numeric=(1, 2)), True, True, 0)
    two.pack_start(kit.card(kit.bar_chart([4, 7, 3, 9, 6, 8, 5], ["M", "T", "W", "T", "F", "S", "S"], 110, 220)), False, False, 0)
    mo.pack_start(two, False, False, 0)
    mo.pack_start(kit.kv([("Hostname", "franzlaptop"), ("Kernel", "6.18.56"), ("Uptime", "3 h 12 min")]), False, False, 0)
    mo.pack_start(kit.pagination(5, 2, lambda n: None), False, False, 0)
    mo.pack_start(kit.accordion("Accordion section", kit.label("Hidden content, folded until you click the title.", "gk-body"), True), False, False, 0)
    mo.pack_start(kit.notice("Update ready", "Restart to apply the new version.", "ok", lambda: None), False, False, 0)
    mo.pack_start(kit.timeline([("10:02", "Build started", "flake check"), ("10:09", "Switched generation", ""), ("10:10", "Done")]), False, False, 0)
    mo.pack_start(kit.code_block("nixos-rebuild switch --flake /etc/nixos"), False, False, 0)
    mo.pack_start(kit.quote("Simplicity is prerequisite for reliability.", "Dijkstra"), False, False, 0)
    mo.pack_start(kit.divider_label("New widgets"), False, False, 0)
    cal_row = hbox(14)
    cal = kit.date_picker(None, lambda d: None)
    cal.set_size_request(260, -1)
    cal_row.pack_start(kit.card(cal), False, False, 0)
    tr = kit.tree([("root", "Root", [("a", "Child A"), ("b", "Child B", [("b1", "Grandchild")])]), ("other", "Other")], lambda k: None)
    tr.select("a")
    cal_row.pack_start(kit.scrolled(tr, 120, 220), True, True, 0)
    mo.pack_start(cal_row, False, False, 0)
    mo.pack_start(kit.form_row("Tags", kit.tag_field(["gtk", "python"], lambda t: None, "Add tag")), False, False, 0)
    mo.pack_start(kit.form_row("Slider with marks", kit.slider(0, 100, 50, lambda v: None, marks=[0, 25, 50, 75, 100])), False, False, 0)
    sp = kit.split(kit.card(kit.label("Left pane", "gk-body")), kit.card(kit.label("Right pane", "gk-body")), 200)
    sp.set_size_request(-1, 90)
    mo.pack_start(sp, False, False, 0)
    mo.pack_start(kit.divider_label("Storage grids & stat charts"), False, False, 0)
    inv = hbox(14)
    picked = {}

    def pick_slot(i):
        for j, w in picked.items():
            w.select(j == i)
    glyphs = ["🗡", "🛡", None, "🧪", None, "💎", "🍎", None, "🔑", None, None, "📜"]
    for i, gl in enumerate(glyphs):
        picked[i] = kit.slot(kit.label(gl, "gk-h1", 0.5) if gl else None, 56, i == 0, lambda i=i: pick_slot(i),
                             corners={"br": str(i + 1) if gl else None, "tr": ("✦", "warn") if i == 5 else None,
                                      "tl": kit.badge("new") if i == 3 else None})
    inv.pack_start(kit.card(kit.slot_grid(list(picked.values()), 6)), False, False, 0)
    fl = kit.flow(per_line=4)
    for name, gl in (("Sword", "🗡"), ("Shield", "🛡"), ("Potion", "🧪"), ("???", "?")):
        fl.add(kit.slot_card(kit.slot(kit.label(gl, "gk-h1", 0.5), 64, corners={"tl": "001"}), name, dim=name == "???"))
    fl.select_child(fl.get_children()[0])
    inv.pack_start(fl, True, True, 0)
    mo.pack_start(inv, False, False, 0)
    charts = hbox(14)
    charts.pack_start(kit.card(kit.radar([24, 18, 30, 9, 21, 27], ["HP", "Atk", "Def", "SpA", "SpD", "Spe"], 31, 190)), False, False, 0)
    bars = vbox(10)
    bars.pack_start(kit.stat_bars([("HP", 24, "ev 12"), ("Atk", 18), ("Def", 30), ("SpA", 9, "ev 3"), ("SpD", 21), ("Spe", 27)], 31), False, False, 0)
    bars.pack_start(kit.stat_bars([("Kanto", 120, "/ 151", 151), ("Johto", 30, "/ 100", 100)], auto=False), False, False, 0)
    charts.pack_start(kit.card(bars), True, True, 0)
    mo.pack_start(charts, False, False, 0)
    spots = hbox(14)
    for role in ("accent", "peach", "teal"):
        spots.pack_start(kit.spotlight(kit.label("◆", "gk-display", 0.5), 120, role), False, False, 0)
    roles = hbox(6)
    for r in ("accent2", "link", "teal", "peach", "match", "error", "sub", "dim"):
        roles.pack_start(kit.chip(r, r), False, False, 0)
    spots.pack_start(roles, False, False, 0)
    st = kit.stat("Collected", "120", "of 151", "ok", progress=120 / 151)
    spots.pack_start(st, True, True, 0)
    mo.pack_start(spots, False, False, 0)
    dz = kit.card(kit.label("Drop zone: lights up while something is dragged over it", "gk-caption", 0.5))
    kit.dropzone(dz, lambda data: None, [Gtk.TargetEntry.new("text/plain", 0, 0)])
    mo.pack_start(dz, False, False, 0)
    # juice: paging with kit.swapper, kit.stagger entrances, kit.shake / kit.flash feedback, kit.count_to
    page_n = [1]
    pager = kit.swapper()

    def page_body(n):
        b = hbox(8)
        for i in range(6):
            b.pack_start(kit.slot(kit.label(str((n - 1) * 6 + i + 1), "gk-h2", 0.5), 48), False, False, 0)
        return b

    def turn(d):
        page_n[0] = max(1, page_n[0] + d)
        pager.put(page_body(page_n[0]), d)
        kit.count_to(counter, page_n[0] * 6)
    pager.put(page_body(1))
    counter = kit.label("6", "gk-h2")
    juice = hbox(8)
    for w in (kit.button("‹", lambda: turn(-1), "ghost icon"), pager, kit.button("›", lambda: turn(1), "ghost icon"), counter,
              kit.button("Shake", lambda: kit.shake(pager), "ghost sm"), kit.button("Flash", lambda: kit.flash(dz, "ok"), "ghost sm"),
              kit.button("Stagger", lambda: kit.stagger(spots), "tonal sm")):
        juice.pack_start(w, False, False, 0)
    mo.pack_start(kit.card(juice), False, False, 0)
    # kit.carousel: picture cards loaded lazily around the selection (here plain palette swatches)
    def swatch(role):
        r, g, b = (int(x * 255) for x in kit.rgb(role))
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 160, 90)
        pb.fill((r << 24) | (g << 16) | (b << 8) | 0xff)
        return pb
    car = kit.carousel(["accent", "accent2", "teal", "ok", "warn", "peach", "error"], swatch, card=(160, 90),
                       spacing=125, gap=50)
    car.set_size_request(-1, 170)
    mo.pack_start(kit.card(car), False, False, 0)
    # kit.dock + kit.dock_item: the taskbar (one dot per window; focused / urgent / starting states)
    dock = kit.dock("pill")
    dock.pack_start(kit.dock_item("view-app-grid-symbolic", 22), False, False, 0)
    for icon, n, kw in (("firefox", 1, {"focused": True}), ("utilities-terminal", 2, {}), ("folder", 0, {}),
                        ("text-editor", 0, {"starting": True})):
        dock.pack_start(kit.dock_item(icon, 32, n, tip=icon, **kw), False, False, 0)
    dock.pack_start(kit.dock_sep(), False, False, 0)
    dock.pack_start(kit.dock_item("mail-unread", 32, 1, urgent=True, tip="urgent"), False, False, 0)
    dock.set_halign(Gtk.Align.CENTER)
    mo.pack_start(dock, False, False, 0)
    # kit.notification + kit.osd: what guikit-notifd draws (desktop notifications, volume/brightness)
    nrow = hbox(12)
    nrow.pack_start(kit.notification("Download finished", "report.pdf <b>2.1 MB</b>", "Firefox", "firefox", width=300),
                    False, False, 0)
    nrow.pack_start(kit.notification("Battery low", "5% left", "Battery", "battery-caution", 2, [("ok", "Got it")], width=300),
                    False, False, 0)
    mo.pack_start(nrow, False, False, 0)
    osd = kit.osd("audio-volume-medium-symbolic", 0.55)
    osd.set_halign(Gtk.Align.CENTER)
    mo.pack_start(osd, False, False, 0)
    mo_sw = Gtk.ScrolledWindow()                                   # the longest page: scroll it
    mo_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    mo_sw.add(kit.page(mo))
    stack.add_titled(mo_sw, "mo", "More")

    # ── agents: what ai-gui is built from ─────────────────────────────────
    ag = vbox(14)
    # kit.graph: live activity (actors left as a tree by parent, files right by directory); a fake feed drives it here
    g = kit.graph(on_pick=lambda k: None, on_activate=lambda k: None)
    g.set_size_request(-1, 340)
    g.node("claude", "claude", "agent", badge="$0.42", tip="Claude Code · opus · 3 turns")
    g.node("oc", "opencode", "agent", glyph="O")
    g.node("explore", "explorer", "subagent", parent="oc")
    g.node("dlg", "oc-delegate", "delegate", parent="claude")
    g.node("you", "you", "you")
    g.state("claude", "running")
    g.state("explore", "waiting")
    files = ["tools/guikit/guikit.py", "tools/guikit/gallery.py", "modules/ai/gui.nix", "modules/ai/hub.nix",
             "tools/ai-hub/aihub/store.py", "README.md"]
    feed = [("claude", "edit"), ("dlg", "read"), ("explore", "read"), ("oc", "spawn"), ("you", "edit"), ("claude", "bash")]
    step = [0]

    def tick():
        i = step[0]
        step[0] += 1
        who, kind = feed[i % len(feed)]
        if kind == "spawn":
            g.edge("oc", "explore", "spawn")
        elif kind == "bash":
            g.edge(who, "tools/ai-hub/aihub/store.py", "write")
        else:
            g.edge(who, files[(i * 5) % len(files)], kind)
        return g.get_mapped() or step[0] < 200
    for i in range(6):
        tick()
    GLib.timeout_add(1400, tick)
    ag.pack_start(kit.card(g), False, False, 0)
    # kit.flowgraph: a mermaid-style flowchart laid out automatically; the button walks highlight() through two paths
    fg = kit.flowgraph(on_pick=lambda k: None)
    fg.set_size_request(-1, 420)
    fg.set([{"id": "s", "label": "answer(q)", "shape": "start"}, {"id": "m", "label": "is it maths?", "shape": "decision"},
            {"id": "calc", "label": "safe eval", "shape": "call"}, {"id": "draft", "label": "local draft", "shape": "step"},
            {"id": "ok", "label": "Laya: good?", "shape": "decision"}, {"id": "tries", "label": "for attempt in 1..2", "shape": "loop"},
            {"id": "esc", "label": "escalate", "shape": "call", "count": 3}, {"id": "r", "label": "return answer", "shape": "end"}],
           [{"from": "s", "to": "m"}, {"from": "m", "to": "calc", "label": "yes"}, {"from": "m", "to": "draft", "label": "no"},
            {"from": "calc", "to": "r"}, {"from": "draft", "to": "ok"}, {"from": "ok", "to": "r", "label": "yes"},
            {"from": "ok", "to": "tries", "label": "no"}, {"from": "tries", "to": "esc", "label": "next"},
            {"from": "esc", "to": "tries", "label": "again"}, {"from": "tries", "to": "r", "label": "done"}])
    fg_paths = [["s", "m", "draft", "ok", "tries", "esc"], ["s", "m", "calc", "r"], None]
    fg_i = [0]

    def fg_next(_b=None):
        fg.highlight(fg_paths[fg_i[0] % len(fg_paths)])
        fg_i[0] += 1
    ag.pack_start(kit.card(fg), False, False, 0)
    ag.pack_start(kit.button("Next path", fg_next), False, False, 0)
    # kit.status_dot / kit.diffstat: one per row in a session list; kit.tree rows carry them on the right (4th item)
    right = lambda st_, a, d: (lambda b: ([b.pack_start(w, False, False, 0) for w in (kit.diffstat(a, d), kit.status_dot(st_))], b)[1])(hbox(8))  # noqa: E731
    tr = kit.tree([("claude", "claude · opus", [("t1", "turn 1: add graph widget", [], right("review", 214, 12)),
                                                  ("t2", "turn 2: hook gallery", [], right("running", 31, 2))], right("running", 245, 14)),
                   ("oc", "opencode · deepseek", [("ex", "explorer", [], right("waiting", 0, 0))], right("idle", 0, 0)),
                   ("aider", "aider", [], right("error", 3, 40))], on_activate=lambda k: None)
    tr.expand("claude")
    lists = hbox(14)
    lists.pack_start(kit.card(sized(tr, 360)), False, False, 0)
    # kit.decision_bar: approve-before-edit, with a reason that goes back to the agent
    col = vbox(10)
    col.pack_start(kit.decision_bar("claude wants to edit modules/ai/hub.nix (+12 −3)",
                                    [("Reject", "danger", lambda r: None), ("Approve", "primary", lambda r: None)], reason=True),
                   False, False, 0)
    # kit.markdown: agent replies and turn summaries
    md = kit.markdown("### Turn summary\nAdded **kit.graph** and `kit.diff_view` to guikit, so ai-gui no longer draws its own.\n"
                      "- live *activity* graph\n- diff with line numbers\n```\nkit.graph(on_pick=…)\n```")
    col.pack_start(kit.card(md), False, False, 0)
    lists.pack_start(col, True, True, 0)
    ag.pack_start(lists, False, False, 0)
    # kit.diff_view: a unified diff with line numbers; on_hunk adds per-hunk undo buttons
    dv = kit.diff_view("diff --git a/modules/ai/gui.nix b/modules/ai/gui.nix\n--- a/modules/ai/gui.nix\n+++ b/modules/ai/gui.nix\n"
                       "@@ -10,6 +10,7 @@ let\n   cfg = config.custom.ai.gui;\n-  py = pkgs.python3;\n+  py = pkgs.python3.withPackages (p: [ p.pygobject3 ]);\n"
                       "+  hub = config.custom.ai.hub.package;\n in {\n   options = {};\n", on_hunk=lambda p, i, h: None)
    dv.set_size_request(-1, 170)
    ag.pack_start(dv, False, False, 0)
    # kit.lines: an automation as code-like lines (a trigger, then one agent per line); web twin gk-lines
    ag.pack_start(kit.section("Automation lines"), False, False, 0)
    ag.pack_start(kit.lines([
        {"kw": "WHEN", "text": "a run of orchestrator fails", "chips": [("out of credits", "warn")], "trig": True},
        {"kw": "RUN", "text": "planner", "arg": '"Break this into steps: {input}"', "chips": [("free", "ok")], "state": "done"},
        {"kw": "RUN", "text": "executor", "arg": '"Do: {previous}"', "chips": [("ON FAIL → 4", "warn")], "state": "running"},
        {"kw": "RUN", "text": "executor-free", "chips": [("free", "ok")], "state": "skipped"}], on_pick=lambda i: kit.toast(f"line {i + 1}")),
        False, False, 0)
    # kit.imagegrid: photos as square thumbnails (web twin gk.imagegrid), used by ai-web's Gallery
    ag.pack_start(kit.section("Photos"), False, False, 0)
    _pics = []
    for _role in ("accent", "teal", "peach", "ok", "info", "warn"):
        _pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 160, 120)
        _c = kit.c.get(_role, "#888888").lstrip("#")
        _pb.fill(int(_c[:6], 16) << 8 | 0xFF)
        _pics.append({"pixbuf": _pb, "label": _role, "badge": "★" if _role == "teal" else ""})
    ag.pack_start(kit.imagegrid(_pics, size=96, on_open=lambda i: kit.toast(f"photo {i + 1}")), False, False, 0)
    # kit.calgrid: a month view (web twin gk.calgrid), used by ai-web's Calendar
    ag.pack_start(kit.section("Month grid"), False, False, 0)
    import datetime as _dt
    _m = _dt.date.today().strftime("%Y-%m")
    _cal = {_dt.date.today().isoformat(): [{"label": "Lecture", "role": "accent"}, {"label": "Gym", "role": "teal"}],
            _m + "-12": [{"label": "Exam BAL2200", "role": "peach"}]}
    _grid = kit.calgrid(_m, _cal, on_pick=lambda d: _grid.set_month(_m, _cal, d))
    ag.pack_start(_grid, False, False, 0)
    # kit.terminal: a real terminal (Vte) in the theme's colours; nothing runs until .spawn()
    term = kit.terminal(["sh", "-c", "printf '\\033[1;32mguikit\\033[0m terminal: \\033[34mblue\\033[0m \\033[31mred\\033[0m\\n'; exec sh"],
                        os.path.expanduser("~"))
    term.set_size_request(-1, 120)
    ag.pack_start(term, False, False, 0)
    GLib.idle_add(lambda: (term.spawn(), False)[1])
    ag_sw = Gtk.ScrolledWindow()
    ag_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    ag_sw.add(kit.page(ag))
    stack.add_titled(ag_sw, "ag", "Agents")

    # ── shell ────────────────────────────────────────────────────────────
    top = kit.tabs([("ov", "Overview"), ("fm", "Forms"), ("ls", "Lists"), ("fb", "Feedback"), ("mo", "More"), ("ag", "Agents")], "ov",
                   lambda k: stack.set_visible_child_name(k))
    top.set_margin_start(kit.token("pad"))
    top.set_margin_end(kit.token("pad"))
    win.box.pack_start(top, False, False, 0)
    win.box.pack_start(stack, True, True, 0)
    win.box.pack_end(kit.hints([("esc", "close"), ("↵", "open"), ("^F", "find")]), False, False, 0)
    win.show_all()
    if len(sys.argv) > 1 and sys.argv[1] in ("ov", "fm", "ls", "fb", "mo", "ag"):
        stack.set_visible_child_name(sys.argv[1])
        top.select(sys.argv[1])
    kit.open_anim(win)
    return win


if __name__ == "__main__":
    guikit.run_app("guikit.gallery", build)
