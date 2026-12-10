"""The main stylesheet: surfaces, the type scale, lists, controls, charts -- every gk-* class.

_css_base() reads as a stylesheet with a computed header: derived values (radii, alphas, transition
times) first, then one big f-string of rules.  Token -> CSS happens once per restyle, not per widget.
"""
CURVES = ["cubic-bezier(0.34, 0.8, 0.34, 1)", "ease-out", "linear", "ease-in-out"]


_BORDER_STYLES = ("solid", "dashed", "dotted", "double")

# palette roles a chip can take as its kind (kit.chip(text, "peach")), besides ok/warn/bad/info/off
CHIP_ROLES = ("accent", "accent2", "link", "teal", "peach", "match", "info", "ok", "warn", "error", "sub", "dim")

def _css_base(c, t, font):
    g = lambda k: "#" + c[k]  # noqa: E731
    fs = 11 * t["fontScale"] / 100
    pa = t["panelAlpha"] / 100
    sa = t["selectionAlpha"] / 100
    rr = t["rowRadius"]
    sh = t["shadow"] / 100                         # elevation strength: shadows under cards, buttons, dialogs
    gl = t["gloss"] / 100 * t["topLight"]          # how much light the surfaces carry: top highlights, gradients
    gw = t["glow"] / 100                           # accent halo on focus / primary buttons
    fx = CURVES[int(t["curve"]) % 4]               # transition curve (0 = Material 3 expressive, as in caelestia-shell)
    fg, ac, bgc = g('fg'), g('accent'), g('bg')
    br, fr_, cr, chr_ = t['buttonRadius'], t['fieldRadius'], t['cardRadius'], t['chipRadius']
    hv = t['hoverStrength'] / 100                  # multiplies every hover/active tint
    tn = t['tonalStrength'] / 100                  # tint of tonal buttons, chips, banners
    ring, bs = t['focusRing'], t['borderStrength'] / 100
    hw, ls, hm, cs = t['headingWeight'], t['sectionSpacing'], (t['hoverMs'] if t['hoverAnim'] and t['anims'] else 0), t['controlSize'] / 100
    on = t['hoverAnim'] and t['anims']
    hb, hf, hc, hr, hs, ht = ((t[k] if on else 0) for k in ("btnHoverMs", "fieldHoverMs", "cardHoverMs", "rowHoverMs", "sliderHoverMs", "tabHoverMs"))
    sbw = t['scrollbarWidth']
    ba, ts = t['borderAccent'] / 100, t['textSpacing'] / 10
    dis, th, sbo = t['disabledOpacity'] / 100, t['troughHeight'], t['scrollbarOpacity'] / 100
    fgl, fin = t['focusGlow'], t['fieldInset']
    bar = lambda a: f"inset 3px 0 0 alpha({ac}, {a})"  # noqa: E731
    rowfx = ("," + bar(0.85)) if t['rowBar'] else ""
    hovfx = bar(0.55) if t['hoverBar'] else "none"
    divfx = f"inset 0 -1px 0 alpha({fg}, 0.07)" if t['rowDividers'] else "none"
    cb = f"alpha({ac}, 0.4)" if t['chipBorder'] else "transparent"
    return f"""
window.guikit {{ background: {bgc}; }}
window.guikit.gk-layer {{ background: transparent; }}
window.guikit, window.guikit * {{ font-family: "{font}"; }}
window.guikit .gk-mono, window.guikit .gk-code, window.guikit .gk-kbd, window.guikit .gk-hexlabel,
window.guikit .gk-bubble-code, window.guikit .gk-bubble-code * {{ font-family: monospace; }}

/* ── surfaces ─────────────────────────────────────────────────────────── */
.gk-panel {{ background-color: alpha({bgc}, {pa}); color: {fg}; font-size: {fs}pt;
            background-image: linear-gradient(180deg, alpha({fg}, {0.035 * gl:.3f}) 0, alpha({fg}, 0) 180px);
            border: {t['border']}px solid alpha(mix({g('border')}, {ac}, {ba:.2f}), {bs:.3f}); border-radius: {t['radius']}px; letter-spacing: {ts}px;
            box-shadow: inset 0 1px 0 alpha({fg}, {0.07 * gl:.3f}); }}
.gk-panel.gk-attach-top {{ border-radius: 0 0 {t['radius']}px {t['radius']}px; border-top-width: 0; }}
.gk-panel.gk-attach-left {{ border-radius: 0 {t['radius']}px {t['radius']}px 0; border-left-width: 0; }}
.gk-s1 {{ background: alpha({fg}, 0.04); border-radius: {rr}px; }}
.gk-s2 {{ background: alpha({fg}, 0.07); border-radius: {rr}px; }}
.gk-s3 {{ background: alpha({fg}, 0.11); border-radius: {rr}px; }}

/* ── type scale ───────────────────────────────────────────────────────── */
.gk-display {{ font-size: {fs * 2.3}pt; font-weight: {min(hw + 100, 900)}; color: {fg}; }}
.gk-h1, .gk-title {{ font-size: {fs * 1.35}pt; font-weight: {hw}; color: {fg}; }}
.gk-h2 {{ font-size: {fs * 1.12}pt; font-weight: {hw}; color: {fg}; }}
.gk-sub, .gk-dim, .gk-caption {{ color: {g('dim')}; font-size: {fs * 0.85}pt; }}
.gk-body {{ color: {g('sub')}; font-weight: {t['bodyWeight']}; }}
.gk-accent {{ color: {ac}; }}
.gk-num {{ font-feature-settings: "tnum"; }}
.gk-mono {{ font-family: monospace; font-size: {fs * 0.9}pt; }}
.gk-ok {{ color: {g('ok')}; }}
.gk-warn {{ color: {g('warn')}; }}
.gk-bad {{ color: {g('error')}; }}

/* ── inputs ───────────────────────────────────────────────────────────── */
.gk-entry, .gk-panel entry {{ background: transparent; border: none; box-shadow: none; outline: none;
            font-size: {fs * 1.6}px; color: {fg}; caret-color: {ac}; padding: 4px 0; min-height: 28px; }}
.gk-entry selection, .gk-panel entry selection {{ background: alpha({ac}, 0.35); }}
.gk-field, entry.gk-field {{ background: alpha({fg}, 0.06); border-radius: {fr_}px; padding: 7px 14px; border: 1px solid alpha({fg}, 0.07);
            box-shadow: inset 0 1px 2px alpha(black, {0.18 * sh * fin:.3f}); color: {fg}; min-height: 0; font-size: {fs * 1.3}px;
            caret-color: {ac}; transition: border-color {hf}ms {fx}, box-shadow {hf}ms {fx}, background {hf}ms {fx}; }}
.gk-field:hover, entry.gk-field:hover {{ background: alpha({fg}, 0.085); }}
.gk-field:focus, entry.gk-field:focus {{ border-color: alpha({ac}, 0.8); background: alpha({fg}, 0.07);
            box-shadow: 0 0 0 {(ring + 1) * fgl}px alpha({ac}, {0.22 * gw + 0.08:.3f}); }}
.gk-field.bad {{ border-color: alpha({g('error')}, 0.8); }}
.gk-field:disabled {{ opacity: {dis + 0.05:.2f}; }}
.gk-search {{ background: alpha({fg}, 0.06); border-radius: {max(fr_, min(br, 99))}px; padding: 2px 14px; border: 1px solid alpha({fg}, 0.05);
            transition: background {hf}ms {fx}, box-shadow {hf}ms {fx}; }}
.gk-search.focused {{ background: alpha({fg}, 0.09); border-color: alpha({ac}, 0.6);
            box-shadow: 0 0 0 {3 * fgl}px alpha({ac}, {0.18 * gw + 0.05:.3f}); }}
.gk-search entry {{ font-size: {fs * 1.2}px; min-height: 22px; padding: 3px 0; }}
.gk-search .gk-dim {{ font-size: {fs * 1.1}pt; }}
.gk-formlabel {{ color: {g('sub')}; font-size: {fs * 0.85}pt; font-weight: 600; }}
.gk-hint {{ color: {g('dim')}; font-size: {fs * 0.8}pt; }}

/* ── buttons ──────────────────────────────────────────────────────────── */
.gk-button {{ background-color: alpha({fg}, 0.075); background-image: linear-gradient(180deg, alpha({fg}, {0.05 * gl:.3f}), alpha({fg}, 0));
            color: {fg}; border: 1px solid alpha({fg}, 0.06); box-shadow: none; text-shadow: none;
            border-radius: {br}px; padding: {t['btnPadY']}px {t['btnPadX']}px; min-height: 0; min-width: 0; font-weight: {t['buttonWeight']};
            transition: background-color {hb}ms {fx}, color {hb}ms {fx}, box-shadow {hb}ms {fx}, border-color {hb}ms {fx}; }}
.gk-button:hover {{ background-color: alpha({fg}, {min(0.13 * hv, 0.6):.3f}); border-color: alpha({fg}, {min(0.1 * hv, 0.6):.3f}); }}
.gk-button:active {{ background-color: alpha({fg}, {min(0.19 * hv, 0.7):.3f}); border-radius: {max(br - 4, 4) if br < 40 else br}px; }}
.gk-button:focus {{ box-shadow: 0 0 0 {ring * fgl}px alpha({ac}, 0.55); }}
.gk-button:disabled {{ opacity: {dis:.2f}; }}
.gk-button.ghost {{ background: transparent; border-color: transparent; color: {g('sub')}; padding: {max(t['btnPadY'] - 1, 0)}px {max(t['btnPadX'] - 4, 2)}px; }}
.gk-button.ghost:hover {{ background: alpha({fg}, {min(0.08 * hv, 0.5):.3f}); color: {fg}; }}
.gk-button.ghost:active {{ background: alpha({fg}, 0.13); }}
.gk-button.icon {{ padding: 4px 8px; min-width: 22px; }}
.gk-button.tonal {{ background-color: alpha({ac}, {tn:.3f}); background-image: none; color: {ac}; border-color: alpha({ac}, 0.12); }}
.gk-button.tonal:hover {{ background-color: alpha({ac}, {min(tn + 0.10 * hv, 0.8):.3f}); }}
.gk-button.primary {{ background-color: {ac}; background-image: linear-gradient(180deg, alpha(white, {0.20 * gl:.3f}), alpha(white, 0));
            color: {g('onAccent')}; font-weight: 600; border-color: alpha({ac}, 0.0);
            box-shadow: 0 2px 10px alpha({ac}, {0.38 * gw:.3f}), inset 0 1px 0 alpha(white, {0.28 * gl:.3f}); }}
.gk-button.primary:hover {{ background-image: linear-gradient(180deg, alpha(white, {0.30 * gl + 0.06:.3f}), alpha(white, 0.06));
            box-shadow: 0 3px 16px alpha({ac}, {0.5 * gw:.3f}), inset 0 1px 0 alpha(white, {0.3 * gl:.3f}); }}
.gk-button.primary:active {{ background-image: linear-gradient(180deg, alpha(black, 0.08), alpha(black, 0.12)); box-shadow: none; }}
.gk-button.danger {{ background-color: alpha({g('error')}, 0.18); background-image: none; color: {g('error')}; border-color: alpha({g('error')}, 0.1); }}
.gk-button.danger:hover {{ background-color: alpha({g('error')}, 0.3); }}
.gk-button.ghost.danger {{ background: transparent; color: {g('dim')}; border-color: transparent; }}
.gk-button.ghost.danger:hover {{ background: alpha({g('error')}, 0.16); color: {g('error')}; }}
.gk-button.ok {{ background-color: alpha({g('ok')}, 0.18); background-image: none; color: {g('ok')}; }}
.gk-button.sm {{ padding: {max(t['btnPadY'] - 3, 0)}px {max(t['btnPadX'] - 5, 2)}px; font-size: {fs * 0.88}pt; }}

/* ── rows, lists ──────────────────────────────────────────────────────── */
.gk-row {{ border-radius: {rr}px; padding: {t['rowPad']}px 14px; margin: {t['rowMargin']}px 0; box-shadow: {divfx}; transition: background {hr}ms {fx}, box-shadow {hr}ms {fx}; }}
.gk-row .gk-sub {{ margin-top: 1px; }}
.gk-row:hover {{ background: alpha({fg}, {min(0.065 * hv, 0.5):.3f}); box-shadow: {hovfx}; }}
.gk-row:selected, .gk-row.selected {{ background: alpha({ac}, {sa}); box-shadow: inset 0 0 0 1px alpha({ac}, {min(sa * 1.6, 0.6):.3f}){rowfx}; color: {fg}; }}
.gk-row.marked {{ background: alpha({ac}, {sa * 0.7}); }}
.gk-row.cut {{ opacity: 0.45; }}
.gk-name {{ color: {fg}; }}
iconview, list, listbox, treeview {{ background: transparent; color: {fg}; }}
iconview:selected, iconview .cell:selected {{ background: alpha({ac}, {sa}); color: {fg}; border-radius: {rr}px; box-shadow: none; }}
selection, entry selection, textview text selection {{ background: alpha({ac}, 0.35); color: {fg}; }}
.gk-colhead {{ color: {g('dim')}; font-size: {fs * 0.78}pt; font-weight: 700; padding: 2px 14px; }}
.gk-colhead:hover {{ color: {fg}; }}
.gk-section {{ color: {g('dim')}; font-size: {fs * 0.76}pt; font-weight: 700; padding: 14px 14px 5px 14px; letter-spacing: {ls}px; }}
.gk-divider {{ min-height: 1px; background: alpha({fg}, 0.07); margin: 8px {t['pad']}px; }}
separator {{ background: alpha({fg}, 0.07); min-height: 1px; min-width: 1px; }}

/* ── scrolling ────────────────────────────────────────────────────────── */
scrolledwindow undershoot, scrolledwindow overshoot {{ background: none; }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: alpha({fg}, {sbo:.3f}); border-radius: 99px; min-width: {sbw}px; min-height: 28px; border: 2px solid transparent; transition: background {hs}ms {fx}; }}
scrollbar slider:hover {{ background: alpha({fg}, 0.34); }}
scrollbar slider:active {{ background: alpha({ac}, 0.7); }}

/* ── header, footer, titlebar ─────────────────────────────────────────── */
.gk-header {{ padding: {t['pad'] - 2}px {t['pad']}px 6px {t['pad']}px; }}
.gk-header-sub {{ color: {g('dim')}; font-size: {fs * 0.85}pt; }}
.gk-titlebar {{ padding: 12px 10px 4px {t['pad']}px; }}
.gk-footer {{ padding: 8px {t['pad']}px 10px {t['pad']}px; border-top: 1px solid alpha({fg}, 0.06); background: alpha(black, {0.10 * gl:.3f});
            border-radius: 0 0 {max(t['radius'] - t['border'], 0)}px {max(t['radius'] - t['border'], 0)}px; }}
.gk-toolbar {{ padding: 4px 8px; }}
.gk-hair {{ min-height: 1px; background: alpha({ac}, 0.5); }}
.gk-toast {{ color: {g('sub')}; font-size: {fs * 0.95}pt; padding: 2px {t['pad']}px 12px {t['pad']}px; }}
.gk-toast.bad {{ color: {g('error')}; }}
.gk-toast.busy {{ color: {ac}; }}
.gk-empty-icon {{ font-size: {fs * 2.6}pt; opacity: 0.45; }}
.gk-empty {{ color: {g('dim')}; }}
.gk-empty-title {{ color: {g('sub')}; font-size: {fs * 1.1}pt; font-weight: 600; }}

/* ── tags, chips, badges ──────────────────────────────────────────────── */
.gk-chip {{ background: alpha({ac}, {tn:.3f}); color: {ac}; border-radius: {chr_}px; padding: 0 9px; border: 1px solid {cb}; font-size: {fs * 0.85}pt; font-weight: 500; }}
.gk-chip.ok {{ background: alpha({g('ok')}, {tn:.3f}); color: {g('ok')}; }}
.gk-chip.warn {{ background: alpha({g('warn')}, {tn:.3f}); color: {g('warn')}; }}
.gk-chip.bad {{ background: alpha({g('error')}, {tn:.3f}); color: {g('error')}; }}
.gk-chip.info {{ background: alpha({g('info')}, {tn:.3f}); color: {g('info')}; }}
.gk-chip.off {{ background: alpha({g('dim')}, 0.18); color: {g('dim')}; }}
.gk-badge {{ background: {ac}; color: {g('onAccent')}; border-radius: {chr_}px; padding: 0 6px; font-size: {fs * 0.75}pt; font-weight: 700; min-width: 8px; }}
.gk-badge.bad {{ background: {g('error')}; }}
.gk-avatar {{ border-radius: 99px; color: {g('onAccent')}; font-weight: 700; }}
.gk-kbd {{ background: alpha({fg}, 0.09); color: {g('sub')}; border-radius: 6px; padding: 0 6px; font-size: {fs * 0.78}pt;
            font-family: monospace; font-weight: 600; border: 1px solid alpha({fg}, 0.08); border-bottom-width: 2px; }}
tooltip {{ background: {g('panel')}; color: {fg}; border-radius: 10px; border: 1px solid alpha({g('border')}, 0.6); box-shadow: 0 4px 14px alpha(black, {0.4 * sh:.3f}); }}
tooltip * {{ color: {fg}; padding: 2px 4px; }}

/* ── cards, groups, stats, banners ────────────────────────────────────── */
.gk-card {{ background: alpha({fg}, 0.045); border: 1px solid alpha({fg}, 0.055); border-radius: {cr}px;
            background-image: linear-gradient(180deg, alpha({fg}, {0.03 * gl:.3f}), alpha({fg}, 0));
            box-shadow: 0 2px 8px alpha(black, {0.16 * sh:.3f}); transition: background {hc}ms {fx}, box-shadow {hc}ms {fx}; }}
.gk-card.clickable:hover {{ background-color: alpha({fg}, 0.08); box-shadow: 0 6px 18px alpha(black, {0.26 * sh:.3f}); }}
.gk-card.flat {{ box-shadow: none; }}
.gk-glass, .gk-card.gk-glass, .gk-card.gk-glass:hover, .gk-card.gk-glass.accent {{ background: none; background-color: transparent; border-color: transparent; box-shadow: none; }}
.gk-card.accent {{ background-color: alpha({ac}, 0.12); border-color: alpha({ac}, 0.22); }}
.gk-group {{ background: alpha({fg}, 0.045); border: 1px solid alpha({fg}, 0.055); border-radius: {cr}px; }}
.gk-group-row {{ padding: 11px 16px; }}
.gk-group-row + .gk-group-row {{ border-top: 1px solid alpha({fg}, 0.06); }}
.gk-group-title {{ color: {g('dim')}; font-size: {fs * 0.76}pt; font-weight: 700; letter-spacing: {ls}px; padding: 0 6px 6px 6px; }}
.gk-stat-value {{ font-size: {fs * 1.9}pt; font-weight: 700; color: {fg}; font-feature-settings: "tnum"; }}
.gk-stat-label {{ color: {g('dim')}; font-size: {fs * 0.78}pt; font-weight: 700; letter-spacing: {ls}px; }}
.gk-banner {{ border-radius: {rr}px; padding: 9px 14px; background: alpha({ac}, 0.13); border: 1px solid alpha({ac}, 0.2); border-left: 3px solid {ac}; color: {fg}; }}
.gk-banner.ok {{ background: alpha({g('ok')}, 0.13); border-color: alpha({g('ok')}, 0.22); border-left-color: {g('ok')}; }}
.gk-banner.warn {{ background: alpha({g('warn')}, 0.13); border-color: alpha({g('warn')}, 0.22); border-left-color: {g('warn')}; }}
.gk-banner.bad {{ background: alpha({g('error')}, 0.14); border-color: alpha({g('error')}, 0.25); border-left-color: {g('error')}; }}
.gk-preview {{ background: alpha({g('panel')}, 0.55); border-radius: {rr}px; padding: 14px; }}
.gk-skeleton {{ background: alpha({fg}, 0.08); border-radius: 8px; }}

/* ── navigation: segmented, tabs, sidebar, crumbs ─────────────────────── */
.gk-seg {{ background: alpha({fg}, 0.06); border-radius: {br}px; padding: 3px; border: 1px solid alpha({fg}, 0.04); }}
.gk-seg button {{ background: transparent; background-image: none; border: none; box-shadow: none; color: {g('sub')};
            border-radius: {max(br - 3, 0)}px; padding: 4px 14px; min-height: 0; min-width: 0; font-weight: 500; transition: background {ht}ms {fx}, color {ht}ms {fx}; }}
.gk-seg button:hover {{ background: alpha({fg}, 0.08); color: {fg}; }}
.gk-seg button.active {{ border-radius: {max(br - 3, 0)}px; background: {ac}; color: {g('onAccent')}; font-weight: 600; box-shadow: 0 1px 6px alpha({ac}, {0.35 * gw:.3f}); }}
.gk-tabs {{ border-bottom: 1px solid alpha({fg}, 0.07); }}
.gk-tab {{ background: transparent; background-image: none; border: none; box-shadow: none; border-radius: 0; color: {g('dim')};
            padding: 8px 14px 7px 14px; min-height: 0; min-width: 0; font-weight: 500; border-bottom: 2px solid transparent;
            transition: color {ht}ms {fx}, border-color {ht}ms {fx}; }}
.gk-tab:hover {{ color: {fg}; }}
.gk-tab.active {{ color: {ac}; border-bottom-color: {ac}; font-weight: 600; }}
.gk-side {{ background: alpha({g('panel')}, 0.6); border: 1px solid alpha({fg}, 0.045); border-radius: {rr}px; padding: 6px; }}
.gk-side .gk-row {{ padding: 7px 12px; margin: 2px 0; }}
.gk-side .gk-row.current {{ background: alpha({ac}, 0.22); color: {fg}; border-radius: 99px; box-shadow: inset 0 0 0 1px alpha({ac}, 0.25); }}
.gk-crumb {{ background: transparent; background-image: none; border: none; box-shadow: none; color: {g('sub')};
            border-radius: 99px; padding: 2px 10px; min-height: 0; min-width: 0; }}
.gk-crumb:hover {{ background: alpha({fg}, 0.10); color: {fg}; }}
.gk-crumb.last {{ color: {fg}; font-weight: 600; }}
.gk-crumb-sep {{ color: {g('dim')}; }}
notebook > header {{ background: transparent; border: none; }}
notebook > header tab {{ background: transparent; border: none; color: {g('sub')}; padding: 6px 14px; border-radius: {rr}px; }}
notebook > header tab:checked {{ background: alpha({ac}, {sa}); color: {ac}; }}

/* ── dialogs, menus ───────────────────────────────────────────────────── */
.gk-dialog {{ background: {bgc}; background-image: linear-gradient(180deg, alpha({fg}, {0.045 * gl:.3f}), alpha({fg}, 0) 140px);
            border: 1px solid alpha({g('border')}, 0.7); border-radius: {t['radius']}px; color: {fg}; font-size: {fs}pt;
            box-shadow: 0 16px 48px alpha(black, {0.55 * sh:.3f}), inset 0 1px 0 alpha({fg}, {0.07 * gl:.3f}); }}
.gk-scrim {{ background: alpha(black, 0.45); }}
menu, .menu, .popup menu {{ background: {g('panel')}; color: {fg}; border: 1px solid alpha({g('border')}, 0.6);
            border-radius: {rr}px; padding: 5px; box-shadow: 0 8px 24px alpha(black, {0.4 * sh:.3f}); }}
menuitem {{ border-radius: {max(rr - 4, 4)}px; padding: 6px 12px; color: {fg}; }}
menuitem:hover {{ background: alpha({ac}, {sa}); }}
menuitem:disabled label {{ color: {g('dim')}; }}
menu separator {{ background: alpha({fg}, 0.1); min-height: 1px; margin: 4px 6px; }}
popover, popover.background {{ background: {g('panel')}; border: 1px solid alpha({g('border')}, 0.6); border-radius: {rr}px; color: {fg};
            box-shadow: 0 8px 24px alpha(black, {0.4 * sh:.3f}); }}

/* ── toggles, sliders, progress ───────────────────────────────────────── */
scale trough {{ background: alpha({fg}, 0.11); border-radius: 99px; min-height: {th * cs:.0f}px; border: none; }}
scale highlight {{ background: {ac}; border-radius: 99px; border: none; min-height: {th * cs:.0f}px; }}
scale slider {{ background: {fg}; border-radius: 99px; min-width: {16 * cs:.0f}px; min-height: {16 * cs:.0f}px; border: none;
            box-shadow: 0 1px 4px alpha(black, 0.45); margin: -{5 + 5 * cs:.0f}px; transition: box-shadow {hs}ms {fx}; }}
scale slider:hover {{ box-shadow: 0 1px 4px alpha(black, 0.45), 0 0 0 5px alpha({ac}, {0.25 * gw + 0.05:.3f}); }}
scale slider:active {{ box-shadow: 0 1px 4px alpha(black, 0.45), 0 0 0 7px alpha({ac}, {0.3 * gw + 0.05:.3f}); }}
switch {{ background: alpha({fg}, 0.14); border: 1px solid alpha({fg}, 0.06); border-radius: 99px; color: transparent; min-width: {42 * cs:.0f}px; min-height: {24 * cs:.0f}px;
            transition: background {hs}ms {fx}; }}
switch:checked {{ background: {ac}; border-color: transparent; box-shadow: 0 0 10px alpha({ac}, {0.35 * gw:.3f}); }}
switch slider {{ background: {fg}; border: none; border-radius: 99px; box-shadow: 0 1px 3px alpha(black, 0.4); min-width: {18 * cs:.0f}px; min-height: {18 * cs:.0f}px; margin: 2px; }}
switch:checked slider {{ background: {fg}; }}
progressbar trough {{ background: alpha({fg}, 0.11); border-radius: 99px; min-height: {th}px; border: none; }}
progressbar progress {{ background: {ac}; border-radius: 99px; border: none; min-height: 6px; }}
progressbar.ok progress {{ background: {g('ok')}; }}
progressbar.warn progress {{ background: {g('warn')}; }}
progressbar.bad progress {{ background: {g('error')}; }}
progressbar.thick trough, progressbar.thick progress {{ min-height: 10px; }}
check, radio {{ background: alpha({fg}, 0.1); border: 1px solid alpha({fg}, 0.12); border-radius: 6px; min-width: 16px; min-height: 16px; color: {g('onAccent')}; box-shadow: none; }}
radio {{ border-radius: 99px; }}
check:checked, radio:checked {{ background: {ac}; border-color: transparent; }}
spinner {{ color: {ac}; }}
textview, textview text {{ background: transparent; color: {fg}; }}
combobox button, button.combo {{ background: alpha({fg}, 0.07); border: 1px solid alpha({fg}, 0.06); box-shadow: none; background-image: none;
            border-radius: {rr}px; color: {fg}; padding: 5px 12px; }}
combobox button:hover {{ background: alpha({fg}, 0.12); }}

/* ── v4 widgets ───────────────────────────────────────────────────────── */
.gk-check-label {{ color: {fg}; }}
checkbutton, radiobutton {{ color: {fg}; }}
checkbutton check:hover, radiobutton radio:hover {{ background: alpha({fg}, {min(0.16 * hv, 0.6):.3f}); }}
.gk-spin {{ background: alpha({fg}, 0.06); border: 1px solid alpha({fg}, 0.07); border-radius: {fr_}px; padding: 1px; }}
.gk-spin button {{ background: transparent; background-image: none; border: none; box-shadow: none; color: {g('sub')}; border-radius: {max(fr_ - 2, 0)}px;
            min-width: 26px; min-height: 0; padding: 3px 8px; }}
.gk-spin button:hover {{ background: alpha({fg}, {min(0.1 * hv, 0.5):.3f}); color: {fg}; }}
.gk-spin entry {{ background: transparent; border: none; box-shadow: none; color: {fg}; min-height: 0; padding: 2px 4px; font-feature-settings: "tnum"; }}
.gk-textarea {{ background: alpha({fg}, 0.06); border: 1px solid alpha({fg}, 0.07); border-radius: {fr_}px; padding: 6px 10px;
            box-shadow: inset 0 1px 2px alpha(black, {0.18 * sh:.3f}); transition: border-color {hf}ms {fx}, box-shadow {hf}ms {fx}; }}
.gk-textarea.focused {{ border-color: alpha({ac}, 0.8); box-shadow: 0 0 0 {ring + 1}px alpha({ac}, {0.22 * gw + 0.08:.3f}); }}
.gk-textarea text {{ background: transparent; color: {fg}; font-size: {fs * 1.2}px; caret-color: {ac}; }}
.gk-togglechip {{ background: alpha({fg}, 0.06); background-image: none; border: 1px solid alpha({fg}, 0.09); box-shadow: none; color: {g('sub')};
            border-radius: {chr_}px; padding: 2px 12px; min-height: 0; min-width: 0; font-size: {fs * 0.9}pt;
            transition: background {hb}ms {fx}, color {hb}ms {fx}, border-color {hb}ms {fx}; }}
.gk-togglechip:hover {{ background: alpha({fg}, {min(0.1 * hv, 0.5):.3f}); color: {fg}; }}
.gk-togglechip.active {{ background: alpha({ac}, {tn + 0.04:.3f}); color: {ac}; border-color: alpha({ac}, 0.45); font-weight: 600; }}
.gk-swatch {{ border-radius: {max(fr_ - 4, 4)}px; border: 1px solid alpha({fg}, 0.2); min-width: 30px; min-height: 22px; padding: 0; background-image: none;
            box-shadow: 0 1px 3px alpha(black, {0.3 * sh:.3f}); transition: box-shadow {hm}ms {fx}; }}
.gk-swatch:hover {{ box-shadow: 0 0 0 {ring + 1}px alpha({ac}, 0.45); }}
.gk-swatch.big {{ min-width: 44px; min-height: 36px; }}
.gk-hexlabel {{ font-family: monospace; color: {g('sub')}; font-size: {fs * 0.85}pt; }}
.gk-accordion {{ background: alpha({fg}, 0.04); border: 1px solid alpha({fg}, 0.055); border-radius: {cr}px; }}
.gk-accordion-head {{ background: transparent; background-image: none; border: none; box-shadow: none; border-radius: {cr}px; padding: 10px 16px;
            color: {fg}; font-weight: 600; min-height: 0; }}
.gk-accordion-head:hover {{ background: alpha({fg}, {min(0.05 * hv, 0.4):.3f}); }}
.gk-accordion-body {{ padding: 2px 16px 14px 16px; }}
.gk-step {{ border-radius: 99px; min-width: 26px; min-height: 26px; background: alpha({fg}, 0.09); color: {g('dim')}; font-weight: 700; font-size: {fs * 0.85}pt; }}
.gk-step.done {{ background: alpha({g('ok')}, {tn + 0.04:.3f}); color: {g('ok')}; }}
.gk-step.current {{ background: {ac}; color: {g('onAccent')}; box-shadow: 0 0 10px alpha({ac}, {0.4 * gw:.3f}); }}
.gk-step-label {{ color: {g('dim')}; font-size: {fs * 0.85}pt; }}
.gk-step-label.current {{ color: {fg}; font-weight: 600; }}
.gk-step-line {{ min-height: 2px; background: alpha({fg}, 0.1); }}
.gk-step-line.done {{ background: alpha({g('ok')}, 0.5); }}
.gk-star {{ background: transparent; background-image: none; border: none; box-shadow: none; padding: 0 2px; min-height: 0; min-width: 0; color: alpha({fg}, 0.22); font-size: {fs * 1.5}pt; }}
.gk-star.on {{ color: {g('warn')}; }}
.gk-star:hover {{ color: {g('warn')}; }}
.gk-page {{ background: transparent; background-image: none; border: 1px solid transparent; box-shadow: none; border-radius: {br}px; min-height: 0; min-width: 28px; padding: 3px 8px; color: {g('sub')};
            transition: background {hm}ms {fx}; }}
.gk-page:hover {{ background: alpha({fg}, {min(0.08 * hv, 0.5):.3f}); color: {fg}; }}
.gk-page.active {{ background: {ac}; color: {g('onAccent')}; font-weight: 600; }}
.gk-kv-key {{ color: {g('dim')}; font-size: {fs * 0.9}pt; }}
.gk-kv-val {{ color: {fg}; }}
.gk-table {{ background: alpha({fg}, 0.035); border: 1px solid alpha({fg}, 0.055); border-radius: {cr}px; }}
.gk-table-head {{ color: {g('dim')}; font-size: {fs * 0.76}pt; font-weight: 700; letter-spacing: {ls}px; padding: 9px 14px; border-bottom: 1px solid alpha({fg}, 0.08); }}
.gk-table-cell {{ padding: {t['rowPad']}px 14px; color: {fg}; }}
.gk-table-cell.alt {{ background: alpha({fg}, 0.03); }}
.gk-table-cell.num {{ font-feature-settings: "tnum"; }}
.gk-notice {{ background: alpha({fg}, 0.06); border: 1px solid alpha({fg}, 0.08); border-left: 3px solid {ac}; border-radius: {rr}px; padding: 12px 14px;
            box-shadow: 0 6px 20px alpha(black, {0.3 * sh:.3f}); }}
.gk-notice.ok {{ border-left-color: {g('ok')}; }}
.gk-notice.warn {{ border-left-color: {g('warn')}; }}
.gk-notice.bad {{ border-left-color: {g('error')}; }}
.gk-notice-title {{ color: {fg}; font-weight: 600; }}
.gk-link, button.gk-link {{ background: transparent; background-image: none; border: none; box-shadow: none; color: {g('link')}; padding: 0; min-height: 0; min-width: 0; text-decoration: underline; }}
.gk-link:hover {{ color: {ac}; }}
.gk-code {{ background: alpha(black, 0.28); border: 1px solid alpha({fg}, 0.06); border-radius: {rr}px; padding: 10px 14px; font-family: monospace; font-size: {fs * 0.9}pt; color: {g('teal')}; }}
.gk-bubble {{ background: alpha({fg}, 0.05); border: 1px solid alpha({fg}, 0.08); border-radius: {cr}px; padding: 8px 12px; }}
.gk-bubble.mine {{ background: alpha({ac}, {0.16 * tn:.3f}); border-color: alpha({ac}, 0.22); }}
.gk-bubble.error {{ border-color: alpha({g('error')}, 0.6); }}
.gk-bubble-code {{ font-family: monospace; }}
.gk-diff, .gk-diff text {{ background: shade({bgc}, {1 - t['codeFill'] / 300:.3f}); color: {fg}; font-family: monospace; font-size: {fs * 0.88}pt; }}
.gk-diff-frame {{ border: 1px solid alpha({fg}, 0.07); border-radius: {rr}px; }}
.gk-terminal {{ border-radius: {rr}px; }}
.gk-markdown .gk-code {{ margin: 2px 0; }}
.gk-md-bullet {{ color: {ac}; font-weight: 700; }}
.gk-diffstat-add {{ color: {g('ok')}; font-size: {fs * 0.85}pt; }}
.gk-diffstat-del {{ color: {g('error')}; font-size: {fs * 0.85}pt; }}
.gk-decision {{ background: alpha({ac}, {0.08 * tn:.3f}); border: 1px solid alpha({ac}, 0.25); border-radius: {cr}px; padding: 10px 14px; }}
.gk-graph {{ background: alpha({fg}, 0.02); border-radius: {cr}px; }}
.gk-tab-badge {{ margin-left: 6px; }}
.gk-quote {{ border-left: 3px solid alpha({ac}, 0.7); padding: 2px 0 2px 14px; color: {g('sub')}; font-style: italic; }}
.gk-fab {{ background-color: {ac}; background-image: linear-gradient(180deg, alpha(white, {0.2 * gl:.3f}), alpha(white, 0)); color: {g('onAccent')}; border: none; border-radius: 99px;
            min-width: 44px; min-height: 44px; padding: 0; font-size: {fs * 1.4}pt; font-weight: 700; box-shadow: 0 4px 16px alpha({ac}, {0.5 * gw + 0.1:.3f}); }}
.gk-fab:hover {{ background-image: linear-gradient(180deg, alpha(white, {0.3 * gl + 0.06:.3f}), alpha(white, 0.06)); }}
.gk-timeline-dot {{ background: {ac}; border-radius: 99px; min-width: 10px; min-height: 10px; box-shadow: 0 0 8px alpha({ac}, {0.5 * gw:.3f}); }}
.gk-timeline-line {{ background: alpha({fg}, 0.12); min-width: 2px; }}
.gk-divlabel {{ color: {g('dim')}; font-size: {fs * 0.78}pt; font-weight: 700; letter-spacing: {ls}px; }}
.gk-avatars .gk-avatar {{ border: 2px solid {bgc}; margin-left: -9px; }}
.gk-avatars .gk-avatar:first-child {{ margin-left: 0; }}
.gk-colorpop {{ padding: 14px; }}
.gk-selectable {{ border: 1px solid alpha({fg}, 0.08); border-radius: {cr}px; padding: 2px; transition: border-color {hc}ms {fx}, background {hc}ms {fx}; }}
.gk-selectable.selected {{ border-color: alpha({ac}, 0.8); background: alpha({ac}, 0.08); box-shadow: 0 0 0 {ring}px alpha({ac}, 0.25); }}

/* ── calendar, tree, split, tag field ──────────────────────────────────── */
.gk-calendar {{ padding: 4px; }}
.gk-calendar-header {{ color: {fg}; }}
.gk-calendar-header label {{ color: {fg}; font-weight: 600; }}
.gk-calendar calendar {{ background: transparent; color: {fg}; }}
.gk-calendar calendar:selected {{ background: {ac}; color: {g('onAccent')}; border-radius: {rr}px; }}
.gk-calendar calendar.highlight {{ color: {g('dim')}; }}
.gk-calendar calendar:indeterminate {{ color: alpha({g('dim')}, 0.5); }}
.gk-calendar calendar.button {{ color: {g('dim')}; }}
.gk-calendar-today {{ color: {ac}; }}
.gk-calendar-today:hover {{ background: alpha({ac}, 0.12); }}
.gk-tree-row {{ padding-left: 0; }}
.gk-tree-indent {{ min-width: {t['gap']}px; }}
.gk-tree-chevron {{ color: {g('dim')}; min-width: 16px; font-size: {fs * 0.85}pt; }}
.gk-tree-chevron.expanded {{ color: {fg}; }}
.gk-split > separator {{ background: alpha({fg}, 0.1); background-image: none; min-width: 1px; min-height: 1px; }}
.gk-split > separator:hover {{ background: {ac}; }}
.gk-calendar calendar.header, .gk-calendar calendar.highlight {{ font-size: {fs * 0.8}pt; font-weight: 700; }}
.gk-tagfield {{ background: alpha({fg}, 0.06); border: 1px solid alpha({fg}, 0.07); border-radius: {fr_}px; padding: 5px 10px; }}
.gk-tagfield entry {{ background: transparent; border: none; box-shadow: none; color: {fg}; min-height: 0; padding: 3px 4px; }}
scale mark {{ color: alpha({fg}, 0.35); }}
scale indicator {{ background: alpha({fg}, 0.25); }}

/* ── slots (storage / inventory grids), drop zones, stat bars ─────────── */
.gk-slot {{ background: alpha({fg}, 0.05); border: 1px solid alpha({fg}, 0.08); border-radius: {rr}px;
            transition: border-color {hc}ms {fx}, background {hc}ms {fx}, box-shadow {hc}ms {fx}; }}
.gk-slot:hover {{ background: alpha({fg}, {0.05 + 0.06 * hv:.3f}); border-color: alpha({fg}, 0.18); }}
.gk-slot.empty {{ background: alpha({fg}, 0.018); border-style: dashed; border-color: alpha({fg}, 0.07); }}
.gk-slot.empty:hover {{ background: alpha({fg}, {0.018 + 0.03 * hv:.3f}); }}
.gk-slot.selected {{ border-style: solid; border-color: alpha({ac}, 0.85); background: alpha({ac}, 0.13); box-shadow: 0 0 0 {ring}px alpha({ac}, 0.25), 0 0 14px alpha({ac}, {0.3 * gw:.3f}); }}
.gk-slot.drop {{ border-style: solid; border-color: {ac}; background: alpha({ac}, 0.2); }}
.gk-slot-corner {{ color: {g('sub')}; font-size: {fs * 0.74}pt; font-weight: 700; font-feature-settings: "tnum"; }}
.gk-slot-corner.warn {{ color: {g('warn')}; }}
.gk-slot-corner.accent {{ color: {ac}; }}
.gk-slot .gk-badge {{ font-size: {fs * 0.66}pt; padding: 0 4px; }}

/* ── dock (taskbar strip + app buttons with window dots) ───────────────── */
.gk-dock {{ color: {fg}; font-size: {fs}pt; padding: 4px 8px; }}
.gk-dock.bar {{ background-color: alpha({bgc}, {pa}); border-top: {t['border']}px solid alpha({g('border')}, {bs * 0.8:.3f}); }}
.gk-dock.pill {{ background-color: alpha({bgc}, {pa}); border: {t['border']}px solid alpha(mix({g('border')}, {ac}, {ba:.2f}), {bs:.3f});
                border-radius: {min(t['radius'] + 6, 99)}px; box-shadow: inset 0 1px 0 alpha({fg}, {0.07 * gl:.3f}); }}
.gk-dock .gk-dock-edge {{ padding: 0 10px; }}
.gk-dock-sep {{ min-width: 1px; background: alpha({fg}, 0.16); margin: 10px 6px; }}
button.gk-dock-item {{ background: transparent; border: none; box-shadow: none; border-radius: {br if br < 99 else t['radius']}px;
                       padding: 5px 9px 2px 9px; min-height: 0; min-width: 0; outline: none;
                       transition: background {hb}ms {fx}; }}
button.gk-dock-item.start {{ padding: 5px 11px; margin-right: 4px; }}
button.gk-dock-item:hover {{ background: alpha({ac}, {0.18 * hv:.3f}); }}
button.gk-dock-item:active {{ background: alpha({ac}, {0.30 * hv:.3f}); }}
button.gk-dock-item.focused {{ background: alpha({ac}, 0.15); }}
button.gk-dock-item.drop {{ background: alpha({ac}, 0.35); }}
button.gk-dock-item.dim image {{ opacity: 0.82; }}
button.gk-dock-item.dim:hover image {{ opacity: 1; }}
.gk-dock-dots {{ min-height: 4px; margin-top: 3px; }}
.gk-dock-dots > box {{ min-width: 5px; min-height: 4px; border-radius: 4px; background: alpha({fg}, 0.5); margin: 0 1px;
                      transition: min-width {hb}ms {fx}, background {hb}ms {fx}; }}
button.gk-dock-item.focused .gk-dock-dots > box {{ min-width: 18px; background: {ac}; }}
button.gk-dock-item.urgent .gk-dock-dots > box {{ min-width: 14px; background: {g('error')}; }}
/* ── desktop notifications and the OSD (guikit-notifd) ─────────────────── */
.gk-notif {{ background-color: alpha({g('panel')}, {max(pa, 0.9):.3f}); color: {fg}; font-size: {fs}pt;
             border: {max(1, t['border'])}px solid alpha(mix({g('border')}, {ac}, {ba:.2f}), {min(1.0, bs + 0.15):.3f});
             border-radius: {cr}px; box-shadow: inset 0 1px 0 alpha({fg}, {0.07 * gl:.3f}); }}
.gk-notif:hover {{ border-color: alpha({ac}, 0.6); }}
.gk-notif.low {{ color: {g('sub')}; }}
.gk-notif.critical {{ border-color: {g('error')}; box-shadow: inset 3px 0 0 {g('error')}; }}
.gk-notif-app {{ color: {g('dim')}; font-size: {fs * 0.82}pt; font-weight: 600; }}
.gk-notif-summary {{ color: {fg}; font-weight: 700; }}
.gk-notif.low .gk-notif-summary {{ color: {g('sub')}; }}
.gk-notif-body {{ color: {g('sub')}; }}
.gk-notif-icon {{ border-radius: {rr}px; }}
.gk-notif progressbar trough {{ min-height: 4px; }}
.gk-osd {{ background-color: alpha({g('panel')}, {max(pa, 0.9):.3f}); color: {fg}; font-size: {fs}pt;
           border: {max(1, t['border'])}px solid alpha(mix({g('border')}, {ac}, {ba:.2f}), {bs:.3f});
           border-radius: {min(t['radius'] + 6, 99)}px; padding: 10px 18px; }}
.gk-osd.muted .gk-osd-icon, .gk-osd.muted .gk-osd-value {{ color: {g('dim')}; }}
.gk-osd-icon {{ color: {fg}; }}
.gk-osd-value {{ color: {fg}; font-weight: 700; font-feature-settings: "tnum"; min-width: 3em; }}
.gk-osd progressbar trough {{ min-height: 6px; min-width: 220px; }}
@keyframes gk-dock-pulse {{ 0% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} 100% {{ opacity: 1; }} }}
button.gk-dock-item.starting image {{ animation: gk-dock-pulse {900 if t['anims'] else 0}ms ease-in-out infinite; }}
.gk-flow flowboxchild {{ background: transparent; padding: 0; outline: none; box-shadow: none; }}
.gk-flow flowboxchild:selected .gk-slot {{ border-style: solid; border-color: alpha({ac}, 0.85); background: alpha({ac}, 0.13); box-shadow: 0 0 0 {ring}px alpha({ac}, 0.25), 0 0 14px alpha({ac}, {0.3 * gw:.3f}); }}
.gk-flow flowboxchild:selected .gk-slot-name {{ color: {ac}; }}
.gk-slot-name {{ color: {fg}; font-size: {fs * 0.9}pt; font-weight: 600; }}
.gk-slot-name.dim {{ color: {g('dim')}; font-weight: 400; }}
.gk-dropzone {{ border-radius: {cr}px; transition: box-shadow {hc}ms {fx}, background {hc}ms {fx}; }}
.gk-dropzone.drop {{ background: alpha({ac}, 0.06); box-shadow: inset 0 0 0 2px alpha({ac}, 0.55); }}
.gk-statbar-label {{ color: {g('sub')}; font-size: {fs * 0.85}pt; font-weight: 600; }}
.gk-statbar-val {{ color: {fg}; font-weight: 600; font-feature-settings: "tnum"; }}
.gk-statbar-note {{ color: {g('dim')}; font-size: {fs * 0.8}pt; font-feature-settings: "tnum"; }}
""" + "".join(f".gk-chip.r-{r} {{ background: alpha({g(r)}, {tn:.3f}); color: {g(r)}; }}\n" for r in CHIP_ROLES if r in c)
