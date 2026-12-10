"""Composing the stylesheet: base rules + the token-driven extras + the motion rules."""
from .base import _css_base
from .extras import extras_css
from .juice import juice_css
from .monitor import monitor_css
from .mobile import mobile_css
from ..tokens import with_density


def css_for(c, t, font):
    """The complete stylesheet for palette `c` and tokens `t` (density folded in)."""
    t = with_density(t)
    out = _css_base(c, t, font) + extras_css(c, t) + juice_css(c, t) + monitor_css(c, t) + mobile_css(c, t)
    if t.get("shadowTint"):                              # shadows coloured by the accent
        import re
        tint = "mix(black, #%s, %.2f)" % (c["accent"], t["shadowTint"] / 100 * 0.6)
        out = re.sub(r"box-shadow:[^;}]*", lambda m: m.group(0).replace("alpha(black,", "alpha(%s," % tint), out)
    return out
