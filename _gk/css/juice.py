"""CSS-only motion (the "juice" tokens): hover growth, selection pops, chart entrances -- the bits
GTK can animate without a frame callback."""
from .base import CURVES

def juice_css(c, t):
    """CSS-only motion (v5 juice tokens): slot pictures grow on hover, the selected one hops, the selection ring pops,
    spotlight pictures float. All of it runs on GTK's own CSS animation clock, so it costs no Python per frame;
    -gtk-icon-transform moves only the picture, never the layout. Off with `anims`, `animSpeed` 0 or motionBudget Never."""
    ac, gw, ring = "#" + c["accent"], t["glow"] / 100, t["focusRing"]
    fx = CURVES[int(t["curve"]) % 4]
    sp = t["animSpeed"]
    live = t["anims"] and sp > 0
    ms = lambda base: int(base * 100 / sp) if live else 0  # noqa: E731
    calm = int(t["motionBudget"]) == 2                     # "Never": no looping motion
    out = []
    if t["slotShadow"]:
        out.append(f".gk-slot image {{ -gtk-icon-shadow: 0 {2 + t['slotShadow'] // 40}px {2 + t['slotShadow'] // 25}px "
                   f"alpha(black, {t['slotShadow'] * 0.007:.3f}); }}")
    grow = t["slotHoverGrow"] / 100
    hov = ms(t["cardHoverMs"]) if t["hoverAnim"] else 0
    out.append(f".gk-slot image {{ -gtk-icon-transform: none; transition: -gtk-icon-transform {hov}ms {fx}; }}")
    if grow > 1:
        out.append(f".gk-slot:hover image {{ -gtk-icon-transform: translateY(-{max(1, int(grow * 10 - 10))}px) scale({grow:.3f}); }}")
    sel = ".gk-slot.selected, .gk-flow flowboxchild:selected .gk-slot"
    if live and t["slotPop"]:
        rest = f"0 0 0 {ring}px alpha({ac}, 0.25), 0 0 14px alpha({ac}, {0.3 * gw:.3f})"
        out.append(f"@keyframes gk-slot-pop {{ 0% {{ box-shadow: 0 0 0 0 alpha({ac}, 0.7), 0 0 0 alpha({ac}, 0); }}"
                   f" 45% {{ box-shadow: 0 0 0 {ring + 6}px alpha({ac}, 0.12), 0 0 22px alpha({ac}, {0.5 * gw + 0.15:.3f}); }}"
                   f" 100% {{ box-shadow: {rest}; }} }}")
        out.append(f"{sel} {{ animation: gk-slot-pop {ms(460)}ms ease-out 1; }}")
    if live and t["slotHop"] and not calm:
        h, g = t["slotHopPx"], max(grow, 1.04)
        out.append(f"@keyframes gk-slot-hop {{ 0% {{ -gtk-icon-transform: scale({g:.3f}); }}"
                   f" 30% {{ -gtk-icon-transform: translateY(-{h}px) scale({g:.3f}); }}"
                   f" 55% {{ -gtk-icon-transform: scale({g + 0.03:.3f}, {g - 0.04:.3f}); }}"
                   f" 70% {{ -gtk-icon-transform: scale({g:.3f}); }} 100% {{ -gtk-icon-transform: scale({g:.3f}); }} }}")
        out.append(f".gk-slot.selected image, .gk-flow flowboxchild:selected .gk-slot image "
                   f"{{ animation: gk-slot-hop {ms(t['slotHopMs'])}ms ease-in-out infinite; }}")
    if live and t["heroFloat"] and not calm:
        out.append("@keyframes gk-float { 0% { -gtk-icon-transform: none; } 50% { -gtk-icon-transform: translateY(-7px); } 100% { -gtk-icon-transform: none; } }")
        out.append(f".gk-float {{ animation: gk-float {ms(3600)}ms ease-in-out infinite; }}")
    return "\n".join(out) + "\n"
