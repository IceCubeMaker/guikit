"""Design tokens and palette -> the GTK stylesheet.

    css_for(colours, tokens, font)   the stylesheet to install
    full_css(...)                    css_for plus per-element colours
    extras_css / juice_css           the token-driven extra rules
    scope_css(css, selector)         clamp a stylesheet to a subtree (ui-studio)
"""
from .base import CHIP_ROLES, CURVES
from .build import css_for
from .element import ELEMENT_ROLES, ELEMENT_SELECTORS, element_css, load_element_colors
from .extras import extras_css
from .juice import juice_css
from .scope import scope_css


def full_css(c, t, font, ec=None):
    """css_for() plus the per-element overrides in `ec` (load_element_colors())."""
    return css_for(c, t, font) + "\n" + element_css(c, t, font, ec)
