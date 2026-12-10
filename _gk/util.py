"""Pure helpers shared by the widgets: colours and contrast, fuzzy matching, sizes and dates,
keyboard accelerators, and the easing curves the whole motion system is built from.

Nothing here touches a widget, so all of it is testable without a display.
"""

import colorsys
import math

from .base import GLib, Gdk


def rgb(hexstr):
    """'cba6f7' (or '#cba6f7') -> (r, g, b) floats in 0..1."""
    h = hexstr.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


def luminance(c):
    """WCAG relative luminance of an (r, g, b) tuple in 0..1 (or a hex string)."""
    if isinstance(c, str):
        c = rgb(c)
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c[:3]]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    """WCAG contrast ratio of two relative luminances (1..21)."""
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def esc(s):
    """Escape text for Pango markup."""
    return GLib.markup_escape_text(s)


# ---------------------------------------------------------------- search
# fold accents so a query typed without them still finds the word
FOLD = str.maketrans("øåæéèêëáàäâöôóòüûúùíìîïñç", "oaaeeeeaaaaoooouuuuiiiinc")


def fuzzy(query, text):
    """Subsequence match -> (score, [positions]) or None. Prefers starts of words and runs, like the launcher."""
    q, t = query.lower().translate(FOLD), text.lower().translate(FOLD)
    pos, score, last, ti = [], 0, -2, 0
    for ch in q:
        j = t.find(ch, ti)
        if j < 0:
            return None
        sc = 1
        if j == 0:
            sc += 8
        elif not t[j - 1].isalnum():
            sc += 5
        if j == last + 1:
            sc += 4
        score += sc
        pos.append(j)
        last, ti = j, j + 1
    if t.startswith(q):
        score += 12
    return score - len(t) * 0.05, pos


def highlight(text, pos, color):
    """Pango markup for text with the matched character positions emphasised."""
    if not pos:
        return esc(text)
    pos, out, run, on = set(pos), [], [], False

    def flush(on):
        if run:
            chunk = esc("".join(run))
            out.append(
                f'<span foreground="{color}" weight="bold">{chunk}</span>'
                if on
                else chunk
            )
            run.clear()

    for i, ch in enumerate(text):
        hit = i in pos
        if hit != on:
            flush(on)
            on = hit
        run.append(ch)
    flush(on)
    return "".join(out)


# ------------------------------------------------------------ sizes, dates
def human_size(n):
    """1000 -> '1.0 KB' (decimal units, as file managers show them)."""
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return (
                f"{int(n)} B"
                if unit == "B"
                else f"{n:.1f} {unit}"
                if n < 100
                else f"{n:.0f} {unit}"
            )
        n /= 1000


def ago(ts, now=None):
    """'3 min ago', 'yesterday', '12 Mar' ... for a unix timestamp."""
    import time

    now = time.time() if now is None else now
    d = now - ts
    if d < 45:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)} min ago"
    if d < 86400:
        return f"{int(d // 3600)} h ago"
    if d < 172800:
        return "yesterday"
    if d < 7 * 86400:
        return f"{int(d // 86400)} days ago"
    lt = time.localtime(ts)
    return time.strftime(
        "%d %b" if lt.tm_year == time.localtime(now).tm_year else "%d %b %Y", lt
    )


_KEYS = {
    "esc": "Escape",
    "enter": "Return",
    "del": "Delete",
    "space": "space",
    "backspace": "BackSpace",
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "tab": "Tab",
    "home": "Home",
    "end": "End",
    "pgup": "Page_Up",
    "pgdn": "Page_Down",
}
# looked up on Gdk at call time, so importing this module never needs a display
_MODS = {
    "ctrl": "CONTROL_MASK",
    "shift": "SHIFT_MASK",
    "alt": "MOD1_MASK",
    "super": "SUPER_MASK",
}


def accel(spec):
    """'ctrl+shift+n' -> (keyval, modifier mask)."""
    parts = spec.lower().split("+")
    mods = 0
    for m in parts[:-1]:
        mods |= getattr(Gdk.ModifierType, _MODS[m])
    return Gdk.keyval_from_name(_KEYS.get(parts[-1], parts[-1])), mods


# --------------------------------------------------------------- easings
# Every curve takes progress 0..1 and returns eased progress.  The open-ease token picks one of them.
def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_out_q(x):
    """Cubic out, quarter-turn flavour; the same curve as ease_out, kept as its own name for the token table."""
    return ease_out(x)


def ease_in_out(x):
    return 3 * x * x - 2 * x * x * x


def ease_back(over):
    """Overshoots, by `over` percent (the overshoot token)."""
    k = 1.70158 * over / 40.0

    def f(x):
        x = x - 1
        return 1 + (k + 1) * x**3 + k * x**2

    return f


def ease_elastic(x):
    x = max(0.0, min(1.0, x))
    return (
        x
        if x in (0.0, 1.0)
        else 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi / 3)) + 1
    )


def ease_bounce(x):
    x = max(0.0, min(1.0, x))
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


def ease_spring(x):
    x = max(0.0, min(1.0, x))
    return 1 - math.exp(-6 * x) * math.cos(x * 9)


def ease_sine(x):
    return math.sin(max(0.0, min(1.0, x)) * math.pi / 2)


def ease_expo(x):
    x = max(0.0, min(1.0, x))
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def ease_back_inout(x):
    x = max(0.0, min(1.0, x))
    c = 1.70158 * 1.525
    return (
        ((2 * x) ** 2 * ((c + 1) * 2 * x - c)) / 2
        if x < 0.5
        else ((2 * x - 2) ** 2 * ((c + 1) * (x * 2 - 2) + c) + 2) / 2
    )


def ease_anticipate(x):
    """Pulls back a little first, then springs forward."""
    x = max(0.0, min(1.0, x))
    if x < 0.3:
        return -0.18 * math.sin(x / 0.3 * math.pi / 2)
    return -0.18 + 1.18 * ease_out_q((x - 0.3) / 0.7)


def _quart(x):
    return 1 - (1 - max(0.0, min(1.0, x))) ** 4


# indices match the openEase token's enum; slot 2 is ease_back and needs the overshoot token, so it is built on demand
_EASE_TABLE = (
    _quart,
    ease_out_q,
    None,
    lambda x: x,
    ease_in_out,
    ease_elastic,
    ease_bounce,
    ease_spring,
    ease_sine,
    ease_expo,
    ease_back_inout,
    ease_anticipate,
)


def ease_for(t):
    """The easing function chosen by the openEase token."""
    i = int(t["openEase"]) % 12
    return ease_back(t["overshoot"]) if i == 2 else _EASE_TABLE[i]


# ---------------------------------------------------------------- colours
def grade(c, t):
    """Colour grade of the whole palette: saturation / brightness / hue shift tokens (no-op at 100/100/0)."""
    sat, bri, hue = (
        t["saturation"] / 100.0,
        t["brightness"] / 100.0,
        t["hueShift"] / 360.0,
    )
    con = t.get("contrast", 0) / 100.0
    if (
        con and "bg" in c
    ):  # text/border roles move away from (or towards) the background
        b0 = rgb(c["bg"])
        c = dict(c)
        for k in ("fg", "sub", "dim", "border"):
            if k in c:
                v = rgb(c[k])
                v = [min(1.0, max(0.0, x + (x - y) * con)) for x, y in zip(v, b0)]
                c[k] = "%02x%02x%02x" % tuple(round(x * 255) for x in v)
    if sat == 1.0 and bri == 1.0 and hue % 1.0 == 0:
        return c
    out = {}
    for k, v in c.items():
        r, g_, b = rgb(v)
        h, s_, val = colorsys.rgb_to_hsv(r, g_, b)
        r, g_, b = colorsys.hsv_to_rgb(
            (h + hue) % 1.0, min(1.0, s_ * sat), min(1.0, val * bri)
        )
        out[k] = "%02x%02x%02x" % (round(r * 255), round(g_ * 255), round(b * 255))
    return out


def desktop_entry(path):
    """{name, icon, exec, terminal, categories, comment} from a .desktop file (pyxdg), or {} when it cannot be
    read or pyxdg is not installed. Localised Name/Comment follow the user's locale."""
    try:
        from xdg.DesktopEntry import DesktopEntry
        entry = DesktopEntry(str(path))
    except Exception:                                       # no pyxdg, or not a desktop file
        return {}
    return {"name": entry.getName(), "icon": entry.getIcon(), "exec": entry.getExec(),
            "terminal": entry.getTerminal(), "categories": entry.getCategories(),
            "comment": entry.getComment()}
