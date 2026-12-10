"""guikit web layer: the same design tokens + palette as guikit.py, for HTML apps.

`css()` returns one stylesheet: `:root{--gk-*}` variables built from ~/.config/theme (tui.json palette,
ui.json tokens, ui.local.json live edits from ui-studio) followed by guikit-web.css (the widgets).
`stamp()` changes whenever any input changes, so pages can live-reload (see guikit-web.js).
Stdlib only; the html-apps bridge serves it at /guikit.css, /guikit.js, /guikit/stamp, /guikit (gallery).
"""
import colorsys
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.environ.get("GUIKIT_THEME_DIR") or os.path.expanduser("~/.config/theme")
DEFAULT_COLORS = dict(accent="cba6f7", accent2="b4befe", bg="1e1e2e", border="585b70", dim="6c7086",
                      error="f38ba8", fg="cdd6f4", ok="a6e3a1", onAccent="11111b", panel="181825",
                      peach="fab387", selection="313244", sub="a6adc8", warn="f9e2af", info="89dceb",
                      link="89b4fa", teal="94e2d5", match="f5c2e7")
DEFAULT_TOKENS = dict(radius=28, rowRadius=16, border=1, pad=24, rowPad=9, gap=12, iconSize=30,
                      fontScale=100, selectionAlpha=16, hairline=1, animSpeed=100, openMs=420,
                      cascadeMs=28, panelAlpha=100, shadow=60, gloss=60, glow=50, glass=40,
                       popMs=150, fadeMs=220, slideMs=300, flipMs=450, staggerMs=60, followWallpaper=1)
# the motion tokens the web layer reads (their defaults; the files only list what differs from the installed theme)
WEB_DEFAULTS = dict(anims=1, openAnim=1, openStyle=0, openEase=0, openRise=22, overshoot=40, closeAnim=0, curve=0, hoverAnim=1, hoverMs=160,
                    btnHoverMs=160, fieldHoverMs=160, cardHoverMs=160, rowHoverMs=160, tabHoverMs=160, sliderHoverMs=160,
                    btnLift=0, btnPress=0, btnRipple=0, btnRippleStyle=0, btnHoverGlow=0, cardLift=0, cardHoverGlow=0, toggleRipple=0, tabRipple=0,
                    rowEnter=0, rowEnterMs=260, cardEnter=0, cardEnterMs=320, bannerAnim=0, bannerShake=0, bannerPulse=0, barAnimMs=0,
                    pageTransition=1, pageMs=160, textGlow=0, motionBudget=0)
FILES = ("guikit-web.css", "guikit-web.js", "gallery.html")


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def grade(c, t):
    """Colour grade: saturation / brightness / hue shift / contrast (no-op at defaults)."""
    sat, bri, hue = t["saturation"] / 100.0, t["brightness"] / 100.0, t["hueShift"] / 360.0
    con = t.get("contrast", 0) / 100.0
    if con and "bg" in c:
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
        r, g_, b = colorsys.hsv_to_rgb((h + hue) % 1.0, min(1.0, s_ * sat), min(1.0, val * bri))
        out[k] = "%02x%02x%02x" % (round(r * 255), round(g_ * 255), round(b * 255))
    return out


DENSITY_KEYS = ("pad", "gap", "rowPad", "rowMargin", "sidePad", "sideItemPad", "menuItemPad", "segPad",
                "chipPadX", "chipPadY", "btnPadX", "btnPadY", "tabPadX", "titleBarPad", "cardPadExtra")


def with_density(t):
    k = t.get("density", 100) / 100.0
    if k == 1.0:
        return t
    return {**t, **{n: max(0, round(t[n] * k)) for n in DENSITY_KEYS if n in t}}


# defaults for the extra style tokens the web layer now honours (mirrors guikit.py DEFAULT_TOKENS + EXTRA_TOKENS)
STYLE_DEFAULTS = dict(
    buttonRadius=99, cardRadius=24, fieldRadius=16, chipRadius=99, popupRadius=16,
    borderStrength=55, borderAccent=0, hoverStrength=100, tonalStrength=16,
    headingWeight=600, bodyWeight=400, sectionCaps=1, textSpacing=0,
    linkUnderline=0, disabledOpacity=40, focusRing=2, focusGlow=1,
    btnUppercase=0, btnGradient=0, btnPadX=15, btnPadY=5, btnMinHeight=0, btnBorder=1, btnShadow=0,
    cardBorder=6, cardShadow=0, cardAccentEdge=0, cardGradient=0,
    fieldFill=6, fieldUnderline=0, fieldBorder=1,
    chipUppercase=0, chipPadX=9, chipPadY=0,
    barHeight=6, barRadius=99, barStripes=0, barGradient=0,
    rowStripe=0, scrollbarWidth=4, toastPill=0,
    codeRadius=16, kbdRadius=6, subOpacity=100, selectionText=35,
    panelGradient=0, innerGlow=0, density=100, contrast=0, shadowTint=0, surface=100,
    saturation=100, brightness=100, hueShift=0,
)


def _json(name):
    try:
        with open(os.path.join(THEME_DIR, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def colors():
    c = dict(DEFAULT_COLORS)
    c.update({k: v.lstrip("#") for k, v in _json("tui.json").get("colors", {}).items() if isinstance(v, str)})
    # wallpaper-theme rewrites tui.json on every wallpaper change; saved colours would pin the web UI to an old wallpaper
    if not tokens().get("followWallpaper", 1):
        c.update({k: v.lstrip("#") for k, v in _json("ui.local.json").get("colors", {}).items() if isinstance(v, str)})
    return c


def tokens():
    t = {**DEFAULT_TOKENS, **STYLE_DEFAULTS, **WEB_DEFAULTS}
    for name in ("ui.json", "ui.local.json"):
        t.update({k: v for k, v in _json(name).items()
                  if isinstance(v, (int, float)) and not isinstance(v, bool)})
    return with_density(t)


def read(name):
    with open(os.path.join(HERE, name)) as f:
        return f.read()


def stamp():
    parts = []
    for p in [os.path.join(THEME_DIR, n) for n in ("tui.json", "ui.json", "ui.local.json")] + \
             [os.path.join(HERE, n) for n in FILES]:
        try:
            parts.append(str(os.stat(p).st_mtime_ns))
        except OSError:
            parts.append("0")
    return "-".join(parts)


def variables():
    t = tokens()
    c = grade(colors(), t)
    anim = t["animSpeed"] / 100.0 if t["anims"] else 0.0
    sp = lambda ms: round(ms / anim) if anim > 0 else 0  # noqa: E731
    v = {("--gk-" + k): "#" + h for k, h in c.items()}
    k = t["fontScale"] / 100.0
    v.update({
        "--gk-radius": "%dpx" % t["radius"], "--gk-row-radius": "%dpx" % t["rowRadius"],
        "--gk-bw": "%dpx" % t["border"], "--gk-pad": "%dpx" % t["pad"], "--gk-row-pad": "%dpx" % t["rowPad"],
        "--gk-gap": "%dpx" % t["gap"], "--gk-font-k": "%.3f" % k,
        "--gk-sel-alpha": "%d%%" % t["selectionAlpha"], "--gk-shadow-k": "%.2f" % (t["shadow"] / 100.0),
        "--gk-glow-k": "%.2f" % (t["glow"] / 100.0), "--gk-gloss-k": "%.2f" % (t["gloss"] / 100.0),
        "--gk-panel-alpha": "%d%%" % t["panelAlpha"],
        "--gk-anim": "%.3f" % anim,
        # durations: higher animSpeed = shorter (like the GTK side); 0 when animations are off
        "--gk-t-fast": "%dms" % sp(140), "--gk-t": "%dms" % sp(220), "--gk-t-slow": "%dms" % sp(420),
        "--gk-t-pop": "%dms" % sp(t["popMs"]), "--gk-t-fade": "%dms" % sp(t["fadeMs"]),
        "--gk-t-slide": "%dms" % sp(t["slideMs"]), "--gk-t-flip": "%dms" % sp(t["flipMs"]),
        "--gk-t-stagger": "%dms" % sp(t["staggerMs"]),
        # shape / density / polish tokens
        "--gk-btn-radius": "%dpx" % t["buttonRadius"], "--gk-card-radius": "%dpx" % t["cardRadius"],
        "--gk-field-radius": "%dpx" % t["fieldRadius"], "--gk-chip-radius": "%dpx" % t["chipRadius"],
        "--gk-popup-radius": "%dpx" % t["popupRadius"],
        "--gk-border-strength": "%.2f" % (t["borderStrength"] / 100.0),
        "--gk-border-accent": "%.2f" % (t["borderAccent"] / 100.0),
        "--gk-hover-strength": "%.2f" % (t["hoverStrength"] / 100.0),
        "--gk-tonal-strength": "%.2f" % (t["tonalStrength"] / 100.0),
        "--gk-heading-weight": "%d" % t["headingWeight"], "--gk-body-weight": "%d" % t["bodyWeight"],
        "--gk-section-caps": "%d" % t["sectionCaps"], "--gk-text-spacing": "%.1fpx" % (t["textSpacing"] / 10.0),
        "--gk-link-underline": "%d" % t["linkUnderline"],
        "--gk-disabled-opacity": "%.2f" % (t["disabledOpacity"] / 100.0),
        "--gk-focus-ring": "%dpx" % t["focusRing"], "--gk-focus-glow": "%d" % t["focusGlow"],
        "--gk-btn-uppercase": "%d" % t["btnUppercase"], "--gk-btn-gradient": "%.2f" % (t["btnGradient"] / 100.0),
        "--gk-btn-pad-x": "%dpx" % t["btnPadX"], "--gk-btn-pad-y": "%dpx" % t["btnPadY"],
        "--gk-btn-min-height": "%dpx" % t["btnMinHeight"], "--gk-btn-border": "%dpx" % t["btnBorder"], "--gk-btn-border-n": "%d" % t["btnBorder"],
        "--gk-btn-shadow": "%.2f" % (t["btnShadow"] / 100.0),
        "--gk-card-border": "%.2f" % (t["cardBorder"] / 100.0), "--gk-card-shadow": "%.2f" % (t["cardShadow"] / 100.0),
        "--gk-card-accent-edge": "%d" % t["cardAccentEdge"], "--gk-card-gradient": "%.2f" % (t["cardGradient"] / 100.0),
        "--gk-field-fill": "%.2f" % (t["fieldFill"] / 100.0),
        "--gk-field-underline": "%d" % t["fieldUnderline"], "--gk-field-border": "%dpx" % t["fieldBorder"],
        "--gk-chip-uppercase": "%d" % t["chipUppercase"],
        "--gk-chip-pad-x": "%dpx" % t["chipPadX"], "--gk-chip-pad-y": "%dpx" % t["chipPadY"],
        "--gk-bar-height": "%dpx" % t["barHeight"], "--gk-bar-radius": "%dpx" % t["barRadius"],
        "--gk-bar-stripes": "%d" % t["barStripes"], "--gk-bar-gradient": "%d" % t["barGradient"],
        "--gk-row-stripe": "%.2f" % (t["rowStripe"] / 100.0), "--gk-scrollbar-width": "%dpx" % t["scrollbarWidth"],
        "--gk-toast-pill": "%d" % t["toastPill"],
        "--gk-code-radius": "%dpx" % t["codeRadius"], "--gk-kbd-radius": "%dpx" % t["kbdRadius"],
        "--gk-sub-opacity": "%.2f" % (t["subOpacity"] / 100.0),
        "--gk-selection-text": "%.2f" % (t["selectionText"] / 100.0),
        "--gk-panel-gradient": "%.2f" % (t["panelGradient"] / 100.0), "--gk-inner-glow": "%dpx" % t["innerGlow"],
        "--gk-density": "%.2f" % (t["density"] / 100.0), "--gk-contrast": "%.2f" % (t["contrast"] / 100.0),
        "--gk-shadow-tint": "%.2f" % (t["shadowTint"] / 100.0), "--gk-surface": "%.2f" % (t["surface"] / 100.0),
        "--gk-saturation": "%.2f" % (t["saturation"] / 100.0), "--gk-brightness": "%.2f" % (t["brightness"] / 100.0),
        "--gk-hue-shift": "%ddeg" % t["hueShift"],
    })
    v.update(motion_vars(t))
    return ":root{" + ";".join("%s:%s" % kv for kv in sorted(v.items())) + "}\n"


def _ease_fns(over):
    import math
    clamp = lambda x: max(0.0, min(1.0, x))  # noqa: E731

    def elastic(x):
        x = clamp(x)
        return x if x in (0.0, 1.0) else 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi / 3)) + 1

    def bounce(x):
        x = clamp(x)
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

    def back(x):
        k = 1.70158 * over / 40.0
        x = clamp(x) - 1
        return 1 + (k + 1) * x ** 3 + k * x ** 2

    def back_inout(x):
        x = clamp(x)
        c = 1.70158 * 1.525
        return ((2 * x) ** 2 * ((c + 1) * 2 * x - c)) / 2 if x < 0.5 else ((2 * x - 2) ** 2 * ((c + 1) * (x * 2 - 2) + c) + 2) / 2

    def anticipate(x):
        x = clamp(x)
        return -0.18 * math.sin(x / 0.3 * math.pi / 2) if x < 0.3 else -0.18 + 1.18 * (1 - (1 - (x - 0.3) / 0.7) ** 3)
    return {
        0: "cubic-bezier(.25,1,.5,1)", 1: "cubic-bezier(.33,1,.68,1)", 2: back, 3: "linear", 4: "cubic-bezier(.65,0,.35,1)",
        5: elastic, 6: bounce, 7: lambda x: 1 - math.exp(-6 * clamp(x)) * math.cos(clamp(x) * 9), 8: lambda x: math.sin(clamp(x) * math.pi / 2),
        9: lambda x: 1.0 if x >= 1 else 1 - 2 ** (-10 * clamp(x)), 10: back_inout, 11: anticipate,
    }, elastic, bounce


def _linear(fn, n=48):
    """A CSS linear() easing sampled from a function (so springs and bounces work in transitions and the Web Animations API)."""
    return "linear(" + ", ".join("%.4f" % fn(i / n) for i in range(n + 1)) + ")"


def motion_vars(t):
    """CSS variables for the animation tokens: every one as --gk-n-<token>, plus the easing curves as ready-made strings."""
    eases, elastic, bounce = _ease_fns(t["overshoot"])
    pick = eases[int(t["openEase"]) % 12]
    fx = ("cubic-bezier(0.34,0.8,0.34,1)", "ease-out", "linear", "ease-in-out")[int(t["curve"]) % 4]
    v = {"--gk-n-" + k: ("%g" % t[k]) for k in WEB_DEFAULTS}
    v.update({
        "--gk-ease-open": pick if isinstance(pick, str) else _linear(pick), "--gk-ease-elastic": _linear(elastic),
        "--gk-ease-bounce": _linear(bounce), "--gk-ease-out": "cubic-bezier(.33,1,.68,1)", "--gk-fx": fx,
    })
    on = t["hoverAnim"] and t["anims"]
    for name, key in (("btn", "btnHoverMs"), ("field", "fieldHoverMs"), ("card", "cardHoverMs"), ("row", "rowHoverMs"), ("tab", "tabHoverMs"),
                      ("slider", "sliderHoverMs")):
        v["--gk-%s-ms" % name] = "%dms" % (round(t[key] * 100.0 / t["animSpeed"]) if on and t["animSpeed"] > 0 else 0)
    v["--gk-bar-ms"] = "%dms" % (round(t["barAnimMs"] * 100.0 / t["animSpeed"]) if t["anims"] and t["animSpeed"] > 0 else 0)
    return v


# elements the motion layer treats as buttons / cards / rows / tabs, both the gk-* widgets and the study app's older classes
BTN = ".gk-btn,.btn,.icon-btn,.label-btn,.small-btn"
CARD = ".gk-card,.card,.modal-card"
ROW = ".gk-row,.setting-row,.def-row,.file-row,.job-row,.answer-row"
FIELD = ".gk-field,.field,input[type=text],input[type=search],input[type=number],input[type=password],textarea,select"


def _sel(lst, suffix=""):
    """:root:root in front of every selector of a comma list (so the rules beat the page's own), with `suffix` on each."""
    return ",".join(":root:root %s%s" % (x, suffix) for x in lst.split(","))


def style_css(t):
    """Rules for boolean / effect tokens that cannot be expressed as simple variables."""
    d = lambda k: t[k] != STYLE_DEFAULTS[k]  # noqa: E731
    r = []
    if d("panelGradient") or d("innerGlow"):
        grad = "linear-gradient(180deg, color-mix(in srgb, var(--gk-accent) calc(var(--gk-panel-gradient, 0) * 18%), transparent), transparent 75%)"
        glow = "inset 0 0 calc(18px + var(--gk-inner-glow, 0) / 3) color-mix(in srgb, var(--gk-accent) calc(var(--gk-inner-glow, 0) * 0.4%), transparent)"
        r.append(f":root:root .gk, :root:root body.gk {{ background-image: {grad}; box-shadow: {glow}; }}")
    if d("shadowTint"):
        # keeps a shadow's softness: the tint is mixed into black, then made translucent (like alpha(mix(black, accent)) on GTK)
        r.append(":root { --gk-shadow-color: color-mix(in srgb, color-mix(in srgb, var(--gk-accent) calc(var(--gk-shadow-tint, 0) * 60%), black) 45%, transparent); }")
    if d("btnUppercase"):
        r.append(f"{_sel(BTN)} {{ text-transform: uppercase; letter-spacing: .05em; }}")
    if d("btnGradient"):
        r.append(f"{_sel('.gk-btn.primary')} {{ background-image: linear-gradient(135deg, color-mix(in srgb, var(--gk-accent2) calc(var(--gk-btn-gradient, 0) * 100%), transparent), transparent 120%); }}")
    if d("cardAccentEdge"):
        r.append(f"{_sel(CARD)} {{ border-left: 3px solid var(--gk-accent); }}")
    if d("cardGradient"):
        r.append(f"{_sel(CARD)} {{ background-image: linear-gradient(155deg, color-mix(in srgb, var(--gk-accent) calc(var(--gk-card-gradient, 0) * 100%), transparent), transparent 70%); }}")
    if d("fieldUnderline"):
        r.append(f"{_sel(FIELD)} {{ background: transparent; border-radius: 0; border-width: 0 0 max(var(--gk-field-border, 1px), 2px) 0; border-color: color-mix(in srgb, var(--gk-fg) 30%, transparent); box-shadow: none; }}")
    if d("barStripes"):
        r.append(f"{_sel('.gk-meter>i,.bar>*')} {{ background-image: repeating-linear-gradient(45deg, color-mix(in srgb, var(--gk-fg) 14%, transparent) 0 6px, transparent 6px 12px); }}")
    if d("barGradient"):
        r.append(f"{_sel('.gk-meter>i,.bar>*')} {{ background-image: linear-gradient(90deg, var(--gk-accent2), var(--gk-accent)); }}")
    if d("rowStripe"):
        r.append(f"{_sel('.gk-row:nth-child(even),.gk-li:nth-child(even),.setting-row:nth-child(even),.def-row:nth-child(even),.file-row:nth-child(even),.job-row:nth-child(even),.answer-row:nth-child(even)')} {{ background: color-mix(in srgb, var(--gk-fg) calc(var(--gk-row-stripe, 0) * 100%), transparent); }}")
    if d("linkUnderline"):
        r.append(f"{_sel('.gk-btn.link')}, :root:root .gk a {{ text-decoration: underline; text-underline-offset: 3px; }}")
    if d("sectionCaps"):                                  # default is capitals; 0 turns them off
        r.append(f"{_sel('.gk-group-title,.gk-section')} {{ text-transform: none; letter-spacing: normal; }}")
    if d("subOpacity"):
        r.append(f"{_sel('.gk-sub,.gk-caption,.gk-dim')} {{ opacity: var(--gk-sub-opacity, 1); }}")
    if d("selectionText"):
        r.append(f"{_sel('.gk,.gk-field,textarea,input', '::selection')} {{ background: color-mix(in srgb, var(--gk-accent) calc(var(--gk-selection-text, .35) * 100%), transparent); }}")
    if d("surface"):
        r.append(f"{_sel(CARD)} {{ background-color: color-mix(in srgb, var(--gk-fg) calc(var(--gk-surface, 1) * 4.5%), var(--gk-panel)); border-color: color-mix(in srgb, var(--gk-fg) calc(min(var(--gk-surface, 1) * 5.5%, 30%)), transparent); }}")
        r.append(f"{_sel('.gk-card.clickable,.card.clickable', ':hover')} {{ background-color: color-mix(in srgb, var(--gk-fg) calc(var(--gk-surface, 1) * 8%), var(--gk-panel)); }}")
    if d("toastPill"):
        r.append(f"{_sel('.gk-toast')} {{ border-radius: 99px; padding: 6px 16px; background: var(--gk-panel); border: 1px solid color-mix(in srgb, var(--gk-fg) 8%, transparent); }}")
    if d("chipUppercase"):
        r.append(f"{_sel('.gk-chip,.gk-badge')} {{ text-transform: uppercase; letter-spacing: .05em; }}")
    return "\n".join(r)


def motion_css(t):
    """Rules for the animation tokens that need a stylesheet: hover fades per element, lift / press / glow. Only what differs from
    the default is emitted, so an untouched look is the old stylesheet."""
    r = []
    on = t["hoverAnim"] and t["anims"]
    fx = "var(--gk-fx)"
    clickable = BTN + ",.tab"
    if on:
        r.append("%s{transition:background var(--gk-btn-ms) %s,color var(--gk-btn-ms) %s,border-color var(--gk-btn-ms) %s,"
                 "box-shadow var(--gk-btn-ms) %s,translate var(--gk-btn-ms) %s,transform var(--gk-btn-ms) %s}" % ((_sel(clickable),) + (fx,) * 6))
        r.append("%s{transition:background var(--gk-card-ms) %s,border-color var(--gk-card-ms) %s,box-shadow var(--gk-card-ms) %s,"
                 "translate var(--gk-card-ms) %s}" % ((_sel(CARD + ",.flashcard"),) + (fx,) * 4))
        r.append("%s{transition:background var(--gk-row-ms) %s,box-shadow var(--gk-row-ms) %s,translate var(--gk-row-ms) %s}"
                 % ((_sel(ROW),) + (fx,) * 3))
        r.append("%s{transition:border-color var(--gk-field-ms) %s,box-shadow var(--gk-field-ms) %s,background var(--gk-field-ms) %s}"
                 % ((_sel(FIELD),) + (fx,) * 3))
    else:
        r.append(":root:root *{transition-duration:0ms!important}")
    if not t["anims"]:
        r.append(":root:root *{animation-duration:0ms!important;animation-delay:0ms!important}")
    if t["btnLift"]:
        r.append("%s{translate:0 -%dpx}" % (_sel(clickable, ":hover:not(:disabled)"), t["btnLift"]))
    if t["btnPress"]:
        r.append("%s{translate:0 %dpx}" % (_sel(clickable, ":active:not(:disabled)"), t["btnPress"]))
    if t["btnHoverGlow"]:
        r.append("%s{box-shadow:0 0 %dpx color-mix(in srgb,var(--gk-accent) %d%%,transparent)}"
                 % (_sel(BTN, ":hover"), 6 + t["btnHoverGlow"] // 6, round(t["btnHoverGlow"] * 0.7)))
    lift_cards = ".gk-card.clickable,.card.clickable,.flashcard"
    if t["cardLift"]:
        r.append("%s{translate:0 -%dpx}" % (_sel(lift_cards, ":hover"), t["cardLift"]))
    if t["cardHoverGlow"]:
        r.append("%s{box-shadow:0 0 %dpx color-mix(in srgb,var(--gk-accent) %d%%,transparent)}"
                 % (_sel(lift_cards, ":hover"), 8 + t["cardHoverGlow"] // 5, round(t["cardHoverGlow"] * 0.6)))
    if t["barAnimMs"]:
        r.append("%s{transition:width var(--gk-bar-ms) var(--gk-ease-out)}" % _sel(".gk-meter>i,.bar>*"))
    if t["textGlow"]:
        r.append("%s{text-shadow:0 0 %dpx color-mix(in srgb,var(--gk-accent) %d%%,transparent)}"
                 % (_sel("h1,h2,h3,.gk-accent,.brand"), 4 + t["textGlow"] // 10, round(t["textGlow"] * 0.8)))
    return "\n".join(r)


def css():
    t = tokens()
    return variables() + read("guikit-web.css") + style_css(t) + motion_css(t)


def js():
    return read("guikit-web.js")


def gallery():
    return read("gallery.html")


if __name__ == "__main__":      # guikit_web.py DIR: write DIR/guikit.css + DIR/guikit.js (web apps that ship a static copy)
    import sys
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: guikit_web.py DIR")
    for name, text in (("guikit.css", css()), ("guikit.js", js())):
        with open(os.path.join(sys.argv[1], name), "w") as f:
            f.write(text)
