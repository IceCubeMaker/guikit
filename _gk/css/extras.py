"""Rules for the EXTRA_TOKENS: emitted one block at a time, and only where a token differs from
its default, so the common case stays a small stylesheet."""
from .base import CURVES, _BORDER_STYLES
from ..tokens import DEFAULT_TOKENS

def extras_css(c, t):
    """Rules for the EXTRA_TOKENS, emitted only where a token differs from its default."""
    g = lambda k: "#" + c[k]  # noqa: E731
    fs, fg, ac = 11 * t["fontScale"] / 100, g("fg"), g("accent")
    d = lambda k: t[k] != DEFAULT_TOKENS[k]  # noqa: E731
    gl = t["gloss"] / 100 * t["topLight"]
    out = []
    if d("panelGradient") or d("innerGlow"):
        out.append(f".gk-panel {{ background-image: linear-gradient(180deg, alpha({ac}, {t['panelGradient'] * 0.0018:.3f}), alpha({ac}, 0) 75%), "
                   f"linear-gradient(180deg, alpha({fg}, {0.035 * gl:.3f}) 0, alpha({fg}, 0) 180px); "
                   f"box-shadow: inset 0 1px 0 alpha({fg}, {0.07 * gl:.3f}), inset 0 0 {18 + t['innerGlow'] // 3}px alpha({ac}, {t['innerGlow'] * 0.004:.3f}); }}")
    if d("titleBarPad"):
        out.append(f".gk-titlebar {{ padding: {t['titleBarPad']}px 10px {t['titleBarPad'] // 2}px {t['pad']}px; }}")
    if d("dividerAlpha"):
        out.append(f".gk-divider {{ background: alpha({fg}, {t['dividerAlpha'] / 100:.3f}); }}\nseparator {{ background: alpha({fg}, {t['dividerAlpha'] / 100:.3f}); }}")
    btn = []
    if d("btnBorder"):
        btn.append(f"border-width: {t['btnBorder']}px; border-color: alpha({fg}, {0.06 + 0.04 * t['btnBorder']:.3f})")
    if d("btnMinHeight"):
        btn.append(f"min-height: {t['btnMinHeight']}px")
    shadows = []
    if d("btnShadow"):
        shadows.append(f"0 2px 7px alpha(black, {t['btnShadow'] * 0.005:.3f})")
    if t["btnHardShadow"]:
        shadows.append(f"{t['btnHardShadow']}px {t['btnHardShadow']}px 0 {g('border')}")
    if t["btnEmboss"]:
        e = t["btnEmboss"]
        shadows.append(f"-4px -4px 9px alpha(white, {e * 0.0012:.3f}), 4px 4px 9px alpha(black, {e * 0.004:.3f})")
    if shadows:
        btn.append("box-shadow: " + ", ".join(shadows))
    if t["btnBorderStyle"]:
        btn.append(f"border-style: {_BORDER_STYLES[t['btnBorderStyle'] % 4]}")
    if d("btnTextShadow"):
        btn.append(f"text-shadow: 0 1px 2px alpha(black, {t['btnTextShadow'] * 0.007:.3f})")
    if btn:
        out.append(".gk-button { " + "; ".join(btn) + "; }")
        out.append(".gk-button.ghost, .gk-button.icon { border-color: transparent; box-shadow: none; }")
    fld = []
    if d("fieldBorder"):
        fld.append(f"border-width: {t['fieldBorder']}px; border-color: alpha({fg}, {0.07 + 0.04 * t['fieldBorder']:.3f})")
    if d("fieldMinHeight"):
        fld.append(f"min-height: {t['fieldMinHeight']}px")
    if d("fieldFill"):
        fld.append(f"background: alpha({fg}, {t['fieldFill'] / 100:.3f})")
    fs_ = []
    if t["fieldHardShadow"]:
        fs_.append(f"{t['fieldHardShadow']}px {t['fieldHardShadow']}px 0 {g('border')}")
    if t["fieldEmboss"]:
        e = t["fieldEmboss"]
        fs_.append(f"inset 3px 3px 7px alpha(black, {e * 0.004:.3f}), inset -3px -3px 7px alpha(white, {e * 0.0012:.3f})")
    if fs_:
        fld.append("box-shadow: " + ", ".join(fs_))
    if t["fieldUnderline"]:
        fld.append(f"background: transparent; border-radius: 0; border-width: 0 0 {max(t['fieldBorder'], 2)}px 0; border-color: alpha({fg}, 0.3); box-shadow: none")
    if fld:
        out.append(".gk-field, entry.gk-field { " + "; ".join(fld) + "; }")
    if d("focusFill"):
        out.append(f".gk-field:focus, entry.gk-field:focus {{ background: alpha({ac}, {t['focusFill'] / 100:.3f}); }}")
    card = []
    if d("cardBorder"):
        card.append(f"border-color: alpha({fg}, {t['cardBorder'] / 100:.3f})")
    cs = []
    if t["cardShadow"]:
        cs.append(f"0 5px 16px alpha(black, {t['cardShadow'] * 0.0045:.3f}), inset 0 1px 0 alpha({fg}, {0.06 * gl:.3f})")
    if t["cardHardShadow"]:
        cs.append(f"{t['cardHardShadow']}px {t['cardHardShadow']}px 0 {g('border')}")
    if t["cardEmboss"]:
        e = t["cardEmboss"]
        cs.append(f"-6px -6px 14px alpha(white, {e * 0.0012:.3f}), 6px 6px 14px alpha(black, {e * 0.004:.3f})")
    if cs:
        card.append("box-shadow: " + ", ".join(cs))
    if t["cardBorderStyle"]:
        card.append(f"border-style: {_BORDER_STYLES[t['cardBorderStyle'] % 4]}")
    if t["cardGradient"]:
        card.append(f"background-image: linear-gradient(155deg, alpha({ac}, {t['cardGradient'] * 0.0025:.3f}), alpha({ac}, 0) 70%)")
    if t["cardAccentEdge"]:
        card.append(f"border-left: 3px solid {ac}")
    if card:
        out.append(".gk-card, .gk-group { " + "; ".join(card) + "; }")
    chip = []
    if d("chipPadX") or d("chipPadY"):
        chip.append(f"padding: {t['chipPadY']}px {t['chipPadX']}px")
    if d("chipSize"):
        chip.append(f"font-size: {fs * 0.85 * t['chipSize'] / 100:.2f}pt")
    if chip:
        out.append(".gk-chip, .gk-badge { " + "; ".join(chip) + "; }")
    if t["chipGlow"]:
        for kind, role in ((".gk-chip", "accent"), (".gk-chip.ok", "ok"), (".gk-chip.warn", "warn"), (".gk-chip.bad", "error"), (".gk-chip.info", "info")):
            out.append(f"{kind} {{ box-shadow: 0 0 10px alpha({g(role)}, {t['chipGlow'] * 0.005:.3f}); }}")
    if t["rowStripe"]:
        out.append(f".gk-row:nth-child(even) {{ background: alpha({fg}, {t['rowStripe'] / 100:.3f}); }}")
    if t["rowHoverShift"]:
        out.append(f".gk-row:hover {{ padding-left: {14 + t['rowHoverShift']}px; padding-right: {max(14 - t['rowHoverShift'], 0)}px; }}")
    if d("rowSubSize"):
        out.append(f".gk-row .gk-sub {{ font-size: {fs * 0.85 * t['rowSubSize'] / 100:.2f}pt; }}")
    if t["rowUseSelection"]:
        out.append(f".gk-row:selected, .gk-row.selected, .gk-side .gk-row.current {{ background: {g('selection')}; }}")
    if t["rowSelectGlow"]:
        sa = t["selectionAlpha"] / 100
        bar = f", inset 3px 0 0 {ac}" if t["rowBar"] else ""
        out.append(f".gk-row:selected, .gk-row.selected {{ box-shadow: inset 0 0 0 1px alpha({ac}, {min(sa * 1.6, 0.6):.3f}){bar}, "
                   f"0 0 16px alpha({ac}, {t['rowSelectGlow'] * 0.005:.3f}); }}")
    if d("bannerBorder") or d("bannerTint") or d("bannerRadius") or t["bannerEdge"]:
        for kind, role in ((".gk-banner", "accent"), (".gk-banner.ok", "ok"), (".gk-banner.warn", "warn"), (".gk-banner.bad", "error")):
            col = g(role)
            edge = f"; border-left: 4px solid {col}" if t["bannerEdge"] else ""
            out.append(f"{kind} {{ background: alpha({col}, {t['bannerTint'] / 100:.3f}); border-width: {t['bannerBorder']}px; "
                       f"border-radius: {t['bannerRadius']}px{edge}; }}")
    if d("toastSize"):
        out.append(f".gk-toast {{ font-size: {fs * 0.95 * t['toastSize'] / 100:.2f}pt; }}")
    if d("titleSize"):
        k = t["titleSize"] / 100
        out.append(f".gk-display {{ font-size: {fs * 2.3 * k:.2f}pt; }}\n.gk-h1, .gk-title {{ font-size: {fs * 1.35 * k:.2f}pt; }}\n"
                   f".gk-h2 {{ font-size: {fs * 1.12 * k:.2f}pt; }}")
    if d("subOpacity") or t["subItalic"]:
        out.append(f".gk-sub, .gk-dim, .gk-caption {{ opacity: {t['subOpacity'] / 100:.2f};{' font-style: italic;' if t['subItalic'] else ''} }}")
    if t["textShadow"]:
        out.append(f".gk-display, .gk-h1, .gk-title, .gk-h2 {{ text-shadow: 0 2px 6px alpha(black, {t['textShadow'] * 0.006:.3f}); }}")
    if d("iconOpacity"):
        out.append(f"image {{ opacity: {t['iconOpacity'] / 100:.2f}; }}")
    if t["iconShadow"]:
        out.append(f"image {{ -gtk-icon-shadow: 0 1px 3px alpha(black, {t['iconShadow'] * 0.006:.3f}); }}")
    if t["iconStyle"]:
        out.append(f"image {{ -gtk-icon-style: {('requested', 'symbolic', 'regular')[t['iconStyle'] % 3]}; }}")
    if t["textGlow"]:
        x = t["textGlow"]
        out.append(f".gk-display, .gk-h1, .gk-title, .gk-h2, .gk-accent {{ text-shadow: 0 0 {4 + x // 10}px alpha({ac}, {x * 0.008:.3f}); }}")
    if t["windowBorderStyle"]:
        out.append(f".gk-panel {{ border-style: {_BORDER_STYLES[t['windowBorderStyle'] % 4]}; }}")
    on = t["hoverAnim"] and t["anims"]
    fx = CURVES[int(t["curve"]) % 4]
    if t["btnLift"] or t["btnPress"]:
        ms = t["btnHoverMs"] if on else 0
        out.append(f".gk-button {{ transition: background-color {ms}ms {fx}, color {ms}ms {fx}, box-shadow {ms}ms {fx}, border-color {ms}ms {fx}, margin {ms}ms {fx}; }}")
        if t["btnLift"]:
            # a drop shadow, not a margin shift: moving the button moves its hit area, so a pointer near the lower edge
            # un-hovers it, it drops back, re-hovers ... and flickers
            lf = t["btnLift"]
            out.append(f".gk-button:hover {{ box-shadow: 0 {lf}px {lf * 4}px alpha(black, 0.35); }}")
        if t["btnPress"]:
            out.append(f".gk-button:active {{ margin: {t['btnPress']}px 0 -{t['btnPress']}px 0; }}")
    if t["btnHoverGlow"]:
        out.append(f".gk-button:hover {{ box-shadow: 0 0 {6 + t['btnHoverGlow'] // 6}px alpha({ac}, {t['btnHoverGlow'] * 0.007:.3f}); }}")
    if t["cardHoverGlow"]:
        out.append(f".gk-card.clickable:hover {{ box-shadow: 0 0 {8 + t['cardHoverGlow'] // 5}px alpha({ac}, {t['cardHoverGlow'] * 0.006:.3f}); }}")
    if t["cardLift"]:
        ms = t["cardHoverMs"] if on else 0
        out.append(f".gk-card {{ transition: background {ms}ms {fx}, box-shadow {ms}ms {fx}, border-color {ms}ms {fx}, margin {ms}ms {fx}; }}")
        out.append(f".gk-card.clickable:hover {{ margin: -{t['cardLift']}px 0 {t['cardLift']}px 0; }}")
    if t["knobGlow"]:
        out.append(f"scale slider {{ box-shadow: 0 1px 4px alpha(black, 0.45), 0 0 {8 + t['knobGlow'] // 8}px alpha({ac}, {t['knobGlow'] * 0.006:.3f}); }}")
    if t["trackGradient"]:
        out.append(f"scale highlight {{ background-image: linear-gradient(90deg, {g('accent2')}, {ac}); }}")
    sh = t["shadow"] / 100
    rr = t["rowRadius"]
    if d("segPad"):
        out.append(f".gk-seg {{ padding: {t['segPad']}px; }}")
    if d("tabPadX"):
        out.append(f".gk-tab {{ padding: 8px {t['tabPadX']}px 7px {t['tabPadX']}px; }}\n.gk-seg button {{ padding: 4px {t['tabPadX']}px; }}")
    if d("tabUnderline"):
        out.append(f".gk-tab {{ border-bottom-width: {t['tabUnderline']}px; }}")
    if d("tabSize"):
        out.append(f".gk-tab, .gk-seg button {{ font-size: {fs * t['tabSize'] / 100:.2f}pt; }}")
    if t["segActiveGlow"]:
        out.append(f".gk-seg button.active {{ box-shadow: 0 1px 6px alpha({ac}, {0.35 * t['glow'] / 100:.3f}), 0 0 14px alpha({ac}, {t['segActiveGlow'] * 0.006:.3f}); }}")
    if d("sideRadius") or d("sidePad") or d("sideFill"):
        out.append(f".gk-side {{ background: alpha({g('panel')}, {t['sideFill'] / 100:.3f}); border-radius: {t['sideRadius']}px; padding: {t['sidePad']}px; }}")
    if d("sideItemPad"):
        out.append(f".gk-side .gk-row {{ padding: {t['sideItemPad']}px 12px; }}")
    if d("sideCurrentFill") or not t["sideCurrentPill"]:
        out.append(f".gk-side .gk-row.current {{ background: alpha({ac}, {t['sideCurrentFill'] / 100:.3f}); border-radius: {99 if t['sideCurrentPill'] else rr}px; }}")
        # keyboard / controller focus on an entry (sidebar(..., follow_focus) or arrows / Tab)
        out.append(f".gk-side .gk-row:focus {{ box-shadow: inset 0 0 0 2px alpha({ac}, 0.85); border-radius: {99 if t['sideCurrentPill'] else rr}px; }}")
        # controller windows (kit.pad_ui): whatever has focus gets an unmistakable ring
        out.append(f"window.gk-pad button:focus, window.gk-pad switch:focus, window.gk-pad spinbutton:focus, "
                   f"window.gk-pad entry:focus {{ box-shadow: 0 0 0 3px {ac}; }}")
    pop = []
    if d("popupRadius"):
        pop.append(f"border-radius: {t['popupRadius']}px")
    if d("popupBorder"):
        pop.append(f"border-color: alpha({g('border')}, {t['popupBorder'] / 100:.3f})")
    if d("popupShadow"):
        pop.append(f"box-shadow: 0 8px 24px alpha(black, {t['popupShadow'] / 100 * sh:.3f})")
    if pop:
        out.append("menu, .menu, .popup menu, popover, popover.background { " + "; ".join(pop) + "; }")
    if d("popupBorder") or d("tooltipRadius") or d("popupShadow"):
        out.append(f"tooltip {{ border-radius: {t['tooltipRadius']}px; border-color: alpha({g('border')}, {t['popupBorder'] / 100:.3f}); "
                   f"box-shadow: 0 4px 14px alpha(black, {t['popupShadow'] / 100 * sh:.3f}); }}")
    if d("menuItemPad"):
        out.append(f"menuitem {{ padding: {t['menuItemPad']}px 12px; }}")
    if d("barHeight"):
        out.append(f"progressbar trough, progressbar progress {{ min-height: {t['barHeight']}px; }}")
    if d("barRadius") or d("barTrack"):
        out.append(f"progressbar trough {{ background: alpha({fg}, {t['barTrack'] / 100:.3f}); border-radius: {t['barRadius']}px; }}\n"
                   f"progressbar progress {{ border-radius: {t['barRadius']}px; }}")
    if t["barGlow"]:
        out.append(f"progressbar progress {{ box-shadow: 0 0 10px alpha({ac}, {t['barGlow'] * 0.006:.3f}); }}")
    if t["barGradient"]:
        out.append(f"progressbar progress {{ background-image: linear-gradient(90deg, {g('accent2')}, {ac}); }}")
    if d("codeFill") or d("codeRadius") or d("codeBorder") or d("codeSize"):
        out.append(f".gk-code {{ background: alpha(black, {t['codeFill'] / 100:.3f}); border-radius: {t['codeRadius']}px; "
                   f"border-color: alpha({fg}, {t['codeBorder'] / 100:.3f}); font-size: {fs * t['codeSize'] / 100:.2f}pt; }}")
    if d("kbdRadius") or d("kbdDepth") or d("kbdFill"):
        out.append(f".gk-kbd {{ border-radius: {t['kbdRadius']}px; border-bottom-width: {t['kbdDepth']}px; background: alpha({fg}, {t['kbdFill'] / 100:.3f}); }}")
    if d("avatarRadius"):
        out.append(f".gk-avatar {{ border-radius: {t['avatarRadius']}px; }}")
    if d("avatarOverlap") or d("avatarBorder"):
        out.append(f".gk-avatars .gk-avatar {{ border-width: {t['avatarBorder']}px; margin-left: -{t['avatarOverlap']}px; }}\n"
                   f".gk-avatars .gk-avatar:first-child {{ margin-left: 0; }}")
    if t["avatarRing"]:
        out.append(f".gk-avatar {{ box-shadow: 0 0 0 2px {ac}; }}")
    rr_ = t["rowRadius"]
    # ── v4 polish rules ──
    a2 = g("accent2")
    if d("panelSheen") or d("panelVignette") or d("panelTint") or d("panelRing"):
        layers, shad = [], []
        if t["panelSheen"]:
            layers.append(f"linear-gradient(115deg, alpha({fg}, 0) 30%, alpha({fg}, {t['panelSheen'] * 0.0007:.4f}) 45%, alpha({fg}, 0) 60%)")
        if t["panelTint"]:
            layers.append(f"linear-gradient(0deg, alpha({a2}, {t['panelTint'] * 0.0014:.4f}), alpha({a2}, 0) 55%)")
        if t["panelVignette"]:
            shad.append(f"inset 0 0 {60 + t['panelVignette']}px alpha(black, {t['panelVignette'] * 0.003:.3f})")
        if t["panelRing"]:
            shad.append(f"0 0 0 1px alpha({ac}, {t['panelRing'] * 0.004:.3f})")
        if layers:
            out.append(".gk-panel { background-image: " + ", ".join(layers) + "; }")
        if shad:
            out.append(".gk-panel { box-shadow: " + ", ".join(shad) + "; }")
    if t["headerDivider"]:
        out.append(f".gk-header {{ border-bottom: 1px solid alpha({fg}, 0.07); margin-bottom: 4px; }}")
    if t["footerFill"]:
        out.append(f".gk-footer {{ background: alpha({fg}, {t['footerFill'] / 100:.3f}); }}")
    if t["btnGradient"]:
        out.append(f".gk-button.primary {{ background-image: linear-gradient(135deg, alpha({a2}, {t['btnGradient'] / 100:.3f}), alpha({ac}, 0) 120%); }}")
    if t["btnInnerLight"]:
        out.append(f".gk-button {{ box-shadow: inset 0 1px 0 alpha(white, {t['btnInnerLight'] * 0.0025:.4f}); }}")
        out.append(".gk-button.ghost, .gk-button.icon { box-shadow: none; }")
    if t["btnUppercase"] or d("btnSpacing"):
        out.append(f".gk-button {{ {'text-transform: uppercase; ' if t['btnUppercase'] else ''}letter-spacing: {t['btnSpacing'] / 10:.1f}px; }}")
    if d("btnGhostHover"):
        out.append(f".gk-button.ghost:hover, .gk-button.icon:hover {{ background: alpha({fg}, {t['btnGhostHover'] / 100:.3f}); }}")
    if t["btnDangerSoft"]:
        er = g("error")
        out.append(f".gk-button.danger {{ background: alpha({er}, 0.16); color: {er}; border-color: alpha({er}, 0.35); background-image: none; }}\n"
                   f".gk-button.danger:hover {{ background: alpha({er}, 0.28); }}")
    if t["fieldFocusRing"]:
        out.append(f".gk-field:focus, entry.gk-field:focus {{ box-shadow: 0 0 0 {t['fieldFocusRing']}px alpha({ac}, 0.45); border-color: {ac}; }}")
    if d("fieldPlaceholder"):
        out.append(f"entry placeholder, .gk-field placeholder {{ opacity: {t['fieldPlaceholder'] / 100:.2f}; }}")
    if t["fieldShadow"]:
        out.append(f".gk-field, entry.gk-field {{ box-shadow: 0 2px 8px alpha(black, {t['fieldShadow'] * 0.004:.3f}); }}")
    if t["cardInnerLight"]:
        out.append(f".gk-card, .gk-group {{ box-shadow: inset 0 1px 0 alpha(white, {t['cardInnerLight'] * 0.0018:.4f}); }}")
    if t["cardHeaderTint"]:
        out.append(f".gk-group .gk-section {{ background: alpha({fg}, {t['cardHeaderTint'] / 100:.3f}); border-radius: {t['cardRadius']}px {t['cardRadius']}px 0 0; }}")
    if t["cardPadExtra"]:
        out.append(f".gk-card {{ padding: {t['cardPadExtra']}px; }}")
    if t["chipUppercase"] or d("chipTint"):
        chipcss = "text-transform: uppercase; letter-spacing: 0.6px; " if t["chipUppercase"] else ""
        out.append(f".gk-chip, .gk-badge {{ {chipcss}}}")
    if d("chipTint"):
        for kind, role in ((".gk-chip", "accent"), (".gk-chip.ok", "ok"), (".gk-chip.warn", "warn"), (".gk-chip.bad", "error"), (".gk-chip.info", "info")):
            out.append(f"{kind} {{ background: alpha({g(role)}, {t['chipTint'] / 100:.3f}); }}")
    if t["rowLeadAccent"]:
        out.append(f".gk-row:hover {{ box-shadow: inset 3px 0 0 alpha({ac}, 0.6); }}")
    if t["rowSelectedBold"]:
        out.append(".gk-row:selected label, .gk-row.selected label { font-weight: 700; }")
    if t["rowSelectedBorder"]:
        out.append(f".gk-row:selected, .gk-row.selected {{ box-shadow: inset 0 0 0 1px alpha({ac}, 0.55); }}")
    if t["sectionRule"]:
        out.append(f".gk-section {{ border-bottom: 1px solid alpha({fg}, 0.08); margin-bottom: 4px; }}")
    if t["statGradient"]:
        out.append(f".gk-stat-value {{ color: {ac}; text-shadow: 0 0 18px alpha({a2}, 0.35); }}")
    if t["linkUnderline"]:
        out.append(f"link, .gk-link {{ text-decoration: underline; color: {g('link')}; }}")
    if t["headingAccent"]:
        out.append(f".gk-display, .gk-h1, .gk-title {{ color: {ac}; }}")
    if d("headingSpacing"):
        out.append(f".gk-display, .gk-h1, .gk-title, .gk-h2 {{ letter-spacing: {t['headingSpacing'] / 10:.1f}px; }}")
    if d("monoSize"):
        out.append(f".gk-mono, .gk-num {{ font-size: {fs * t['monoSize'] / 100:.2f}pt; }}")
    if d("selectionText"):
        out.append(f"selection, entry selection, textview text selection {{ background: alpha({ac}, {t['selectionText'] / 100:.3f}); }}")
    if d("switchHeight"):
        k = t["switchHeight"] / 100 * t["controlSize"] / 100
        out.append(f"switch {{ min-width: {42 * k:.0f}px; min-height: {24 * k:.0f}px; }}\nswitch slider {{ min-width: {18 * k:.0f}px; min-height: {18 * k:.0f}px; }}")
    if d("switchGlow"):
        out.append(f"switch:checked {{ box-shadow: 0 0 {6 + t['switchGlow'] // 6}px alpha({ac}, {t['switchGlow'] * 0.01:.3f}); }}")
    if d("checkRadius"):
        out.append(f"check, radio {{ border-radius: {t['checkRadius'] * 2}px; }}\nradio {{ border-radius: 99px; }}")
    if d("scrollHover"):
        out.append(f"scrollbar slider:hover {{ background: alpha({fg}, {t['scrollHover'] / 100:.3f}); }}")
    if t["tooltipTint"]:
        out.append(f"tooltip {{ background-image: linear-gradient(alpha({ac}, {t['tooltipTint'] / 100:.3f}), alpha({ac}, {t['tooltipTint'] / 100:.3f})); }}")
    if t["menuBlur"]:
        out.append(f"menu, .menu, popover contents {{ padding: {t['menuBlur']}px; }}")
    if t["toastPill"]:
        out.append(f".gk-toast {{ border-radius: 99px; padding: 6px 16px; background: alpha({g('panel')}, 0.9); border: 1px solid alpha({fg}, 0.08); }}")
    if t["bannerIconGlow"]:
        for kind, role in ((".gk-banner", "accent"), (".gk-banner.ok", "ok"), (".gk-banner.warn", "warn"), (".gk-banner.bad", "error")):
            out.append(f"{kind} {{ box-shadow: 0 0 18px alpha({g(role)}, {t['bannerIconGlow'] * 0.004:.3f}); }}")
    if t["tabActiveFill"]:
        out.append(f".gk-tab.active {{ background: alpha({ac}, {t['tabActiveFill'] / 100:.3f}); border-radius: {rr_}px {rr_}px 0 0; }}")
    if t["sideDivider"]:
        out.append(f".gk-side {{ border-right: 1px solid alpha({fg}, 0.08); }}")
    if t["barStripes"]:
        # one position per stop: GTK3 rejects the two-position form ("c 0 6px") and with it the whole stylesheet
        out.append("progressbar progress { background-image: repeating-linear-gradient(45deg, alpha(white, 0.14) 0px, "
                   "alpha(white, 0.14) 6px, alpha(white, 0) 6px, alpha(white, 0) 12px); }")
    if d("surface"):                                     # how far cards / groups / notices stand out from the window
        k = t["surface"] / 100
        out.append(f".gk-card, .gk-group {{ background-color: alpha({fg}, {0.045 * k:.3f}); border-color: alpha({fg}, {min(0.3, 0.055 * k):.3f}); }}")
        out.append(f".gk-card.clickable:hover {{ background-color: alpha({fg}, {0.045 * k + 0.035:.3f}); }}")
        out.append(f".gk-notice {{ background-color: alpha({fg}, {0.06 * k:.3f}); }}")
        out.append(f".gk-s1 {{ background: alpha({fg}, {0.04 * k:.3f}); }} .gk-s2 {{ background: alpha({fg}, {0.07 * k:.3f}); }} "
                   f".gk-s3 {{ background: alpha({fg}, {0.11 * k:.3f}); }}")
    return "\n" + "\n".join(out) + "\n"
