# guikit: the one UI library for this PC

**Every GUI on this machine is built on `guikit.py`.** No exceptions for "a quick little window":
no hand-written GTK CSS, no hex colours, no `Gtk.Button` styled by hand, no Tk/Qt. If the widget you need
is missing, **add it to guikit** (and to `gallery.py`) and then use it; the next app gets it for free.

## Layout & checks

```
guikit.py      the public entry point: docstring, `import _gk`, one flat namespace (and the theme/mango CLI)
_gk/           the library proper (stdlib + PyGObject + cairo), one module per concern:
  base.py        the GTK/cairo imports, install paths, layer-shell preload
  util.py        pure helpers: colours, fuzzy search, sizes, dates, easings
  tokens.py      the design tokens and palette (mostly data), theme files
  proc.py        threads / subprocesses / file watches / sockets, main-loop safe
  css/           tokens -> stylesheet: base.py (the big one), extras, juice, element, scope, build
  kit/           Kit, one mixin per widget family: core, motion, window, controls, lists, nav,
                 stat, forms, content, agent, charts, graph, flow, tiles, layers, canvas
                 (canvas.py is the shared pan/zoom/drag/selection layer under graph and flow)
  app.py         run_app, popup argv, named themes, the window-manager config
gallery.py     guikit-gallery: every widget in the live theme
gen-api.py     generates API.md from the package; `--check` fails when stale
template.py    what `guikit-new NAME` writes for a new GUI
web/           the gk-* web layer (guikit-web.css/js, guikit_web.py)
themes/        named palettes
tests/         headless suite: pure helpers + API.md drift (stubs gi/cairo)
```

```bash
python3 -m unittest discover -s tests -t .   # 12 tests, no GTK or display needed
nix build .#checks.x86_64-linux.default       # the same, in a sandbox
nix develop                                   # real GTK3 stack, for running the gallery
```

The NixOS config consumes this repo as a flake input: `modules/desktop/gui-apps.nix`
copies `guikit.py` and the `_gk/` package next to `gallery.py` and `template.py` in one
store directory beside the apps that `import guikit`, and several modules take `web/`
from the same input.

## Start a new GUI
```
guikit-new myapp            # writes /etc/nixos/tools/myapp/myapp-gui.py from template.py
```
then register it in `modules/desktop/gui-apps.nix` (install line + `mk myapp myapp-gui.py`), `git add`, dry-build.
`guikit-gallery` (source: `gallery.py`) shows every widget in the live theme: copy from there.
`API.md` lists every Kit method, helper, `gk.*` web function and `gk-*` class with its signature; it is generated:
run `python3 tools/guikit/gen-api.py` after adding or changing an API (`--check` reports a stale index).
`PATTERNS.md` has copyable shapes (settings page, tabs, list + detail, form dialog, dashboard, web page).

## Rules
1. `kit = guikit.Kit("app-class")`, then windows from `kit.app_window` (apps), `kit.popup_window` (bar pill popups),
   `kit.layer_window(app, title, layer, anchors, exclusive=, keyboard=, margins=)` (bars/docks, desktop widgets on the
   background layer, full-screen overlay covers; a plain window without layer-shell), `kit.dialog/confirm/ask` (modal). Content goes in `win.box`.
2. Layout: `kit.header` / `kit.toolbar` on top, `kit.page(content)` for padded content, `kit.hints([...])` footer
   with key hints, `kit.toast()` for status. Spacing comes from tokens (`kit.token("pad")`, `"gap"`), not numbers.
3. Settings screens: `kit.group(title, [kit.setting(title, sub, control), ...])`. Forms: `kit.form_row(label, kit.field())`.
   Dashboards: `kit.stat`, `kit.meter`, `kit.ring`, `kit.spark`. Navigation: `kit.tabs`, `kit.segmented`, `kit.sidebar`, `kit.crumbs`.
4. Lists: `kit.listbox` + `kit.list_row` + `kit.fill` (chunked, cancels stale fills). Empty state: `kit.empty`.
   Storage / inventory grids: `kit.slot(child, size, selected, cb, corners={"tl","tr","bl","br"})` in `kit.slot_grid(slots, cols)`;
   pickers with keyboard nav: `kit.flow(on_pick)` of `kit.slot_card(slot, name)`. Drag targets: `kit.dropzone(widget, on_drop, targets)`.
   Stat spreads: `kit.stat_bars(rows, top)`, `kit.radar(values, labels, top)`; hero pictures: `kit.spotlight(image, size, role)`; chat messages: `kit.bubble(child, mine=)`; picture carousels: `kit.carousel(items, load, start, on_select, on_pick)` (lazy pixbufs, `.move()`);
   Taskbars/docks: `kit.dock("bar|pill", alpha=, radius=)` holding `kit.dock_item(icon, size, windows, cb, focused=, urgent=, starting=,
   on_middle=, on_menu=)` and `kit.dock_sep()` (element "Dock"); move a layer window at run time with `kit.layer_place(win, anchors, margins)`;
   text over pictures: `kit.readable(backdrop_luminance)` -> (text role, shadow role), with `guikit.luminance` / `guikit.contrast`;
   desktop notifications: `kit.notification(summary, body, app, icon, urgency, actions, on_action, on_close, progress)`, OSD: `kit.osd(icon, value)` + `.set(icon, value, text, muted)`
   (both used by guikit-notifd, tools/notifd; element "Messages");
   `kit.stat(..., progress=0.4)` adds a meter; `kit.chip(text, "peach")` takes any palette role (`CHIP_ROLES`).
5. Buttons: `kit.button(label, cb, "primary|tonal|ghost|danger|ok|sm|icon")`. One `primary` per view.
6. Text: `kit.label(text, "gk-h1|gk-h2|gk-body|gk-caption|gk-num|gk-mono")`. Colours in custom drawing: `kit.rgb("accent")`,
   and redraw in `kit.on_change(...)`. Roles: bg panel selection border fg sub dim accent accent2 onAccent ok warn error info peach link teal match.
7. Motion: `kit.open_anim(win)`, `kit.tween/fade`; never `time.sleep` or raw timeouts for animation. Honour `animSpeed`.
   Juice (all token-driven, all off with `anims`): `kit.swapper()` + `.put(widget, ±1)` for paged content (slides the way you went),
   `kit.stagger(container)` after rebuilding a detail panel, `kit.shake(w)` on a refused action, `kit.flash(w, "ok")` where something
   landed, `kit.count_to(label, n)` for numbers (`kit.stat` already rolls), `kit.on_map(w, fn)` for entrances. Slots, radar, stat bars
   and spotlight animate by themselves (hover grow, select pop + hop, charts grow in / morph, hero float). Only rebuild a panel (and
   replay its entrance) when what it shows changed, not on every re-render.
8. Keyboard first: `kit.keys(win, {"esc": win.close, "ctrl+f": ...})`, and show them in `kit.hints`.
9. Slow work: `guikit.bg(fn, done)` / `guikit.sh(...)`; never block the main loop.
   Live data: `guikit.watch(path, cb, recursive=)` (inotify, batched set of changed paths), `guikit.stream(argv, on_line, on_exit)`
   (output line by line, `.write()`, `.cancel()`), `guikit.jsonl_socket(path, on_msg, on_open=)` (JSON-lines Unix socket client that
   reconnects, `.send(obj)`).
12. Agent front ends (ai-gui; demo on the gallery's Agents tab): `kit.terminal(argv, cwd, on_enter=, on_activity=)` (Vte in the theme's
    ANSI colours; the program needs `pkgs.vte`), `kit.diff_view(diff, on_hunk=)` (line numbers, per-file headers, per-hunk undo buttons),
    `kit.markdown(text)` + `.append(chunk)` (streamed replies; `kit.md_inline` for one line), `kit.graph()` (live activity: `.node`, `.edge`,
    `.state`, `.pulse`; actors left, files right by directory), `kit.status_dot(state)` (idle running waiting review ok error),
    `kit.diffstat(adds, dels)`, `kit.decision_bar(text, [(label, kind, cb)], reason=)` (approve / reject with a reason),
    `kit.picker(items, active, cb, title=)` (searchable, grouped choice with badges for long lists: models, folders; web: gk.picker),
    `kit.lines(rows, on_pick=)` (numbered code-like lines: a trigger then steps, `.set_state(i, state)`; web: gk-lines).
    `kit.tree` rows take a 4th `right` widget and update live (`.update(key, label=, right=)`, `.set_nodes(nodes)`, `on_activate=`);
    `kit.tabs` can grow and shrink (`.add_tab`, `.remove_tab`, `.set_label`, `.set_badge(key, text, kind)`).
10. HTML apps (the Studying app) use the **web layer** in `tools/guikit/web/`: the bridge serves `/guikit.css` (tokens + palette as `--gk-*`
    variables, then the `gk-*` widgets), `/guikit.js` (live reload + `gk.toast`) and `/guikit` (web gallery, the reference). Same tokens as
    the GTK kit, so ui-studio restyles them too. Widgets: gk-card, gk-btn (primary tonal ghost danger ok sm xs), gk-chip, gk-meter/ring/delta,
    gk-stat, gk-tabs/seg, gk-field, gk-opt (multiple choice), gk-verdict (answer feedback), gk-flow (relation chips), gk-activity (background
    work), gk-banner, gk-toast, gk-diff, gk-msg/gk-step, gk-badge. Twins of the GTK agent widgets (same names and meaning): gk-status
    (kit.status_dot), gk.diffstat (kit.diffstat), gk.avatar (kit.avatar), gk-empty, gk-fab, gk-accordion, gk-search, gk-filters
    (toggle chips), gk-decision (kit.decision_bar), gk-bars (kit.bar_chart), gk-kv, gk.md (kit.markdown), gk.picker (kit.picker:
    searchable grouped choice, a bottom sheet on the web, a popover in GTK), gk.graph (kit.graph style: node cards in columns, edges
    drawn behind, tap focuses, tap again opens), gk.icon (line icons named like the GTK symbolic icons), gk-avatar-st
    (avatar with a state dot), gk-state (quiet state word instead of a chip), gk-lines (kit.lines: numbered code-like lines with WHEN/RUN keywords,
    per-line state and an expandable editor), gk.calgrid (kit.calgrid: a month, Monday first, days with role-coloured marks), gk.imagegrid + gk.lightbox (kit.imagegrid: square photo thumbnails; the web side adds a full-screen viewer with actions). A widget added on one side gets its twin on the other.
    Entrance motion plays once per thing, not per DOM node: pages that redraw with innerHTML keep calm. A thing is its
    `data-gk-key`, else its href / id, else its title text (digits ignored); nothing enters inside `[data-gk-static]`.
    New web widget = add CSS to guikit-web.css and an example to gallery.html. No hex colours: roles only.
11. Other web UIs (tagfiles etc.) read the same tokens from `~/.config/theme/ui.json` + `ui.local.json` (see tagfiles/mango-pill).
    Terminal apps use `tui.json` colours. They still match, but a GUI is the default front end.

## Look & feel (so new widgets match)
Pills for buttons/search/segmented/chips (radius 99); soft rounded rows (`rowRadius`); layered surfaces
(`gk-s1/2/3`, cards with a hairline border + soft shadow); one accent for selection, focus rings and the primary
action; dim secondary text; small-caps section titles; subtle open/hover motion. Depth is controlled by the
`shadow`, `gloss`, `glow` tokens, so respect them instead of adding your own `box-shadow`.

## Tokens and editing the look
`ui-studio` edits tokens + palette live (all running GUIs restyle within ~1s) and saves to `/etc/nixos/modules/desktop/theme/theme.json`.
`followWallpaper` (Everything → Behaviour, on by default) makes GTK and web GUIs take their palette from the live
`~/.config/theme/tui.json` that `wallpaper-theme` rewrites on each wallpaper change; off uses the colours saved in UI Studio.
Editing a palette colour switches it off automatically, so a hand-picked colour always takes effect.
Sound effects: `kit.sfx("Click")` etc. plays a short synthesised sound (cached in ~/.cache/guikit-sfx, played with pw-play) when the `sfx` token is 1 (default 0). Buttons, tabs, segmented, switches, banners and `open_anim` already call it; every sound's pitch/length/volume/slide/shape is a token (`sfx<Event><Param>`, see `SFX_EVENTS`), edited on the page of the element it belongs to (Buttons: click, hover; Fields: focus, typing; Cards; Lists: pick, row hover; Sliders: switch, slide; Window: open; Messages: success, error). Hover fades and animation timings are per element the same way; the master switches (anims, animSpeed, curve, sfx, sfxVolume...) are on the Everything page.
Add a token: `DEFAULT_TOKENS` + `TOKEN_INFO` in guikit.py (ui-studio lists it automatically).
Global look knobs: `density` (scales every padding/gap via `with_density`; `kit.token("pad")` returns the scaled value), `contrast`
(in `grade()`: text/border roles pushed away from bg), `shadowTint` (shadows mixed with the accent), `surface` (how far cards,
groups and notices stand out), `titleAlign` (app_window title left/centre). The web layer reads the same ones.
Tokens are ints (`custom.theme.ui` is `attrsOf int`): a 0/1 range is a switch in ui-studio, a 5th `TOKEN_INFO` element
(list of names) makes an enum dropdown. Groups: Shape Spacing Text Colour Depth Effects Animation Motion. `anims` is the master
animation switch (`kit.ms()` returns 0), `grade()` applies saturation/brightness/hueShift to the palette, `scope_css(css, prefix)`
confines a stylesheet to one subtree (ui-studio gives its chrome and its preview different looks that way).
ui-studio has its own settings in `~/.config/theme/ui-studio.json` (own look, live on/off, scene, panel width).

## Testing headless
Layer surfaces: weston has no layer-shell, so run a headless mango instead (`XDG_RUNTIME_DIR=<tmp> WLR_BACKENDS=headless
WLR_RENDERER=pixman mango -c <empty.conf>`, then the app with that WAYLAND_DISPLAY, the gtk-layer-shell LD_PRELOAD and
`WAYLAND_DEBUG=client`; look for `get_layer_surface` and `wl_surface.attach`). Kill it by PID afterwards.
Xvfb + the python env of any wrapper (`.volui-wrapped`) + `GI_TYPELIB_PATH`; render with
`Gdk.pixbuf_get_from_window(win.get_window(), ...)` after ~3s. Easiest: `~/.config/opencode/tools/shot gtk -- <app>` (or `shot gtk --py script.py` for a standalone guikit script) (Xvfb + ImageMagick `import -window root` works with GDK_BACKEND=x11 GSK_RENDERER=cairo).

Per-element colours: an element (Window, Buttons, Fields, Cards, Chips, Lists, Messages, Text, Sliders, Tabs, Sidebar, Popups, Progress, Code, Avatars) can override palette roles for its own widgets (`ELEMENT_ROLES`, `ELEMENT_SELECTORS`, `element_css`). Stored in ui.local.json `elementColors` (live) and `custom.theme.uiColors` -> ~/.config/theme/ui-colors.json. The UI font is `font` in ui.local.json (live) / theme.json `font.ui`.
ui-studio's Palette page keeps your own named colours (~/.config/theme/ui-studio-palette.json); an element colour can point at one (`"@name"` in ui.local.json `elementColors`, resolved by `load_element_colors` from the `palette` key; theme.json `uiColors` always holds plain hex).
Behaviour tokens (`BEHAVIOUR_TOKENS`, shown under each element's "Behaviour" group): non-visual switches such as Escape closes, double-click guard, select-all-on-focus, hand cursors, wheel-switches-tabs, banner auto-hide, tooltip delay. Most are read when the event fires (live); those marked "new windows" are read when the widget is built. GTK-wide ones (tooltip delay, overlay scrollbars, focus ring) are applied in `Kit._apply`.
Motion: besides open/hover/cascade there are hover lift and press-down (`btnLift`, `btnPress`, `cardLift`), click ripple (`btnRipple`, `Kit.ripple`), list row entrances (`rowEnter`, `Kit.row_enter`), banner pop/slide/shake (`bannerAnim`, `bannerShake`), animated progress bars (`barAnimMs`), fade-on-close (`closeAnim`), page transitions (`Kit.apply_stack`, `pageTransition`) and elastic/bounce/spring easings. Style tokens for themes: hard offset shadows, soft emboss, neon text glow, border styles. ui-studio's Presets page can add ~55 popular themes and the `Motion:` presets (layered on the current look).
Web layer motion: `guikit_web.py` turns the animation tokens into `--gk-n-<token>` variables and ready-made easings (`--gk-ease-open|elastic|bounce`, as CSS `linear()`), `motion_css` adds hover fades, lift/press/glow; `guikit-web.js` runs the motion layer (open style, page changes after nav clicks, row/card entrances, click ripples, toast/banner/modal motion) with the Web Animations API on `translate`/`scale` so it never fights the page's own transforms. It targets the gk-* widgets and the study app's legacy classes (.btn .tab .card .setting-row ...). The proxy imports `guikit_web` at start: restart `quiz-opencode-proxy.service` after editing the .py (CSS/JS are read per request).
Icons: the icon set is the `iconTheme` string in ui.local.json (live, set in ui-studio's Icons page; `Kit._apply` sets gtk-icon-theme-name, and restores the system one when it is removed); `installed_icon_themes()` lists what is on the machine. Saving to theme.json writes `icons.theme` only for packs theming.nix can install. Tokens iconSize/iconOpacity/iconShadow/iconStyle style the images.
Lag: `Kit.lite()` (token motionBudget: Auto/Always/Never) skips layout-moving motion, ripples and glows after three late frames; `tween(min_dt=)` throttles costly per-frame updates. The web motion layer does the same with a frame-time probe and batches its observers.
