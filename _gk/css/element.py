"""Per-element palettes: a theme may give one element (Window, Lists, Buttons...) its own colours.
The ui-studio element picker writes these; element_css() emits the override rules."""
import os
import re

from .build import css_for
from ..tokens import LOCAL_FILE, THEME_DIR, _json
from ..util import grade

ELEMENT_SELECTORS = {
    "Window": ("window.guikit", ".gk-panel", ".gk-titlebar", ".gk-header", ".gk-footer", ".gk-toolbar"),
    "Buttons": (".gk-button",),
    "Fields": (".gk-field", "entry.gk-field", ".gk-search", ".gk-entry", ".gk-formlabel", ".gk-hint"),
    "Cards": (".gk-card", ".gk-group", ".gk-stat", ".gk-slot", ".gk-bubble"),
    "Chips": (".gk-chip", ".gk-badge"),
    "Lists": (".gk-row", "listbox", "list", "iconview", "treeview", ".gk-colhead", ".gk-section", ".gk-divider"),
    "Messages": (".gk-banner", ".gk-toast", ".gk-notif", ".gk-osd"),
    "Text": (".gk-h1", ".gk-title", ".gk-h2", ".gk-sub", ".gk-dim", ".gk-caption", ".gk-body", ".gk-name", ".gk-display"),
    "Sliders": ("scale", "switch", "scrollbar"),
    "Tabs": (".gk-seg", ".gk-tabs", ".gk-tab", ".gk-crumb"), "Sidebar": (".gk-side",),
    "Popups": ("menu", ".menu", ".popup", "menuitem", "popover", "tooltip", ".gk-dialog", ".gk-scrim"),
    "Progress": ("progressbar", "levelbar", ".gk-meter"), "Code": (".gk-code", ".gk-kbd", ".gk-quote"),
    "Avatars": (".gk-avatar", ".gk-avatars"),
    "Dock": (".gk-dock", ".gk-dock-item", ".gk-dock-dots", ".gk-dock-sep"),
}
# the palette roles worth offering on each element's page: (role, what it colours there)
ELEMENT_ROLES = {
    "Window": [("bg", "Window background"), ("panel", "Panel background"), ("border", "Border"), ("accent", "Accent line")],
    "Buttons": [("fg", "Button text and tint"), ("accent", "Primary button"), ("onAccent", "Text on primary"), ("error", "Danger button"),
                ("ok", "OK button")],
    "Fields": [("fg", "Field text and tint"), ("accent", "Focus colour"), ("error", "Invalid field")],
    "Cards": [("fg", "Card tint and text"), ("accent", "Accent card")],
    "Chips": [("accent", "Plain chip"), ("ok", "OK chip"), ("warn", "Warning chip"), ("error", "Error chip"), ("info", "Info chip")],
    "Lists": [("fg", "Row text"), ("sub", "Row description"), ("selection", "Selected row"), ("accent", "Accent bar and highlights")],
    "Messages": [("ok", "Success"), ("warn", "Warning"), ("error", "Error"), ("info", "Info")],
    "Text": [("fg", "Text"), ("sub", "Dim text"), ("dim", "Faint text"), ("accent", "Accent text"), ("link", "Links")],
    "Sliders": [("fg", "Track and knob"), ("accent", "Filled part and switch on")],
    "Focus": [],
    "Tabs": [("dim", "Inactive tab"), ("fg", "Hovered tab, segment tint"), ("accent", "Active tab and segment"), ("onAccent", "Text on active segment"),
             ("sub", "Segment text")],
    "Sidebar": [("panel", "Sidebar background"), ("accent", "Current entry"), ("fg", "Entry text and tint")],
    "Popups": [("panel", "Menu, tooltip and popover background"), ("border", "Outline"), ("fg", "Text"), ("accent", "Hovered menu item"),
               ("bg", "Dialog background")],
    "Progress": [("accent", "Bar"), ("ok", "Good bar"), ("warn", "Warning bar"), ("error", "Bad bar"), ("fg", "Track")],
    "Code": [("teal", "Code text"), ("fg", "Outline and key tint"), ("sub", "Key text")],
    "Avatars": [("onAccent", "Initials"), ("bg", "Outline between overlapping avatars")],
    "Dock": [("bg", "Bar background"), ("border", "Bar outline"), ("fg", "Window dots"), ("accent", "Focused app and hover"),
             ("error", "App asking for attention")],
    "Icons": [],
}


def load_element_colors():
    """{element: {role: rrggbb}} from the installed theme (ui-colors.json) with ui.local.json's live edits on top."""
    out, local = {}, _json(LOCAL_FILE)
    pal = {n: v.lstrip("#") for n, v in (local.get("palette") or {}).items() if isinstance(v, str)}
    for src in (_json(os.path.join(THEME_DIR, "ui-colors.json")), local.get("elementColors") or {}):
        for el, roles in src.items():
            if isinstance(roles, dict):
                # "@name" points at a named colour of ui-studio's palette (kept in ui.local.json while editing)
                vals = {r: (pal.get(v[1:]) if v.startswith("@") else v.lstrip("#")) for r, v in roles.items() if isinstance(v, str)}
                out.setdefault(el, {}).update({r: v for r, v in vals.items() if v})
    return out


def element_css(c, t, font, ec):
    """Extra rules that give each element in `ec` its own palette (appended after the normal stylesheet)."""
    import re
    out = []
    for el, roles in (ec or {}).items():
        sels = ELEMENT_SELECTORS.get(el)
        roles = {r: v for r, v in roles.items() if r in c}
        if not sels or not roles:
            continue
        c2 = {**c, **grade(roles, t)}
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css_for(c2, t, font), flags=re.S)):
            mine = [x.strip() for x in m.group(1).split(",")
                    if any(x.strip() == p or x.strip().startswith((p + " ", p + ".", p + ":", p + "[")) for p in sels)]
            if mine:
                out.append(", ".join(mine) + " {" + m.group(2) + "}")
    return "\n".join(out)
