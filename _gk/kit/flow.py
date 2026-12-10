"""The mermaid-style flowchart: automatic top-down layout, cycle routing, path highlight."""
from ..base import Gdk, Gtk, cairo, math
from ..util import highlight
from .canvas import _Canvas


class _Flow:
    FLOW_ROLES = {"": "accent2", "ok": "ok", "warn": "warn", "bad": "error", "error": "error", "accent": "accent",
                  "muted": "dim", "info": "info", "teal": "teal", "peach": "peach", "link": "link"}

    FLOW_SHAPES = {"start": "accent", "end": "accent", "decision": "warn", "loop": "peach", "call": "link", "step": ""}

    def flowgraph(self, on_pick=None, on_activate=None):
        """A mermaid-style flowchart, laid out top-down automatically: decision trees, code paths, delegation chains.
        .set(nodes, edges) replaces it: nodes = [{id, label (may hold \\n), shape, role, count, tip}], shape one of
        step (box), start / end (stadium), decision (diamond), loop (hexagon), call (subroutine box); role ('' ok warn
        bad accent muted info link peach) overrides the shape's colour. edges = [{from, to, label, count, role}].
        Ranks come from the longest path, cycles (loops) are drawn as arrows back up the right side, long edges get
        routed through their own slots, and edge labels (yes / no) sit on the line. .highlight(ids) emphasises a path,
        .select(id), .center(id), .fit(), .clear(). Wheel scrolls (shift: sideways), ctrl+wheel or +/- zooms, drag
        pans, click picks (on_pick(id or None)), double-click / Enter activates (on_activate(id)), f fits, Home tops."""
        area = Gtk.DrawingArea()
        FS, LH, HGAP, VGAP = 12.0, 16.0, 28.0, 54.0
        st = {"nodes": {}, "order": [], "edges": [], "back": [], "path": [], "pairs": set(), "sel": None, "hover": None,
              "zoom": 1.0, "ox": 0.0, "oy": 0.0, "drag": None, "manual": False, "fit_pending": False, "bw": 0.0, "bh": 0.0}
        probe = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))

        def measure(n):
            probe.select_font_face(self.font, 0, 0)
            probe.set_font_size(FS)
            lines = str(n.get("label") or n["id"]).split("\n")
            tw = max(probe.text_extents(s).x_advance for s in lines) if lines else 10
            th = LH * len(lines)
            shape = n.get("shape") or "step"
            if shape == "decision":
                w, h = tw * 1.25 + 2 * th + 20, th + 24 + min(tw * 0.15, 30)
            elif shape == "loop":
                w, h = tw + 44, th + 16
            elif shape in ("start", "end"):
                w, h = tw + th + 24, th + 14
            elif shape == "call":
                w, h = tw + 36, th + 16
            else:
                w, h = tw + 24, th + 16
            n["lines"], n["w"], n["h"] = lines, max(w, 56.0), h

        def layout():
            nodes, order = st["nodes"], st["order"]
            succ = {k: [] for k in order}
            for e in st["edges"]:
                succ[e["from"]].append(e["to"])
            # 1. break cycles: an edge to a node still on the DFS stack is a loop's way back
            state, back = {}, set()
            for root in order:
                if root in state:
                    continue
                stack = [(root, iter(succ[root]))]
                state[root] = 1
                while stack:
                    k, it = stack[-1]
                    nxt = next(it, None)
                    if nxt is None:
                        state[k] = 2
                        stack.pop()
                    elif state.get(nxt) == 1:
                        back.add((k, nxt))
                    elif nxt not in state:
                        state[nxt] = 1
                        stack.append((nxt, iter(succ[nxt])))
            fwd = [e for e in st["edges"] if (e["from"], e["to"]) not in back and e["from"] != e["to"]]
            st["back"] = [e for e in st["edges"] if (e["from"], e["to"]) in back or e["from"] == e["to"]]
            # 2. ranks by longest path (Kahn order over the forward edges)
            indeg = {k: 0 for k in order}
            fsucc = {k: [] for k in order}
            for e in fwd:
                indeg[e["to"]] += 1
                fsucc[e["from"]].append(e["to"])
            rank = {k: 0 for k in order}
            queue = [k for k in order if not indeg[k]]
            while queue:
                k = queue.pop(0)
                for t in fsucc[k]:
                    rank[t] = max(rank[t], rank[k] + 1)
                    indeg[t] -= 1
                    if not indeg[t]:
                        queue.append(t)
            # 3. long edges get a slot (dummy) on every rank they cross
            slots = {k: {"id": k, "w": nodes[k]["w"], "h": nodes[k]["h"], "real": True} for k in order}
            ups, downs = {k: [] for k in order}, {k: [] for k in order}
            STRAIGHT = ("", "no", "done", "else")
            # else / no / plain edges carry the spine straight down; yes-branches step off to the right
            fwd.sort(key=lambda e: (e.get("label") or "") not in STRAIGHT)
            straight = set()
            for e in fwd:
                a, b = e["from"], e["to"]
                chain = [a]
                for r in range(rank[a] + 1, rank[b]):
                    d = "~%s.%d" % (b, r)             # one shared lane per target: branches merge like mermaid's
                    if d not in slots:
                        slots[d] = {"id": d, "w": 4.0, "h": 0.0, "real": False}
                        rank[d], ups[d], downs[d] = r, [], []
                    chain.append(d)
                chain.append(b)
                e["chain"] = chain
                for i, (u, v) in enumerate(zip(chain, chain[1:])):
                    if v not in downs[u]:
                        downs[u].append(v)
                        ups[v].append(u)
                    if i or (e.get("label") or "") in STRAIGHT:
                        straight.add((u, v))
            nr = max(rank.values(), default=0) + 1
            rows = [[] for _ in range(nr)]
            seen = set()

            def visit(k):                     # DFS order keeps yes-branches left of no-branches
                if k in seen:
                    return
                seen.add(k)
                rows[rank[k]].append(k)
                for t in downs[k]:
                    visit(t)
            for k in order:
                visit(k)
            for k in slots:
                if k not in seen:
                    seen.add(k)
                    rows[rank[k]].append(k)
            pos = {}

            def number():
                for row in rows:
                    for i, k in enumerate(row):
                        pos[k] = i
            number()
            # 4. barycenter sweeps to cut crossings
            for sweep in range(6):
                down = sweep % 2 == 0
                rng = range(1, nr) if down else range(nr - 2, -1, -1)
                for r in rng:
                    links = ups if down else downs

                    def bary(k):
                        ks = links[k]
                        return sum(pos[x] for x in ks) / len(ks) if ks else pos[k]
                    rows[r].sort(key=lambda k: (bary(k), pos[k]))
                    for i, k in enumerate(rows[r]):
                        pos[k] = i
            # 5. x: pack, then pull each node toward the mean of its neighbours, keeping order and gaps

            def gap(a, b):                      # lanes sit closer to each other than boxes do
                return HGAP if slots[a]["real"] or slots[b]["real"] else 10.0
            x = {}
            for row in rows:
                cx, prev = 0.0, None
                for k in row:
                    cx += gap(prev, k) if prev else 0.0
                    x[k] = cx + slots[k]["w"] / 2
                    cx += slots[k]["w"]
                    prev = k
            for it in range(10):
                down = it % 2 == 0
                rng = range(nr) if down else range(nr - 1, -1, -1)
                for r in rng:
                    row = rows[r]
                    want = []
                    for k in row:
                        real = slots[k]["real"]
                        if down:
                            spine = [u for u in ups[k] if (u, k) in straight and slots[u]["real"] == real]
                            ks = spine[:1] or ups[k] or downs[k]
                        else:
                            # boxes never chase merge lanes (that drifts sideways forever); lanes follow boxes
                            spine = [v for v in downs[k] if (k, v) in straight and slots[v]["real"] == real]
                            ks = spine[:1] or [v for v in downs[k] if slots[v]["real"] or not real] or ups[k]
                        want.append(sum(x[n] for n in ks) / len(ks) if ks else x[k])
                    for i, k in enumerate(row):          # left to right: keep the gap
                        lo = (x[row[i - 1]] + (slots[row[i - 1]]["w"] + slots[k]["w"]) / 2 + gap(row[i - 1], k)) if i else -1e9
                        x[k] = max(want[i], lo)
                    for i in range(len(row) - 2, -1, -1):  # right to left: pull back toward the wish
                        k, nk = row[i], row[i + 1]
                        hi = x[nk] - (slots[nk]["w"] + slots[k]["w"]) / 2 - gap(k, nk)
                        x[k] = min(x[k], hi)
            minx = min((x[k] - slots[k]["w"] / 2 for k in slots), default=0.0)
            y, ry = 0.0, []
            for row in rows:
                rh = max([slots[k]["h"] for k in row] + [10.0])
                ry.append((y, rh))
                y += rh + VGAP
            for k, s in slots.items():
                top, rh = ry[rank[k]]
                s["x"], s["y"] = x[k] - minx - s["w"] / 2, top + (rh - s["h"]) / 2
                if s["real"]:
                    nodes[k].update(x=s["x"], y=s["y"], rank=rank[k])
            st["slots"], st["fwd"] = slots, fwd
            right = max((s["x"] + s["w"] for s in slots.values()), default=0.0)
            # 6. loops back: one lane per back edge, right of everything they pass
            for i, e in enumerate(st["back"]):
                a, b = nodes[e["from"]], nodes[e["to"]]
                lo, hi = min(a["rank"], b["rank"]), max(a["rank"], b["rank"])
                edge_r = max((n["x"] + n["w"] for n in nodes.values() if lo <= n["rank"] <= hi), default=right)
                e["lane"] = edge_r + 18 + 10 * (i % 6)
                right = max(right, e["lane"] + 8)
            st["bw"], st["bh"] = right, y - VGAP

        def fit(top=False):
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if W < 10 or H < 10 or not st["nodes"]:
                return
            bw, bh = st["bw"] + 40, st["bh"] + 40
            z_all = min(W / bw, H / bh)
            if z_all >= 0.55 and not top:
                z = min(z_all, 1.15)
                st["ox"], st["oy"] = (W - st["bw"] * z) / 2, (H - st["bh"] * z) / 2
            else:                                   # tall chart: readable size, start box centred at the top
                z = min(1.0, max(0.8, W / bw))
                first = st["nodes"].get(st["order"][0]) if st["order"] else None
                cx = (first["x"] + first["w"] / 2) if first else st["bw"] / 2
                st["ox"] = (W - st["bw"] * z) / 2 if st["bw"] * z <= W else W / 2 - cx * z
                st["oy"] = 20 * z
            st["zoom"], st["manual"] = z, False
            area.queue_draw()

        def center(key):
            n = st["nodes"].get(key)
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if not n or W < 10:
                return
            z = st["zoom"]
            sx, sy = st["ox"] + (n["x"] + n["w"] / 2) * z, st["oy"] + (n["y"] + n["h"] / 2) * z
            if not (40 < sx < W - 40 and 40 < sy < H - 40):
                st["ox"] += W / 2 - sx
                st["oy"] += H / 2 - sy
                st["manual"] = True
            area.queue_draw()

        def hit(px, py):
            wx, wy = to_world(px, py)
            for n in st["nodes"].values():
                if n["x"] <= wx <= n["x"] + n["w"] and n["y"] <= wy <= n["y"] + n["h"]:
                    return n["id"]
            return None

        def colour(role):
            return self.rgb(self.FLOW_ROLES.get(role or "", role or "accent2"))

        def outline(cr, n):
            x, y, w, h = n["x"], n["y"], n["w"], n["h"]
            shape = n.get("shape") or "step"
            if shape == "decision":
                cr.move_to(x + w / 2, y)
                cr.line_to(x + w, y + h / 2)
                cr.line_to(x + w / 2, y + h)
                cr.line_to(x, y + h / 2)
                cr.close_path()
            elif shape == "loop":
                d = 14
                cr.move_to(x + d, y)
                cr.line_to(x + w - d, y)
                cr.line_to(x + w, y + h / 2)
                cr.line_to(x + w - d, y + h)
                cr.line_to(x + d, y + h)
                cr.line_to(x, y + h / 2)
                cr.close_path()
            elif shape in ("start", "end"):
                self._round_rect(cr, x, y, w, h, h / 2)
            else:
                self._round_rect(cr, x, y, w, h, 5)

        def curve(cr, pts):
            cr.move_to(*pts[0])
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                dy = (y1 - y0) / 2
                cr.curve_to(x0, y0 + dy, x1, y1 - dy, x1, y1)

        def arrow(cr, x, y, ang):
            cr.move_to(x, y)
            cr.line_to(x - 9 * math.cos(ang - 0.42), y - 9 * math.sin(ang - 0.42))
            cr.line_to(x - 9 * math.cos(ang + 0.42), y - 9 * math.sin(ang + 0.42))
            cr.close_path()
            cr.fill()

        def label_pill(cr, text, lx, ly, alpha):
            cr.select_font_face(self.font, 0, 0)
            cr.set_font_size(10)
            ext = cr.text_extents(text)
            pw, ph = ext.x_advance + 10, 15
            self._round_rect(cr, lx - pw / 2, ly - ph / 2, pw, ph, 4)
            cr.set_source_rgba(*self.rgb("bg"), 0.92 * alpha)
            cr.fill()
            cr.set_source_rgba(*self.rgb("sub"), alpha)
            cr.move_to(lx - ext.x_advance / 2, ly + 3.5)
            cr.show_text(text)

        def draw(_w, cr):
            if st["fit_pending"]:
                st["fit_pending"] = False
                fit()
            nodes = st["nodes"]
            if not nodes:
                return False
            cr.translate(st["ox"], st["oy"])
            cr.scale(st["zoom"], st["zoom"])
            fg, acc = self.rgb("fg"), self.rgb("accent")
            lit = set(st["path"])
            labels = []

            def edge_style(e):
                on = (e["from"], e["to"]) in st["pairs"]
                count = e.get("count") or 0
                alpha = 1.0 if on else 0.6
                if lit and not on:
                    alpha *= 0.3
                cr.set_source_rgba(*(acc if on else colour(e.get("role") or "muted")), alpha)
                cr.set_line_width(1.4 + 0.8 * math.log1p(count) + (1.6 if on else 0))
                return alpha
            for e in st["fwd"]:
                a, b = nodes[e["from"]], nodes[e["to"]]
                slots = st["slots"]
                pts = [(a["x"] + a["w"] / 2, a["y"] + a["h"])]
                for d in e["chain"][1:-1]:
                    s = slots[d]
                    pts += [(s["x"] + s["w"] / 2, s["y"] - VGAP * 0.15), (s["x"] + s["w"] / 2, s["y"] + VGAP * 0.15)]
                end = (b["x"] + b["w"] / 2, b["y"])
                alpha = edge_style(e)
                curve(cr, pts + [(end[0], end[1] - 7)])
                cr.stroke()
                arrow(cr, end[0], end[1], math.pi / 2)     # the curve always lands vertically
                if e.get("label"):
                    x0, y0 = pts[0]
                    x1, y1 = pts[1] if len(pts) > 1 else end
                    labels.append((e["label"], x0 + (x1 - x0) * 0.42, y0 + min(22.0, (y1 - y0) * 0.42), alpha))
            for e in st["back"]:
                a, b = nodes[e["from"]], nodes[e["to"]]
                sx, sy = a["x"] + a["w"], a["y"] + a["h"] / 2
                tx, ty = b["x"] + b["w"], b["y"] + b["h"] / 2
                lx, r = e["lane"], 10.0
                alpha = edge_style(e)
                cr.move_to(sx, sy)
                cr.line_to(lx - r, sy)
                cr.curve_to(lx, sy, lx, sy, lx, sy - r)
                cr.line_to(lx, ty + r)
                cr.curve_to(lx, ty, lx, ty, lx - r, ty)
                cr.line_to(tx + 7, ty)
                cr.stroke()
                arrow(cr, tx, ty, math.pi)
                if e.get("label"):
                    labels.append((e["label"], lx, (sy + ty) / 2, alpha))
            for n in nodes.values():
                col = colour(n.get("role") or self.FLOW_SHAPES.get(n.get("shape") or "step", ""))
                dim = 0.3 if lit and n["id"] not in lit else 1.0
                sel = n["id"] == st["sel"]
                outline(cr, n)
                cr.set_source_rgba(*self.rgb("panel"), 0.96)
                cr.fill_preserve()
                cr.set_source_rgba(*col, (0.30 if n["id"] in lit else 0.16) * dim + (0.10 if n["id"] == st["hover"] else 0))
                cr.fill_preserve()
                cr.set_source_rgba(*(acc if sel or n["id"] in lit else col), 0.95 * dim)
                cr.set_line_width(2.6 if sel else 1.4)
                cr.stroke()
                if n.get("shape") == "call":
                    cr.set_line_width(1.2)
                    for vx in (n["x"] + 7, n["x"] + n["w"] - 7):
                        cr.move_to(vx, n["y"])
                        cr.line_to(vx, n["y"] + n["h"])
                    cr.stroke()
                cr.select_font_face(self.font, 0, 0)
                cr.set_font_size(FS)
                cr.set_source_rgba(*fg, dim)
                top = n["y"] + (n["h"] - LH * len(n["lines"])) / 2
                for i, line in enumerate(n["lines"]):
                    ext = cr.text_extents(line)
                    cr.move_to(n["x"] + (n["w"] - ext.x_advance) / 2, top + LH * i + 12)
                    cr.show_text(line)
                count = n.get("count") or 0
                if count:
                    cr.select_font_face(self.font, 0, 1)
                    cr.set_font_size(9.5)
                    badge = str(count)
                    bw = cr.text_extents(badge).x_advance + 10
                    self._round_rect(cr, n["x"] + n["w"] - bw / 2 - 4, n["y"] - 7, bw, 15, 7.5)
                    cr.set_source_rgba(*col, dim)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb("onAccent"), dim)
                    cr.move_to(n["x"] + n["w"] - bw / 2 + 1, n["y"] + 4)
                    cr.show_text(badge)
            for text, lx, ly, alpha in labels:
                label_pill(cr, text, lx, ly, alpha)
            return False

        def set_(nodes, edges):
            old = set(st["nodes"])
            st["nodes"], st["order"] = {}, []
            for n in nodes or []:
                item = dict(n, label=n.get("label") or n["id"])
                measure(item)
                st["nodes"][n["id"]] = item
                st["order"].append(n["id"])
            st["edges"] = [dict(e) for e in (edges or []) if e.get("from") in st["nodes"] and e.get("to") in st["nodes"]]
            layout()
            if st["sel"] not in st["nodes"]:
                st["sel"] = None
            highlight([k for k in st["path"] if k in st["nodes"]])
            if not st["manual"] or old != set(st["nodes"]):
                st["fit_pending"] = True
            area.queue_draw()

        def highlight(ids):
            ids = [k for k in (ids or []) if k in st["nodes"]]
            st["path"] = ids
            st["pairs"] = set(zip(ids, ids[1:]))
            area.queue_draw()

        def select(key, notify=False):
            st["sel"] = key if key in st["nodes"] else None
            area.queue_draw()
            if notify and on_pick:
                on_pick(st["sel"])

        def clear():
            st.update(nodes={}, order=[], edges=[], back=[], fwd=[], path=[], pairs=set(), sel=None, hover=None)
            area.queue_draw()

        def keys(ev):
            kv = ev.keyval
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if kv == Gdk.KEY_Home:
                fit(top=True)
            elif kv in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                cv.zoom_at(W / 2, H / 2, 1.15)
            elif kv in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                cv.zoom_at(W / 2, H / 2, 1 / 1.15)
            else:
                return False
            return True

        cv = _Canvas(area, st, fit=fit, hit=hit, redraw=area.queue_draw, css_class="gk-flowgraph",
                     tooltip=lambda k: (st["nodes"][k].get("tip") or st["nodes"][k]["label"]) if k in st["nodes"] else None,
                     on_pick=lambda k: select(k, True), on_activate=on_activate, on_key=keys,
                     on_resize=lambda: st.update(fit_pending=True) if not st["manual"] else None,
                     min_zoom=0.15, pan_wheel=True)
        to_world = cv.to_world
        area.connect("draw", draw)
        cv.bind()
        area.set, area.highlight, area.clear, area.fit, area.center = set_, highlight, clear, fit, center
        area.select = lambda k: select(k)
        area.extent = lambda: (st["bw"], st["bh"], st["zoom"], st["ox"], st["oy"])
        area.boxes = lambda: {k: (n["x"], n["y"], n["w"], n["h"], n.get("rank")) for k, n in st["nodes"].items()}
        self.on_change(lambda _k: area.queue_draw(), area)
        return area
