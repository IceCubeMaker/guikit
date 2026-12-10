"""The live activity graph (actors left, files right) with pan/zoom, replay and sparks."""
from ..base import GLib, Gdk, Gtk, math, os
from ..util import ease_out
from .canvas import _Canvas


class _Graph:
    # ── activity graph ───────────────────────────────────────────────────
    GRAPH_ROLES = {"agent": "accent", "subagent": "accent2", "delegate": "teal", "you": "peach", "shell": "warn",
                   "tool": "info", "file": "sub", "dir": "dim"}

    GRAPH_EDGES = {"spawn": "accent2", "read": "dim", "edit": "ok", "write": "ok", "delete": "error", "bash": "warn",
                   "tool": "info", "ask": "warn"}

    def graph(self, on_pick=None, on_activate=None, max_files=60, window=300):
        """A live picture of who touches what: actors (agent, subagent, delegate, you, shell, tool) on the left, laid
        out as a tree by `parent`, files on the right grouped by `cluster` (their directory). Edges carry what happened
        (spawn read edit write delete bash tool ask); each new one flashes, sends a spark along the line and fades
        over `window` seconds. Node state: running (breathes), waiting (blinks warn: it needs you), error, idle.
        Only the `max_files` most recently touched files are shown. Drag nodes, drag the background to pan, wheel to
        zoom, click picks (on_pick(key or None)), double-click activates (on_activate(key)).
        API: .node(key, label, kind, role=, parent=, badge=, glyph=, cluster=, tip=), .edge(a, b, kind, ts=) (records
        activity; `ts` = when it happened, epoch seconds, for replaying history: only fresh edges flash),
        .pulse(key), .state(key, s), .remove(key), .clear(), .select(key), .fit(), .set_window(sec), .nodes (read only)."""
        import math
        area = Gtk.DrawingArea()
        nodes, edges = {}, {}
        st = {"tick": 0, "sel": None, "hover": None, "zoom": 1.0, "ox": 0.0, "oy": 0.0, "drag": None, "win": float(window),
              "order": 0, "settle": 0, "last_draw": 0, "fit": True, "manual": False}
        ACTORS = ("agent", "you", "shell", "subagent", "delegate", "tool")
        now = lambda: GLib.get_monotonic_time() / 1e6  # noqa: E731

        def touch(key):
            n = nodes.get(key)
            if n:
                n["t"] = now()

        def node(key, label=None, kind="agent", role=None, parent=None, badge=None, glyph=None, cluster=None, tip=None):
            n = nodes.get(key)
            if n is None:
                st["order"] += 1
                n = nodes[key] = {"key": key, "label": key, "kind": kind, "role": None, "parent": None, "badge": None,
                                  "glyph": None, "cluster": None, "tip": None, "state": "idle", "pulse": [], "t": now(),
                                  "x": None, "y": None, "tx": 0.0, "ty": 0.0, "pin": None, "n": st["order"]}
                if kind != "file" and parent in nodes:
                    n["x"], n["y"] = nodes[parent]["x"], nodes[parent]["y"]
            for k, v in (("label", label), ("kind", kind), ("role", role), ("parent", parent), ("badge", badge),
                         ("glyph", glyph), ("cluster", cluster), ("tip", tip)):
                if v is not None:
                    n[k] = v
            if n["kind"] == "file" and not n["cluster"]:
                n["cluster"] = os.path.dirname(n["key"]) or "."
            if not st["manual"]:
                st["fit"] = True                  # keep everything in view until you pan or zoom yourself
            kick()
            return n

        def edge(a, b, kind="edit", role=None, ts=None):
            t = now() if ts is None else now() - max(0.0, GLib.get_real_time() / 1e6 - ts)
            for k in (a, b):
                if k not in nodes:
                    node(k, os.path.basename(k) or k, "file")["t"] = t     # replayed history: not fresh
            e = edges.setdefault((a, b, kind), {"n": 0, "t": 0.0, "role": role})
            e["n"] += 1
            e["t"] = max(e["t"], t)
            if role:
                e["role"] = role
            for k in (a, b):
                nodes[k]["t"] = max(nodes[k]["t"], t)
            if now() - t < 2:
                pulse(b, role or self.GRAPH_EDGES.get(kind, "accent"))
            kick()

        def pulse(key, role=None):
            n = nodes.get(key)
            if n and self.t["anims"] and not self.lite():
                n["pulse"] = [p for p in n["pulse"] if now() - p[0] < 1.0][-3:] + [(now(), role)]
            kick()

        def state(key, s):
            if key in nodes:
                nodes[key]["state"] = s
                kick()

        def remove(key):
            nodes.pop(key, None)
            for k in [k for k in edges if key in k[:2]]:
                edges.pop(k)
            if st["sel"] == key:
                st["sel"] = None
            kick()

        def clear():
            nodes.clear()
            edges.clear()
            st["sel"] = None
            st["fit"] = True
            kick()

        # layout: actors as a tree in columns by depth, files in directory groups to the right
        def visible():
            files = sorted((n for n in nodes.values() if n["kind"] not in ACTORS), key=lambda n: -n["t"])
            shown = {n["key"] for n in files[:max_files]}
            return [n for n in nodes.values() if n["kind"] in ACTORS or n["key"] in shown]

        def layout(vis):
            row, col = 46.0, 190.0
            actors = [n for n in vis if n["kind"] in ACTORS]
            keys = {n["key"] for n in actors}
            kids = {}
            for n in sorted(actors, key=lambda n: n["n"]):
                p = n["parent"] if n["parent"] in keys and n["parent"] != n["key"] else None
                kids.setdefault(p, []).append(n)
            y, depth_max = [0.0], [0]

            def place(n, d, seen):
                depth_max[0] = max(depth_max[0], d)
                ch = [c for c in kids.get(n["key"], []) if c["key"] not in seen]
                seen.add(n["key"])
                if not ch:
                    n["tx"], n["ty"] = d * col, y[0]
                    y[0] += row
                    return
                top = y[0]
                for c in ch:
                    place(c, d + 1, seen)
                n["tx"], n["ty"] = d * col, (top + y[0] - row) / 2
            seen = set()
            for n in kids.get(None, []):
                place(n, 0, seen)
                y[0] += row * 0.35
            for n in actors:                         # parent cycles: put leftovers at the bottom
                if n["key"] not in seen:
                    place(n, 0, seen)
            actors_h = y[0]
            files = [n for n in vis if n["kind"] not in ACTORS]
            groups = {}
            for n in sorted(files, key=lambda n: (n["cluster"] or "", n["label"])):
                groups.setdefault(n["cluster"] or "", []).append(n)
            fx0 = (depth_max[0] + 1) * col + 120
            fy, frow, gap = 0.0, 26.0, 22.0
            heads = []
            total = sum(len(g) * frow + gap + 18 for g in groups.values())
            per_col = max(actors_h, 520.0, total / max(1, math.ceil(total / 900.0)))
            cx = fx0
            for cl, g in groups.items():
                h = len(g) * frow + gap + 18
                if fy > 0 and fy + h > per_col:
                    fy, cx = 0.0, cx + 260
                heads.append((cl, cx, fy))
                fy += 18
                for n in g:
                    n["tx"], n["ty"] = cx, fy
                    fy += frow
                fy += gap
            # centre the shorter side against the taller
            span = max(actors_h, min(per_col, total))
            off_a = (span - actors_h) / 2
            off_f = (span - min(per_col, total)) / 2
            for n in actors:
                n["ty"] += off_a
            for n in files:
                n["ty"] += off_f
            st["heads"] = [(cl, x, yy + off_f) for cl, x, yy in heads]
            for n in vis:
                if n["pin"]:
                    n["tx"], n["ty"] = n["pin"]
                if n["x"] is None:
                    n["x"], n["y"] = n["tx"] - (40 if n["kind"] not in ACTORS else 0), n["ty"]
            return vis

        def bounds(vis):
            if not vis:
                return 0, 0, 1, 1
            xs = [n["tx"] for n in vis]
            ys = [n["ty"] for n in vis]
            return min(xs) - 60, min(ys) - 50, max(xs) + 240, max(ys) + 50

        def fit():
            st["fit"], st["manual"] = True, False
            kick()

        def actor_r(n):
            return 17 if n["kind"] in ("agent", "you") else 12

        def role_of(n):
            return n["role"] or self.GRAPH_ROLES.get(n["kind"], "accent")

        def draw(w, cr):
            t = now()
            a = w.get_allocation()
            vis = layout(visible())
            if st["fit"] and vis:
                x0, y0, x1, y1 = bounds(vis)
                z = max(0.35, min(1.4, min(a.width / (x1 - x0), a.height / (y1 - y0))))
                st["zoom"], st["ox"], st["oy"] = z, (a.width - (x1 - x0) * z) / 2 - x0 * z, (a.height - (y1 - y0) * z) / 2 - y0 * z
                st["fit"] = False
            moving = False
            for n in vis:                            # glide towards the layout spot
                dx, dy = n["tx"] - n["x"], n["ty"] - n["y"]
                if abs(dx) + abs(dy) > 0.5 and self.t["anims"]:
                    n["x"] += dx * 0.2
                    n["y"] += dy * 0.2
                    moving = True
                else:
                    n["x"], n["y"] = n["tx"], n["ty"]
            cr.save()
            cr.translate(st["ox"], st["oy"])
            cr.scale(st["zoom"], st["zoom"])
            cr.select_font_face(self.font, 0, 0)
            # directory headings
            cr.set_font_size(10.5)
            for cl, x, y in st.get("heads", []):
                cr.set_source_rgba(*self.rgb("dim"), 0.9)
                cr.move_to(x - 6, y + 6)
                cr.show_text((cl if len(cl) < 34 else "…" + cl[-33:]).upper() if cl not in ("", ".") else "TOP LEVEL")
            shown = {n["key"] for n in vis}
            win = max(5.0, st["win"])
            live = False
            for (ka, kb, kind), e in edges.items():
                if ka not in shown or kb not in shown:
                    continue
                na, nb = nodes[ka], nodes[kb]
                age = t - e["t"]
                fresh = max(0.0, 1.0 - age / win)
                if fresh <= 0 and st["sel"] not in (ka, kb):
                    continue
                role = e["role"] or self.GRAPH_EDGES.get(kind, "accent")
                al = 0.12 + 0.6 * fresh + (0.25 if st["sel"] in (ka, kb) else 0)
                x0, y0 = na["x"] + (actor_r(na) if na["kind"] in ACTORS else 0), na["y"]
                x1, y1 = nb["x"] - (actor_r(nb) if nb["kind"] in ACTORS else 6), nb["y"]
                mx = (x0 + x1) / 2
                cr.move_to(x0, y0)
                cr.curve_to(mx, y0, mx, y1, x1, y1)
                cr.set_source_rgba(*self.rgb(role), min(1.0, al))
                flash = max(0.0, 1.0 - age / 0.8)
                cr.set_line_width(1.2 + min(3, math.log1p(e["n"]) * 0.7) + 2.5 * flash)
                cr.set_dash([4, 4] if kind == "read" else [])
                cr.stroke()
                cr.set_dash([])
                if age < 0.9 and self.t["anims"] and not self.lite():   # a spark running along the edge
                    live = True
                    s = min(1.0, age / 0.9)
                    u = 1 - s
                    px = u ** 3 * x0 + 3 * u * u * s * mx + 3 * u * s * s * mx + s ** 3 * x1
                    py = u ** 3 * y0 + 3 * u * u * s * y0 + 3 * u * s * s * y1 + s ** 3 * y1
                    cr.set_source_rgba(*self.rgb(role), 1.0 - s * 0.6)
                    cr.arc(px, py, 3.5, 0, 2 * math.pi)
                    cr.fill()
                if age < win:
                    live = live or age < 2
            for n in vis:
                role = role_of(n)
                x, y = n["x"], n["y"]
                for p0, prole in n["pulse"]:
                    age = t - p0
                    if age < 1.0:
                        live = True
                        rr = (actor_r(n) if n["kind"] in ACTORS else 7) + 22 * ease_out(age)
                        cr.set_source_rgba(*self.rgb(prole or role), 0.55 * (1 - age))
                        cr.set_line_width(2)
                        cr.arc(x, y, rr, 0, 2 * math.pi)
                        cr.stroke()
                if n["kind"] in ACTORS:
                    r = actor_r(n)
                    if n["state"] in ("running", "waiting") and self.t["anims"]:
                        live = True
                        k = 0.5 + 0.5 * math.sin(t * 2 * math.pi / (1.6 if n["state"] == "running" else 0.8))
                        hr = "warn" if n["state"] == "waiting" else role
                        cr.set_source_rgba(*self.rgb(hr), 0.18 + 0.22 * k)
                        cr.arc(x, y, r + 5 + 3 * k, 0, 2 * math.pi)
                        cr.fill()
                    cr.set_source_rgb(*self.rgb(role))
                    cr.arc(x, y, r, 0, 2 * math.pi)
                    cr.fill()
                    if n["state"] in ("waiting", "error"):
                        cr.set_source_rgb(*self.rgb("warn" if n["state"] == "waiting" else "error"))
                        cr.set_line_width(2.5)
                        cr.arc(x, y, r + 2, 0, 2 * math.pi)
                        cr.stroke()
                    g = n["glyph"] or (n["label"][:1].upper() if n["label"] else "?")
                    cr.set_source_rgb(*self.rgb("onAccent"))
                    cr.set_font_size(r * 0.95)
                    ext = cr.text_extents(g)
                    cr.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
                    cr.show_text(g)
                    cr.set_source_rgb(*self.rgb("fg"))
                    cr.set_font_size(12)
                    lab = n["label"] if len(n["label"]) < 26 else n["label"][:25] + "…"
                    ext = cr.text_extents(lab)
                    cr.move_to(x - ext.width / 2 - ext.x_bearing, y + r + 15)
                    cr.show_text(lab)
                    if n["badge"]:
                        cr.set_font_size(9.5)
                        be = cr.text_extents(str(n["badge"]))
                        bx, by = x + r * 0.6, y - r - 4
                        cr.set_source_rgb(*self.rgb("panel"))
                        self._round_rect(cr, bx - 3, by - be.height - 3, be.width + 8, be.height + 6, 6)
                        cr.fill()
                        cr.set_source_rgb(*self.rgb("sub"))
                        cr.move_to(bx + 1 - be.x_bearing, by)
                        cr.show_text(str(n["badge"]))
                else:
                    fresh = max(0.0, 1.0 - (t - n["t"]) / win)
                    cr.set_font_size(11.5)
                    lab = n["label"] if len(n["label"]) < 30 else n["label"][:29] + "…"
                    ext = cr.text_extents(lab)
                    cr.set_source_rgba(*self.rgb("fg"), 0.05 + 0.07 * fresh)
                    self._round_rect(cr, x - 4, y - 10, ext.x_advance + 26, 20, 10)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb(role), 0.5 + 0.5 * fresh)
                    cr.arc(x + 6, y, 3.5, 0, 2 * math.pi)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb("fg"), 0.55 + 0.45 * fresh)
                    cr.move_to(x + 15, y + 4)
                    cr.show_text(lab)
                if st["sel"] == n["key"] or st["hover"] == n["key"]:
                    cr.set_source_rgba(*self.rgb("accent"), 0.9 if st["sel"] == n["key"] else 0.45)
                    cr.set_line_width(2)
                    if n["kind"] in ACTORS:
                        cr.arc(x, y, actor_r(n) + 4, 0, 2 * math.pi)
                    else:
                        ext = cr.text_extents(n["label"][:30])
                        self._round_rect(cr, x - 6, y - 12, ext.x_advance + 30, 24, 12)
                    cr.stroke()
            cr.restore()
            if not vis:
                cr.set_source_rgba(*self.rgb("dim"), 1)
                cr.select_font_face(self.font, 0, 0)
                cr.set_font_size(13)
                msg = "Nothing happening yet: activity shows up here live"
                ext = cr.text_extents(msg)
                cr.move_to((a.width - ext.width) / 2, a.height / 2)
                cr.show_text(msg)
            st["animating"] = moving or live
            return False

        def tick(w, clock):
            ft = clock.get_frame_time()
            self._frame_seen(ft)
            # full rate while things move, ~20 fps for breathing / fading only
            if st.get("animating", True) or ft - st["last_draw"] > 50000:
                st["last_draw"] = ft
                w.queue_draw()
            if not st.get("animating", True) and not any(n["state"] in ("running", "waiting") for n in nodes.values()):
                st["settle"] += 1
                if st["settle"] > 3:
                    st["tick"] = 0
                    return False
            else:
                st["settle"] = 0
            return True

        def kick():
            area.queue_draw()
            st["animating"] = True
            if not st["tick"] and area.get_mapped():
                st["settle"] = 0
                st["tick"] = area.add_tick_callback(tick)

        def hit(ex, ey):
            wx, wy = to_world(ex, ey)
            best, bd = None, 1e9
            for n in visible():
                if n["x"] is None:
                    continue
                if n["kind"] in ACTORS:
                    d = math.hypot(wx - n["x"], wy - n["y"])
                    if d <= actor_r(n) + 4 and d < bd:
                        best, bd = n["key"], d
                elif n["x"] - 6 <= wx <= n["x"] + 8 + 7.2 * min(30, len(n["label"])) + 20 and abs(wy - n["y"]) <= 11:
                    best, bd = n["key"], 0
            return best

        def select(key, notify=False):
            st["sel"] = key if key in nodes else None
            area.queue_draw()
            if notify and on_pick:
                on_pick(st["sel"])

        def set_window(sec):
            st["win"] = float(sec)
            kick()
        def drag_node(key, wx, wy):
            n = nodes.get(key)
            if n is None:
                return False
            n["pin"] = (n["x"], n["y"]) = (wx, wy)
            kick()
            return True

        def keys(ev):
            if ev.keyval in (Gdk.KEY_f, Gdk.KEY_F, Gdk.KEY_Home):
                for n in nodes.values():
                    n["pin"] = None
                fit()
                return True
            return False

        def resized():
            st["fit"] = st["fit"] or not st["manual"]

        cv = _Canvas(area, st, fit=fit, hit=hit, redraw=area.queue_draw, css_class="gk-graph",
                     tooltip=lambda k: (nodes[k]["tip"] or nodes[k]["label"]) if k in nodes else None,
                     on_pick=lambda k: select(k, True), on_activate=on_activate,
                     on_drag=drag_node, on_key=keys, on_resize=resized)
        to_screen, to_world = cv.to_screen, cv.to_world
        area.connect("draw", draw)
        area.connect("map", lambda _w: kick())
        cv.bind()
        area.node, area.edge, area.pulse, area.state, area.remove, area.clear = node, edge, pulse, state, remove, clear
        area.select, area.fit, area.set_window, area.nodes = (lambda k: select(k)), fit, set_window, nodes
        self.on_change(lambda _k: area.queue_draw(), area)
        return area
