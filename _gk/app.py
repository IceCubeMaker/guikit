"""Program boilerplate: the Gtk.Application runner, popup argv parsing, named themes, and the
window-manager config generated from the Desktop tokens.

This is the part apps touch before they build a window: guikit.run_app(...) and friends.
"""

import json
import os
import sys

from .base import Gtk, HERE
from .tokens import LOCAL_FILE, THEME_DIR, _json, load_colors, load_tokens
from .util import grade


def popup_args(argv):
    """Pop launcher-style args: `--title NAME` (the pill looks windows up by title), ignoring --class=..."""
    title = None
    rest = []
    it = iter(argv)
    for a in it:
        if a == "--title":
            title = next(it, None)
        elif a.startswith("--class=") or a.startswith("--title="):
            if a.startswith("--title="):
                title = a.split("=", 1)[1]
        else:
            rest.append(a)
    return title, rest


def run_app(app_id, build, argv=None):
    """Boilerplate: a Gtk.Application whose activate() calls build(app) and presents the window it returns."""
    argv = list(sys.argv if argv is None else argv)

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id=app_id)
            self.win = None

        def do_activate(self):
            if self.win is None:
                self.win = build(self)
                self.win.show_all()  # widgets added after kit.window() are still hidden; no_show_all ones stay so
            self.win.present()

    return App().run(argv[:1])


# ---- named themes: tools/guikit/themes/<name>.json = {token: int, ..., "colors": {role: "#rrggbb"}} ------------------
THEMES_DIR = os.path.join(HERE, "themes")


def list_themes():
    try:
        return sorted(f[:-5] for f in os.listdir(THEMES_DIR) if f.endswith(".json"))
    except OSError:
        return []


def apply_theme(name):
    """Make a named theme the live look (ui.local.json; every running guikit app restyles within ~1s)."""
    t = _json(os.path.join(THEMES_DIR, name + ".json"))
    if not t:
        raise SystemExit(f"no theme {name!r}; have: {', '.join(list_themes())}")
    os.makedirs(THEME_DIR, exist_ok=True)
    cur = _json(LOCAL_FILE)
    keep = {
        k: v for k, v in cur.items() if k in ("font", "iconTheme", "palette")
    }  # fonts/icons are not part of a theme
    tmp = LOCAL_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({**keep, **t}, f, indent=1)
    os.replace(tmp, LOCAL_FILE)
    return t


MANGO_FILE = os.path.expanduser("~/.config/mango/guikit.conf")


def mango_conf(t=None, c=None):
    """The window manager's look from the Desktop tokens + palette, as a mango config (sourced last by config.conf)."""
    t = load_tokens() if t is None else t
    c = grade(load_colors() if c is None else c, t)
    out = [
        "# Written by guikit (guikit-mango); sourced last by config.conf. Edit in ui-studio (Desktop) or settingsui, not here."
    ]
    if not t["wmSync"]:
        return "\n".join(out + ["# wmSync is off: mango keeps its generated look.", ""])
    col = lambda role, a=255: f"0x{c[role]}{int(a):02x}"
    speed = t["animSpeed"] / 100.0
    anims = 1 if t["anims"] and t["wmAnims"] and speed > 0 else 0
    ms = lambda k: max(1, round(t[k] / speed)) if speed > 0 else t[k]
    style = ["zoom", "slide", "fade"][int(t["wmOpenStyle"]) % 3]
    shadow = c["accent"] if t.get("shadowTint") else "000000"
    out += [
        f"border_radius={int(t['wmRadius'])}",
        f"border_px={int(t['wmBorder'])}",
        f"no_border_when_single={int(bool(t['wmNoBorderSingle']))}",
        *(
            f"gap_{a}_{b}={int(t['wmGapInner' if a == 'inner' else 'wmGapOuter'])}"
            for a in ("inner", "outer")
            for b in ("horizontal", "vertical")
        ),
        f"unfocused_opacity={t['wmUnfocused'] / 100:.2f}",
        f"focus_color={col('accent')}",
        f"border_color={col('border')}",
        f"urgent_color={col('error')}",
        f"maximized_screen_color={col('ok')}",
        f"global_color={col('warn')}",
        f"overlay_color={col('info')}",
        f"root_color={col('bg')}",
        f"blur={int(bool(t['wmBlur']))}",
        f"blur_layer={int(bool(t['wmBlur']))}",
        f"blur_params_radius={int(t['wmBlurRadius'])}",
        f"shadows={int(bool(t['wmShadows']) and t['wmShadowSize'] > 0)}",
        f"layer_shadows={int(bool(t['wmShadows']) and t['wmShadowSize'] > 0)}",
        f"shadows_size={int(t['wmShadowSize'])}",
        f"shadows_blur={int(t['wmShadowSize'] * 7 // 4)}",
        f"shadows_color=0x{shadow}{round(t['wmShadowAlpha'] * 2.55):02x}",
        f"animations={anims}",
        f"layer_animations={anims}",
        f"animation_type_open={style}",
        f"animation_type_close={style}",
        f"animation_duration_open={ms('wmOpenMs')}",
        f"animation_duration_close={ms('wmCloseMs')}",
        f"animation_duration_move={ms('wmMoveMs')}",
        f"animation_duration_tag={ms('wmTagMs')}",
        f"animation_duration_focus={ms('wmFocusMs')}",
        "",
    ]
    return "\n".join(out)


def sync_mango(reload=True):
    """Write MANGO_FILE when the look changed and tell mango to re-read its config. True if it changed."""
    text = mango_conf()
    try:
        if open(MANGO_FILE).read() == text:
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(MANGO_FILE), exist_ok=True)
    tmp = MANGO_FILE + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, MANGO_FILE)
    if reload and os.environ.get("WAYLAND_DISPLAY"):
        import subprocess

        subprocess.run(
            ["mmsg", "dispatch", "reload_config"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
    return True


def set_local(**tokens):
    """Write tokens into ui.local.json (the live look every guikit program follows)."""
    os.makedirs(THEME_DIR, exist_ok=True)
    cur = _json(LOCAL_FILE)
    cur.update(tokens)
    tmp = LOCAL_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cur, f, indent=1)
    os.replace(tmp, LOCAL_FILE)
