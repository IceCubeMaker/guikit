# guikit patterns: copy one instead of reading gallery.py

Starting point for every app: `guikit-new <name>` (template.py: app window, search + list, toast, key hints).
Signatures: API.md. Inside `App.__init__` below, `kit` is the Kit and `win` the `kit.app_window(...)`.

## Settings page
```python
page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=kit.token("gap"))
page.pack_start(kit.group("General", [
    kit.setting("Start at login", "Open the window when the session starts", kit.switch(cfg["autostart"], self.set_autostart)),
    kit.setting("Theme", "", kit.dropdown([("auto", "Auto"), ("dark", "Dark")], cfg["theme"], self.set_theme)),
    kit.setting("Volume", "", kit.slider(0, 100, cfg["vol"], self.set_vol)),
]), False, False, 0)
win.box.pack_start(kit.page(kit.scrolled(page, 300, 700)), True, True, 0)
```

## Tabs over pages
```python
stack = kit.stack()                                   # page-change motion follows the tokens
for key, widget in (("ov", overview), ("log", log)):
    stack.add_named(widget, key)
win.box.pack_start(kit.tabs([("ov", "Overview"), ("log", "Log")], "ov", stack.set_visible_child_name), False, False, 0)
win.box.pack_start(stack, True, True, 0)
```

## List + detail
```python
self.list = kit.listbox(on_activate=self.show)
self.detail = kit.swapper()                           # .put(widget, direction) slides new content in
win.box.pack_start(kit.split(kit.scrolled(self.list, 200, 2000), self.detail, pos=280), True, True, 0)

def show(self, row):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.kit.token("gap"))
    box.pack_start(self.kit.header(row.title.get_text(), "details"), False, False, 0)
    self.detail.put(self.kit.page(box), 1)
```
Nothing to show: `kit.empty("∅", "No items yet")`. Long or slow lists: `kit.fill(listbox, rows)`; work off the UI
thread with `guikit.bg(fn, done)`.

## Form in a dialog
```python
name = kit.field(placeholder="Name")
body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=kit.token("gap"))
body.pack_start(kit.form_row("Name", name, "shown in the list"), False, False, 0)
d = kit.dialog(win, "New item", content=body, buttons=(("Cancel", "", None), ("Create", "primary", "ok")))
d.run(lambda r: r == "ok" and self.create(name.get_text()))
```
One line of text: `kit.ask(win, "Rename", cb, text=old)`. Yes/no: `kit.confirm(win, "Delete?", "Cannot be undone", cb, danger=True)`.

## Dashboard
```python
grid = Gtk.FlowBox(); grid.set_selection_mode(Gtk.SelectionMode.NONE)
for label, value, sub, frac in stats:
    grid.add(kit.stat(label, value, sub, progress=frac))
```
Charts: `kit.spark`, `kit.ring`, `kit.meter`, `kit.bar_chart`, `kit.radar` (see API.md).

## Web page (HTML apps)
```html
<link id="gk-css" rel="stylesheet" href="/guikit.css"><script src="/guikit.js"></script>
<div class="gk-card"><button class="gk-btn">Save</button></div>
<script>gk.toast('Saved'); el.innerHTML = gk.icon('list') + gk.esc(name);</script>
```
The html-apps bridge serves `/guikit.css`, `/guikit.js` and `/guikit/stamp` (live reload) from `web/guikit_web.py`;
an app shipping a static copy runs `python3 web/guikit_web.py DIR`.
