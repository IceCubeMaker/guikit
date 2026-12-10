"""Rules for the mobile widgets: bottom nav, sheet, snackbar, pager dots, swipe actions."""


def mobile_css(c, t):
    fg, ac, panel = "#" + c["fg"], "#" + c["accent"], "#" + c["panel"]
    r, cr, rr = t["rowRadius"], t["cardRadius"], t["radius"]
    return f"""
.gk-bottomnav {{ background: alpha({fg}, 0.05); border-top: 1px solid alpha({fg}, 0.08);
                 padding: {max(2, t['touchSize'] // 12)}px; }}
.gk-bottomnav button {{ background: transparent; border: none; border-radius: {r}px; padding: 6px 0; }}
.gk-bottomnav button.active {{ color: {ac}; background: alpha({ac}, 0.12); }}
.gk-sheet {{ background: alpha({panel}, 0.98); border-radius: {cr}px {cr}px 0 0; padding: 4px 16px 18px; }}
.gk-sheet-handle {{ min-width: 36px; min-height: 4px; margin: 6px; border-radius: 99px; background: alpha({fg}, 0.28); }}
.gk-snackbar {{ background: alpha({panel}, 0.98); color: {fg}; border-radius: {r}px; padding: 10px 14px;
                margin: 10px; box-shadow: 0 4px 18px alpha(black, 0.35); }}
.gk-pager-dot {{ min-width: 8px; min-height: 8px; border-radius: 99px; background: alpha({fg}, 0.25); margin: 3px; }}
.gk-pager-dot.on {{ background: {ac}; }}
.gk-swipe-action {{ margin: 2px 0 2px 6px; }}
.gk-swipe-row {{ border-radius: {r}px; }}
.gk-appbar {{ background: alpha({fg}, 0.06); padding: 8px 12px; border-bottom: 1px solid alpha({fg}, 0.08); }}
.gk-appbar-title {{ font-size: {11 * t['fontScale'] / 100 * 1.15:.1f}pt; font-weight: 700; }}
.gk-appbar-back {{ min-width: 40px; min-height: 40px; font-size: 20pt; padding: 0; background: transparent; }}
.gk-action-sheet {{ padding: 8px; }}
.gk-action-row {{ padding: 10px 12px; border-radius: {rr}px; background: transparent; border: none; }}
.gk-action-row:hover {{ background: alpha({fg}, 0.07); }}
.gk-numpad button {{ min-height: {t['touchSize'] + 8}px; font-size: {11 * t['fontScale'] / 100 * 1.5:.1f}pt;
                     border-radius: {r}px; background: alpha({fg}, 0.06); }}
.gk-numpad button:hover {{ background: alpha({fg}, 0.11); }}
.gk-pin-dot {{ min-width: 14px; min-height: 14px; border-radius: 99px; background: alpha({fg}, 0.22); }}
.gk-pin-dot.on {{ background: {ac}; }}
.gk-time {{ font-size: {11 * t['fontScale'] / 100 * 1.3:.1f}pt; }}
.gk-time entry {{ background: alpha({fg}, 0.07); color: {fg}; border-radius: {r}px; padding: 6px; }}
.gk-time button {{ background: transparent; color: {fg}; }}
.gk-section-group {{ background: alpha({fg}, 0.05); border-radius: {r}px; padding: 2px; }}
.gk-section-list {{ margin: 0 2px; }}
.gk-imageview {{ border-radius: {r}px; }}
.gk-nav-badge {{ background: {ac}; color: #{c['onAccent']}; border-radius: 99px; padding: 0 5px;
                 font-size: {11 * t['fontScale'] / 100 * 0.72:.1f}pt; font-weight: 700; margin: 2px; }}
.gk-scrim {{ background: alpha(black, 0.45); }}
.gk-nav-badge:disabled {{ opacity: 0.5; }}
"""
