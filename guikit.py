"""guikit: the shared GTK3 widget/style library behind every GUI program in this setup.

One place defines how all GUI programs look and move, from design tokens:
  * colours   ~/.config/theme/tui.json                       (roles bg panel selection fg accent ...)
  * tokens    ~/.config/theme/ui.json (built from custom.theme.ui) overlaid by
              ~/.config/theme/ui.local.json (live edits from `ui-studio`)
Programs call `Kit(app_class)` once; it loads both files, builds the CSS and watches them, so changing a
token (in ui-studio, or by hand) restyles every running program within a moment, no restart.

Building blocks (all styled by the same CSS, so they stay consistent):
  surfaces   Kit.window / popup_window / app_window, panel, card, group, stat, banner, dialog/confirm/ask
  input      entry, field, form_row, search, dropdown, slider, switch, segmented, tabs, button(kind: primary tonal
             ghost danger ok sm icon), keys()
  display    label(cls: gk-display gk-h1 gk-h2 gk-body gk-caption gk-num gk-mono), chip, badge, avatar, portrait, qr, backdrop(glow), glass/pane (frosted panels), kbd/hints,
             meter, ring, spark, skeleton, spinner, icon/file_icon, empty, toast, tip
  structure  header, toolbar, sidebar, crumbs, setting (rows for group), listbox/list_row/fill, row, section, divider
  storage    slot / slot_grid (inventory grids), flow + slot_card (pickers), dropzone;  charts: stat_bars, radar, spotlight
  motion     Kit.tween / fade / open_anim / cascade (all honour the animSpeed token)
  Kit.menu    context menus;  helpers: fuzzy, human_size, ago, highlight, bg, sh
Tokens (ui-studio edits them): radius rowRadius border pad rowPad gap iconSize fontScale selectionAlpha hairline
panelAlpha shadow gloss glow glass animSpeed openMs cascadeMs.  See tools/guikit/README.md; `guikit-gallery` shows it all.
Stdlib + PyGObject only.
"""
import colorsys
import json
import math
import os
import sys
import traceback

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

try:                                        # popups are layer surfaces when the compositor has wlr-layer-shell
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell as LayerShell  # noqa: E402
    os.environ.pop("LD_PRELOAD", None)      # it only had to be preloaded for this process, not for what we spawn
except (ValueError, ImportError):
    LayerShell = None

THEME_DIR = os.environ.get("GUIKIT_THEME_DIR") or os.path.expanduser("~/.config/theme")   # GUIKIT_THEME_DIR: apps with no home of their own (the login greeter)
DEFAULT_COLORS = dict(accent="cba6f7", accent2="b4befe", bg="1e1e2e", border="585b70", dim="6c7086",
                      error="f38ba8", fg="cdd6f4", ok="a6e3a1", onAccent="11111b", panel="181825",
                      peach="fab387", selection="313244", sub="a6adc8", warn="f9e2af", info="89dceb",
                      link="89b4fa", teal="94e2d5", match="f5c2e7")
DEFAULT_TOKENS = dict(radius=28, rowRadius=16, border=1, pad=24, rowPad=9, gap=12, iconSize=30,
                      fontScale=100, selectionAlpha=16, hairline=1, animSpeed=100, openMs=420,
                      cascadeMs=28, panelAlpha=100, shadow=60, gloss=60, glow=50, glass=40,
                      popMs=150, fadeMs=220, slideMs=300, flipMs=450, staggerMs=60,
                      buttonRadius=99, fieldRadius=16, cardRadius=24, chipRadius=99, btnPadX=15, btnPadY=5,
                      focusRing=2, borderStrength=55, hoverStrength=100, tonalStrength=16, headingWeight=600,
                      sectionSpacing=1, hoverMs=160, scrollbarWidth=4, controlSize=100,
                      anims=1, hoverAnim=1, openAnim=1, openStyle=0, openRise=22, openEase=0, overshoot=40, hairlineMs=420,
                      curve=0, focusGlow=1, topLight=1, fieldInset=1, rowBar=0, hoverBar=0, rowDividers=0,
                      borderAccent=0, chipBorder=0, sectionCaps=1, textSpacing=0, bodyWeight=400, buttonWeight=500,
                      disabledOpacity=40, troughHeight=6, scrollbarOpacity=16, saturation=100, brightness=100,
                      hueShift=0, rowMargin=1)
# what ui-studio shows for each token: (label, min, max, group)
TOKEN_INFO = {
    "radius": ("Window corner radius", 0, 40, "Window"), "rowRadius": ("Row / button corner radius", 0, 30, "Lists"),
    "border": ("Window border width", 0, 6, "Window"), "pad": ("Window padding", 8, 48, "Window"),
    "rowPad": ("Row padding", 2, 20, "Lists"), "gap": ("Gap between items", 2, 30, "Layout"),
    "iconSize": ("Icon size", 16, 64, "Lists"), "fontScale": ("Text size (%)", 70, 160, "Text"),
    "selectionAlpha": ("Selection strength (%)", 4, 60, "Lists"), "hairline": ("Accent hairline (0/1)", 0, 1, "Window"),
    "panelAlpha": ("Panel opacity (%)", 40, 100, "Window"),
    "shadow": ("Shadow depth (%)", 0, 100, "Window"), "gloss": ("Surface gloss (%)", 0, 100, "Cards"),
    "glow": ("Accent glow (%)", 0, 100, "Buttons"), "glass": ("Frosted glass tint (%)", 0, 90, "Window"),
    "animSpeed": ("Animation speed (%, 0 = off)", 0, 300, "Animation"), "openMs": ("Open animation (ms)", 0, 800, "Animation"),
    "cascadeMs": ("List cascade step (ms)", 0, 120, "Animation"),
    "popMs": ("Press pop (ms)", 0, 400, "Animation"), "fadeMs": ("Fade in/out (ms)", 0, 1000, "Animation"),
    "slideMs": ("Slide in/out (ms)", 0, 1000, "Animation"), "flipMs": ("Card flip (ms)", 0, 1200, "Animation"),
    "staggerMs": ("Reveal stagger (ms)", 0, 300, "Animation"),
    "buttonRadius": ("Button corner radius", 0, 99, "Buttons"), "fieldRadius": ("Field / input corner radius", 0, 40, "Fields"),
    "cardRadius": ("Card / group corner radius", 0, 40, "Cards"), "chipRadius": ("Chip / badge corner radius", 0, 99, "Chips"),
    "btnPadX": ("Button padding, sideways", 4, 36, "Buttons"), "btnPadY": ("Button padding, vertical", 0, 16, "Buttons"),
    "focusRing": ("Focus ring width", 0, 6, "Focus"), "borderStrength": ("Window border strength (%)", 0, 100, "Window"),
    "hoverStrength": ("Hover highlight strength (%)", 20, 250, "Lists"), "tonalStrength": ("Tonal / chip tint strength (%)", 4, 50, "Buttons"),
    "headingWeight": ("Heading weight", 400, 900, "Text"), "sectionSpacing": ("Section title letter spacing (px)", 0, 4, "Text"),
    "hoverMs": ("Hover transition (ms)", 0, 600, "Animation"), "scrollbarWidth": ("Scrollbar width", 2, 14, "Sliders"),
    "controlSize": ("Control size, sliders/switches (%)", 70, 160, "Sliders"),
    # toggles are 0/1 tokens; a 5th element lists the names of an enum token (ui-studio draws a segmented control)
    "anims": ("All animations", 0, 1, "Animation"), "hoverAnim": ("Hover transitions", 0, 1, "Animation"),
    "openAnim": ("Window open animation", 0, 1, "Animation"),
    "openStyle": ("Open style", 0, 8, "Animation", ["Rise", "Fade", "Grow", "Slide", "Unfold", "Drift", "Squash", "Zoom", "Corner"]),
    "openRise": ("Open travel distance (px)", 0, 90, "Animation"),
    "openEase": ("Open easing", 0, 11, "Animation", ["Out quart", "Out cubic", "Overshoot", "Linear", "In-out", "Elastic", "Bounce", "Spring", "Sine", "Expo out", "Back in-out", "Anticipate"]),
    "overshoot": ("Overshoot amount (%)", 0, 100, "Animation"), "hairlineMs": ("Hairline draw (ms)", 0, 1200, "Animation"),
    "curve": ("Transition curve", 0, 3, "Animation", ["Expressive", "Ease out", "Linear", "Ease in-out"]),
    "focusGlow": ("Focus halo", 0, 1, "Focus"), "topLight": ("Top light / gloss", 0, 1, "Cards"),
    "fieldInset": ("Inset shadow in fields", 0, 1, "Fields"), "rowBar": ("Accent bar on selected row", 0, 1, "Lists"),
    "hoverBar": ("Accent bar on hovered row", 0, 1, "Lists"), "rowDividers": ("Lines between rows", 0, 1, "Lists"),
    "borderAccent": ("Window border takes accent (%)", 0, 100, "Window"), "chipBorder": ("Outline on chips", 0, 1, "Chips"),
    "saturation": ("Colour saturation (%)", 0, 200, "Colour"), "brightness": ("Colour brightness (%)", 60, 140, "Colour"),
    "hueShift": ("Hue shift (deg)", 0, 359, "Colour"),
    "sectionCaps": ("Section titles in capitals", 0, 1, "Text"), "textSpacing": ("Letter spacing (1/10 px)", 0, 20, "Text"),
    "bodyWeight": ("Body text weight", 300, 700, "Text"), "buttonWeight": ("Button text weight", 300, 800, "Buttons"),
    "disabledOpacity": ("Disabled control opacity (%)", 10, 80, "Colour"), "troughHeight": ("Slider / progress thickness", 2, 14, "Sliders"),
    "scrollbarOpacity": ("Scrollbar visibility (%)", 4, 60, "Sliders"), "rowMargin": ("Space between rows", 0, 8, "Lists"),
}
# one plain line per token: what it changes and where you see it (ui-studio shows it under the label)
TOKEN_HELP = {
    "radius": "How round the window's outer corners are",
    "rowRadius": "Corners of list rows and the highlight on a selected row",
    "border": "Thickness of the line around the window",
    "pad": "Empty space between the window edge and its content",
    "rowPad": "Height of list rows: space above and below the text",
    "gap": "Space between neighbouring widgets and sections",
    "iconSize": "Size of app and file icons in lists",
    "fontScale": "Scales every piece of text at once",
    "selectionAlpha": "How strongly the selected row is tinted",
    "hairline": "The thin accent line along the top of the window",
    "panelAlpha": "See-through-ness of the window background (lower = more see-through)",
    "shadow": "How deep the shadow under windows, cards and menus is",
    "gloss": "Strength of the soft sheen on the top of surfaces",
    "glow": "Strength of the coloured glow around accent buttons and focus",
    "glass": "Tints the window like frosted glass (needs panel opacity below 100)",
    "animSpeed": "Speed of every animation; 0 turns them all off",
    "openMs": "How long a window takes to appear",
    "cascadeMs": "Delay between list rows appearing one after another",
    "popMs": "Length of the little bounce when you press a button",
    "fadeMs": "Length of fade-in and fade-out transitions",
    "slideMs": "Length of slide-in and slide-out transitions",
    "flipMs": "Length of a card flip (quiz cards and similar)",
    "staggerMs": "Delay between items when a group of things is revealed",
    "buttonRadius": "Corner roundness of buttons (99 = pill shaped)",
    "fieldRadius": "Corner roundness of text fields and dropdowns",
    "cardRadius": "Corner roundness of cards and setting groups",
    "chipRadius": "Corner roundness of chips and badges (99 = pill shaped)",
    "btnPadX": "Space left and right of the label inside a button",
    "btnPadY": "Space above and below the label inside a button",
    "focusRing": "Width of the outline on the keyboard-focused control",
    "borderStrength": "How visible the window border is",
    "hoverStrength": "How bright a row or button gets under the mouse",
    "tonalStrength": "Tint strength of tonal buttons and chips",
    "headingWeight": "Boldness of titles and headings",
    "sectionSpacing": "Extra space between the letters of section titles",
    "hoverMs": "How fast the hover highlight fades in and out",
    "scrollbarWidth": "Thickness of scrollbars",
    "controlSize": "Overall size of sliders and switches",
    "anims": "Master switch: off disables every animation",
    "hoverAnim": "Smooth fade on hover instead of an instant change",
    "openAnim": "Animate windows when they open",
    "openStyle": "The kind of motion a window opens with",
    "openRise": "How far a window travels while opening (Rise/Slide styles)",
    "openEase": "Acceleration curve of the open motion",
    "overshoot": "How far the Overshoot easing goes past its target before settling",
    "hairlineMs": "How long the top accent line takes to draw across",
    "curve": "Acceleration curve of hover and press transitions",
    "focusGlow": "Soft halo around the focused control, besides the ring",
    "topLight": "Light edge along the top of cards and buttons",
    "fieldInset": "Darker inner shadow at the top of text fields",
    "rowBar": "Accent-coloured bar on the left of the selected row",
    "hoverBar": "Accent-coloured bar on the left of the row under the mouse",
    "rowDividers": "Thin separator lines between list rows",
    "borderAccent": "How much the window border is tinted with the accent colour",
    "chipBorder": "Thin outline around chips and badges",
    "saturation": "Colourfulness of the whole palette (0 = greyscale)",
    "brightness": "Lightens or darkens the whole palette",
    "hueShift": "Rotates every colour around the colour wheel",
    "sectionCaps": "Show section titles in CAPITAL LETTERS",
    "textSpacing": "Extra space between all letters, in tenths of a pixel",
    "bodyWeight": "Boldness of normal text",
    "buttonWeight": "Boldness of text on buttons",
    "disabledOpacity": "How faded greyed-out controls look",
    "troughHeight": "Thickness of slider tracks and progress bars",
    "scrollbarOpacity": "How visible the scrollbar handle is",
    "rowMargin": "Vertical gap between list rows",
}
# more per-element settings: (default, label, min, max, element, help). Rules for them are only emitted when the value differs
# from the default, so an untouched look is byte-for-byte the old stylesheet (see extras_css).
EXTRA_TOKENS = {
    "panelGradient": (0, "Accent wash from the top (%)", 0, 100, "Window", "Fades the accent colour down from the top edge of the window"),
    "innerGlow": (0, "Glow along the inside edge (%)", 0, 100, "Window", "A soft accent-coloured glow just inside the window border"),
    "titleBarPad": (8, "Title bar height", 0, 30, "Window", "Space above the window's title bar"),
    "dividerAlpha": (7, "Divider visibility (%)", 0, 30, "Layout", "How visible the thin lines between sections are"),
    "btnShadow": (0, "Button shadow (%)", 0, 100, "Buttons", "A drop shadow under buttons"),
    "btnBorder": (1, "Button outline width", 0, 4, "Buttons", "Thickness of the line around buttons"),
    "btnMinHeight": (0, "Button minimum height", 0, 60, "Buttons", "Makes buttons at least this tall (0 = fit the text)"),
    "btnTextShadow": (0, "Button text shadow (%)", 0, 100, "Buttons", "A soft shadow behind the text on buttons"),
    "fieldBorder": (1, "Field outline width", 0, 4, "Fields", "Thickness of the line around text fields"),
    "fieldMinHeight": (0, "Field minimum height", 0, 70, "Fields", "Makes fields at least this tall (0 = fit the text)"),
    "fieldUnderline": (0, "Underline style", 0, 1, "Fields", "Fields show only a line underneath instead of a filled box"),
    "fieldFill": (6, "Field fill (%)", 0, 30, "Fields", "How strongly the inside of a field is tinted"),
    "focusFill": (0, "Fill when focused (%)", 0, 30, "Focus", "Tints the inside of the focused field with the accent colour"),
    "cardBorder": (6, "Card outline strength (%)", 0, 40, "Cards", "How visible the line around cards is"),
    "cardShadow": (0, "Card drop shadow (%)", 0, 100, "Cards", "A drop shadow under cards and setting groups"),
    "cardAccentEdge": (0, "Accent edge on the left", 0, 1, "Cards", "A thick accent-coloured edge down the left side of cards"),
    "cardGradient": (0, "Accent gradient (%)", 0, 100, "Cards", "Fades the accent colour across the card from the top left"),
    "chipPadX": (9, "Chip padding, sideways", 0, 24, "Chips", "Space left and right of the text in a chip"),
    "chipPadY": (0, "Chip padding, vertical", 0, 10, "Chips", "Space above and below the text in a chip"),
    "chipSize": (100, "Chip text size (%)", 60, 160, "Chips", "Size of the text inside chips and badges"),
    "chipGlow": (0, "Chip glow (%)", 0, 100, "Chips", "A soft glow around chips in their own colour"),
    "rowStripe": (0, "Alternating row shade (%)", 0, 20, "Lists", "Every second row gets a slightly different shade"),
    "rowHoverShift": (0, "Slide right on hover (px)", 0, 16, "Lists", "A row nudges to the right when the mouse is over it"),
    "rowSubSize": (100, "Description text size (%)", 60, 130, "Lists", "Size of the dim second line under a row's title"),
    "rowUseSelection": (0, "Selected row uses the selection colour", 0, 1, "Lists", "The selected row is filled with the palette's selection colour instead of a tint of the accent"),
    "rowSelectGlow": (0, "Glow on selected row (%)", 0, 100, "Lists", "A soft accent glow around the selected row"),
    "bannerBorder": (1, "Banner outline width", 0, 4, "Messages", "Thickness of the line around banners"),
    "bannerTint": (13, "Banner fill (%)", 4, 40, "Messages", "How strongly a banner is tinted with its colour"),
    "bannerRadius": (16, "Banner corner radius", 0, 30, "Messages", "Corner roundness of banners"),
    "bannerEdge": (0, "Coloured edge on the left", 0, 1, "Messages", "A thick edge in the message's colour down the left side"),
    "toastSize": (100, "Status line text size (%)", 60, 160, "Messages", "Size of the one-line status text at the bottom of windows"),
    "titleSize": (100, "Title text size (%)", 60, 200, "Text", "Size of the big titles, on top of the overall text size"),
    "subOpacity": (100, "Dim text opacity (%)", 20, 100, "Text", "Makes descriptions and captions more or less faint"),
    "textShadow": (0, "Heading shadow (%)", 0, 100, "Text", "A soft shadow behind titles and headings"),
    "subItalic": (0, "Italic descriptions", 0, 1, "Text", "Descriptions and captions in italics"),
    "btnLift": (0, "Lift on hover (px)", 0, 8, "Buttons", "A button rises this far when the mouse is over it"),
    "btnPress": (0, "Press down (px)", 0, 6, "Buttons", "A button sinks this far while pressed"),
    "btnRipple": (0, "Press ripple (%)", 0, 100, "Buttons", "A ring of accent colour spreads out from a button when it is clicked"),
    "cardLift": (0, "Lift on hover (px)", 0, 10, "Cards", "A clickable card rises this far when the mouse is over it"),
    "rowEnter": (0, "Entrance", 0, 4, "Lists", "How new list rows appear: not at all, fading, sliding in, dropping in or popping"),
    "rowEnterMs": (260, "Entrance length (ms)", 0, 800, "Lists", "How long a row takes to arrive"),
    "bannerAnim": (0, "Appear with", 0, 5, "Messages", "How a banner shows up: instantly, fading, sliding down or popping"),
    "bannerShake": (0, "Shake on errors", 0, 1, "Messages", "An error banner wobbles sideways to get your attention"),
    "closeAnim": (0, "Fade out when closing", 0, 1, "Window", "The window fades away instead of vanishing"),
    "closeMs": (160, "Close animation (ms)", 0, 800, "Window", "How long the fade-out takes"),
    "barAnimMs": (0, "Animate changes (ms)", 0, 1500, "Progress", "Progress bars glide to a new value instead of jumping (0 = jump)"),
    "pageTransition": (1, "Page change", 0, 15, "Everything", "How windows move between pages: instantly, crossfade, slide or cover"),
    "pageMs": (160, "Page change length (ms)", 0, 800, "Everything", "How long a page change takes"),
    "btnHardShadow": (0, "Hard offset shadow (px)", 0, 12, "Buttons", "A solid, unblurred shadow offset down and to the right (a poster / brutalist look)"),
    "cardHardShadow": (0, "Hard offset shadow (px)", 0, 12, "Cards", "A solid, unblurred shadow offset down and to the right"),
    "fieldHardShadow": (0, "Hard offset shadow (px)", 0, 12, "Fields", "A solid, unblurred shadow offset down and to the right"),
    "btnEmboss": (0, "Soft emboss (%)", 0, 100, "Buttons", "Buttons look pressed out of the surface: light from one corner, shade from the other"),
    "cardEmboss": (0, "Soft emboss (%)", 0, 100, "Cards", "Cards look pressed out of the surface"),
    "fieldEmboss": (0, "Soft inset (%)", 0, 100, "Fields", "Fields look pressed into the surface"),
    "textGlow": (0, "Neon glow on headings (%)", 0, 100, "Text", "Titles, headings and accent text glow in the accent colour"),
    "btnBorderStyle": (0, "Outline style", 0, 3, "Buttons", "Solid, dashed, dotted or double line around buttons"),
    "cardBorderStyle": (0, "Outline style", 0, 3, "Cards", "Solid, dashed, dotted or double line around cards"),
    "windowBorderStyle": (0, "Border style", 0, 3, "Window", "Solid, dashed, dotted or double window border"),
    "closeStyle": (0, "Close style", 0, 3, "Window", "How a closing window leaves: fading, shrinking, dropping away or sliding off"),
    "btnRippleStyle": (0, "Click effect", 0, 3, "Buttons", "What a click looks like when the ripple is on: a ring, a flash, a double ring or a glow burst"),
    "btnHoverGlow": (0, "Glow on hover (%)", 0, 100, "Buttons", "An accent-coloured glow around a button while the mouse is over it"),
    "cardHoverGlow": (0, "Glow on hover (%)", 0, 100, "Cards", "An accent-coloured glow around a clickable card while the mouse is over it"),
    "cardEnter": (0, "Entrance", 0, 6, "Cards", "How new cards arrive: not at all, fading, sliding in, dropping in, popping, growing wide or in a wave"),
    "cardEnterMs": (320, "Entrance length (ms)", 0, 1000, "Cards", "How long a card takes to arrive"),
    "bannerPulse": (0, "Pulse warnings and errors", 0, 1, "Messages", "Warning and error banners glow three times when they appear"),
    "toggleRipple": (0, "Ripple when toggled (%)", 0, 100, "Sliders", "A ring spreads from a switch when you flip it"),
    "tabRipple": (0, "Ripple on click (%)", 0, 100, "Tabs", "A ring spreads from a tab or segment when you click it"),
    "iconOpacity": (100, "Icon opacity (%)", 20, 100, "Icons", "Makes icons more or less faint"),
    "iconShadow": (0, "Icon shadow (%)", 0, 100, "Icons", "A soft shadow under icons so they lift off the background"),
    "iconStyle": (0, "Icon style", 0, 2, "Icons", "Use the icon theme's own style, or force the flat one-colour (symbolic) or full-colour (regular) variant"),
    "motionBudget": (0, "Heavy animations", 0, 2, "Everything", "Auto turns the costly motions (moving, ripples, glows) off while the screen is struggling; Always keeps them; Never keeps only fades"),
    "knobGlow": (0, "Slider knob glow (%)", 0, 100, "Sliders", "A soft accent glow around the knob of a slider"),
    "trackGradient": (0, "Gradient on filled track", 0, 1, "Sliders", "The filled part of a slider fades between two accent colours"),
    "segPad": (3, "Segment bar padding", 0, 10, "Tabs", "Space between the segmented control's edge and its buttons"),
    "tabPadX": (14, "Tab padding, sideways", 4, 32, "Tabs", "Space left and right of the text in a tab or segment"),
    "tabUnderline": (2, "Tab underline thickness", 0, 6, "Tabs", "Thickness of the line under the active tab"),
    "tabSize": (100, "Tab text size (%)", 70, 150, "Tabs", "Size of the text on tabs and segments"),
    "segActiveGlow": (0, "Active segment glow (%)", 0, 100, "Tabs", "A soft accent glow around the selected segment"),
    "sideRadius": (16, "Sidebar corner radius", 0, 30, "Sidebar", "Corner roundness of the sidebar panel"),
    "sidePad": (6, "Sidebar padding", 0, 20, "Sidebar", "Space between the sidebar edge and its entries"),
    "sideFill": (60, "Sidebar background (%)", 0, 100, "Sidebar", "How solid the sidebar's background is"),
    "sideItemPad": (7, "Entry height", 0, 20, "Sidebar", "Space above and below each sidebar entry"),
    "sideCurrentFill": (22, "Current entry fill (%)", 0, 60, "Sidebar", "How strongly the current entry is tinted"),
    "sideCurrentPill": (1, "Pill-shaped current entry", 0, 1, "Sidebar", "The current entry is fully rounded instead of following the row radius"),
    "popupRadius": (16, "Menu corner radius", 0, 30, "Popups", "Corner roundness of menus and popovers"),
    "tooltipRadius": (10, "Tooltip corner radius", 0, 24, "Popups", "Corner roundness of tooltips"),
    "popupBorder": (60, "Outline strength (%)", 0, 100, "Popups", "How visible the line around menus, tooltips and popovers is"),
    "popupShadow": (40, "Shadow strength (%)", 0, 100, "Popups", "Depth of the shadow under menus, tooltips and popovers"),
    "menuItemPad": (6, "Menu entry height", 0, 16, "Popups", "Space above and below each menu entry"),
    "barHeight": (6, "Bar thickness", 2, 20, "Progress", "Thickness of progress bars"),
    "barRadius": (99, "Bar corner radius", 0, 99, "Progress", "Roundness of the ends of progress bars (99 = round)"),
    "barTrack": (11, "Track visibility (%)", 0, 40, "Progress", "How visible the empty part of a progress bar is"),
    "barGlow": (0, "Bar glow (%)", 0, 100, "Progress", "A soft glow around the filled part of a progress bar"),
    "barGradient": (0, "Gradient on filled part", 0, 1, "Progress", "The filled part fades between two accent colours"),
    "codeFill": (28, "Code block darkness (%)", 0, 80, "Code", "How dark the background of code blocks is"),
    "codeRadius": (16, "Code block corner radius", 0, 30, "Code", "Corner roundness of code blocks"),
    "codeBorder": (6, "Code block outline (%)", 0, 40, "Code", "How visible the line around code blocks is"),
    "codeSize": (90, "Code text size (%)", 60, 140, "Code", "Size of text in code blocks"),
    "kbdRadius": (6, "Key cap corner radius", 0, 12, "Code", "Corner roundness of the little key hints like Ctrl+F"),
    "kbdDepth": (2, "Key cap depth", 0, 5, "Code", "Thickness of the edge under a key hint, so it looks pressable"),
    "kbdFill": (9, "Key cap fill (%)", 0, 30, "Code", "How strongly key hints are tinted"),
    "avatarRadius": (99, "Avatar corner radius", 0, 99, "Avatars", "Round avatars (99) or rounded squares"),
    "avatarOverlap": (9, "Overlap in a group", 0, 24, "Avatars", "How far avatars in a group overlap"),
    "avatarBorder": (2, "Outline in a group", 0, 6, "Avatars", "Thickness of the gap line between overlapping avatars"),
    "avatarRing": (0, "Accent ring", 0, 1, "Avatars", "A ring in the accent colour around every avatar"),
    # ── v4 polish options ──
    "panelSheen": (0, "Diagonal sheen (%)", 0, 100, "Window", "A faint light streak across the window, like glass catching light"),
    "panelVignette": (0, "Edge vignette (%)", 0, 100, "Window", "Darkens the window corners slightly to focus attention on the middle"),
    "panelTint": (0, "Secondary colour wash (%)", 0, 100, "Window", "Fades the second accent colour in from the bottom of the window"),
    "panelRing": (0, "Outer ring (%)", 0, 100, "Window", "A thin accent ring just outside the window edge"),
    "headerDivider": (0, "Line under the header", 0, 1, "Window", "A thin hairline separates the header from the content"),
    "footerFill": (0, "Footer fill (%)", 0, 40, "Window", "Tints the footer strip so key hints sit on their own band"),
    "btnGradient": (0, "Primary gradient (%)", 0, 100, "Buttons", "The primary button fades from one accent colour to the other"),
    "btnInnerLight": (0, "Inner highlight (%)", 0, 100, "Buttons", "A bright line along the top inside edge of buttons, for a glassy look"),
    "btnUppercase": (0, "Capital letters", 0, 1, "Buttons", "Button labels are shown in capitals"),
    "btnSpacing": (0, "Letter spacing (tenths of px)", 0, 20, "Buttons", "Extra space between button letters"),
    "btnGhostHover": (8, "Ghost hover fill (%)", 0, 30, "Buttons", "How strongly a ghost or icon button fills when hovered"),
    "btnDangerSoft": (0, "Soft danger buttons", 0, 1, "Buttons", "Danger buttons are tinted instead of solid red"),
    "fieldFocusRing": (0, "Focus ring width", 0, 4, "Focus", "An extra solid accent ring around the focused field"),
    "fieldPlaceholder": (100, "Placeholder opacity (%)", 20, 100, "Fields", "How faint the hint text inside empty fields is"),
    "fieldShadow": (0, "Field drop shadow (%)", 0, 100, "Fields", "A soft shadow under text fields"),
    "cardInnerLight": (0, "Inner highlight (%)", 0, 100, "Cards", "A bright line along the top inside edge of cards"),
    "cardHeaderTint": (0, "Group title band (%)", 0, 30, "Cards", "Setting group headings sit on a slightly tinted band"),
    "cardPadExtra": (0, "Extra card padding", 0, 20, "Cards", "More breathing room inside cards and groups"),
    "chipUppercase": (0, "Capital letters", 0, 1, "Chips", "Chip and badge labels in capitals"),
    "chipTint": (0, "Chip fill (%)", 0, 40, "Chips", "How strongly chips are tinted with their colour (0 = theme default)"),
    "rowLeadAccent": (0, "Accent dot on hover", 0, 1, "Lists", "A small accent line grows at the left of a hovered row"),
    "rowSelectedBold": (0, "Bold selected row", 0, 1, "Lists", "The selected row's text turns heavier"),
    "rowSelectedBorder": (0, "Outline on selected row", 0, 1, "Lists", "A thin accent outline surrounds the selected row"),
    "sectionRule": (0, "Rule beside section titles", 0, 1, "Lists", "A thin line under each small-caps section title"),
    "statGradient": (0, "Gradient on big numbers", 0, 1, "Cards", "Stat values fade between the two accent colours"),
    "linkUnderline": (0, "Underline links", 0, 1, "Text", "Links are always underlined, not only on hover"),
    "headingAccent": (0, "Accent-coloured headings", 0, 1, "Text", "Titles use the accent colour instead of the text colour"),
    "headingSpacing": (0, "Heading letter spacing (tenths)", -10, 20, "Text", "Tightens or loosens the letters in titles"),
    "monoSize": (100, "Monospace text size (%)", 60, 140, "Text", "Size of numbers and monospaced text"),
    "selectionText": (35, "Text selection strength (%)", 10, 80, "Text", "How strong the highlight is when you select text"),
    "switchHeight": (100, "Switch size (%)", 70, 150, "Sliders", "Scales on/off switches up or down"),
    "switchGlow": (35, "Switch glow (%)", 0, 100, "Sliders", "Glow around a switched-on switch"),
    "checkRadius": (6, "Checkbox corner radius", 0, 10, "Sliders", "Roundness of checkboxes (10 = nearly round)"),
    "scrollHover": (34, "Scrollbar hover strength (%)", 5, 80, "Sliders", "How bold the scrollbar gets under the mouse"),
    "tooltipTint": (0, "Tooltip accent tint (%)", 0, 40, "Popups", "Tooltips pick up a hint of the accent colour"),
    "menuBlur": (0, "Menu padding", 0, 12, "Popups", "Extra padding around the inside of menus and popovers"),
    "toastPill": (0, "Pill-shaped status line", 0, 1, "Messages", "The bottom status line floats as a rounded pill"),
    "bannerIconGlow": (0, "Glow behind banner", 0, 100, "Messages", "A soft glow in the banner's colour around its edge"),
    "tabActiveFill": (0, "Active tab fill (%)", 0, 40, "Tabs", "The current tab gets a tinted background as well as its underline"),
    "sideDivider": (0, "Sidebar separator line", 0, 1, "Sidebar", "A thin line along the sidebar edge"),
    "barStripes": (0, "Stripes on filled bars", 0, 1, "Progress", "The filled part of progress bars gets subtle diagonal stripes"),
    "density": (100, "Density (%)", 60, 150, "Layout", "Scales every padding and gap at once: lower is compact, higher is airy"),
    "contrast": (0, "Text contrast", -50, 50, "Colour", "Pushes text and border colours away from the background (negative: softer)"),
    "shadowTint": (0, "Shadow tint (%)", 0, 100, "Window", "Colours shadows with the accent instead of plain black"),
    "surface": (100, "Card surface strength (%)", 0, 250, "Cards", "How much cards, groups and notices stand out from the window"),
    "titleAlign": (0, "Title position", 0, 1, "Window", "Where the title sits in an app window's title bar (new windows)"),
    # ── v5 juice: storage slots, hero pictures, numbers, charts, content entrances, feedback ──
    "slotHoverGrow": (108, "Item grows on hover (%)", 100, 140, "Cards", "Pictures in storage slots grow a little under the mouse"),
    "slotShadow": (35, "Item shadow (%)", 0, 100, "Cards", "A soft shadow under pictures in slots, so they stand on the slot"),
    "slotPop": (1, "Ring pops on select", 0, 1, "Cards", "The selection ring bursts out and settles when a slot is picked"),
    "slotHop": (1, "Selected item hops", 0, 1, "Cards", "The picture in the selected slot bobs gently, like a picked-up item"),
    "slotHopPx": (3, "Hop height (px)", 1, 10, "Cards", "How high the selected item hops"),
    "slotHopMs": (900, "Hop length (ms)", 300, 2400, "Cards", "How long one hop takes"),
    "heroFloat": (1, "Hero pictures float", 0, 1, "Cards", "Big spotlight pictures drift slowly up and down"),
    "heroEnter": (1, "Hero glow swells in", 0, 1, "Cards", "A spotlight's glow grows in when a new picture is shown"),
    "staggerIn": (2, "Panel entrance", 0, 3, "Cards", "How a freshly shown detail panel arrives: at once, fading, rising piece by piece, or sliding in"),
    "staggerInMs": (300, "Panel entrance length (ms)", 0, 1000, "Cards", "How long each piece of a detail panel takes to arrive"),
    "swapSlide": (1, "Slide when paging", 0, 1, "Layout", "Paged content (boxes, pages of a grid) slides over in the direction you went"),
    "countUp": (1, "Numbers count up", 0, 1, "Progress", "Big stat numbers roll to their new value instead of jumping"),
    "countMs": (650, "Count-up length (ms)", 0, 2000, "Progress", "How long a number takes to roll to its new value"),
    "chartGrow": (1, "Charts grow in", 0, 1, "Progress", "Radar charts and stat bars grow out from zero when they appear"),
    "chartMs": (560, "Chart grow length (ms)", 0, 2000, "Progress", "How long charts take to grow in"),
    "shakeOnError": (1, "Shake on errors", 0, 1, "Messages", "A widget wobbles when an action on it fails"),
    "flashMs": (620, "Success flash (ms)", 0, 1500, "Messages", "How long a slot or card glows after something lands in it (0 = off)"),
}
for _k, (_d, _l, _lo, _hi, _g, _h) in EXTRA_TOKENS.items():
    DEFAULT_TOKENS[_k], TOKEN_INFO[_k], TOKEN_HELP[_k] = _d, (_l, _lo, _hi, _g), _h
TOKEN_INFO["titleAlign"] = (*TOKEN_INFO["titleAlign"], ["Left", "Centre"])
TOKEN_INFO["staggerIn"] = (*TOKEN_INFO["staggerIn"], ["None", "Fade", "Rise", "Slide in"])
# spacing tokens the density token scales (CSS and Kit.token both see the scaled value)
DENSITY_KEYS = ("pad", "gap", "rowPad", "rowMargin", "sidePad", "sideItemPad", "menuItemPad", "segPad", "chipPadX", "chipPadY",
                "btnPadX", "btnPadY", "tabPadX", "titleBarPad", "cardPadExtra")


def with_density(t):
    """`t` with the spacing tokens scaled by `density` (same dict when it is 100)."""
    k = t.get("density", 100) / 100.0
    if k == 1.0:
        return t
    return {**t, **{n: max(0, round(t[n] * k)) for n in DENSITY_KEYS if n in t}}
# behaviour settings per element (not looks): (default, label, min, max, element, help). Most are read when the event happens,
# so open windows follow live; the ones marked "(new windows)" are read when the widget is built.
BEHAVIOUR_TOKENS = {
    "followWallpaper": (1, "Adapt UI to wallpaper", 0, 1, "Everything", "Use the current wallpaper's colours for every GUI; off uses the colours saved in UI Studio"),
    "windowEsc": (0, "Close on Escape", 0, 1, "Window", "Pressing Escape closes the window (unless the app uses Escape itself)"),
    "btnDebounce": (0, "Ignore double clicks (ms)", 0, 1000, "Buttons", "A second click on the same button within this time is ignored (0 = off)"),
    "btnHandCursor": (0, "Hand cursor over buttons", 0, 1, "Buttons", "The mouse pointer becomes a hand over buttons"),
    "fieldSelectAll": (0, "Select all when focused", 0, 1, "Fields", "Clicking into a field selects its whole text, so typing replaces it"),
    "fieldClear": (0, "Clear button in fields (new windows)", 0, 1, "Fields", "A small x at the end of a field empties it"),
    "cardHandCursor": (0, "Hand cursor over clickable cards", 0, 1, "Cards", "The mouse pointer becomes a hand over cards you can press"),
    "rowSingleClick": (0, "Open items with a single click (new windows)", 0, 1, "Lists", "One click activates a list item instead of two"),
    "rowHandCursor": (0, "Hand cursor over rows", 0, 1, "Lists", "The mouse pointer becomes a hand over list rows"),
    "tabsWheel": (0, "Mouse wheel switches tabs", 0, 1, "Tabs", "Scrolling the wheel over the tabs moves to the next or previous one"),
    "sliderWheel": (1, "Mouse wheel moves sliders", 0, 1, "Sliders", "Scrolling over a slider changes it; off passes the scroll on to the page"),
    "overlayScroll": (1, "Scrollbars appear only when scrolling", 0, 1, "Sliders", "Thin scrollbars that fade away when not in use"),
    "kineticScroll": (1, "Kinetic scrolling (new windows)", 0, 1, "Sliders", "Touch and touchpad scrolling keeps gliding after you let go"),
    "bannerHideS": (0, "Hide banners after (s)", 0, 60, "Messages", "Banners disappear on their own after this many seconds (0 = stay)"),
    "toastHideS": (0, "Hide status line after (s)", 0, 60, "Messages", "The bottom status text clears itself after this many seconds (0 = stay)"),
    "tooltipDelay": (500, "Tooltip delay (ms)", 0, 2000, "Popups", "How long the mouse rests on something before its tooltip appears"),
    "focusVisible": (0, "Show the focus ring", 0, 2, "Focus", "When keyboard focus is drawn: only while using the keyboard, always, or never"),
    "codeWrap": (0, "Wrap long code lines (new windows)", 0, 1, "Code", "Long lines in code blocks wrap instead of running off the side"),
    "codeSelectable": (1, "Selectable code (new windows)", 0, 1, "Code", "Code blocks can be selected and copied with the mouse"),
}
for _k, (_d, _l, _lo, _hi, _g, _h) in BEHAVIOUR_TOKENS.items():
    DEFAULT_TOKENS[_k], TOKEN_INFO[_k], TOKEN_HELP[_k] = _d, (_l, _lo, _hi, _g), _h
_BS = ["Solid", "Dashed", "Dotted", "Double"]
_ENTER = ["None", "Fade", "Slide in", "Drop in", "Pop", "Grow wide", "Wave"]
_PAGE = ["None", "Crossfade", "Slide sideways", "Slide vertical", "Cover up", "Cover down", "Cover left", "Cover right", "Uncover up", "Uncover down",
         "Uncover left", "Uncover right", "Slide left", "Slide right", "Slide up", "Slide down"]
for _k, _names in (("rowEnter", _ENTER), ("cardEnter", _ENTER), ("closeStyle", ["Fade", "Shrink", "Drop", "Slide"]),
                   ("btnRippleStyle", ["Ring", "Flash", "Double ring", "Glow burst"]),
                   ("bannerAnim", ["None", "Fade", "Slide down", "Pop", "Bounce drop", "Grow"]),
                   ("pageTransition", _PAGE),
                   ("btnBorderStyle", _BS), ("cardBorderStyle", _BS), ("windowBorderStyle", _BS)):
    TOKEN_INFO[_k] = (*TOKEN_INFO[_k], _names)
TOKEN_INFO["motionBudget"] = (*TOKEN_INFO["motionBudget"], ["Auto", "Always", "Never"])
# the window manager's look (mango): `guikit.py mango --watch` turns these plus the palette into ~/.config/mango/guikit.conf,
# so window borders, gaps, blur, shadows and animations follow guikit like the apps do (see mango_conf below)
DESKTOP_TOKENS = {
    "wmSync": (1, "Window manager follows guikit", 0, 1, "Desktop", "Mango's borders, colours, gaps, blur, shadows and animations come from here"),
    "wmRadius": (20, "Window corner radius", 0, 40, "Desktop", "How round the corners of every window are"),
    "wmBorder": (2, "Window border width", 0, 8, "Desktop", "Thickness of the coloured line around windows (accent when focused)"),
    "wmNoBorderSingle": (0, "No border on a lone window", 0, 1, "Desktop", "A window alone on its screen gets no border"),
    "wmGapInner": (10, "Gap between windows", 0, 40, "Desktop", "Space between tiled windows"),
    "wmGapOuter": (18, "Gap to screen edge", 0, 60, "Desktop", "Space between the windows and the edge of the screen"),
    "wmUnfocused": (100, "Unfocused window opacity (%)", 50, 100, "Desktop", "See-through-ness of the windows you are not using"),
    "wmBlur": (1, "Blur behind windows", 0, 1, "Desktop", "See-through windows and panels blur what is behind them"),
    "wmBlurRadius": (10, "Blur strength", 1, 20, "Desktop", "How strongly the background is blurred"),
    "wmShadows": (1, "Window shadows", 0, 1, "Desktop", "A soft shadow under every window (coloured by the accent with Shadow tint)"),
    "wmShadowSize": (16, "Shadow size", 0, 40, "Desktop", "How far the shadow reaches out from the window"),
    "wmShadowAlpha": (22, "Shadow darkness (%)", 0, 100, "Desktop", "How dark the window shadow is"),
    "wmAnims": (1, "Window animations", 0, 1, "Desktop", "Windows animate when they open, close, move and switch tags (also off with All animations)"),
    "wmOpenStyle": (0, "Open / close animation", 0, 2, "Desktop", "How windows appear and disappear"),
    "wmOpenMs": (300, "Open duration (ms)", 50, 800, "Desktop", "How long a window takes to appear (scaled by Animation speed)"),
    "wmCloseMs": (200, "Close duration (ms)", 50, 800, "Desktop", "How long a window takes to disappear"),
    "wmMoveMs": (350, "Move duration (ms)", 50, 800, "Desktop", "How long windows take to slide to a new place"),
    "wmTagMs": (400, "Tag switch duration (ms)", 50, 800, "Desktop", "How long switching to another tag (workspace) takes"),
    "wmFocusMs": (250, "Focus fade (ms)", 50, 800, "Desktop", "How long the border colour takes to follow the focus"),
}
for _k, (_d, _l, _lo, _hi, _g, _h) in DESKTOP_TOKENS.items():
    DEFAULT_TOKENS[_k], TOKEN_INFO[_k], TOKEN_HELP[_k] = _d, (_l, _lo, _hi, _g), _h
TOKEN_INFO["wmOpenStyle"] = (*TOKEN_INFO["wmOpenStyle"], ["Zoom", "Slide", "Fade"])
TOKEN_INFO["iconStyle"] = (*TOKEN_INFO["iconStyle"], ["Theme default", "Symbolic (flat)", "Regular (colour)"])
TOKEN_INFO["focusVisible"] = (*TOKEN_INFO["focusVisible"], ["Only with keyboard", "Always", "Never"])
# hover/focus fade per element (hoverMs stays for everything else)
HOVER_TOKENS = {"btnHoverMs": ("Button", "Buttons"), "fieldHoverMs": ("Field", "Fields"), "cardHoverMs": ("Card", "Cards"),
                "rowHoverMs": ("Row", "Lists"), "tabHoverMs": ("Tab", "Tabs"), "sliderHoverMs": ("Slider / switch / scrollbar", "Sliders")}
for _k, (_n, _g) in HOVER_TOKENS.items():
    DEFAULT_TOKENS[_k] = DEFAULT_TOKENS["hoverMs"]
    TOKEN_INFO[_k] = (f"{_n} hover fade (ms)", 0, 600, _g)
    TOKEN_HELP[_k] = f"How fast the highlight fades in and out when the mouse reaches a {_n.lower()}"
TOKEN_HELP["hoverMs"] = "How fast other things (swatches, pages) fade on hover"
TOKEN_INFO["hoverMs"] = ("Other hover fades (ms)", 0, 600, "Everything")
# font weights are named steps, not a slider (a 5th element of (value, label) pairs makes ui-studio draw a dropdown)
WEIGHTS = [(300, "Light"), (400, "Regular"), (500, "Medium"), (600, "Semibold"), (700, "Bold"), (800, "Extra bold"), (900, "Black")]
for _k in ("headingWeight", "bodyWeight", "buttonWeight"):
    TOKEN_INFO[_k] = (*TOKEN_INFO[_k][:4], WEIGHTS)
# which element's page each token is edited on
_PAGES = {"Window": "radius border pad panelAlpha glass shadow borderStrength borderAccent hairline openAnim openStyle openRise openEase overshoot openMs hairlineMs",
          "Layout": "gap", "Buttons": "buttonRadius btnPadX btnPadY buttonWeight tonalStrength glow popMs",
          "Fields": "fieldRadius fieldInset", "Cards": "cardRadius gloss topLight flipMs", "Chips": "chipRadius chipBorder",
          "Icons": "iconSize", "Lists": "rowRadius rowPad rowMargin selectionAlpha hoverStrength rowBar hoverBar rowDividers cascadeMs staggerMs",
          "Focus": "focusRing focusGlow", "Text": "fontScale headingWeight bodyWeight textSpacing sectionSpacing sectionCaps",
          "Sliders": "controlSize troughHeight scrollbarWidth scrollbarOpacity",
          "Messages": "fadeMs slideMs", "Everything": "motionBudget anims animSpeed curve hoverAnim saturation brightness hueShift disabledOpacity"}
for _g, _ks in _PAGES.items():
    for _k in _ks.split():
        TOKEN_INFO[_k] = (*TOKEN_INFO[_k][:3], _g, *TOKEN_INFO[_k][4:])

# ── sound effects: a few short synthesised sounds, every parameter an int token (group "Sound" in ui-studio) ──
SFX_WAVES = ["Sine", "Soft", "Triangle", "Square", "Bell", "Tick"]
# event -> (label, pitch Hz, length ms, volume %, sweep in semitones over the sound, wave index, element it belongs to);
# token names are sfx<Event><Param>, and each sound is edited on its element's page in ui-studio
SFX_EVENTS = {
    "Click": ("Button click", 880, 45, 70, -3, 1, "Buttons"), "Hover": ("Hover over a button", 1200, 25, 35, 0, 0, "Buttons"),
    "Focus": ("Field focused", 1000, 35, 50, 2, 0, "Fields"), "Type": ("Typing in a field", 1400, 15, 30, 0, 5, "Fields"),
    "Card": ("Card pressed", 760, 60, 65, -4, 1, "Cards"),
    "Pick": ("Item picked", 820, 50, 60, 3, 2, "Lists"), "Row": ("Hover over a row", 1100, 20, 30, 0, 0, "Lists"),
    "Toggle": ("Switch toggled", 660, 70, 70, 5, 2, "Sliders"), "Slide": ("Slider moved", 900, 20, 40, 0, 0, "Sliders"),
    "Open": ("Window opens", 440, 180, 60, 7, 1, "Window"),
    "Tab": ("Tab or segment chosen", 760, 40, 60, 2, 2, "Tabs"), "Nav": ("Sidebar entry chosen", 700, 45, 55, 3, 1, "Sidebar"),
    "Menu": ("Menu item chosen", 900, 50, 60, 4, 1, "Popups"), "Popup": ("Menu or dialog opens", 520, 120, 50, 6, 1, "Popups"),
    "Ok": ("Success message", 700, 160, 70, 7, 4, "Messages"), "Bad": ("Error message", 220, 200, 50, -6, 3, "Messages"),
}
SFX_QUIET = ("Hover", "Row")    # only with the sfxHover switch on
SFX_PARAMS = (("Pitch", "pitch (Hz)", 100, 3000), ("Len", "length (ms)", 10, 800), ("Vol", "volume (%)", 0, 100),
              ("Sweep", "pitch slide (semitones)", -24, 24), ("Wave", "sound shape", 0, len(SFX_WAVES) - 1))
SFX_HELP = {"Pitch": "How high the sound is", "Len": "How long it lasts", "Vol": "Loudness of this sound only (0 = silent)",
            "Sweep": "Slides the pitch up (+) or down (-) over the sound", "Wave": "The timbre: soft and round, buzzy, bell-like or a click"}
DEFAULT_TOKENS.update(sfx=0, sfxVolume=80, sfxHover=0, sfxSoft=30)
TOKEN_INFO.update({"sfx": ("Sound effects", 0, 1, "Everything"), "sfxVolume": ("Master volume (%)", 0, 100, "Everything"),
                   "sfxHover": ("Sound on hover", 0, 1, "Everything"), "sfxSoft": ("Softness (%)", 0, 100, "Everything")})
TOKEN_HELP.update({"sfx": "Play short sounds for clicks, switches, messages and windows opening",
                   "sfxVolume": "Overall loudness of every sound effect",
                   "sfxHover": "Also tick softly when the mouse moves over buttons and rows",
                   "sfxSoft": "Rounds off the sharp edges of all sounds"})
for _ev, (_lab, *_d) in SFX_EVENTS.items():
    for (_pn, _pl, _lo, _hi), _dv in zip(SFX_PARAMS, _d[:5]):
        DEFAULT_TOKENS["sfx" + _ev + _pn] = _dv
        TOKEN_INFO["sfx" + _ev + _pn] = (f"Sound, {_lab.lower()}: {_pl}", _lo, _hi, _d[5], *([SFX_WAVES] if _pn == "Wave" else []))
        TOKEN_HELP["sfx" + _ev + _pn] = SFX_HELP[_pn]


def sfx_file(ev, t):
    """The cached .wav for event `ev` ('Click', ...) under tokens `t`; synthesised on first use (22 kHz mono, no dependencies)."""
    import hashlib, math, random, struct, wave
    pitch, ms, vol, sweep, shape = (t.get("sfx" + ev + p[0], DEFAULT_TOKENS["sfx" + ev + p[0]]) for p in SFX_PARAMS)
    soft, master = t.get("sfxSoft", 30), t.get("sfxVolume", 60)
    amp = max(0.0, min(1.0, master / 100 * vol / 100)) * 0.95     # 100% x 100% = nearly full scale
    key = hashlib.md5(repr(("v2", pitch, ms, round(amp, 3), sweep, shape, soft)).encode()).hexdigest()[:16]
    d = os.path.join(os.path.expanduser("~/.cache"), "guikit-sfx")
    path = os.path.join(d, key + ".wav")
    if os.path.exists(path) or amp <= 0:
        return path if amp > 0 else None
    sr, n = 22050, max(int(22050 * ms / 1000), 8)
    rnd, ph, lp, noise_lp, out = random.Random(7), 0.0, 0.0, 0.0, []
    a = 1.0 - 0.9 * soft / 100
    for i in range(n):
        f = pitch * 2 ** (sweep / 12 * i / n)
        ph += 2 * math.pi * f / sr
        sn = math.sin(ph)
        if shape == 0:
            x = sn
        elif shape == 1:
            x = (sn + 0.25 * math.sin(2 * ph)) / 1.25
        elif shape == 2:
            x = 2 / math.pi * math.asin(sn)
        elif shape == 3:
            x = 0.6 if sn >= 0 else -0.6
        elif shape == 4:
            x = (sn + 0.5 * math.sin(2.76 * ph) + 0.25 * math.sin(5.4 * ph)) / 1.75
        else:
            noise_lp += min(1.0, 2 * math.pi * f / sr) * (rnd.uniform(-1, 1) - noise_lp)
            x = noise_lp * 2.5
        env = min(1.0, i / 44) * math.exp(-5.0 * i / n)
        lp += a * (x * env - lp)
        out.append(lp)
    peak = max(max(map(abs, out)), 1e-6)       # normalise first, so quiet shapes (soft, tick) are as loud as the rest at equal volume
    out = [int(v / peak * amp * 32767) for v in out]
    os.makedirs(d, exist_ok=True)
    with wave.open(path + ".tmp", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(struct.pack(f"<{len(out)}h", *out))
    os.replace(path + ".tmp", path)
    return path


LOCAL_FILE = os.path.join(THEME_DIR, "ui.local.json")


def _json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _mtime(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


def base_font():
    return _json(os.path.join(THEME_DIR, "colors.json")).get("font", {}).get("ui") or "Inter"


def mono_font():
    """(family, size) of the theme's monospace font, for terminals and code views."""
    f = _json(os.path.join(THEME_DIR, "colors.json")).get("font", {})
    return f.get("mono") or "monospace", int(f.get("size") or 11)


ANSI_NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")


def load_ansi(c=None):
    """The 16 terminal colours (rrggbb, black..white then the bright ones) from tui.json's "ansi", for a Vte or
    similar; missing ones fall back to palette roles of `c` (load_colors() when None)."""
    c = c or load_colors()
    a = {k: v.lstrip("#") for k, v in _json(os.path.join(THEME_DIR, "tui.json")).get("ansi", {}).items()}
    base = dict(black=c["border"], red=c["error"], green=c["ok"], yellow=c["warn"], blue=c["link"], magenta=c["match"],
                cyan=c["teal"], white=c["sub"])
    low = [a.get(n) or base[n] for n in ANSI_NAMES]
    high = [a.get("bright" + n.capitalize()) or low[i] for i, n in enumerate(ANSI_NAMES)]
    high[7] = a.get("brightWhite") or c["fg"]
    return low + high


def installed_fonts():
    """Sorted family names fontconfig knows (first name of each entry)."""
    code, out = sh("fc-list", ":", "family")
    return sorted({ln.split(",")[0].strip() for ln in out.splitlines() if ln.strip()}) if code == 0 else []


def installed_icon_themes():
    """Names of the icon themes found on this machine (a directory with an index.theme that lists icon Directories)."""
    dirs = [os.path.expanduser("~/.local/share/icons"), os.path.expanduser("~/.icons"), "/run/current-system/sw/share/icons",
            *[os.path.join(d, "icons") for d in os.environ.get("XDG_DATA_DIRS", "").split(":") if d]]
    out = set()
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            try:
                with open(os.path.join(d, n, "index.theme"), errors="ignore") as f:
                    head = f.read(20000)
            except OSError:
                continue
            if "Directories=" in head and "Hidden=true" not in head and n != "hicolor":
                out.add(n)
    return sorted(out, key=str.lower)


def load_colors():
    c = dict(DEFAULT_COLORS)
    c.update({k: v.lstrip("#") for k, v in _json(os.path.join(THEME_DIR, "tui.json")).get("colors", {}).items() if isinstance(v, str)})
    # wallpaper-theme rewrites tui.json on every wallpaper change; saved colours would pin the UI to an old wallpaper.
    if not load_tokens().get("followWallpaper", 1):
        c.update({k: v.lstrip("#") for k, v in _json(LOCAL_FILE).get("colors", {}).items() if isinstance(v, str)})
    return c


def load_tokens():
    t = dict(DEFAULT_TOKENS)
    for path in (os.path.join(THEME_DIR, "ui.json"), LOCAL_FILE):
        t.update({k: v for k, v in _json(path).items() if isinstance(v, (int, float)) and not isinstance(v, bool)})
    return t


def bg(fn, done=None):
    """Run fn() on a worker thread; done(result) is called on the UI thread afterwards."""
    import threading

    def work():
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001 - a failed helper must not kill the window
            res = e
        if done:
            GLib.idle_add(lambda: (done(res), False)[1])
    threading.Thread(target=work, daemon=True).start()


def sh(*args, timeout=15, env=None):
    """Run a command; returns (exit code, combined output). Never raises."""
    import subprocess
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=timeout, env=env,
                           stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


WATCH_SKIP = {".git", "node_modules", "result", "__pycache__", ".direnv", "target", ".venv", ".cache"}


class _Handle:
    """What watch() / stream() / jsonl_socket() return: .cancel() stops it, `.alive` tells whether it still runs."""

    def __init__(self, cancel):
        self._cancel, self.alive = cancel, True

    def cancel(self):
        if self.alive:
            self.alive = False
            self._cancel()


def watch(path, cb, debounce_ms=300, recursive=False, skip=WATCH_SKIP):
    """Call cb(paths) on the UI thread when the file or directory `path` changes: changes are collected for
    `debounce_ms` after the first one and handed over as one set of paths. recursive=True watches subdirectories
    too (new ones included, names in `skip` left out). Uses Gio file monitors (inotify), so it costs nothing while
    quiet. Returns a handle with .cancel()."""
    from gi.repository import Gio
    mons, pending, tid = {}, set(), [0]
    noise = (Gio.FileMonitorEvent.ATTRIBUTE_CHANGED, Gio.FileMonitorEvent.PRE_UNMOUNT, Gio.FileMonitorEvent.UNMOUNTED)

    def fire():
        tid[0] = 0
        got = set(pending)
        pending.clear()
        if h.alive and got:
            cb(got)
        return False

    def changed(_m, f, other, ev):
        if not h.alive or ev in noise:
            return
        p = f.get_path()
        if recursive and ev in (Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.MOVED_IN) and p and os.path.isdir(p):
            add(p)
        pending.update(x for x in (p, other.get_path() if other else None) if x)
        if not tid[0]:
            tid[0] = GLib.timeout_add(max(1, debounce_ms), fire)

    def add(d):
        if d in mons or len(mons) > 4000:
            return
        try:
            m = Gio.File.new_for_path(d).monitor(Gio.FileMonitorFlags.WATCH_MOVES, None)
        except GLib.Error:
            return
        m.connect("changed", changed)
        mons[d] = m
        if recursive and os.path.isdir(d):
            try:
                subs = [e.path for e in os.scandir(d) if e.is_dir(follow_symlinks=False) and e.name not in skip]
            except OSError:
                subs = []
            for s in subs:
                add(s)

    def cancel():
        for m in mons.values():
            m.cancel()
        mons.clear()
        if tid[0]:
            GLib.source_remove(tid[0])
    h = _Handle(cancel)
    add(os.path.abspath(path))
    h.paths = mons
    return h


def stream(argv, on_line, on_exit=None, cwd=None, env=None, stdin=False):
    """Run argv without blocking: on_line(text) for every line of output (stdout and stderr together, newline
    stripped), then on_exit(code), both on the UI thread. `env` replaces the environment (pass {**os.environ, ...}
    to extend it). Returns a handle: .write(text) (with stdin=True), .cancel() (SIGTERM), .pid."""
    from gi.repository import Gio
    flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
    if stdin:
        flags |= Gio.SubprocessFlags.STDIN_PIPE
    launcher = Gio.SubprocessLauncher.new(flags)
    if cwd:
        launcher.set_cwd(str(cwd))
    if env is not None:
        launcher.set_environ([f"{k}={v}" for k, v in env.items()])
    try:
        proc = launcher.spawnv([str(a) for a in argv])
    except GLib.Error as e:
        msg = f"{argv[0]}: {e.message}"
        h = _Handle(lambda: None)
        h.alive, h.pid, h.write = False, None, lambda _t: None
        GLib.idle_add(lambda: (on_line(msg), on_exit and on_exit(127), False)[2])
        return h
    data = Gio.DataInputStream.new(proc.get_stdout_pipe())

    def finished(p, res):
        try:
            p.wait_finish(res)
        except GLib.Error:
            pass
        h.alive = False
        if on_exit:
            on_exit(p.get_exit_status() if p.get_if_exited() else 128 + (p.get_term_sig() if p.get_if_signaled() else 0))

    def got(s, res):
        # read_line_finish_utf8: None at end of output. (read_line_finish's bytes come back as b"" at the
        # end with this PyGObject, the same as an empty line, so a reader on it never stopped: 100% CPU and
        # on_exit never called.) Invalid UTF-8 raises; fall back to reading the raw bytes then.
        try:
            line, _n = s.read_line_finish_utf8(res)
        except GLib.Error as e:
            # a line that isn't valid UTF-8 is skipped, not taken for the end of the output
            line = "" if "utf-8" in (e.message or "").lower() or "invalid" in (e.message or "").lower() else None
        except UnicodeDecodeError:
            line = ""
        if line is None:
            proc.wait_async(None, finished)
            return
        on_line(line.rstrip("\r"))
        s.read_line_async(GLib.PRIORITY_DEFAULT, None, got)

    def write(text):
        if stdin and h.alive:
            proc.get_stdin_pipe().write_all(text.encode() if isinstance(text, str) else text, None)
    h = _Handle(lambda: proc.send_signal(15))
    h.pid, h.write, h.proc = proc.get_identifier(), write, proc
    data.read_line_async(GLib.PRIORITY_DEFAULT, None, got)
    return h


def jsonl_socket(path, on_msg, on_open=None, on_close=None, reconnect_ms=2000):
    """A client for a Unix socket speaking one JSON object per line: on_msg(obj) for each line that arrives,
    on_open() after every (re)connect (subscribe there), on_close() when it drops; it reconnects every
    `reconnect_ms` (0 = never). .send(obj) writes one line (dropped while disconnected, so resend in on_open).
    .connected; .cancel() closes it for good."""
    from gi.repository import Gio
    st = {"conn": None, "out": None, "tid": 0}

    def retry():
        st["tid"] = 0
        connect()
        return False

    def dropped():
        was = st["conn"] is not None
        if was:
            try:
                st["conn"].close(None)
            except GLib.Error:
                pass
        st["conn"] = st["out"] = None
        h.connected = False
        if was and on_close:
            on_close()
        if h.alive and reconnect_ms and not st["tid"]:
            st["tid"] = GLib.timeout_add(reconnect_ms, retry)

    def got(s, res, conn):
        if conn is not st["conn"]:
            return
        # read_line_finish_utf8, not read_line_finish: the latter gives b"" at the end of the stream (see stream()),
        # so a closed socket was never noticed: the reader spun at 100% CPU and never reconnected.
        try:
            line, _n = s.read_line_finish_utf8(res)
        except GLib.Error as e:
            line = "" if "utf-8" in (e.message or "").lower() or "invalid" in (e.message or "").lower() else None
        except UnicodeDecodeError:
            line = ""
        if line is None:
            dropped()
            return
        try:
            obj = json.loads(line) if line.strip() else None
        except ValueError:
            obj = None
        if obj is not None:
            try:
                on_msg(obj)
            except Exception:  # noqa: BLE001 - a broken handler must not stop the stream
                traceback.print_exc()
        if conn is st["conn"]:
            s.read_line_async(GLib.PRIORITY_DEFAULT, None, got, conn)

    def done(client, res):
        try:
            conn = client.connect_finish(res)
        except GLib.Error:
            if h.alive and reconnect_ms and not st["tid"]:
                st["tid"] = GLib.timeout_add(reconnect_ms, retry)
            return
        if not h.alive:
            conn.close(None)
            return
        st["conn"], st["out"] = conn, conn.get_output_stream()
        h.connected = True
        if on_open:
            on_open()
        Gio.DataInputStream.new(conn.get_input_stream()).read_line_async(GLib.PRIORITY_DEFAULT, None, got, conn)

    def connect():
        if h.alive and st["conn"] is None:
            Gio.SocketClient.new().connect_async(Gio.UnixSocketAddress.new(str(path)), None, done)

    def send(obj):
        if st["out"] is None:
            return False
        try:
            st["out"].write_all((json.dumps(obj) + "\n").encode(), None)
            return True
        except GLib.Error:
            dropped()
            return False

    def cancel():
        if st["tid"]:
            GLib.source_remove(st["tid"])
        if st["conn"] is not None:
            try:
                st["conn"].close(None)
            except GLib.Error:
                pass
        st["conn"] = st["out"] = None
    h = _Handle(cancel)
    h.connected, h.send = False, send
    connect()
    return h


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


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
    return GLib.markup_escape_text(s)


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
    for i, ch in enumerate(text):
        m = i in pos
        if m != on:
            if run:
                chunk = esc("".join(run))
                out.append(f'<span foreground="{color}" weight="bold">{chunk}</span>' if on else chunk)
            run, on = [], m
        run.append(ch)
    if run:
        chunk = esc("".join(run))
        out.append(f'<span foreground="{color}" weight="bold">{chunk}</span>' if on else chunk)
    return "".join(out)


def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{int(n)} B" if unit == "B" else f"{n:.1f} {unit}" if n < 100 else f"{n:.0f} {unit}"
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
    return time.strftime("%d %b" if lt.tm_year == time.localtime(now).tm_year else "%d %b %Y", lt)


def accel(spec):
    """'ctrl+shift+n' -> (keyval, modifier mask)."""
    parts = spec.lower().split("+")
    mods = 0
    for m in parts[:-1]:
        mods |= {"ctrl": Gdk.ModifierType.CONTROL_MASK, "shift": Gdk.ModifierType.SHIFT_MASK,
                 "alt": Gdk.ModifierType.MOD1_MASK, "super": Gdk.ModifierType.SUPER_MASK}[m]
    key = parts[-1]
    kv = Gdk.keyval_from_name({"esc": "Escape", "enter": "Return", "del": "Delete", "space": "space",
                               "backspace": "BackSpace", "left": "Left", "right": "Right", "up": "Up", "down": "Down",
                               "tab": "Tab", "home": "Home", "end": "End", "pgup": "Page_Up", "pgdn": "Page_Down"}.get(key, key))
    return kv, mods


def ease_in_out(x):
    return 3 * x * x - 2 * x * x * x


def ease_back(over):
    k = 1.70158 * over / 40.0

    def f(x):
        x = x - 1
        return 1 + (k + 1) * x ** 3 + k * x ** 2
    return f


def ease_elastic(x):
    x = max(0.0, min(1.0, x))
    return x if x in (0.0, 1.0) else 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi / 3)) + 1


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
    return ((2 * x) ** 2 * ((c + 1) * 2 * x - c)) / 2 if x < 0.5 else ((2 * x - 2) ** 2 * ((c + 1) * (x * 2 - 2) + c) + 2) / 2


def ease_anticipate(x):
    """Pulls back a little first, then springs forward."""
    x = max(0.0, min(1.0, x))
    if x < 0.3:
        return -0.18 * math.sin(x / 0.3 * math.pi / 2)
    return -0.18 + 1.18 * ease_out_q((x - 0.3) / 0.7)


def ease_out_q(x):
    return 1 - (1 - max(0.0, min(1.0, x))) ** 3


def ease_for(t):
    """The easing function chosen by the openEase token."""
    return [lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 4, lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3,
            ease_back(t["overshoot"]), lambda x: x, ease_in_out, ease_elastic, ease_bounce, ease_spring, ease_sine, ease_expo, ease_back_inout,
            ease_anticipate][int(t["openEase"]) % 12]


def grade(c, t):
    """Colour grade of the whole palette: saturation / brightness / hue shift tokens (no-op at 100/100/0)."""
    sat, bri, hue = t["saturation"] / 100.0, t["brightness"] / 100.0, t["hueShift"] / 360.0
    con = t.get("contrast", 0) / 100.0
    if con and "bg" in c:                                 # text/border roles move away from (or towards) the background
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


def scope_css(css, prefix):
    """Restrict a flat stylesheet to descendants of `prefix` (a selector), so one window can carry its own look
    (ui-studio: its chrome and its preview each get their own tokens). Root `window.guikit` rules are dropped."""
    import re
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    frames = re.compile(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*\s*\}")
    out = frames.findall(css)                                  # @keyframes are global names: kept as they are
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", frames.sub("", css)):
        sels = [x.strip() for x in m.group(1).split(",") if x.strip() and not x.strip().startswith("window.guikit")]
        if sels:
            out.append(", ".join(f"{prefix} {x}" for x in sels) + " {" + m.group(2) + "}")
    return "\n".join(out)


# Per-element colours: an element can override any palette role for its own widgets. The override stylesheet is
# the normal one generated with the element's palette, cut down to the selectors that belong to that element.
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


def full_css(c, t, font, ec=None):
    return css_for(c, t, font) + "\n" + element_css(c, t, font, ec)


CURVES = ["cubic-bezier(0.34, 0.8, 0.34, 1)", "ease-out", "linear", "ease-in-out"]


_BORDER_STYLES = ("solid", "dashed", "dotted", "double")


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


def css_for(c, t, font):
    t = with_density(t)
    out = _css_base(c, t, font) + extras_css(c, t) + juice_css(c, t)
    if t.get("shadowTint"):                              # shadows coloured by the accent
        import re
        tint = "mix(black, #%s, %.2f)" % (c["accent"], t["shadowTint"] / 100 * 0.6)
        out = re.sub(r"box-shadow:[^;}]*", lambda m: m.group(0).replace("alpha(black,", "alpha(%s," % tint), out)
    return out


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


class Kit:
    """Per-program handle on the shared style: tokens, palette, live reload and animation helpers."""

    def __init__(self, app_class):
        Gdk.set_program_class(app_class)
        GLib.set_prgname(app_class)
        self.t = load_tokens()
        self.c = grade(load_colors(), self.t)
        self.ec = load_element_colors()
        self.font = self._font()
        self.sig = self._sig()
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.listeners = []
        self.sfx_scope = None       # fn(widget) -> tokens for widgets that should sound under other tokens (ui-studio's preview)
        self._sfx_procs, self._sfx_last = [], {}
        self._enter_n, self._enter_reset = 0, 0
        self._lite_until, self._ft_last, self._late = 0, 0, []
        import weakref
        self._stacks = weakref.WeakSet()
        self._apply()
        GLib.timeout_add(700, self._watch)

    # ── tokens / palette ─────────────────────────────────────────────────
    @staticmethod
    def _font():
        """The UI font: a live "font" edit in ui.local.json (ui-studio), else the installed theme's."""
        live = _json(LOCAL_FILE).get("font")
        return live if isinstance(live, str) and live else base_font()

    def _sig(self):
        return tuple(_mtime(os.path.join(THEME_DIR, n)) for n in ("tui.json", "ui.json", "ui.local.json", "colors.json", "ui-colors.json"))

    def _apply(self):
        self.provider.load_from_data(full_css(self.c, self.t, self.font, self.ec).encode())
        st = Gtk.Settings.get_default()
        if not hasattr(self, "_sys_icons"):
            self._sys_icons = st.get_property("gtk-icon-theme-name")
        live_icons = _json(LOCAL_FILE).get("iconTheme")      # ui-studio's live pick; without one the system's theme applies again
        want = live_icons if isinstance(live_icons, str) and live_icons else self._sys_icons
        if st.get_property("gtk-icon-theme-name") != want:
            st.set_property("gtk-icon-theme-name", want)
        for name, val in (("gtk-tooltip-timeout", int(self.t["tooltipDelay"])), ("gtk-overlay-scrolling", bool(self.t["overlayScroll"])),
                          ("gtk-visible-focus", ("automatic", "always", "never")[int(self.t["focusVisible"]) % 3])):
            try:
                st.set_property(name, val)
            except (TypeError, ValueError):
                pass    # an older GTK without the setting: the behaviour stays at its default

    def _watch(self):
        # Any exception escaping here would make GLib drop this timeout and end live reload for good.
        try:
            s = self._sig()
            if s != self.sig:
                self.sig = s
                self.t, self.font = load_tokens(), self._font()
                self.c = grade(load_colors(), self.t)
                self.ec = load_element_colors()
                self._apply()
                for st in list(self._stacks):
                    self.apply_stack(st)
                for fn in list(self.listeners):
                    try:
                        fn(self)
                    except Exception:  # noqa: BLE001 - one broken listener must not stop the others
                        traceback.print_exc()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        return True

    def on_change(self, fn, widget=None):
        """Call fn(kit) whenever palette or tokens changed on disk (apps redraw custom drawing here).
        With a `widget` the listener goes away when that widget is destroyed (otherwise it, and all it holds, lives forever)."""
        self.listeners.append(fn)
        if widget is not None:
            widget.connect("destroy", lambda _w: fn in self.listeners and self.listeners.remove(fn))

    def token(self, name):
        v = self.t.get(name, DEFAULT_TOKENS.get(name))
        return max(0, round(v * self.t.get("density", 100) / 100)) if name in DENSITY_KEYS else v

    def rgb(self, role):
        return rgb(self.c.get(role, DEFAULT_COLORS.get(role, "ffffff")))

    def readable(self, backdrop, prefer="fg", ratio=4.5, roles=("fg", "bg", "onAccent", "sub")):
        """Text over a picture (wallpaper, cover art): the role to draw in on a backdrop of relative luminance
        `backdrop` (guikit.luminance of the sampled pixels). `prefer` if it reaches the WCAG `ratio` there, else
        whichever of `roles` contrasts most. Returns (role, shadow_role): the shadow is the role at the other end."""
        lums = {r: luminance(self.rgb(r)) for r in dict.fromkeys((prefer,) + tuple(roles))}
        best = prefer if contrast(lums[prefer], backdrop) >= ratio else max(lums, key=lambda r: contrast(lums[r], backdrop))
        shadow = max(lums, key=lambda r: contrast(lums[r], lums[best]))
        return best, shadow

    # ── juice: tokens per widget, ripple, entrances, banner motion, page transitions ─────────
    def tok(self, widget, name):
        """A token as the widget sees it: ui-studio's preview widgets read the edited tokens, everything else the live ones."""
        t = self.sfx_scope(widget) if widget is not None and self.sfx_scope else None
        return (t or self.t)[name]

    def ripple(self, w, token="btnRipple"):
        """A burst of accent colour from the widget (strength from `token`, shape from btnRippleStyle): ring, flash, double ring or glow."""
        strength = self.tok(w, token)
        if not strength or not self.t["anims"] or self.lite():
            return
        prov = getattr(w, "_gk_rpv", None)
        if prov is None:
            prov = w._gk_rpv = Gtk.CssProvider()
            w.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        ac, style, k = self.c["accent"], int(self.tok(w, "btnRippleStyle")), strength / 100

        def paint(v):
            fade = 1 - v
            if style == 1:        # flash: the whole widget lights up and fades
                css = f"* {{ background-image: none; background-color: alpha(#{ac}, {k * 0.55 * fade:.3f}); }}"
            elif style == 2:      # double ring
                css = (f"* {{ box-shadow: 0 0 0 {v * 12:.1f}px alpha(#{ac}, {k * 0.45 * fade:.3f}), "
                       f"0 0 0 {max(v - 0.2, 0) * 24:.1f}px alpha(#{ac}, {k * 0.3 * max(1 - v * 1.2, 0):.3f}); }}")
            elif style == 3:      # glow burst
                css = f"* {{ box-shadow: 0 0 {v * 26:.1f}px {v * 6:.1f}px alpha(#{ac}, {k * 0.7 * fade:.3f}); }}"
            else:
                css = f"* {{ box-shadow: 0 0 0 {v * 14:.1f}px alpha(#{ac}, {k * 0.5 * fade:.3f}); }}"
            prov.load_from_data(css.encode())
        self.tween(w, 0.0, 1.0, max(self.tok(w, "popMs"), 60) * 3, paint, done=lambda: prov.load_from_data(b""), key="_gk_rp", min_dt=32)

    @staticmethod
    def _rest_margins(w):
        """The (top, start, end) margins a motion moves w away from and back to: the app's own, saved while any motion
        runs, so a motion that starts mid-way through another one doesn't take the shifted margins for the rest pose."""
        m = getattr(w, "_gk_m0", None)
        if m is None:
            m = w._gk_m0 = (w.get_margin_top(), w.get_margin_start(), w.get_margin_end())
        return m

    @staticmethod
    def _restore_margins(w, m0):
        w.set_margin_top(m0[0])
        w.set_margin_start(m0[1])
        w.set_margin_end(m0[2])
        w._gk_m0 = None

    def row_enter(self, w, style_key="rowEnter", ms_key="rowEnterMs"):
        """Make a freshly built row / card arrive with the entrance style, one after another (the first 24 of a burst)."""
        style = int(self.t[style_key])
        if not style or not self.t["anims"] or self.t[ms_key] <= 0:
            return
        idx = self._enter_n
        self._enter_n += 1
        if self._enter_reset:
            GLib.source_remove(self._enter_reset)
        self._enter_reset = GLib.timeout_add(120, lambda: (setattr(self, "_enter_n", 0), setattr(self, "_enter_reset", 0), False)[2])
        if idx >= 24:
            return
        delay = int(idx * self.ms(self.t["staggerMs"]))
        w.set_opacity(0.0)
        ease = ease_elastic if style in (4, 6) else ease_out
        lite = self.lite()

        def start():
            m0 = self._rest_margins(w)

            def apply(v):
                w.set_opacity(max(0.0, min(1.0, v * 1.5)))
                if lite:
                    return
                d = max(0, int(16 * (1 - v)))
                if style in (2, 4, 6):
                    w.set_margin_start(m0[1] + d)
                if style in (3, 6):
                    w.set_margin_top(m0[0] + d)
                if style == 5:
                    w.set_margin_start(m0[1] + d * 3)
                    w.set_margin_end(m0[2] + d * 3)
            self.tween(w, 0.0, 1.0, self.t[ms_key], apply, ease=ease, key="_gk_re",
                       done=lambda: (self._restore_margins(w, m0), w.set_opacity(1.0)))
            return False
        hid = []
        hid.append(w.connect("map", lambda _w: (w.disconnect(hid[0]), GLib.timeout_add(delay, start))[0] and None))

    def banner_motion(self, lb, kind):
        """Animate a banner that was just shown (bannerAnim), wobble it for errors (bannerShake) and pulse warnings (bannerPulse)."""
        style = int(self.tok(lb, "bannerAnim"))
        lite = self.lite()
        moving = (self.t["anims"] and style) or (kind == "bad" and self.t["anims"] and not lite and self.tok(lb, "bannerShake"))
        m0 = self._rest_margins(lb) if moving else None     # the app's own margins (habitsui pads its banner): back to them, not 0
        if self.t["anims"] and style:
            ease = {3: ease_elastic, 4: ease_bounce}.get(style, ease_out)
            ms = self.tok(lb, "fadeMs" if style in (1, 5) else "slideMs")

            def apply(v):
                lb.set_opacity(max(0.0, min(1.0, v * 1.4)))
                if lite:
                    return
                lb.set_margin_top(m0[0] + (0 if style in (1, 5) else max(0, int((24 if style == 4 else 14) * (1 - v)))))
                if style == 5:
                    d = max(0, int(40 * (1 - v)))
                    lb.set_margin_start(m0[1] + d)
                    lb.set_margin_end(m0[2] + d)
            self.tween(lb, 0.0, 1.0, ms, apply, ease=ease, key="_gk_bm",
                       done=lambda: (self._restore_margins(lb, m0), lb.set_opacity(1.0)))
        if kind == "bad" and self.t["anims"] and not lite and self.tok(lb, "bannerShake"):
            def shake(v):
                off = 10 * math.exp(-4 * v) * math.sin(v * 6 * math.pi)
                lb.set_margin_start(m0[1] + max(0, int(off)))
                lb.set_margin_end(m0[2] + max(0, int(-off)))
            self.tween(lb, 0.0, 1.0, 520, shake, done=lambda: self._restore_margins(lb, m0), ease=lambda x: x, key="_gk_bs")
        if kind in ("warn", "bad") and self.t["anims"] and not lite and self.tok(lb, "bannerPulse"):
            prov = getattr(lb, "_gk_pulse", None)
            if prov is None:
                prov = lb._gk_pulse = Gtk.CssProvider()
                lb.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
            col = self.c["error" if kind == "bad" else "warn"]
            self.tween(lb, 0.0, 1.0, 1300, lambda v: prov.load_from_data(
                f"* {{ box-shadow: 0 0 {4 + 14 * math.sin(v * 3 * math.pi) ** 2:.1f}px alpha(#{col}, {0.75 * math.sin(v * 3 * math.pi) ** 2:.3f}); }}".encode()),
                done=lambda: prov.load_from_data(b""), ease=lambda x: x, key="_gk_bp", min_dt=40)

    def stagger(self, widgets, style=None):
        """Bring freshly built pieces (the children of a detail panel) in one after another: fade, rise or slide in,
        per the staggerIn / staggerInMs / staggerMs tokens. Pass a container to animate its children."""
        if isinstance(widgets, Gtk.Container):
            widgets = widgets.get_children()
        style = int(self.t["staggerIn"]) if style is None else style
        dur = self.t["staggerInMs"]
        if not style or not self.t["anims"] or self.ms(dur) <= 0:
            return
        lite = self.lite()
        step = self.ms(max(self.t["staggerMs"], 18) * 1.6)
        for i, w in enumerate(widgets[:14]):
            w.set_opacity(0.0)
            m0 = self._rest_margins(w)

            def apply(v, w=w, m0=m0):
                w.set_opacity(max(0.0, min(1.0, v * 1.3)))
                if lite or style == 1:
                    return
                d = int(14 * (1 - v))
                if style == 2:
                    w.set_margin_top(m0[0] + d)
                else:
                    w.set_margin_start(m0[1] + d * 2)

            def start(w=w, m0=m0, apply=apply):
                self.tween(w, 0.0, 1.0, dur, apply, key="_gk_st",
                           done=lambda: (w.set_opacity(1.0), self._restore_margins(w, m0)))
                return False
            GLib.timeout_add(int(i * step), start) if i else start()

    def swapper(self):
        """A holder for paged content (a storage box, a page of results): `.put(widget, direction)` slides the new
        content in from the right (+1) or the left (-1), crossfades for 0, per the swapSlide / slideMs tokens. The old
        child is dropped once the move is over."""
        st = Gtk.Stack()
        st.set_hhomogeneous(False)
        st.set_vhomogeneous(False)
        st.set_interpolate_size(True)
        n = [0]

        def put(widget, direction=0):
            old = st.get_visible_child()
            n[0] += 1
            widget.show_all()
            st.add_named(widget, f"p{n[0]}")
            ms = int(self.ms(self.t["slideMs"])) if self.t["swapSlide"] and old is not None and not self.lite() else 0
            T = Gtk.StackTransitionType
            st.set_transition_type(T.NONE if not ms else T.SLIDE_LEFT if direction > 0 else T.SLIDE_RIGHT if direction < 0 else T.CROSSFADE)
            st.set_transition_duration(ms)
            st.set_visible_child(widget)
            if old is not None:
                GLib.timeout_add(ms + 40, lambda: (old.get_parent() is st and st.remove(old), False)[1])
        st.put = put
        return st

    def shake(self, w):
        """Wobble a widget sideways (a refused action, a wrong answer). shakeOnError token."""
        if not (self.t["anims"] and self.t["shakeOnError"]) or self.lite():
            return
        m0 = self._rest_margins(w)

        def apply(v):
            off = int(9 * math.exp(-4 * v) * math.sin(v * 6 * math.pi))
            w.set_margin_start(m0[1] + max(0, off))
            w.set_margin_end(m0[2] + max(0, -off))
        self.tween(w, 0.0, 1.0, 480, apply, ease=lambda x: x, key="_gk_sh", done=lambda: self._restore_margins(w, m0))

    def flash(self, w, role="ok"):
        """A glow in a palette role that swells and fades on the widget: something just landed here (flashMs token)."""
        if not self.t["anims"] or self.t["flashMs"] <= 0:
            return
        prov = getattr(w, "_gk_flp", None)      # not "_gk_fl": that attribute is the tween's generation counter below
        if prov is None:
            prov = w._gk_flp = Gtk.CssProvider()
            w.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 3)
        col = self.c.get(role, self.c["accent"])

        def paint(v):
            k = math.sin(min(v * 1.6, 1.0) * math.pi / 2) * (1 - v) ** 0.7
            prov.load_from_data((f"* {{ background-color: alpha(#{col}, {0.28 * k:.3f}); border-color: alpha(#{col}, {0.9 * k:.3f}); "
                                 f"box-shadow: 0 0 0 {2 + 5 * v:.1f}px alpha(#{col}, {0.4 * k:.3f}), 0 0 {18 * k:.1f}px alpha(#{col}, {0.5 * k:.3f}); }}").encode())
        self.tween(w, 0.0, 1.0, self.t["flashMs"], paint, ease=lambda x: x, key="_gk_fl", min_dt=30,
                   done=lambda: prov.load_from_data(b""))

    def count_to(self, label, value, fmt="{:d}"):
        """Roll a label's number to `value` (countUp / countMs tokens); text that is not a whole number is just set."""
        import re
        try:
            new = int(value)
            old = int(re.sub(r"[^\d-]", "", label.get_text()) or 0)
        except (TypeError, ValueError):
            label.set_text(str(value))
            return
        if not self.t["countUp"] or not self.t["anims"] or old == new or self.ms(self.t["countMs"]) <= 0:
            label.set_text(fmt.format(new))
            return
        self.tween(label, float(old), float(new), self.t["countMs"], lambda v: label.set_text(fmt.format(int(round(v)))),
                   ease=ease_out_q, key="_gk_cu", min_dt=24)

    def _close_anim(self, win):
        """Fade/move the window out before it goes (closeAnim). Apps that handle delete-event themselves never get here."""
        if getattr(win, "_gk_closing", False):
            return False
        win._gk_closing = self.leave(win, win.box, win.destroy)
        return win._gk_closing

    def stack(self):
        """A Gtk.Stack that follows the pageTransition / pageMs tokens, live."""
        st = Gtk.Stack()
        self.apply_stack(st)
        self._stacks.add(st)
        return st

    def apply_stack(self, stack, tokens=None):
        """Give a Gtk.Stack the page-change transition and length chosen in the tokens."""
        t = tokens or self.t
        names = ("NONE", "CROSSFADE", "SLIDE_LEFT_RIGHT", "SLIDE_UP_DOWN", "OVER_UP", "OVER_DOWN", "OVER_LEFT", "OVER_RIGHT", "UNDER_UP",
                 "UNDER_DOWN", "UNDER_LEFT", "UNDER_RIGHT", "SLIDE_LEFT", "SLIDE_RIGHT", "SLIDE_UP", "SLIDE_DOWN")
        stack.set_transition_type(getattr(Gtk.StackTransitionType, names[int(t["pageTransition"]) % 16]))
        stack.set_transition_duration(int(0 if not t["anims"] or t["animSpeed"] <= 0 else t["pageMs"] * 100.0 / t["animSpeed"]))

    # ── sound ────────────────────────────────────────────────────────────
    def sfx(self, event, widget=None, tokens=None, force=False):
        """Play a short UI sound ('Click', 'Hover', 'Toggle', 'Open', 'Ok', 'Bad') if the sfx token is on.
        force ignores the on/off switches (ui-studio's Play buttons); tokens overrides the kit's own."""
        import subprocess
        import time
        t = tokens or (self.sfx_scope(widget) if widget is not None and self.sfx_scope else None) or self.t
        if not force and (not t.get("sfx") or (event in SFX_QUIET and not t.get("sfxHover"))):
            return
        now = time.monotonic()
        if now - self._sfx_last.get(event, 0) < 0.04:
            return
        self._sfx_last[event] = now
        self._sfx_procs = [p for p in self._sfx_procs if p.poll() is None]
        if len(self._sfx_procs) >= 6:
            return
        try:
            path = sfx_file(event, t)
            if path:
                self._sfx_procs.append(subprocess.Popen(["pw-play", path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                        stderr=subprocess.DEVNULL))
        except (OSError, ValueError):
            pass    # no sound is never worth a crash

    def sfx_button(self, b, click="Click", hover="Hover"):
        """Give a widget its press (and optional hover) sound; buttons are Click/Hover, tab and segmented buttons pick an item."""
        b.connect("clicked", lambda w: self.sfx(click, w))
        if hover:
            b.connect("enter-notify-event", lambda w, _e: (self.sfx(hover, w), False)[1])
        return b

    def _autohide(self, lb, text, token, say):
        """Clear a banner / status line by itself after the `token` behaviour's seconds (0 = never)."""
        lb._hide_id = getattr(lb, "_hide_id", 0) + 1
        n, mine = int(self.t[token]), lb._hide_id
        if n and text:
            GLib.timeout_add_seconds(n, lambda: (say("", "") if lb._hide_id == mine else None, False)[1])

    def hand(self, w, token):
        """Pointer cursor over w while the behaviour token `token` is on (checked on every entry, so it is live)."""
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

        def enter(x, _e):
            win = x.get_window()
            if win is not None and self.t[token]:
                win.set_cursor(Gdk.Cursor.new_from_name(x.get_display(), "pointer"))
            return False
        w.connect("enter-notify-event", enter)
        w.connect("leave-notify-event", lambda x, _e: (x.get_window().set_cursor(None) if x.get_window() is not None else None, False)[1])
        return w

    def _select_all(self, e):
        if self.t["fieldSelectAll"]:
            GLib.idle_add(lambda: (e.select_region(0, -1), False)[1])

    def sfx_entry(self, e):
        e.connect("focus-in-event", lambda w, _e: (self.sfx("Focus", w), self._select_all(w), False)[2])
        e.connect("changed", lambda w: self.sfx("Type", w) if w.has_focus() else None)
        return e

    def sfx_hover_press(self, w, press, hover):
        """The same for an EventBox / ListBoxRow, which have no 'clicked' signal."""
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        if hover:
            w.connect("enter-notify-event", lambda x, _e: (self.sfx(hover, x), False)[1])
        if press:
            w.connect("button-press-event", lambda x, _e: (self.sfx(press, x), False)[1])
        return w

    # ── motion ───────────────────────────────────────────────────────────
    def ms(self, base):
        """A duration in ms scaled by the animSpeed token (0 = instant)."""
        sp = self.t["animSpeed"]
        return 0 if sp <= 0 or not self.t["anims"] else base * 100.0 / sp

    def lite(self):
        """True when the costly motions (layout changes, ripples, glows) should be skipped: always (motionBudget 'Never'), or
        automatically for a few seconds after frames were seen to run late (motionBudget 'Auto')."""
        mode = int(self.t["motionBudget"])
        return mode == 2 or (mode == 0 and GLib.get_monotonic_time() < self._lite_until)

    def _frame_seen(self, now_us):
        """Called for every animation frame: three late frames (> 45 ms) within half a second switch lite mode on for 4 s."""
        last, self._ft_last = self._ft_last, now_us
        if not last or now_us - last < 45000:
            return
        self._late = [t for t in self._late if now_us - t < 500000] + [now_us]
        if len(self._late) >= 3:
            self._lite_until = now_us + 4000000

    def tween(self, widget, frm, to, ms, apply, done=None, ease=ease_out, key="_gk_tw", min_dt=0):
        """Run apply(value) from frm to to on the widget's frame clock; a new tween on the same widget
        and key replaces the previous one (give independent animations on one widget their own `key`).
        min_dt (ms) skips frames that come sooner than that after the last apply: for costly updates such as a CSS reload."""
        ms = self.ms(ms)
        tid = getattr(widget, key, 0) + 1
        setattr(widget, key, tid)
        if ms <= 0:
            apply(to)
            if done:
                done()
            return
        t0, last = [None], [-1e9]

        def tick(w, clock):
            if getattr(widget, key, 0) != tid:
                return False
            now = clock.get_frame_time()
            self._frame_seen(now)
            t0[0] = now if t0[0] is None else t0[0]
            x = min(1.0, (now - t0[0]) / (ms * 1000.0))
            if x >= 1.0 or not min_dt or (now - last[0]) >= min_dt * 1000:
                last[0] = now
                apply(frm + (to - frm) * ease(x))
            if x >= 1.0:
                if done:
                    done()
                return False
            return True
        widget.add_tick_callback(tick)

    def on_map(self, w, fn):
        """Run fn() once, the first time `w` is shown on screen (entrance motion that must not play while hidden)."""
        if w.get_mapped():
            GLib.idle_add(lambda: (fn(), False)[1])
            return
        hid = []
        hid.append(w.connect("map", lambda _w: (w.disconnect(hid[0]), GLib.idle_add(lambda: (fn(), False)[1]))[0] and None))

    def fade(self, widget, frm, to, ms=180, done=None):
        self.tween(widget, frm, to, ms, widget.set_opacity, done)

    def cascade(self, store, items, on_first=None, step=None, lead=10):
        """Append `items` to a Gtk.ListStore one after another on the frame clock (the first `lead`, then rest)."""
        step = self.ms(self.t["cascadeMs"] if step is None else step)
        key = getattr(store, "_gk_fill", 0) + 1
        store._gk_fill = key
        if step <= 0 or len(items) < 2:
            for it in items:
                store.append(it)
            if on_first and items:
                on_first()
            return
        n, t0 = [0], [None]
        holder = getattr(store, "_gk_widget", None)

        def add_until(want):
            while n[0] < min(want, len(items)):
                store.append(items[n[0]])
                if n[0] == 0 and on_first:
                    on_first()
                n[0] += 1

        if holder is None:
            add_until(len(items))
            return

        def tick(w, clock):
            if store._gk_fill != key:
                return False
            now = clock.get_frame_time()
            t0[0] = now if t0[0] is None else t0[0]
            want = int((now - t0[0]) / (step * 1000.0)) + 1
            add_until(len(items) if want >= lead else want)
            return n[0] < len(items)
        holder.add_tick_callback(tick)

    # ── widgets ──────────────────────────────────────────────────────────
    def window(self, app, title, width, height, app_id=None, show=True):
        """An undecorated, solid window; `win.box` is the panel everything goes into. show=False: not mapped yet
        (a layer-shell surface has to be set up first; run_app shows it afterwards)."""
        win = Gtk.ApplicationWindow(application=app)
        win.get_style_context().add_class("guikit")
        win.set_title(title)
        win.set_decorated(False)
        win.set_default_size(width, height)
        win.set_skip_taskbar_hint(True)
        win.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.box.get_style_context().add_class("gk-panel")
        win.add(win.box)
        if show:
            win.show_all()
        return win

    def open_pose(self, box, v, tokens=None):
        """Put `box` where the open motion has it at progress v (0 = start pose, 1 = rest): margins per openStyle / openRise."""
        t = tokens or self.t
        rise, style = t["openRise"], int(t["openStyle"])
        d = max(0, int(rise * (1 - v)))
        top = bottom = start = end = 0
        if style == 0:
            top = d
        elif style == 2:
            top = bottom = start = end = d
        elif style == 3:
            start = d * 2
        elif style == 4:
            top = bottom = d
        elif style == 5:
            top, start = d, d
        elif style == 6:
            top = bottom = d // 3
            start = end = d * 2
        elif style == 7:
            top = bottom = start = end = d * 2
        elif style == 8:
            top, end = d, d
        for setter, val in ((box.set_margin_top, top), (box.set_margin_bottom, bottom), (box.set_margin_start, start), (box.set_margin_end, end)):
            setter(val)

    def open_anim(self, win):
        """The shared open motion (openStyle token: rise / fade / grow / slide ...), easing from openEase."""
        t = self.t
        self.sfx("Open", win)
        if getattr(win, "_gk_popup", False):
            return self._popup_open(win)
        if not t["openAnim"]:
            return

        lite = self.lite()      # a struggling screen gets a plain fade: moving the margins re-lays-out the whole window every frame

        def apply(v):
            if not lite:
                self.open_pose(win.box, v)
            win.set_opacity(max(0.0, min(1.0, v * 1.4)))
        win.set_opacity(0.0)
        self.tween(win, 0.0, 1.0, t["openMs"] * (0.6 if lite else 1), apply, ease=ease_for(t),
                   done=lambda: self.open_pose(win.box, 1.0))

    def _attach_setup(self, win, side, color):
        """Caelestia-style drawer: the popup is flush against the bar in the bar's colour, with concave flares where
        it meets the bar, and grows out of the bar edge (a clip that opens) instead of fading in."""
        r = int(self.t["radius"])
        color = color.lstrip("#")
        rgb = tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))
        win._gk_attach = side
        win._gk_reveal = 0.0
        win.box.get_style_context().add_class("gk-attach-" + side)
        if side == "top":
            win.box.set_margin_start(r)
            win.box.set_margin_end(r)
        else:
            win.box.set_margin_top(r)
            win.box.set_margin_bottom(r)

        def fillet(cr, rr):                       # the flare at the top-left of a drawer hanging from a top bar
            cr.move_to(0, 0)
            cr.line_to(rr, 0)
            cr.line_to(rr, rr)
            cr.arc_negative(0, rr, rr, 0, -math.pi / 2)
            cr.close_path()
            cr.fill()

        def draw(w, cr):
            ww, hh, v = w.get_allocated_width(), w.get_allocated_height(), w._gk_reveal
            if side == "top":
                cr.rectangle(0, 0, ww, max(1, hh * v))
            else:
                cr.rectangle(0, 0, max(1, ww * v), hh)
            cr.clip()
            cr.set_source_rgb(*rgb)
            ms = []
            if side == "top":
                ms = [cairo.Matrix(1, 0, 0, 1, 0, 0), cairo.Matrix(-1, 0, 0, 1, ww, 0)]
            else:
                ms = [cairo.Matrix(0, 1, 1, 0, 0, 0), cairo.Matrix(0, -1, 1, 0, 0, hh)]
            for m in ms:
                cr.save()
                cr.transform(m)
                fillet(cr, r)
                cr.restore()
            return False                          # carry on: the children draw inside the clip
        win.connect("draw", draw)

    @staticmethod
    def _plog(text):
        if os.environ.get("GUIKIT_ANCHOR_SIDE"):
            try:
                with open(os.path.expanduser("~/.cache/waybar-popup.log"), "a") as f:
                    f.write(text + "\n")
            except OSError:
                pass

    def _popup_open(self, win):
        """Bar popups: a short fade plus a slide out of the bar's side. A layer popup is placed beside the clicked
        pill once its size is known (still invisible), then fades in."""
        win.set_opacity(0.0)
        side = getattr(win, "_gk_side", "")
        t = {"openRise": 18, "openStyle": 3 if side == "left" else 0}

        def start():
            if getattr(win, "_gk_started", False) or getattr(win, "_gk_closing", False):
                return False                                    # already shown, or closed before it ever appeared
            win._gk_started = True
            if getattr(win, "_gk_attach", None):                # grow out of the bar
                win.set_opacity(1.0)
                if not self.t["anims"]:
                    win._gk_reveal = 1.0
                    win.queue_draw()
                    return False
                self.tween(win, 0.0, 1.0, 230, lambda v: (setattr(win, "_gk_reveal", v), win.queue_draw()),
                           ease=lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3, key="_gk_rv")
                return False
            if not self.t["anims"]:
                win.set_opacity(1.0)
                return False
            self.tween(win, 0.0, 1.0, 170, lambda v: (win.set_opacity(v), self.open_pose(win.box, v, t)),
                       done=lambda: self.open_pose(win.box, 1.0, t), ease=lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3)
            return False
        if not getattr(win, "_gk_layer", False):
            return start()

        # Place the surface before it is first mapped, from the size the content asks for: a layer surface that is
        # moved after it appears makes the compositor animate the move (the popup would travel across the screen).
        win.box.show_all()
        left = getattr(win, "_gk_side", "") == "left"
        w0 = max(win._gk_req_w, win.box.get_preferred_width()[0])           # the width this popup will have, fixed here:
        h0 = win.box.get_preferred_height_for_width(w0)[1]                   # a surface whose size changes after it maps
        win.set_default_size(w0, h0 if left else 1)                          # is moved by the compositor (it would travel)
        win.set_size_request(w0, h0 if left else -1)
        win._gk_placed = (w0, h0)
        win._gk_place(w0, h0)
        self._plog(f"  placed for {w0}x{h0} pos={os.environ.get('GUIKIT_ANCHOR_POS')}")

        def allocated(w, rect):                              # the real size can differ a little: nudge only if it does
            if rect.width > 1 and rect.height > 1:
                pw, ph = getattr(w, "_gk_placed", (0, 0))
                if abs(rect.width - pw) > 2 or (left and abs(rect.height - ph) > 2):
                    self._plog(f"  moved: {pw}x{ph} -> allocated={rect.width}x{rect.height}")
                    w._gk_placed = (rect.width, rect.height)
                    w._gk_place(rect.width, rect.height)
            if not getattr(w, "_gk_armed", False) and rect.width > 1 and rect.height > 1:
                w._gk_armed = True
                GLib.timeout_add(60, start)
        win.connect("size-allocate", allocated)
        GLib.timeout_add(500, start)                        # never stay invisible

    def _popup_close(self, win):
        """Quick fade-out for a popup; returns True when it took over the close."""
        if getattr(win, "_gk_closing", False):
            return True
        if not self.t["anims"]:
            return False
        win._gk_closing = True
        if not getattr(win, "_gk_started", False) and getattr(win, "_gk_layer", False):
            win.destroy()                                       # never shown: nothing to fade out, and no frames to run a fade on
            return True
        if getattr(win, "_gk_attach", None):                    # fold back into the bar
            self.tween(win, getattr(win, "_gk_reveal", 1.0), 0.0, 170, lambda v: (setattr(win, "_gk_reveal", v), win.queue_draw()),
                       done=win.destroy, key="_gk_rv", ease=lambda x: x * x)
            return True
        self.tween(win, 1.0, 0.0, 110, lambda v: win.set_opacity(v), done=win.destroy, key="_gk_cl")
        return True

    def leave(self, win, box, done):
        """Run the close motion (closeStyle / closeMs) on `win`, moving `box`, then call done(). False when closeAnim is off."""
        t = self.t
        if not (t["closeAnim"] and t["anims"] and t["closeMs"] > 0):
            return False
        style = int(t["closeStyle"])

        lite = self.lite()

        def apply(v):          # 1 -> 0
            win.set_opacity(max(0.0, min(1.0, v * 1.3)))
            if lite:
                return
            d = int(70 * (1 - v))
            for setter, val in ((box.set_margin_top, d if style == 1 else int(120 * (1 - v)) if style == 2 else 0),
                                (box.set_margin_bottom, d if style == 1 else 0),
                                (box.set_margin_start, d if style == 1 else int(260 * (1 - v)) if style == 3 else 0),
                                (box.set_margin_end, d if style == 1 else 0)):
                setter(val)

        def finish():
            for m in (box.set_margin_top, box.set_margin_bottom, box.set_margin_start, box.set_margin_end):
                m(0)
            done()
        self.tween(win, 1.0, 0.0, t["closeMs"], apply, done=finish, key="_gk_close", ease=ease_out_q if style else ease_out)
        return True

    def hairline(self):
        """The accent line that draws itself on open (kept under the header of windows that want the flourish)."""
        h = Gtk.Box()
        h.get_style_context().add_class("gk-hair")
        h.set_size_request(-1, 1)
        h.set_margin_start(self.t["pad"])
        h.set_margin_end(self.t["pad"])
        return h

    def reveal_hairline(self, h):
        """The accent hairline draws itself out from the centre."""
        pad = self.t["pad"]
        w = max(h.get_toplevel().get_allocated_width() - 2 * pad, 1) if h.get_toplevel() else 400

        def apply(v):
            m = int(pad + (w / 2) * (1 - v))
            h.set_margin_start(m)
            h.set_margin_end(m)
        if self.t["hairline"]:
            self.tween(h, 0.0, 1.0, self.t["hairlineMs"], apply)
        else:
            h.set_opacity(0)

    def button(self, label, cb=None, kind=""):
        b = Gtk.Button(label=label)
        b.set_can_focus(getattr(self, "_pad", False))   # mouse-first, except in a pad_ui window (A presses it)
        ctx = b.get_style_context()
        ctx.add_class("gk-button")
        for k in kind.split():
            ctx.add_class(k)
        self.sfx_button(b)
        self.hand(b, "btnHandCursor")
        b.connect("clicked", self.ripple)
        if cb:
            last = [0.0]

            def clicked(_b):
                import time
                gap = self.t["btnDebounce"]
                if gap:
                    now = time.monotonic() * 1000
                    if now - last[0] < gap:
                        return
                    last[0] = now
                cb()
            b.connect("clicked", clicked)
        return b

    def label(self, text="", cls="", xalign=0.0, markup=False):
        lb = Gtk.Label(xalign=xalign)
        (lb.set_markup if markup else lb.set_text)(text)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE if ("gk-title" in cls or len(text) <= 3) else Pango.EllipsizeMode.END)
        for k in cls.split():
            lb.get_style_context().add_class(k)
        return lb

    def chip(self, text, kind=""):
        """A pill label. kind: '', ok, warn, bad, info, off, or any palette role in CHIP_ROLES ("peach", "teal", ...)."""
        kind = " ".join("r-" + k if k in CHIP_ROLES else k for k in kind.split())
        lb = self.label(text, "gk-chip " + kind, 0.5)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        lb.set_valign(Gtk.Align.CENTER)
        return lb

    def section(self, text):
        return self.label(text.upper() if self.t["sectionCaps"] else text, "gk-section")

    def slider(self, lo, hi, value, cb, step=1, marks=None):
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        s.set_draw_value(False)
        s.set_value(value)
        s.set_hexpand(True)
        if marks:
            for m in marks:
                if isinstance(m, (tuple, list)):
                    s.add_mark(m[0], Gtk.PositionType.BOTTOM, esc(str(m[1])) if m[1] is not None else None)
                else:
                    s.add_mark(m, Gtk.PositionType.BOTTOM, None)
        s.hid = s.connect("value-changed", lambda w: (self.sfx("Slide", w) if w.has_focus() else None, cb(w.get_value())))
        s.connect("scroll-event", self._slider_wheel)
        return s

    def date_picker(self, date=None, cb=None):
        """A styled month calendar with header navigation and a Today link. .get_date() returns datetime.date; .set_date(d)."""
        import datetime
        today = datetime.date.today()
        date = date or today
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.token("gap"))
        box.get_style_context().add_class("gk-calendar")
        header = Gtk.Box(spacing=self.token("gap"))
        header.get_style_context().add_class("gk-calendar-header")
        month_label = self.label(date.strftime("%B %Y"), "gk-name")
        month_label.set_halign(Gtk.Align.CENTER)
        prev_btn = self.button("‹", None, "ghost icon")
        next_btn = self.button("›", None, "ghost icon")
        today_btn = self.button("Today", None, "ghost")
        today_btn.get_style_context().add_class("gk-calendar-today")
        header.pack_start(prev_btn, False, False, 0)
        header.pack_start(month_label, True, True, 0)
        header.pack_end(today_btn, False, False, 0)
        header.pack_end(next_btn, False, False, 0)
        cal = Gtk.Calendar()
        cal.get_style_context().add_class("gk-calendar-grid")
        cal.set_property("show-heading", False)

        def sync_header():
            y, m, _ = cal.get_date()
            month_label.set_text(datetime.date(y, m + 1, 1).strftime("%B %Y"))

        def set_date(d):
            cal.handler_block_by_func(day_selected)
            cal.select_month(d.month - 1, d.year)
            cal.select_day(d.day)
            cal.handler_unblock_by_func(day_selected)
            sync_header()

        def get_date():
            y, m, d = cal.get_date()
            return datetime.date(y, m + 1, d)

        def shift_month(delta):
            y, m, d = cal.get_date()
            nm = m + delta
            ny = y
            while nm < 0:
                nm += 12
                ny -= 1
            while nm > 11:
                nm -= 12
                ny += 1
            cal.handler_block_by_func(day_selected)
            cal.select_month(nm, ny)
            cal.handler_unblock_by_func(day_selected)
            sync_header()

        def day_selected(_cal):
            sync_header()
            if cb:
                cb(get_date())

        def today_clicked(_b):
            set_date(today)
            if cb:
                cb(today)

        prev_btn.connect("clicked", lambda _b: shift_month(-1))
        next_btn.connect("clicked", lambda _b: shift_month(1))
        today_btn.connect("clicked", today_clicked)
        cal.connect("month-changed", lambda _cal: sync_header())
        cal.connect("day-selected", day_selected)
        set_date(date)
        box.pack_start(header, False, False, 0)
        box.pack_start(cal, True, True, 0)
        box.get_date = get_date
        box.set_date = set_date
        return box

    def _slider_wheel(self, w, e):
        if self.t["sliderWheel"]:
            return False
        sw = w.get_ancestor(Gtk.ScrolledWindow)
        if sw is not None:
            Gtk.propagate_event(sw, e)       # off: the wheel scrolls the page instead of moving the slider
        return True

    def switch(self, active, cb):
        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda w, _p: (self.sfx("Toggle", w), self.ripple(w, "toggleRipple"), cb(w.get_active())))
        return sw

    def toast(self):
        """A one-line status label at the bottom of a window; call .say(text, kind) on it."""
        lb = self.label("", "gk-toast")

        def say(text, kind=""):
            ctx = lb.get_style_context()
            for k in ("bad", "busy"):
                ctx.remove_class(k)
            if kind:
                ctx.add_class(kind)
            lb.set_text(text)
            lb.set_visible(bool(text))
            self._autohide(lb, text, "toastHideS", say)
        lb.say = say
        lb.set_no_show_all(True)
        return lb

    def scrolled(self, child, min_h=300, max_h=520):
        """A vertical scroller that is as tall as its content, up to max_h (then it scrolls)."""
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(min_h)
        sw.set_max_content_height(max_h)
        sw.set_propagate_natural_height(True)
        sw.set_kinetic_scrolling(bool(self.t["kineticScroll"]))
        sw.add(child)
        return sw

    def split(self, a, b, pos=280, vertical=False):
        """A styled Gtk.Paned. Returns the paned."""
        p = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL)
        p.get_style_context().add_class("gk-split")
        p.set_wide_handle(False)                                 # a hairline; the grab area stays wider than it looks
        p.pack1(a, False, False)
        p.pack2(b, True, True)
        p.set_position(pos)
        return p

    def header(self, title, sub="", *right):
        """The standard window header: title (+ dim subtitle) on the left, actions on the right, then a divider."""
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        row = Gtk.Box(spacing=8)
        row.get_style_context().add_class("gk-header")
        row.pack_start(self.label(title, "gk-title"), False, False, 0)
        sl = self.label(sub, "gk-header-sub")
        sl.set_valign(Gtk.Align.END)
        sl.set_margin_bottom(3)
        sl.set_margin_start(4)
        row.pack_start(sl, True, True, 0)
        wrap.sub = sl
        for w in reversed(right):
            row.pack_end(w, False, False, 0)
        wrap.pack_start(row, False, False, 0)
        div = Gtk.Box()
        div.get_style_context().add_class("gk-divider")
        wrap.pack_start(div, False, False, 0)
        wrap.divider = div
        return wrap

    def empty(self, icon, text):
        """A centred empty state: big dim glyph and one line of explanation."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_top(36)
        box.set_margin_bottom(36)
        box.pack_start(self.label(icon, "gk-empty-icon", 0.5), False, False, 0)
        box.pack_start(self.label(text, "gk-empty", 0.5), False, False, 0)
        return box

    def row(self, icon=None, title="", sub="", right=None, sound=True):
        """A list row: icon, title (+ dim subtitle) and an optional widget on the right."""
        eb = Gtk.EventBox()
        eb.get_style_context().add_class("gk-row")
        self.sfx_hover_press(eb, "Pick" if sound else None, "Row")
        self.hand(eb, "rowHandCursor")
        self.row_enter(eb)
        box = Gtk.Box(spacing=self.t["gap"])
        eb.add(box)
        if icon is not None:
            box.pack_start(icon, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.set_valign(Gtk.Align.CENTER)
        eb.title = self.label(title)
        col.pack_start(eb.title, False, False, 0)
        eb.sub = self.label(sub, "gk-sub")
        if sub:
            col.pack_start(eb.sub, False, False, 0)
        box.pack_start(col, True, True, 0)
        if right is not None:
            box.pack_end(right, False, False, 0)
        eb.show_all()
        return eb

    # ── v2 widgets ───────────────────────────────────────────────────────
    def app_window(self, app, title, width, height, app_id=None, *right):
        """A full application window: solid, rounded, undecorated, with its own draggable title bar
        (title on the left, `right` widgets then a close button). `win.box` is the panel; content goes
        below `win.titlebar`. Double-click the bar to maximise."""
        win = Gtk.ApplicationWindow(application=app)
        win.get_style_context().add_class("guikit")
        win.set_title(title)
        win.set_decorated(False)
        win.set_default_size(width, height)
        win.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        win.box.get_style_context().add_class("gk-panel")
        win.add(win.box)
        bar = Gtk.EventBox()
        row = Gtk.Box(spacing=6)
        row.get_style_context().add_class("gk-titlebar")
        bar.add(row)
        win.title_label = self.label(title, "gk-title")
        row.pack_start(win.title_label, False, False, 0)
        win.title_sub = self.label("", "gk-header-sub")
        win.title_sub.set_valign(Gtk.Align.END)
        win.title_sub.set_margin_bottom(3)
        win.title_sub.set_margin_start(6)
        if self.t["titleAlign"]:                           # centred: title + subtitle in the middle, buttons on the right
            mid = Gtk.Box()
            row.remove(win.title_label)                    # out of the row first: a widget with a parent can't be packed
            mid.pack_start(win.title_label, False, False, 0)
            mid.pack_start(win.title_sub, False, False, 0)
            row.set_center_widget(mid)
            row.pack_start(Gtk.Box(), True, True, 0)
        else:
            row.pack_start(win.title_sub, True, True, 0)
        win.connect_after("delete-event", lambda w, _e: self._close_anim(w))
        win.connect_after("key-press-event", lambda w, e: (w.close(), True)[1] if e.keyval == Gdk.KEY_Escape and self.t["windowEsc"] else False)
        close = self.button("✕", win.close, "ghost icon danger")
        for w in right:
            row.pack_start(w, False, False, 0)
        row.pack_start(close, False, False, 0)

        def press(w, e):
            if e.button == 1 and e.type == Gdk.EventType._2BUTTON_PRESS:
                win.unmaximize() if win.is_maximized() else win.maximize()
            elif e.button == 1 and e.type == Gdk.EventType.BUTTON_PRESS:
                win.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
            return False
        bar.connect("button-press-event", press)
        win.titlebar = bar
        win.box.pack_start(bar, False, False, 0)
        win.show_all()
        return win

    def keys(self, win, table):
        """Shortcuts: {"ctrl+f": fn, "esc": fn, ...}. fn() returning False lets the key through
        (typing in an entry etc.); anything else swallows it."""
        parsed = [(accel(k), fn) for k, fn in table.items()]

        def on_key(w, e):
            mods = e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.MOD1_MASK
                              | Gdk.ModifierType.SUPER_MASK)
            kv = Gdk.keyval_to_lower(e.keyval)
            for (k, m), fn in parsed:
                if kv == Gdk.keyval_to_lower(k) and mods == m:
                    return fn() is not False
            return False
        win.connect("key-press-event", on_key)

    def pad_ui(self, win):
        """Make a window controller-navigable even when Steam started it (a Big Picture tile): while it
        is open, gamepad-nav keeps turning the pad into keys (D-pad arrows, A Enter, B Esc, X Tab, Y Space)
        instead of treating it as a game. Marks $XDG_RUNTIME_DIR/gamepad-nav-ui/<pid>; gone on destroy."""
        self._pad = True                        # buttons made from now on take focus
        win.get_style_context().add_class("gk-pad")  # a clear focus ring, readable across a room
        run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        marker = os.path.join(run, "gamepad-nav-ui", str(os.getpid()))
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
        except OSError:
            return

        def drop(*_):
            try:
                os.remove(marker)
            except OSError:
                pass
        win.connect("destroy", drop)

        # D-pad up/down always moves between controls: a focused dropdown or stepper would otherwise
        # take them as "change the value", so walking down a settings page changed every value on the way.
        # Values change with A instead: it opens a dropdown (GTK opens one only on Space / Alt+Down), and
        # left/right leave a stepper's text field for its - / + buttons instead of moving the cursor.
        moves = {Gdk.KEY_Up: Gtk.DirectionType.UP, Gdk.KEY_Down: Gtk.DirectionType.DOWN,
                 Gdk.KEY_Left: Gtk.DirectionType.LEFT, Gdk.KEY_Right: Gtk.DirectionType.RIGHT}

        def owner(w):
            node = w.get_focus()
            while node is not None and node is not w:
                if isinstance(node, (Gtk.ComboBox, Gtk.SpinButton, Gtk.Entry, Gtk.Scale)):
                    return node
                node = node.get_parent()
            return None

        def on_key(w, e):
            ctl = owner(w)
            if ctl is None:
                return False
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(ctl, Gtk.ComboBox):
                ctl.popup()
                return True
            if e.keyval in (Gdk.KEY_Left, Gdk.KEY_Right) and not isinstance(ctl, (Gtk.Entry, Gtk.SpinButton)):
                return False
            if e.keyval in moves:
                w.child_focus(moves[e.keyval])
                return True
            return False
        win.connect("key-press-event", on_key)

    def search(self, placeholder="Search", on_change=None, on_activate=None, glyph="⌕"):
        """A pill-shaped search field. `.entry` is the Gtk.Entry; focus ring follows focus."""
        box = Gtk.Box(spacing=8)
        box.get_style_context().add_class("gk-search")
        box.pack_start(self.label(glyph, "gk-dim", 0.5), False, False, 0)
        e = Gtk.Entry()
        e.set_placeholder_text(placeholder)
        e.set_hexpand(True)
        e.set_has_frame(False)
        box.pack_start(e, True, True, 0)
        box.entry = e
        self.sfx_entry(e)
        ctx = box.get_style_context()
        e.connect("focus-in-event", lambda *_: (ctx.add_class("focused"), False)[1])
        e.connect("focus-out-event", lambda *_: (ctx.remove_class("focused"), False)[1])
        if on_change:
            e.connect("changed", lambda w: on_change(w.get_text()))
        if on_activate:
            e.connect("activate", lambda w: on_activate(w.get_text()))
        return box

    def segmented(self, options, active, cb):
        """A pill of mutually exclusive buttons. options: [(key, label)]; cb(key). .select(key) sets it silently."""
        box = Gtk.Box(spacing=2)
        box.get_style_context().add_class("gk-seg")
        btns = {}

        def select(key):
            for k, b in btns.items():
                (b.get_style_context().add_class if k == key else b.get_style_context().remove_class)("active")
        for key, label in options:
            b = self.sfx_button(Gtk.Button(label=label), "Tab", None)
            b.set_can_focus(False)
            b.connect("clicked", lambda _b, k=key: (select(k), cb(k)))
            b.connect("clicked", lambda w: self.ripple(w, "tabRipple"))
            btns[key] = b
            box.pack_start(b, False, False, 0)
        box.select = select
        select(active)
        return box

    def kbd(self, text):
        return self.label(text, "gk-kbd", 0.5)

    def hints(self, pairs):
        """A footer line of key hints: [("↵", "open"), ("^F", "find")]. Returns the footer box."""
        box = Gtk.Box(spacing=14)
        box.get_style_context().add_class("gk-footer")
        for k, lab in pairs:
            item = Gtk.Box(spacing=6)
            item.pack_start(self.kbd(k), False, False, 0)
            item.pack_start(self.label(lab, "gk-dim"), False, False, 0)
            box.pack_start(item, False, False, 0)
        box.right = self.label("", "gk-dim", 1.0)
        box.pack_end(box.right, True, True, 0)
        return box

    def card(self, child=None, clickable=False):
        eb = Gtk.EventBox()
        ctx = eb.get_style_context()
        ctx.add_class("gk-card")
        if clickable:
            ctx.add_class("clickable")
            self.sfx_hover_press(eb, "Card", None)
            self.hand(eb, "cardHandCursor")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)       # EventBox ignores CSS padding, so pad with margins
        for side, m in (("start", 16), ("end", 16), ("top", 13), ("bottom", 13)):
            getattr(inner, "set_margin_" + side)(m)
        eb.add(inner)
        eb.inner = inner
        self.row_enter(eb, "cardEnter", "cardEnterMs")
        if child is not None:
            inner.pack_start(child, True, True, 0)
        return eb

    def banner(self, text="", kind=""):
        """An inline message box (kind: '', ok, warn, bad). .say(text, kind) updates it; empty hides it."""
        lb = self.label("", "gk-banner")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)

        def say(t, k=""):
            ctx = lb.get_style_context()
            for c in ("ok", "warn", "bad"):
                ctx.remove_class(c)
            if k:
                ctx.add_class(k)
            lb.set_text(t)
            lb.set_visible(bool(t))
        lb.say = lambda t, k="": (say(t, k), self.sfx({"ok": "Ok", "bad": "Bad"}[k], lb) if t and k in ("ok", "bad") else None,
                                  self.banner_motion(lb, k) if t else None, self._autohide(lb, t, "bannerHideS", say))
        lb.set_no_show_all(True)
        say(text, kind)
        return lb

    def spinner(self, active=True):
        sp = Gtk.Spinner()
        sp.set_size_request(16, 16)
        sp.set_valign(Gtk.Align.CENTER)
        if active:
            sp.start()
        return sp

    def divider(self, vertical=False):
        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL)
        return sep

    def sidebar(self, entries, on_pick, follow_focus=False):
        """A rounded side list. entries: [(key, glyph, label)] or ("--", section title). on_pick(key).
        .current(key) marks the active entry; .focus(key) moves keyboard focus to one. Entries take focus
        (arrows / Tab) and Enter or Space picks; follow_focus=True picks as soon as an entry gets focus
        (controller UIs, like Big Picture's menus). Returns the box (put it in a scroller if it can grow)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-side")
        rows = {}
        for ent in entries:
            if ent[0] == "--":
                box.pack_start(self.section(ent[1]), False, False, 0)
                continue
            key, glyph, label = ent
            gl = self.label(glyph, "gk-accent", 0.5)
            gl.set_size_request(22, -1)
            r = self.row(gl, label, sound=False)
            inner = r.get_child()      # an EventBox ignores CSS padding, so the entry height comes from the child's margins
            inner.set_margin_top(self.t["sideItemPad"])
            inner.set_margin_bottom(self.t["sideItemPad"])
            inner.set_margin_start(12)
            inner.set_margin_end(12)
            self.sfx_hover_press(r, "Nav", None)
            r.connect("button-release-event", lambda w, e, k=key: on_pick(k) if e.button == 1 else None)
            r.set_can_focus(True)
            r.connect("key-press-event", lambda w, e, k=key: (on_pick(k), True)[1]
                      if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) else False)
            if follow_focus:
                r.connect("focus-in-event", lambda w, e, k=key: (on_pick(k), False)[1])
            rows[key] = r
            box.pack_start(r, False, False, 0)

        def current(key):
            for k, r in rows.items():
                (r.get_style_context().add_class if k == key else r.get_style_context().remove_class)("current")

        def focus(key):
            if key in rows:
                rows[key].grab_focus()
        box.current, box.focus, box.rows = current, focus, rows
        return box

    def crumbs(self, on_go):
        """A breadcrumb bar for a filesystem path: .set_path(path); on_go(path) when a part is clicked.
        Long paths collapse their leading parts into '…'."""
        box = Gtk.Box(spacing=0)

        def set_path(path, home=os.path.expanduser("~")):
            for c in box.get_children():
                box.remove(c)
            parts, acc = [], ""
            if path == home or path.startswith(home + os.sep):
                parts.append(("~", home))
                acc = home
                rest = path[len(home):].strip(os.sep)
            else:
                parts.append(("/", os.sep))
                rest = path.strip(os.sep)
            for seg in filter(None, rest.split(os.sep)):
                acc = os.path.join(acc or os.sep, seg)
                parts.append((seg, acc))
            if len(parts) > 5:
                parts = parts[:1] + [("…", parts[-4][1])] + parts[-3:]
            for i, (name, full) in enumerate(parts):
                b = Gtk.Button(label=name)
                b.set_can_focus(False)
                b.get_style_context().add_class("gk-crumb")
                if i == len(parts) - 1:
                    b.get_style_context().add_class("last")
                b.connect("clicked", lambda _b, p=full: on_go(p))
                box.pack_start(b, False, False, 0)
                if i < len(parts) - 1:
                    box.pack_start(self.label("›", "gk-crumb-sep", 0.5), False, False, 0)
            box.show_all()
        box.set_path = set_path
        return box

    def icon(self, name, size=None, fallback="text-x-generic"):
        """A themed icon image at the iconSize token (or `size`)."""
        img = Gtk.Image()
        theme = Gtk.IconTheme.get_default()
        img.set_from_icon_name(name if theme.has_icon(name) else fallback, Gtk.IconSize.DIALOG)
        img.set_pixel_size(size or self.t["iconSize"])
        return img

    def file_icon(self, name, is_dir=False, size=None, gicon=None):
        """An Image for a file or folder from its content type (no I/O on the file itself)."""
        import mimetypes
        from gi.repository import Gio
        if gicon is None:
            if is_dir:
                gicon = Gio.ThemedIcon.new_from_names(["folder", "inode-directory"])
            else:
                ctype = Gio.content_type_guess(name, None)[0] or "application/octet-stream"
                gicon = Gio.content_type_get_icon(ctype)
        img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG)
        img.set_pixel_size(size or self.t["iconSize"])
        return img

    def listbox(self, multiple=False, on_activate=None):
        """A Gtk.ListBox with kit styling and keyboard navigation; rows come from list_row()."""
        lb = Gtk.ListBox()
        lb.set_selection_mode(Gtk.SelectionMode.MULTIPLE if multiple else Gtk.SelectionMode.SINGLE)
        lb.set_activate_on_single_click(bool(self.t["rowSingleClick"]))
        lb.connect("row-selected", lambda w, r: self.sfx("Pick", w) if r is not None and w.has_focus() else None)
        if on_activate:
            lb.connect("row-activated", lambda w, r: on_activate(r))
        return lb

    def list_row(self, icon=None, title="", sub="", right=None, markup=False):
        """A Gtk.ListBoxRow built like row(): .title / .sub labels, `.cols` box for extra right-hand columns."""
        r = Gtk.ListBoxRow()
        r.get_style_context().add_class("gk-row")
        self.sfx_hover_press(r, None, "Row")
        self.row_enter(r)
        box = Gtk.Box(spacing=self.t["gap"])
        r.add(box)
        if icon is not None:
            box.pack_start(icon, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.set_valign(Gtk.Align.CENTER)
        r.title = self.label(title, markup=markup)
        r.title.get_style_context().add_class("gk-name")
        col.pack_start(r.title, False, False, 0)
        r.sub = self.label(sub, "gk-sub")
        if sub:
            col.pack_start(r.sub, False, False, 0)
        box.pack_start(col, True, True, 0)
        r.cols = box
        if right is not None:
            box.pack_end(right, False, False, 0)
        r.show_all()
        return r

    def tree(self, nodes, cb=None, on_activate=None):
        """An expandable tree. nodes: [(key, label, [children...]) or (key, label)], or (key, label, children, right)
        with a widget shown at the row's right end (status dots, chips, costs). cb(key) on select, on_activate(key) on
        double-click / Enter. .select(key), .expand(key), .collapse(key); live data: .update(key, label=, right=)
        changes one row in place, .set_nodes(nodes) swaps the whole tree but keeps what is open and selected
        (without replaying the row entrance)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-tree")
        state = {"expanded": set(), "selected": None, "rows": {}, "widgets": [], "labels": {}, "rights": {}, "quiet": False}
        nodes = list(nodes)

        over = {}                                    # update()s since the last set_nodes(): key -> {"label", "right"}

        def parts(item):
            key, label = item[0], item[1]
            o = over.get(key, {})
            return (key, o.get("label", label), (item[2] if len(item) > 2 else None) or [],
                    o.get("right", item[3] if len(item) > 3 else None))

        def toggle(key):
            if key in state["expanded"]:
                state["expanded"].discard(key)
            else:
                state["expanded"].add(key)
            render()

        def expand(key, do=True):
            if do:
                state["expanded"].add(key)
            else:
                state["expanded"].discard(key)
            render()

        def select(key):
            prev = state["selected"]
            if prev is not None and prev in state["rows"]:
                state["rows"][prev].get_style_context().remove_class("selected")
            state["selected"] = key
            if key in state["rows"]:
                state["rows"][key].get_style_context().add_class("selected")
            if cb:
                cb(key)

        def make_row(key, label, depth, has_children, right=None):
            row = Gtk.EventBox()
            row.get_style_context().add_class("gk-row")
            row.get_style_context().add_class("gk-tree-row")
            row.set_can_focus(True)
            row.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
            if not state["quiet"]:
                self.row_enter(row)
            hbox = Gtk.Box(spacing=self.token("gap") // 2)
            pad = self.token("rowPad") // 2 + 2                  # an EventBox ignores CSS padding
            hbox.set_margin_top(pad)
            hbox.set_margin_bottom(pad)
            hbox.set_margin_start(8)
            hbox.set_margin_end(8)
            row.add(hbox)
            if depth:
                indent = Gtk.Box()
                indent.set_size_request(depth * (self.token("gap") + 6), -1)
                indent.get_style_context().add_class("gk-tree-indent")
                hbox.pack_start(indent, False, False, 0)
            chevron = self.label("▸" if key not in state["expanded"] else "▾", "gk-tree-chevron", 0.5)
            chevron.set_size_request(16, -1)
            if has_children:
                if key in state["expanded"]:
                    chevron.get_style_context().add_class("expanded")
            else:
                chevron.set_text("")
            hbox.pack_start(chevron, False, False, 0)
            lb = self.label(label)
            hbox.pack_start(lb, True, True, 0)
            holder = Gtk.Box()
            hbox.pack_end(holder, False, False, 0)
            if right is not None:
                if right.get_parent():
                    right.get_parent().remove(right)
                holder.pack_start(right, False, False, 0)
            state["labels"][key], state["rights"][key] = lb, holder
            row.connect("button-press-event", lambda _w, e, k=key: on_press(e, k, has_children))
            row.connect("key-press-event", lambda _w, e, k=key: on_key(e, k))
            state["rows"][key] = row
            return row

        def on_press(e, key, has_children):
            if e.type == Gdk.EventType._2BUTTON_PRESS:
                if on_activate:
                    on_activate(key)
                return False
            select(key)
            if has_children:
                toggle(key)
            return False

        def on_key(e, key):
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                select(key)
                if on_activate:
                    on_activate(key)
                return True
            if e.keyval == Gdk.KEY_space:
                toggle(key)
                return True
            if e.keyval == Gdk.KEY_Right:
                expand(key, True)
                return True
            if e.keyval == Gdk.KEY_Left:
                expand(key, False)
                return True
            return False

        def render():
            for holder in state["rights"].values():  # keep the callers' right-hand widgets alive: removing a row destroys its children
                for c in holder.get_children():
                    holder.remove(c)
            for w in state["widgets"]:
                box.remove(w)
            state["widgets"].clear()
            state["rows"].clear()
            state["labels"].clear()
            state["rights"].clear()

            def walk(items, depth):
                for item in items:
                    key, label, children, right = parts(item)
                    has_children = bool(children)
                    row = make_row(key, label, depth, has_children, right)
                    box.pack_start(row, False, False, 0)
                    state["widgets"].append(row)
                    if has_children and key in state["expanded"]:
                        walk(children, depth + 1)

            walk(nodes, 0)
            box.show_all()
            if state["selected"] in state["rows"]:
                state["rows"][state["selected"]].get_style_context().add_class("selected")

        def select_fn(key):
            if key not in state["rows"]:
                def find_path(items, target):
                    for item in items:
                        k, _lb, children, _r = parts(item)
                        if k == target:
                            return [k]
                        if children:
                            sub = find_path(children, target)
                            if sub:
                                return [k] + sub
                    return []

                path = find_path(nodes, key)
                for k in path[:-1]:
                    state["expanded"].add(k)
                render()
            select(key)

        def update(key, label=None, right=None):
            if label is not None:
                over.setdefault(key, {})["label"] = label
            if right is not None:
                over.setdefault(key, {})["right"] = right
            if label is not None and key in state["labels"]:
                state["labels"][key].set_text(label)
            if right is not None and key in state["rights"]:
                holder = state["rights"][key]
                for c in holder.get_children():
                    holder.remove(c)
                if right.get_parent():
                    right.get_parent().remove(right)
                holder.pack_start(right, False, False, 0)
                holder.show_all()

        def set_nodes(new):
            nodes[:] = list(new)
            over.clear()
            state["quiet"] = True
            render()
            state["quiet"] = False

        render()
        box.select = select_fn
        box.expand = lambda key: expand(key, True)
        box.collapse = lambda key: expand(key, False)
        box.update, box.set_nodes = update, set_nodes
        return box

    def fill(self, listbox, rows, chunk=40, done=None):
        """Replace a listbox's rows without freezing the UI: the first `chunk` at once, the rest on idle.
        A later fill() cancels an unfinished one."""
        listbox._gk_fill = getattr(listbox, "_gk_fill", 0) + 1
        mine = listbox._gk_fill
        for c in listbox.get_children():
            listbox.remove(c)
        it = iter(rows)

        def pump():
            if listbox._gk_fill != mine:
                return False
            for _ in range(chunk):
                r = next(it, None)
                if r is None:
                    listbox.show_all()
                    if done:
                        done()
                    return False
                listbox.add(r)
            listbox.show_all()
            return True
        if pump():
            GLib.idle_add(pump, priority=GLib.PRIORITY_LOW)

    def menu(self, items, event=None, widget=None):
        """A context menu. items: [(label, fn)] / [(label, fn, enabled)] / None for a separator.
        fn may be a list of items instead: that entry opens a submenu (nest as deep as needed).
        Pops at the pointer for `event`, else under `widget`."""
        def fill(m, items):
            for it in items:
                if it is None:
                    m.append(Gtk.SeparatorMenuItem())
                    continue
                mi = Gtk.MenuItem(label=it[0])
                if isinstance(it[1], (list, tuple)):
                    sub = Gtk.Menu()
                    fill(sub, it[1])
                    mi.set_submenu(sub)
                else:
                    mi.connect("activate", lambda _m, fn=it[1]: (self.sfx("Menu", top), fn()))
                if len(it) > 2 and not it[2]:
                    mi.set_sensitive(False)
                m.append(mi)
        top = Gtk.Menu()
        fill(top, items)
        top.show_all()
        self.sfx("Popup", widget)
        if event is not None:
            top.popup_at_pointer(event)
        else:
            top.popup_at_widget(widget, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        return top

    def dialog(self, parent, title, body=None, content=None, buttons=(("OK", "primary", True),), width=380):
        """A modal sheet in kit style. buttons: [(label, kind, response)]. Returns a Gtk.Window with
        .box; call win.run(cb) to wait: cb(response). Esc answers None."""
        self.sfx("Popup", parent)
        win = Gtk.Window()
        win.get_style_context().add_class("guikit")
        win.set_decorated(False)
        win.set_modal(True)
        win.set_resizable(False)
        win.set_transient_for(parent)
        win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        win.set_skip_taskbar_hint(True)
        win.set_default_size(width, 1)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class("gk-dialog")
        win.add(outer)
        pad = self.t["pad"]
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ("start", "end", "top", "bottom"):
            getattr(inner, "set_margin_" + side)(pad)
        outer.pack_start(inner, True, True, 0)
        inner.pack_start(self.label(title, "gk-title"), False, False, 0)
        if body:
            lb = self.label(body, "gk-sub")
            lb.set_line_wrap(True)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_max_width_chars(48)
            inner.pack_start(lb, False, False, 0)
        if content is not None:
            inner.pack_start(content, False, False, 0)
        row = Gtk.Box(spacing=8)
        row.set_halign(Gtk.Align.END)
        row.set_margin_top(6)
        state = {"cb": None, "done": False}

        def answer(resp):
            if state["done"]:
                return
            state["done"] = True
            win.destroy()
            if state["cb"]:
                state["cb"](resp)
        win.answer = answer
        for label, kind, resp in buttons:
            row.pack_start(self.button(label, lambda r=resp: answer(r), kind), False, False, 0)
        inner.pack_start(row, False, False, 0)
        win.connect("key-press-event", lambda w, e: (answer(None), True)[1] if e.keyval == Gdk.KEY_Escape else False)

        def run(cb):
            state["cb"] = cb
            win.show_all()
            win.present()
        win.run = run
        win.box = inner
        return win

    def confirm(self, parent, title, body, cb, ok="OK", danger=False):
        """Ask yes/no; cb() only if confirmed."""
        d = self.dialog(parent, title, body, buttons=(("Cancel", "", False), (ok, "danger" if danger else "primary", True)))
        d.run(lambda r: cb() if r else None)

    def ask(self, parent, title, cb, text="", body=None, ok="OK", placeholder="", select_stem=True):
        """Ask for one line of text; cb(text) on OK/Enter (never with an empty string)."""
        e = Gtk.Entry()
        e.set_text(text)
        e.set_placeholder_text(placeholder)
        e.get_style_context().add_class("gk-field")
        d = self.dialog(parent, title, body, content=e, buttons=(("Cancel", "", None), (ok, "primary", "ok")))
        e.connect("activate", lambda _e: d.answer("ok"))

        def fin(resp):
            if resp == "ok" and e.get_text().strip():
                cb(e.get_text().strip())
        d.run(fin)
        e.grab_focus()
        stem = text.rfind(".")
        e.select_region(0, stem if (select_stem and stem > 0) else -1)
        return d

    # ── v3 widgets: forms, groups, stats, tabs, meters ───────────────────
    def field(self, text="", placeholder="", on_change=None, on_activate=None, password=False):
        """A rounded text field (the form kind, not the big launcher entry). Returns the Gtk.Entry."""
        e = Gtk.Entry()
        e.set_text(text)
        e.set_placeholder_text(placeholder)
        e.set_visibility(not password)
        e.get_style_context().add_class("gk-field")
        self.sfx_entry(e)
        if self.t["fieldClear"]:
            e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "edit-clear-symbolic")
            e.connect("icon-press", lambda w, _pos, _ev: w.set_text(""))
        if on_change:
            e.connect("changed", lambda w: on_change(w.get_text()))
        if on_activate:
            e.connect("activate", lambda w: on_activate(w.get_text()))
        return e

    def form_row(self, label, widget, hint=""):
        """A labelled form control stacked vertically: small bold label, the control, optional hint below."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.pack_start(self.label(label, "gk-formlabel"), False, False, 0)
        box.pack_start(widget, False, False, 0)
        if hint:
            box.pack_start(self.label(hint, "gk-hint"), False, False, 0)
        return box

    def dropdown(self, options, active, cb):
        """A styled combo. options: [(key, label)]; cb(key)."""
        cb_ = Gtk.ComboBoxText()
        keys = [k for k, _ in options]
        for _k, lab in options:
            cb_.append_text(lab)
        if active in keys:
            cb_.set_active(keys.index(active))
        cb_.connect("changed", lambda w: cb(keys[w.get_active()]) if w.get_active() >= 0 else None)
        cb_.set_valign(Gtk.Align.CENTER)
        return cb_

    def picker(self, items, active=None, cb=None, title="", placeholder="Search"):
        """A searchable choice for long lists (models, folders, agents): a combo-style button showing the choice; it opens
        a popover with a search field and grouped rows. items: [{"key", "label", "sub"?, "badge"?, "badge_kind"?,
        "group"?}] (rows keep this order; a new group starts a section). Every typed word must match label, sub or group;
        Enter picks the first row, Esc closes. cb(key). .set_items(items), .select(key) (silent), .key, .popover, .search.
        Web twin: gk.picker() in tools/guikit/web."""
        st = {"items": list(items), "key": active}
        btn = Gtk.Button()
        btn.get_style_context().add_class("combo")
        btn.get_style_context().add_class("gk-picker")
        inner = Gtk.Box(spacing=8)
        lab = self.label("", "gk-body", 0)
        lab.set_ellipsize(Pango.EllipsizeMode.END)
        inner.pack_start(lab, True, True, 0)
        inner.pack_end(self.label("▾", "gk-dim", 0.5), False, False, 0)
        btn.add(inner)
        pop = Gtk.Popover.new(btn)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=self.token("gap") // 2 or 6)
        box.set_border_width(8)
        if title:
            box.pack_start(self.label(title, "gk-h2", 0), False, False, 0)
        srch = self.search(placeholder)
        lst = Gtk.ListBox()
        lst.set_selection_mode(Gtk.SelectionMode.NONE)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(320)
        sw.set_min_content_width(380)
        sw.add(lst)
        box.pack_start(srch, False, False, 0)
        box.pack_start(sw, True, True, 0)
        pop.add(box)

        def label_for(k):
            it = next((i for i in st["items"] if i["key"] == k), None)
            return it["label"] if it else (str(k) if k else "—")

        def refill(q=""):
            for c in lst.get_children():
                lst.remove(c)
            words, group, shown = q.lower().split(), None, 0
            for it in st["items"]:
                hay = f"{it['label']} {it.get('sub', '')} {it.get('group', '')}".lower()
                if not all(w in hay for w in words):
                    continue
                if it.get("group") and it["group"] != group:
                    group = it["group"]
                    hr = Gtk.ListBoxRow()
                    hr.set_activatable(False)
                    hr.add(self.section(group))
                    lst.add(hr)
                right = self.chip(it["badge"], it.get("badge_kind", "")) if it.get("badge") else None
                r = self.list_row(None, it["label"], it.get("sub", ""), right)
                r.key = it["key"]
                if it["key"] == st["key"]:
                    r.get_style_context().add_class("selected")
                lst.add(r)
                shown += 1
                if shown >= 400:
                    break
            lst.show_all()

        def pick(k, emit=True):
            st["key"] = k
            btn.key = k
            lab.set_text(label_for(k))
            if emit:
                pop.popdown()
                self.sfx("Click", btn)
                if cb:
                    cb(k)

        def first():
            for r in lst.get_children():
                if hasattr(r, "key"):
                    return pick(r.key)

        def open_(*_):
            srch.entry.set_text("")
            refill("")
            pop.show_all()
            pop.popup()
            srch.entry.grab_focus()
        lst.connect("row-activated", lambda _l, r: hasattr(r, "key") and pick(r.key))
        srch.entry.connect("changed", lambda e: refill(e.get_text()))
        srch.entry.connect("activate", lambda _e: first())
        btn.connect("clicked", open_)

        def set_items(xs):
            st["items"] = list(xs)
            lab.set_text(label_for(st["key"]))
        btn.set_items, btn.select = set_items, lambda k: pick(k, emit=False)
        btn.popover, btn.search = pop, srch
        pick(active, emit=False)
        return btn

    def tabs(self, options, active, cb):
        """Underline tabs for switching pages. options: [(key, label)]; cb(key); .select(key) sets it silently.
        Tabs that come and go: .add(key, label, pos=None), .remove(key), .set_label(key, label); a count or state on
        a tab: .set_badge(key, text, kind="") (badge kinds; "" or None text hides it)."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-tabs")
        btns, badges, cur = {}, {}, [active]

        def select(key):
            cur[0] = key
            for k, b in btns.items():
                (b.get_style_context().add_class if k == key else b.get_style_context().remove_class)("active")

        def add(key, label, pos=None):
            if key in btns:
                return btns[key]
            b = self.sfx_button(Gtk.Button(label=label), "Tab", None)
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-tab")
            b.connect("clicked", lambda _b, k=key: (select(k), cb(k)))
            b.connect("clicked", lambda w: self.ripple(w, "tabRipple"))
            btns[key] = b
            box.pack_start(b, False, False, 0)
            if pos is not None:
                box.reorder_child(b, pos)
            b.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
            b.connect("scroll-event", lambda _b, e: self._tab_wheel(btns, e))
            b.show_all()
            if key == cur[0]:
                select(key)
            return b

        def remove(key):
            b = btns.pop(key, None)
            badges.pop(key, None)
            if b:
                box.remove(b)

        def set_badge(key, text, kind=""):
            b = btns.get(key)
            if not b:
                return
            inner = b.get_child()
            if isinstance(inner, Gtk.Label):         # first badge: the label moves into a box beside it
                b.remove(inner)
                box_ = Gtk.Box(spacing=0)
                box_.pack_start(inner, False, False, 0)
                b.add(box_)
                box_.show_all()
                inner = box_
            old = badges.pop(key, None)
            if old:
                inner.remove(old)
            if text not in (None, ""):
                bd = self.badge(text, kind)
                bd.get_style_context().add_class("gk-tab-badge")
                inner.pack_start(bd, False, False, 0)
                bd.show()
                badges[key] = bd
        for key, label in options:
            add(key, label)
        box.select, box.buttons, box.add_tab, box.remove_tab, box.set_badge = select, btns, add, remove, set_badge
        def set_label(key, label):
            ch = btns[key].get_child() if key in btns else None
            if isinstance(ch, Gtk.Label):
                ch.set_text(label)
            elif ch is not None:
                ch.get_children()[0].set_text(label)
        box.set_label = set_label
        select(active)
        return box

    def _tab_wheel(self, btns, e):
        """Wheel over a tab bar: step to the next / previous tab (when the tabsWheel behaviour is on)."""
        if not self.t["tabsWheel"]:
            return False
        names = list(btns)
        cur = next((i for i, k in enumerate(names) if btns[k].get_style_context().has_class("active")), 0)
        ok, _dx, dy = e.get_scroll_deltas()
        down = dy > 0 if ok else e.direction == Gdk.ScrollDirection.DOWN
        nxt = max(0, min(len(names) - 1, cur + (1 if down else -1)))
        if nxt != cur:
            btns[names[nxt]].clicked()
        return True

    def toolbar(self, left=(), right=()):
        """A horizontal bar: `left` widgets packed from the start, `right` from the end."""
        box = Gtk.Box(spacing=6)
        box.get_style_context().add_class("gk-toolbar")
        for w in left:
            box.pack_start(w, False, False, 0)
        for w in reversed(list(right)):
            box.pack_end(w, False, False, 0)
        return box

    def group(self, title="", rows=()):
        """A rounded settings group: small caps title above, rows (setting()/any widget) divided by hairlines.
        .add_row(widget) appends one."""
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        if title:
            outer.pack_start(self.label(title.upper(), "gk-group-title"), False, False, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.get_style_context().add_class("gk-group")
        outer.pack_start(card, False, False, 0)

        def add_row(w):
            w.get_style_context().add_class("gk-group-row")
            card.pack_start(w, False, False, 0)
            w.show_all()
        for r in rows:
            add_row(r)
        outer.add_row, outer.card = add_row, card
        return outer

    def setting(self, title, sub="", control=None, icon=None):
        """A settings line for group(): title (+ dim description) on the left, the control on the right."""
        box = Gtk.Box(spacing=self.t["gap"])
        if icon is not None:
            box.pack_start(icon, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_valign(Gtk.Align.CENTER)
        box.title = self.label(title, "gk-name")
        col.pack_start(box.title, False, False, 0)
        box.sub = self.label(sub, "gk-sub")
        if sub:
            col.pack_start(box.sub, False, False, 0)
        box.pack_start(col, True, True, 0)
        if control is not None:
            control.set_valign(Gtk.Align.CENTER)
            box.pack_end(control, False, False, 0)
        return box

    def stat(self, label, value="", sub="", kind="", progress=None):
        """A dashboard tile in a card: small caps label, big number, dim sub line, and with `progress` (0..1) a meter
        under it. .set(value, sub, progress). Whole numbers count up when it first shows and roll on .set (countUp)."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.pack_start(self.label(label.upper(), "gk-stat-label"), False, False, 0)
        roll = str(value).lstrip("-").isdigit() and self.t["countUp"] and self.t["anims"]
        col.value = self.label("0" if roll else str(value),"gk-stat-value " + ("gk-" + kind if kind else ""))
        col.pack_start(col.value, False, False, 0)
        col.subl = self.label(sub, "gk-caption")
        col.pack_start(col.subl, False, False, 0)
        bar = None
        if progress is not None:
            grow = self.t["chartGrow"] and self.t["anims"]
            bar = self.meter(0.0 if grow else progress, {"bad": "bad"}.get(kind, kind if kind in ("ok", "warn") else ""))
            bar.set_margin_top(6)
            col.pack_start(bar, False, False, 0)
            if grow:
                self.on_map(bar, lambda: self.tween(bar, 0.0, max(0.0, min(1.0, progress)), self.t["chartMs"], bar.set_fraction, key="_gk_bar"))
        if roll:
            self.on_map(col.value, lambda: self.count_to(col.value, value))

        def set_(v, s=None, p=None):
            self.count_to(col.value, v)
            if s is not None:
                col.subl.set_text(s)
            if p is not None and bar is not None:
                bar.set(p)
        col.set = set_
        card = self.card(col)
        card.set, card.value = set_, col.value
        return card

    def meter(self, value=0.0, kind="", thick=False):
        """A thin progress bar (0..1). kind: '', ok, warn, bad. .set(v) updates; auto-colours via .auto(v)."""
        pb = Gtk.ProgressBar()
        pb.set_fraction(max(0.0, min(1.0, value)))
        ctx = pb.get_style_context()
        if kind:
            ctx.add_class(kind)
        if thick:
            ctx.add_class("thick")

        def set_(v, k=None):
            v = max(0.0, min(1.0, v))
            ms = self.tok(pb, "barAnimMs")
            if ms and self.t["anims"]:
                self.tween(pb, pb.get_fraction(), v, ms, pb.set_fraction, key="_gk_bar")
            else:
                pb.set_fraction(v)
            if k is not None:
                for c in ("ok", "warn", "bad"):
                    ctx.remove_class(c)
                if k:
                    ctx.add_class(k)
        pb.set = set_
        pb.auto = lambda v, warn=0.7, bad=0.9: set_(v, "bad" if v >= bad else "warn" if v >= warn else "")
        return pb

    def ring(self, value=0.0, size=64, label="", kind=""):
        """A circular gauge drawn with cairo in palette colours, with `label` centred. .set(v, label)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_valign(Gtk.Align.CENTER)
        st = {"v": value, "label": label}
        role = {"": "accent", "ok": "ok", "warn": "warn", "bad": "error"}.get(kind, "accent")

        def draw(w, cr):
            a = w.get_allocation()
            cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 - 5
            cr.set_line_width(6)
            cr.set_line_cap(1)
            cr.set_source_rgba(*self.rgb("fg"), 0.11)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.stroke()
            if st["v"] > 0.002:
                cr.set_source_rgb(*self.rgb(role))
                cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(st["v"], 1.0))
                cr.stroke()
            if st["label"]:
                cr.set_source_rgb(*self.rgb("fg"))
                cr.select_font_face(self.font, 0, 1)
                cr.set_font_size(r * 0.55)
                ext = cr.text_extents(st["label"])
                cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy - ext.height / 2 - ext.y_bearing)
                cr.show_text(st["label"])
            return False
        area.connect("draw", draw)

        def set_(v, lab=None):
            st["v"] = v
            if lab is not None:
                st["label"] = lab
            area.queue_draw()
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    def spark(self, values=(), width=120, height=32, role="accent"):
        """A filled sparkline in palette colours. .set(values)."""
        area = Gtk.DrawingArea()
        area.set_size_request(width, height)
        area.set_valign(Gtk.Align.CENTER)
        st = {"v": list(values)}

        def draw(w, cr):
            v = st["v"]
            a = w.get_allocation()
            if len(v) < 2:
                return False
            lo, hi = min(v), max(v)
            span = (hi - lo) or 1.0
            pts = [(i * a.width / (len(v) - 1), a.height - 3 - (x - lo) / span * (a.height - 6)) for i, x in enumerate(v)]
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.set_source_rgb(*self.rgb(role))
            cr.set_line_width(2)
            cr.set_line_join(1)
            cr.stroke_preserve()
            cr.line_to(a.width, a.height)
            cr.line_to(0, a.height)
            cr.close_path()
            cr.set_source_rgba(*self.rgb(role), 0.16)
            cr.fill()
            return False
        area.connect("draw", draw)

        def set_(vals):
            st["v"] = list(vals)
            area.queue_draw()
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    AVATAR_ROLES = ["accent", "link", "teal", "ok", "warn", "peach", "match", "info"]

    def avatar(self, text, size=36, role=None, glyph=None):
        """A round monogram (or an emoji `glyph`). Colour is picked from the palette by hashing `text` unless
        `role` is given. `.look(role=, glyph=)` changes it afterwards."""
        roles = self.AVATAR_ROLES
        state = {"role": role or roles[sum(map(ord, text)) % len(roles)], "glyph": glyph}
        lb = self.label(glyph or (text.strip()[:1] or "?").upper(), "gk-avatar", 0.5)
        lb.set_size_request(size, size)
        lb.set_valign(Gtk.Align.CENTER)
        lb.set_halign(Gtk.Align.CENTER)
        prov = Gtk.CssProvider()

        def paint(_k=None):
            fs = size * (0.5 if state["glyph"] else 0.42)
            prov.load_from_data(f".gk-avatar {{ background: #{self.c.get(state['role'], '888888')}; font-size: {fs}px; }}".encode())

        def look(role=None, glyph=None):
            if role:
                state["role"] = role
            if glyph is not None:
                state["glyph"] = glyph or None
                lb.set_text(glyph or (text.strip()[:1] or "?").upper())
            paint()
        paint()
        lb.look = look
        lb.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.on_change(paint, lb)
        return lb

    def portrait(self, name, size=160, role=None, glyph=None, image=None):
        """A big round avatar drawn with cairo: a photo (`image` path), an emoji `glyph` or a monogram on a palette colour.
        It takes `size` x `size` and draws smaller (so the layout never moves) until focused: `.set_focus(0..1)` grows
        it, lights a ring and a glow; `.set_focus(v, animate=True)` eases there. `.enter(delay_ms)` plays the entrance,
        `.pulse()` the "chosen" bump, `.look(role=, glyph=, image=)` changes what it shows (image "" = no photo)."""
        roles = self.AVATAR_ROLES
        st = {"role": role or roles[sum(map(ord, name)) % len(roles)], "glyph": glyph or None, "pb": None,
              "focus": 0.0, "enter": 1.0, "pulse": 0.0, "img": None, "name": name}
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)

        def load(path):
            st["pb"] = st["img"] = None
            if path:
                try:
                    st["pb"] = GdkPixbuf.Pixbuf.new_from_file(path)
                except (GLib.Error, OSError):
                    pass
        load(image)

        def draw(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            cx, cy = ww / 2, hh / 2
            f, e = st["focus"], st["enter"]
            k = (0.88 + 0.12 * f) * (0.92 + 0.08 * e) * (1 + 0.04 * st["pulse"])
            half = min(ww, hh) / 2
            rad = half * 0.70 * k
            alpha = (0.55 + 0.45 * f) * e
            ar, ag, ab = self.rgb("accent")
            if f > 0.01:                                         # one thin ring, nothing else
                cr.set_source_rgba(ar, ag, ab, f * e)
                cr.set_line_width(3)
                cr.arc(cx, cy, rad + 8, 0, 6.2832)
                cr.stroke()
            cr.set_source_rgba(0, 0, 0, 0.18 * alpha)            # soft contact shadow
            cr.arc(cx, cy + rad * 0.05, rad * 1.01, 0, 6.2832)
            cr.fill()
            cr.push_group()
            cr.arc(cx, cy, rad, 0, 6.2832)
            cr.clip()
            pb = st["pb"]
            r, g, b = self.rgb(st["role"])
            if pb is None or pb.get_has_alpha():                 # artwork with a see-through background sits on the colour
                lin = cairo.LinearGradient(cx, cy - rad, cx, cy + rad)
                lin.add_color_stop_rgb(0, min(1, r * 1.12 + 0.04), min(1, g * 1.12 + 0.04), min(1, b * 1.12 + 0.04))
                lin.add_color_stop_rgb(1, r * 0.82, g * 0.82, b * 0.82)
                cr.set_source(lin)
                cr.paint()
            if pb is not None:
                d = max(1, int(rad * 2))
                if st["img"] is None or st["img"][0] != d:
                    c = (max if not pb.get_has_alpha() else min)(d / pb.get_width(), d / pb.get_height())
                    sc = pb.scale_simple(max(1, int(pb.get_width() * c)), max(1, int(pb.get_height() * c)),
                                         GdkPixbuf.InterpType.BILINEAR)
                    st["img"] = (d, sc)
                sc = st["img"][1]
                Gdk.cairo_set_source_pixbuf(cr, sc, cx - sc.get_width() / 2, cy - sc.get_height() / 2)
                cr.paint()
            else:
                text = st["glyph"] or (st["name"].strip()[:1] or "?").upper()
                lay = PangoCairo.create_layout(cr)
                fd = Pango.FontDescription("Sans %s" % ("" if st["glyph"] else "Bold "))
                fd.set_absolute_size(rad * (1.05 if st["glyph"] else 0.95) * Pango.SCALE)
                lay.set_font_description(fd)
                lay.set_text(text, -1)
                tw, th = lay.get_pixel_size()
                if st["glyph"]:
                    cr.set_source_rgb(1, 1, 1)
                else:
                    cr.set_source_rgb(*self.rgb("onAccent"))
                cr.move_to(cx - tw / 2, cy - th / 2)
                PangoCairo.show_layout(cr, lay)
            cr.pop_group_to_source()
            cr.paint_with_alpha(alpha)
            return False
        area.connect("draw", draw)

        def set_focus(v, animate=False):
            if animate:
                def step(x):
                    st["focus"] = x
                    area.queue_draw()
                self.tween(area, st["focus"], v, 240, step, key="_gk_pf")
            else:
                st["focus"] = v
                area.queue_draw()

        def enter(delay=0):
            st["enter"] = 0.0
            area.queue_draw()

            def go():
                def step(x):
                    st["enter"] = x
                    area.queue_draw()
                self.tween(area, 0.0, 1.0, 360, step, key="_gk_pe")
                return False
            GLib.timeout_add(int(self.ms(delay)) + 1, go)

        def pulse():
            def step(x):
                st["pulse"] = math.sin(x * 3.14159)
                area.queue_draw()
            self.tween(area, 0.0, 1.0, 380, step, key="_gk_pp", ease=lambda x: x)

        def look(role=None, glyph=None, image=None):
            if role:
                st["role"] = role
            if glyph is not None:
                st["glyph"] = glyph or None
            if image is not None:
                load(image)
            area.queue_draw()
        def set_name_text(text):                                 # the monogram follows the name
            st["name"] = text
            area.queue_draw()
        area.set_focus, area.enter, area.pulse, area.look, area.set_name_text = set_focus, enter, pulse, look, set_name_text
        self.on_change(lambda _k=None: area.queue_draw(), area)
        return area

    def qr(self, text, size=260):
        """A QR code for `text` (needs the python `segno` package; without it a text note). Dark modules on whichever of
        bg/fg is lighter, so a phone camera reads it in any theme."""
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)
        state = {"rows": None}

        def set_text(t):
            try:
                import segno
                state["rows"] = [list(r) for r in segno.make(t, error="m", micro=False).matrix]
            except Exception:                                   # no segno, or the text does not fit
                state["rows"] = None
            area.queue_draw()

        def draw(w, cr):
            rows = state["rows"]
            ww = w.get_allocated_width()
            lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            a, b = self.rgb("bg"), self.rgb("fg")
            light, dark = (a, b) if lum(a) > lum(b) else (b, a)
            r = 18

            def rounded(inset=0.0):
                cr.new_sub_path()
                cr.arc(r, r, r - inset, 3.1416, 4.7124)
                cr.arc(ww - r, r, r - inset, 4.7124, 0)
                cr.arc(ww - r, ww - r, r - inset, 0, 1.5708)
                cr.arc(r, ww - r, r - inset, 1.5708, 3.1416)
                cr.close_path()
            if not rows:                                         # no segno / text too long: a quiet placeholder, not a blank tile
                fg = self.rgb("fg")
                rounded(0.5)
                cr.set_source_rgba(*fg, 0.04)
                cr.fill_preserve()
                cr.set_source_rgba(*fg, 0.18)
                cr.set_line_width(1)
                cr.set_dash([4, 4])
                cr.stroke()
                cr.set_dash([])
                cr.set_source_rgba(*self.rgb("dim"), 1)
                cr.select_font_face("sans", 0, 1)
                cr.set_font_size(max(11, ww * 0.12))
                ext = cr.text_extents("QR")
                cr.move_to((ww - ext.width) / 2 - ext.x_bearing, (ww - ext.height) / 2 - ext.y_bearing)
                cr.show_text("QR")
                return False
            cr.set_source_rgb(*light)
            rounded()
            cr.fill()
            n = len(rows) + 4                                    # quiet zone of two modules
            m = ww / n
            cr.set_source_rgb(*dark)
            for y, row in enumerate(rows):
                for x, v in enumerate(row):
                    if v:
                        cr.rectangle((x + 2) * m, (y + 2) * m, m + 0.5, m + 0.5)
            cr.fill()
            return False
        area.connect("draw", draw)
        area.set_text = set_text
        set_text(text)
        self.on_change(lambda _k=None: area.queue_draw(), area)
        return area

    def _glass_redraw(self):
        for w in list(getattr(self, "_glass_widgets", [])):
            try:
                w.queue_draw()
            except Exception:                                    # destroyed
                self._glass_widgets.remove(w)

    def glass(self, widget, radius=22, strong=False):
        """Make `widget` (any container) a frosted-glass pane: the blurred wallpaper of the nearest `backdrop()` shows
        through, under a tint, a soft top light and a hairline edge. A `accent` style class on it lights an accent ring (a
        cursor). Without a backdrop it is a plain translucent panel. Returns the widget."""
        if not hasattr(self, "_glass_widgets"):
            self._glass_widgets = []
        self._glass_widgets.append(widget)
        widget.connect("destroy", lambda w: w in self._glass_widgets and self._glass_widgets.remove(w))
        widget.get_style_context().add_class("gk-glass")

        def pane(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            if ww < 4 or hh < 4:
                return False
            rad = min(radius, ww / 2, hh / 2)
            cr.new_sub_path()
            cr.arc(rad, rad, rad, math.pi, 1.5 * math.pi)
            cr.arc(ww - rad, rad, rad, 1.5 * math.pi, 0)
            cr.arc(ww - rad, hh - rad, rad, 0, 0.5 * math.pi)
            cr.arc(rad, hh - rad, rad, 0.5 * math.pi, math.pi)
            cr.close_path()
            cr.save()
            cr.clip_preserve()
            src = getattr(self, "_glass_src", None)
            pos = w.translate_coordinates(src, 0, 0) if src is not None and src.get_realized() else None
            if pos is not None and self.t.get("glass", 40) > 0:
                bl = src.blurred(src.get_allocated_width(), src.get_allocated_height())
                cr.set_source_surface(bl, -pos[0], -pos[1])
                cr.paint()
            r, g, b = self.rgb("panel")
            tint = self.t.get("glass", 40) / 100 * (1.3 if strong else 1.0)
            cr.set_source_rgba(r, g, b, min(0.92, tint if pos is not None else 0.7))
            cr.paint()
            lit = w.get_style_context().has_class("accent")
            if lit:
                ar, ag, ab = self.rgb("accent")
                cr.set_source_rgba(ar, ag, ab, 0.16)
                cr.paint()
            lg = cairo.LinearGradient(0, 0, 0, hh)                # soft light from above
            lg.add_color_stop_rgba(0, 1, 1, 1, 0.10 * self.t.get("gloss", 60) / 60)
            lg.add_color_stop_rgba(0.45, 1, 1, 1, 0.0)
            cr.set_source(lg)
            cr.paint()
            cr.restore()
            cr.set_line_width(1.5 if lit else 1.0)                # hairline edge
            if lit:
                cr.set_source_rgba(*self.rgb("accent"), 0.9)
            else:
                cr.set_source_rgba(1, 1, 1, 0.16)
            cr.new_sub_path()
            cr.arc(rad, rad, rad, math.pi, 1.5 * math.pi)
            cr.arc(ww - rad, rad, rad, 1.5 * math.pi, 0)
            cr.arc(ww - rad, hh - rad, rad, 0, 0.5 * math.pi)
            cr.arc(rad, hh - rad, rad, 0.5 * math.pi, math.pi)
            cr.close_path()
            cr.stroke()
            return False
        widget.connect("draw", pane)
        return widget

    def pane(self, child, pad=24, radius=26, strong=False):
        """A padded glass panel around `child`."""
        box = Gtk.Box()
        for side in ("start", "end", "top", "bottom"):
            getattr(box, "set_margin_" + side)(pad)
        box.pack_start(child, True, True, 0)
        outer = Gtk.Box()
        outer.pack_start(box, True, True, 0)
        return self.glass(outer, radius, strong)

    def backdrop(self, path, dim=0.5, glow=False):
        """A full-size picture behind a window's content (put it in a Gtk.Overlay): scaled to cover, centred, under a
        scrim of the panel colour (`dim` 0-1) so text stays readable. No path, or an unreadable file: the plain panel.
        `.set_image(path, fade=True)` swaps the picture (crossfading when `fade`).
        glow=True adds soft coloured light that drifts slowly; `.aim(x, y, role)` glides the main light to a spot
        (fractions of the area) in a palette colour. The flattened picture is cached, the light drawn at low
        resolution, so the animation stays cheap on a CPU-rendered surface."""
        area = Gtk.DrawingArea()
        state = {"pb": None, "path": None, "prev": None, "mix": 1.0, "x": 0.5, "y": 0.5, "c": None, "t": 0.0, "last": 0}
        cache = {}
        self._glass_src = area

        def flat(ww, hh):
            """The picture covering the area, under the scrim, as one surface."""
            if cache.get("size") != (ww, hh):
                cache.clear()
                cache["size"] = (ww, hh)
                pb = state["pb"]
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ww, hh)
                c = cairo.Context(surf)
                if pb is not None:
                    k = max(ww / pb.get_width(), hh / pb.get_height())
                    img = pb.scale_simple(max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k)),
                                          GdkPixbuf.InterpType.BILINEAR)
                    Gdk.cairo_set_source_pixbuf(c, img, (ww - img.get_width()) / 2, (hh - img.get_height()) / 2)
                    c.paint()
                r, g, b = self.rgb("bg")
                c.set_source_rgba(r, g, b, dim if pb is not None else 1.0)
                c.paint()
                cache["flat"] = surf
            return cache["flat"]

        def blurred(ww, hh):
            """The picture, heavily blurred, covering the area: what a frosted panel shows through itself."""
            if cache.get("bsize") != (ww, hh):
                cache["bsize"] = (ww, hh)
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ww, hh)
                c = cairo.Context(surf)
                pb = state["pb"]
                if pb is not None:
                    k = max(ww / pb.get_width(), hh / pb.get_height())
                    f = 14                                                # blur radius: shrink 14x, scale back up smooth
                    sw, sh = max(1, int(pb.get_width() * k / f)), max(1, int(pb.get_height() * k / f))
                    small = pb.scale_simple(sw, sh, GdkPixbuf.InterpType.HYPER)
                    c.translate((ww - sw * f) / 2, (hh - sh * f) / 2)
                    c.scale(f, f)
                    Gdk.cairo_set_source_pixbuf(c, small, 0, 0)
                    c.get_source().set_filter(cairo.FILTER_BILINEAR)
                    c.paint()
                    c.identity_matrix()
                r, g, b = self.rgb("bg")
                c.set_source_rgba(r, g, b, dim * 0.7 if pb is not None else 1.0)
                c.paint()
                cache["blur"] = surf
            return cache["blur"]
        area.blurred = blurred

        def set_image(path, fade=False):
            if path == state["path"] and state["pb"] is not None:
                return
            state["prev"] = cache.get("flat") if fade else None
            state["path"] = path
            try:
                state["pb"] = GdkPixbuf.Pixbuf.new_from_file(path) if path else None
            except (GLib.Error, OSError):
                state["pb"] = None
            cache.pop("size", None)
            cache.pop("bsize", None)
            self._glass_redraw()
            if state["prev"] is not None:
                state["mix"] = 0.0

                def step(v):
                    state["mix"] = v
                    area.queue_draw()
                self.tween(area, 0.0, 1.0, 420, step, key="_gk_bd")
            else:
                state["mix"] = 1.0
            area.queue_draw()

        def draw_glow(cr, ww, hh):
            sc = 8                                                # drawn at 1/8 size, scaled up smooth
            sw, sh = max(1, ww // sc), max(1, hh // sc)
            if cache.get("gsize") != (sw, sh):
                cache["gsize"] = (sw, sh)
                cache["gsurf"] = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
            surf = cache["gsurf"]
            c = cairo.Context(surf)
            c.set_operator(cairo.OPERATOR_CLEAR)
            c.paint()
            c.set_operator(cairo.OPERATOR_OVER)
            r, g, b = state["c"] or self.rgb("accent")
            t, big = state["t"], max(sw, sh)
            for bx, by, rad, a, col in (
                    (state["x"], state["y"], 0.62, 0.30, (r, g, b)),
                    (0.5 + 0.30 * math.sin(t * 0.21), 0.55 + 0.20 * math.cos(t * 0.17), 0.55, 0.12, (r, g, b)),
                    (0.5 + 0.35 * math.cos(t * 0.13 + 1.0), 0.25 + 0.20 * math.sin(t * 0.19), 0.45, 0.10, self.rgb("accent2"))):
                gr = cairo.RadialGradient(bx * sw, by * sh, 0, bx * sw, by * sh, rad * big)
                gr.add_color_stop_rgba(0, col[0], col[1], col[2], a)
                gr.add_color_stop_rgba(1, col[0], col[1], col[2], 0.0)
                c.set_source(gr)
                c.paint()
            cr.save()
            cr.scale(ww / sw, hh / sh)
            cr.set_source_surface(surf, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_BILINEAR)
            cr.paint()
            cr.restore()

        def draw(w, cr):
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            cur = flat(ww, hh)
            prev = state["prev"] if state["mix"] < 1.0 else None
            if prev is not None:
                cr.set_source_surface(prev, 0, 0)
                cr.paint()
            cr.set_source_surface(cur, 0, 0)
            cr.paint_with_alpha(state["mix"] if prev is not None else 1.0)
            if glow:
                draw_glow(cr, ww, hh)
            return False
        area.connect("draw", draw)
        area.connect("style-updated", lambda *a: (cache.pop("size", None), cache.pop("bsize", None), area.queue_draw()))
        self.on_change(lambda _k=None: (cache.pop("size", None), cache.pop("bsize", None), area.queue_draw(), self._glass_redraw()), area)

        if glow:
            def tick(w, clock):
                now = clock.get_frame_time()
                if now - state["last"] > 40000:                   # 25 fps is plenty for a slow glow
                    state["last"] = now
                    state["t"] = now / 1e6
                    area.queue_draw()
                return True
            area.add_tick_callback(tick)

            def aim(x, y, role):
                x0, y0, c0, c1 = state["x"], state["y"], state["c"] or self.rgb("accent"), self.rgb(role)

                def step(v):
                    state["x"], state["y"] = x0 + (x - x0) * v, y0 + (y - y0) * v
                    state["c"] = tuple(a + (b - a) * v for a, b in zip(c0, c1))
                self.tween(area, 0.0, 1.0, 520, step, key="_gk_am")
            area.aim = aim
        area.set_image = set_image
        set_image(path)
        return area

    def badge(self, text, kind=""):
        lb = self.label(str(text), "gk-badge " + kind, 0.5)
        lb.set_valign(Gtk.Align.CENTER)
        return lb

    def skeleton(self, width=160, height=14):
        """A pulsing placeholder bar for content that is still loading."""
        b = Gtk.Box()
        b.get_style_context().add_class("gk-skeleton")
        b.set_size_request(width, height)
        b.set_halign(Gtk.Align.START)
        t0 = [None]

        def tick(w, clock):
            import math
            now = clock.get_frame_time()
            t0[0] = now if t0[0] is None else t0[0]
            w.set_opacity(0.55 + 0.45 * math.sin((now - t0[0]) / 1e6 * 3.0) ** 2)
            return True
        if self.t["animSpeed"] > 0:
            b.add_tick_callback(tick)
        return b

    def tip(self, widget, text):
        widget.set_tooltip_text(text)
        return widget

    def page(self, widget, pad=None):
        """Wrap a content widget with the standard window padding."""
        pad = self.t["pad"] if pad is None else pad
        for side in ("start", "end"):
            getattr(widget, "set_margin_" + side)(pad)
        widget.set_margin_top(8)
        widget.set_margin_bottom(max(pad - 8, 8))
        return widget

    # ── v4 widgets ───────────────────────────────────────────────────────
    def checkbox(self, label="", active=False, cb=None):
        """A labelled check box. cb(active)."""
        c = Gtk.CheckButton()
        c.set_active(active)
        if label:
            c.add(self.label(label, "gk-check-label"))
        if cb:
            c.connect("toggled", lambda w: cb(w.get_active()))
        return c

    def radio_group(self, options, active, cb, horizontal=False):
        """Radio buttons. options: [(key, label)]; cb(key). .select(key) sets silently."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL,
                      spacing=self.t["gap"] if horizontal else 6)
        btns, first, quiet = {}, None, [False]
        for key, lab in options:
            r = Gtk.RadioButton.new_from_widget(first) if first else Gtk.RadioButton()
            first = first or r
            r.add(self.label(lab, "gk-check-label"))
            r.set_active(key == active)
            r.connect("toggled", lambda w, k=key: cb(k) if w.get_active() and not quiet[0] else None)
            btns[key] = r
            box.pack_start(r, False, False, 0)

        def select(key):
            quiet[0] = True
            btns[key].set_active(True)
            quiet[0] = False
        box.select, box.buttons = select, btns
        return box

    def spin(self, lo, hi, value, cb, step=1, width=5):
        """A − [value] + stepper. cb(value). .set(v) updates silently. The text is editable."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-spin")
        state = {"v": value, "mute": False}
        e = Gtk.Entry()
        e.set_width_chars(width)
        e.set_alignment(0.5)
        e.set_has_frame(False)

        def put(v, fire=True):
            v = max(lo, min(hi, v))
            if isinstance(step, int) and float(v).is_integer():
                v = int(v)
            state["v"] = v
            state["mute"] = True
            e.set_text(str(v))
            state["mute"] = False
            if fire:
                cb(v)

        def typed(w):
            if state["mute"]:
                return
            try:
                v = float(w.get_text())
            except ValueError:
                return
            state["v"] = max(lo, min(hi, int(v) if isinstance(step, int) else v))
            cb(state["v"])
        e.connect("changed", typed)
        e.connect("activate", lambda w: put(state["v"], False))
        e.connect("focus-out-event", lambda w, ev: (put(state["v"], False), False)[1])
        box.pack_start(self.button("−", lambda: put(state["v"] - step), "icon"), False, False, 0)
        box.pack_start(e, True, True, 0)
        box.pack_start(self.button("+", lambda: put(state["v"] + step), "icon"), False, False, 0)
        put(value, False)
        box.set = lambda v: put(v, False)
        box.entry = e
        box.set_valign(Gtk.Align.CENTER)
        return box

    def textarea(self, text="", placeholder="", height=90, on_change=None):
        """A multi-line text input in the field style. .get() / .set(text)."""
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_left_margin(4)
        tv.set_right_margin(4)
        buf = tv.get_buffer()
        buf.set_text(text)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(height)
        sw.add(tv)
        sw.get_style_context().add_class("gk-textarea")
        tv.connect("focus-in-event", lambda *a: (sw.get_style_context().add_class("focused"), False)[1])
        tv.connect("focus-out-event", lambda *a: (sw.get_style_context().remove_class("focused"), False)[1])
        if on_change:
            buf.connect("changed", lambda b: on_change(self._buf_text(b)))
        sw.get = lambda: self._buf_text(buf)
        sw.set = buf.set_text
        sw.view = tv
        return sw

    @staticmethod
    def _buf_text(b):
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False)

    def slider_value(self, lo, hi, value, cb, step=1, fmt="{:g}", width=190):
        """A slider with its value shown to the right. .set(v) updates silently."""
        box = Gtk.Box(spacing=10)
        val = self.label(fmt.format(value), "gk-dim gk-num", 1.0)
        val.set_width_chars(max(len(fmt.format(hi)), 3))
        sl = self.slider(lo, hi, value, lambda v: (val.set_text(fmt.format(v)), cb(v)), step)
        sl.set_size_request(width, -1)
        box.pack_start(sl, True, True, 0)
        box.pack_start(val, False, False, 0)

        def set_(v):
            sl.handler_block(sl.hid)
            sl.set_value(v)
            sl.handler_unblock(sl.hid)
            val.set_text(fmt.format(v))
        box.set, box.scale, box.value = set_, sl, val
        return box

    def toggle_chip(self, text, active=False, cb=None):
        """A filter chip that toggles. cb(active). .set_active(bool) works too."""
        b = Gtk.ToggleButton(label=text)
        b.set_can_focus(False)
        ctx = b.get_style_context()
        ctx.add_class("gk-togglechip")

        def sync(w):
            (ctx.add_class if w.get_active() else ctx.remove_class)("active")
            if cb:
                cb(w.get_active())
        b.set_active(active)
        b.connect("toggled", sync)
        if active:
            ctx.add_class("active")
        return b

    def tag_field(self, tags=(), cb=None, placeholder="Add tag"):
        """A box of removable chips plus an inline entry. cb(list) on change. .get_tags()."""
        box = Gtk.Box(spacing=8)
        box.get_style_context().add_class("gk-tagfield")
        chips_box = Gtk.Box(spacing=6)
        entry = Gtk.Entry()
        entry.set_placeholder_text(placeholder)
        entry.set_has_frame(False)
        entry.set_hexpand(True)
        state = {"tags": list(tags), "mute": False}

        def fire():
            if not state["mute"] and cb:
                cb(list(state["tags"]))

        def add_tag(txt):
            txt = txt.strip().strip(",")
            if not txt or txt in state["tags"]:
                return
            state["tags"].append(txt)
            fire()
            rebuild()

        def remove_tag(i):
            del state["tags"][i]
            fire()
            rebuild()

        def rebuild():
            state["mute"] = True
            for c in list(chips_box.get_children()):
                chips_box.remove(c)
            for i, tag in enumerate(state["tags"]):
                chip_box = Gtk.Box(spacing=0)
                chip_box.get_style_context().add_class("gk-chip")
                lbl = self.label(tag)
                lbl.set_valign(Gtk.Align.CENTER)
                chip_box.pack_start(lbl, False, False, 0)
                rm = self.button("✕", lambda i=i: remove_tag(i), "ghost icon sm")
                rm.set_valign(Gtk.Align.CENTER)
                chip_box.pack_start(rm, False, False, 0)
                chips_box.pack_start(chip_box, False, False, 0)
            box.show_all()
            state["mute"] = False

        def on_activate(e):
            add_tag(e.get_text())
            e.set_text("")

        def on_changed(e):
            txt = e.get_text()
            if "," in txt:
                for part in txt.split(","):
                    add_tag(part)
                e.set_text("")

        def on_key(_w, e):
            if e.keyval == Gdk.KEY_BackSpace and not entry.get_text() and state["tags"]:
                remove_tag(len(state["tags"]) - 1)
                return True
            return False

        entry.connect("activate", on_activate)
        entry.connect("changed", on_changed)
        entry.connect("key-press-event", on_key)
        box.pack_start(chips_box, False, False, 0)
        box.pack_start(entry, True, True, 0)
        box.get_tags = lambda: list(state["tags"])
        rebuild()
        return box

    def color_swatch(self, hexstr, cb, big=False):
        """A colour button: a swatch that opens a popover with hue / saturation / value sliders and a hex field.
        cb(hex6). .set(hex6) updates silently."""
        import colorsys
        btn = Gtk.Button()
        btn.set_can_focus(False)
        ctx = btn.get_style_context()
        ctx.add_class("gk-swatch")
        if big:
            ctx.add_class("big")
        st = {"hex": hexstr.lstrip("#"), "mute": False}
        prov = Gtk.CssProvider()
        ctx.add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

        def paint():
            prov.load_from_data(("button { background-color: #%s; }" % st["hex"]).encode())
        pop = Gtk.Popover.new(btn)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.get_style_context().add_class("gk-colorpop")
        sliders = {}
        hexf = self.field(st["hex"])
        hexf.set_max_length(7)
        hexf.set_width_chars(8)

        def hsv():
            r, g_, b = rgb(st["hex"])
            return colorsys.rgb_to_hsv(r, g_, b)

        def commit(fire=True):
            r, g_, b = colorsys.hsv_to_rgb(sliders["h"].get_value() / 360, sliders["s"].get_value() / 100, sliders["v"].get_value() / 100)
            st["hex"] = "%02x%02x%02x" % (round(r * 255), round(g_ * 255), round(b * 255))
            st["mute"] = True
            hexf.set_text(st["hex"])
            st["mute"] = False
            paint()
            if fire:
                cb(st["hex"])

        for key, lab, hi in (("h", "Hue", 360), ("s", "Saturation", 100), ("v", "Brightness", 100)):
            sl = self.slider(0, hi, 0, lambda v: None)
            sl.set_size_request(210, -1)
            sl.handler_block(sl.hid)
            sl.connect("value-changed", lambda w: None if st["mute"] else commit())
            sliders[key] = sl
            body.pack_start(self.form_row(lab, sl), False, False, 0)

        def load(hx):
            st["hex"] = hx.lstrip("#")
            h, s_, v = hsv()
            st["mute"] = True
            sliders["h"].set_value(h * 360)
            sliders["s"].set_value(s_ * 100)
            sliders["v"].set_value(v * 100)
            hexf.set_text(st["hex"])
            st["mute"] = False
            paint()

        def typed(t):
            t = t.lstrip("#")
            if st["mute"] or len(t) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in t):
                return
            load(t)
            cb(st["hex"])
        hexf.connect("changed", lambda w: typed(w.get_text()))
        body.pack_start(self.form_row("Hex", hexf), False, False, 0)
        body.show_all()
        pop.add(body)
        btn.connect("clicked", lambda b: pop.popup())
        load(st["hex"])
        btn.set = load
        btn.get_hex = lambda: st["hex"]
        return btn

    def accordion(self, title, child, open_=False):
        """A collapsible section: click the title to fold. .toggle(bool)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("gk-accordion")
        head = Gtk.Button()
        head.set_can_focus(False)
        head.get_style_context().add_class("gk-accordion-head")
        hb = Gtk.Box(spacing=8)
        hb.pack_start(self.label(title, "gk-name"), True, True, 0)
        arrow = self.label("▾" if open_ else "▸", "gk-dim", 0.5)
        hb.pack_end(arrow, False, False, 0)
        head.add(hb)
        body = Gtk.Box()
        body.get_style_context().add_class("gk-accordion-body")
        body.pack_start(child, True, True, 0)
        box.pack_start(head, False, False, 0)
        revealer = Gtk.Revealer()
        revealer.set_transition_duration(int(self.ms(self.t["slideMs"] * 0.6)))
        revealer.add(body)
        revealer.set_reveal_child(open_)
        box.pack_start(revealer, False, False, 0)

        def toggle(v=None):
            v = (not revealer.get_reveal_child()) if v is None else v
            revealer.set_reveal_child(v)
            arrow.set_text("▾" if v else "▸")
        head.connect("clicked", lambda b: toggle())
        box.toggle = toggle
        box.show_all()
        return box

    def stepper(self, steps, current=0):
        """A wizard progress line: numbered dots joined by lines. .set(index)."""
        box = Gtk.Box(spacing=8)
        dots, labs, lines = [], [], []

        def set_(cur):
            for i, (d, lb) in enumerate(zip(dots, labs)):
                dctx, lctx = d.get_style_context(), lb.get_style_context()
                for c in ("done", "current"):
                    dctx.remove_class(c)
                    lctx.remove_class(c)
                if i < cur:
                    dctx.add_class("done")
                    d.set_text("✓")
                else:
                    d.set_text(str(i + 1))
                    if i == cur:
                        dctx.add_class("current")
                        lctx.add_class("current")
            for i, ln in enumerate(lines):
                (ln.get_style_context().add_class if i < cur else ln.get_style_context().remove_class)("done")
        for i, name in enumerate(steps):
            d = self.label(str(i + 1), "gk-step", 0.5)
            d.set_valign(Gtk.Align.CENTER)
            lb = self.label(name, "gk-step-label")
            dots.append(d)
            labs.append(lb)
            box.pack_start(d, False, False, 0)
            box.pack_start(lb, False, False, 0)
            if i < len(steps) - 1:
                ln = Gtk.Box()
                ln.get_style_context().add_class("gk-step-line")
                ln.set_valign(Gtk.Align.CENTER)
                ln.set_size_request(28, 2)
                lines.append(ln)
                box.pack_start(ln, True, True, 0)
        box.set = set_
        set_(current)
        return box

    def rating(self, value=0, cb=None, n=5):
        """Star rating. cb(value). .set(v) silently."""
        box = Gtk.Box(spacing=0)
        stars = []

        def paint(v):
            for i, s_ in enumerate(stars):
                (s_.get_style_context().add_class if i < v else s_.get_style_context().remove_class)("on")
        for i in range(n):
            b = Gtk.Button(label="★")
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-star")
            b.connect("clicked", lambda _b, i=i: (paint(i + 1), cb(i + 1) if cb else None))
            stars.append(b)
            box.pack_start(b, False, False, 0)
        paint(value)
        box.set = paint
        return box

    def pagination(self, pages, current, cb):
        """‹ 1 2 3 › page buttons. cb(page index from 1). .set(n) silently."""
        box = Gtk.Box(spacing=2)
        btns = {}
        st = {"cur": current}

        def mark(n):
            st["cur"] = n
            for k, b in btns.items():
                (b.get_style_context().add_class if k == n else b.get_style_context().remove_class)("active")

        def go(n):
            n = max(1, min(pages, n))
            mark(n)
            cb(n)
        for lab, fn in (("‹", lambda: go(st["cur"] - 1)),):
            b = Gtk.Button(label=lab)
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-page")
            b.connect("clicked", lambda _b, fn=fn: fn())
            box.pack_start(b, False, False, 0)
        for n in range(1, pages + 1):
            b = Gtk.Button(label=str(n))
            b.set_can_focus(False)
            b.get_style_context().add_class("gk-page")
            b.connect("clicked", lambda _b, n=n: go(n))
            btns[n] = b
            box.pack_start(b, False, False, 0)
        nb = Gtk.Button(label="›")
        nb.set_can_focus(False)
        nb.get_style_context().add_class("gk-page")
        nb.connect("clicked", lambda _b: go(st["cur"] + 1))
        box.pack_start(nb, False, False, 0)
        mark(current)
        box.set = mark
        return box

    def kv(self, pairs):
        """Key / value list: dim keys left, values right. pairs: [(key, value)] (value str or widget)."""
        g = Gtk.Grid(column_spacing=self.t["pad"], row_spacing=6)
        for i, (k, v) in enumerate(pairs):
            g.attach(self.label(k, "gk-kv-key"), 0, i, 1, 1)
            w = v if isinstance(v, Gtk.Widget) else self.label(str(v), "gk-kv-val")
            w.set_halign(Gtk.Align.START)
            g.attach(w, 1, i, 1, 1)
        return g

    def table(self, columns, rows, numeric=()):
        """A simple data table: header row + zebra rows. columns: [str]; rows: [[cell]]; numeric: column indexes right-aligned."""
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.get_style_context().add_class("gk-table")
        g = Gtk.Grid()
        for c, name in enumerate(columns):
            h = self.label(name.upper(), "gk-table-head", 1.0 if c in numeric else 0.0)
            h.set_hexpand(True)
            g.attach(h, c, 0, 1, 1)
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                w = cell if isinstance(cell, Gtk.Widget) else self.label(str(cell), "gk-table-cell" + (" num" if c in numeric else "") + (" alt" if r % 2 else ""),
                                                                           1.0 if c in numeric else 0.0)
                if isinstance(cell, Gtk.Widget):
                    w.get_style_context().add_class("gk-table-cell")
                g.attach(w, c, r + 1, 1, 1)
        outer.pack_start(g, False, False, 0)
        return outer

    def bar_chart(self, values, labels=(), height=120, width=320, role="accent"):
        """Vertical bars (cairo, redrawn live). .set(values)."""
        da = Gtk.DrawingArea()
        da.set_size_request(width, height)
        st = {"v": list(values)}

        def draw(w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height()
            vs = st["v"]
            if not vs:
                return False
            top = max(max(vs), 1e-9)
            lab_h = 16 if labels else 0
            n = len(vs)
            gap = 8
            bw = max((W - gap * (n - 1)) / n, 2)
            r, g_, b = self.rgb(role)
            fr, fg_, fb = self.rgb("fg")
            for i, v in enumerate(vs):
                h = (H - lab_h - 4) * v / top
                x = i * (bw + gap)
                y = H - lab_h - h
                rad = min(bw / 2, self.t["rowRadius"] / 2, 8)
                cr.new_sub_path()
                cr.arc(x + bw - rad, y + rad, rad, -math.pi / 2, 0)
                cr.line_to(x + bw, H - lab_h)
                cr.line_to(x, H - lab_h)
                cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
                cr.close_path()
                cr.set_source_rgba(r, g_, b, 0.45 + 0.55 * v / top)
                cr.fill()
                if labels and i < len(labels):
                    cr.set_source_rgba(fr, fg_, fb, 0.55)
                    cr.set_font_size(10)
                    ext = cr.text_extents(str(labels[i]))
                    cr.move_to(x + (bw - ext.width) / 2, H - 3)
                    cr.show_text(str(labels[i]))
            return False
        da.connect("draw", draw)
        da.set = lambda v: (st.update(v=list(v)), da.queue_draw())
        return da

    def timeline(self, events):
        """Vertical timeline. events: [(when, title, detail)]."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for i, ev in enumerate(events):
            when, title = ev[0], ev[1]
            detail = ev[2] if len(ev) > 2 else ""
            row = Gtk.Box(spacing=12)
            rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            dot = Gtk.Box()
            dot.get_style_context().add_class("gk-timeline-dot")
            dot.set_halign(Gtk.Align.CENTER)
            dot.set_margin_top(5)
            rail.pack_start(dot, False, False, 0)
            if i < len(events) - 1:
                ln = Gtk.Box()
                ln.get_style_context().add_class("gk-timeline-line")
                ln.set_halign(Gtk.Align.CENTER)
                rail.pack_start(ln, True, True, 2)
            row.pack_start(rail, False, False, 0)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            col.set_margin_bottom(10)
            col.pack_start(self.label(when, "gk-caption"), False, False, 0)
            col.pack_start(self.label(title, "gk-name"), False, False, 0)
            if detail:
                col.pack_start(self.label(detail, "gk-sub"), False, False, 0)
            row.pack_start(col, True, True, 0)
            box.pack_start(row, False, False, 0)
        return box

    def notice(self, title, body="", kind="", on_close=None):
        """A toast-card with a coloured edge (kind: '', ok, warn, bad) and an optional close button."""
        row = Gtk.Box(spacing=10)
        row.get_style_context().add_class("gk-notice")
        if kind:
            row.get_style_context().add_class(kind)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.pack_start(self.label(title, "gk-notice-title"), False, False, 0)
        if body:
            lb = self.label(body, "gk-sub")
            lb.set_line_wrap(True)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            col.pack_start(lb, False, False, 0)
        row.pack_start(col, True, True, 0)
        if on_close:
            row.pack_end(self.button("✕", lambda: (on_close(), row.destroy()), "ghost icon sm"), False, False, 0)
        return row

    def notification(self, summary, body="", app="", icon=None, urgency=1, actions=(), on_action=None, on_close=None,
                     progress=None, markup=True, width=380):
        """A desktop notification card (guikit-notifd's popups, also fine inline): icon (a GdkPixbuf, an absolute
        path or an icon name), app name, summary, body (Pango markup; falls back to plain text when it does not
        parse), action buttons [(key, label)] -> on_action(key), progress 0..1 (the `value` hint). urgency 0 low
        (dimmed), 1 normal, 2 critical (error edge). A click on the card calls on_close() (dismiss); .ttl holds
        nothing: timing is the caller's. Returns a Gtk.EventBox."""
        eb = Gtk.EventBox()
        eb.set_size_request(width, -1)
        ctx = eb.get_style_context()
        ctx.add_class("gk-notif")
        ctx.add_class({0: "low", 2: "critical"}.get(urgency, "normal"))
        row = Gtk.Box(spacing=12)
        if icon is not None and icon != "":
            size = 44
            img = None
            try:
                if isinstance(icon, GdkPixbuf.Pixbuf):
                    pb = icon
                elif isinstance(icon, str) and os.path.isabs(icon):
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon, size, size, True)
                else:
                    pb = None
                    img = self.icon(str(icon), size, "dialog-information")
                if pb is not None:
                    if max(pb.get_width(), pb.get_height()) > size:
                        k = size / max(pb.get_width(), pb.get_height())
                        pb = pb.scale_simple(max(1, int(pb.get_width() * k)), max(1, int(pb.get_height() * k)),
                                             GdkPixbuf.InterpType.BILINEAR)
                    img = Gtk.Image.new_from_pixbuf(pb)
            except (GLib.Error, ValueError):
                img = None
            if img is not None:
                img.set_valign(Gtk.Align.START)
                img.get_style_context().add_class("gk-notif-icon")
                row.pack_start(img, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        if app:
            col.pack_start(self.label(app, "gk-notif-app"), False, False, 0)
        sm = self.label(summary or app or "", "gk-notif-summary")
        sm.set_line_wrap(True)
        sm.set_ellipsize(Pango.EllipsizeMode.NONE)
        col.pack_start(sm, False, False, 0)
        if body:
            lb = self.label("", "gk-notif-body")
            ok = False
            if markup:
                try:
                    Pango.parse_markup(body, -1, "\0")
                    lb.set_markup(body)
                    ok = True
                except GLib.Error:
                    pass
            if not ok:
                lb.set_text(body)
            lb.set_line_wrap(True)
            lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_lines(6)
            col.pack_start(lb, False, False, 0)
        if progress is not None:
            col.pack_start(self.meter(progress), False, False, 4)
        acts = [(k, lbl) for k, lbl in actions if k != "default"]
        if acts:
            bar = Gtk.Box(spacing=6)
            bar.set_margin_top(6)
            for k, lbl in acts[:3]:
                bar.pack_start(self.button(lbl or k, lambda k=k: on_action and on_action(k), "tonal sm"), True, True, 0)
            col.pack_start(bar, False, False, 0)
        row.pack_start(col, True, True, 0)
        for side, px in (("top", 12), ("bottom", 12), ("start", 14), ("end", 14)):    # an EventBox ignores CSS padding
            getattr(row, "set_margin_" + side)(px)
        eb.add(row)
        default = any(k == "default" for k, _l in actions)

        def click(_w, ev):
            if ev.button == 1 and default and on_action:
                on_action("default")
            elif ev.button in (1, 3) and on_close:
                on_close()
            return True
        eb.connect("button-release-event", click)
        self.hand(eb, "rowHandCursor")
        return eb

    def osd(self, icon="audio-volume-high-symbolic", value=0.0, text=None):
        """An on-screen display pill (volume, brightness): icon, level bar, value. .set(icon, value, text=None,
        muted=False) updates it in place (text defaults to the percentage)."""
        box = Gtk.Box(spacing=12)
        ctx = box.get_style_context()
        ctx.add_class("gk-osd")
        img = Gtk.Image()
        img.get_style_context().add_class("gk-osd-icon")
        bar = self.meter(value)
        bar.set_valign(Gtk.Align.CENTER)
        val = self.label("", "gk-osd-value", 1.0)
        box.pack_start(img, False, False, 0)
        box.pack_start(bar, True, True, 0)
        box.pack_start(val, False, False, 0)

        def set_(icon, value, text=None, muted=False):
            img.set_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            img.set_pixel_size(22)
            v = max(0.0, min(1.0, value))
            bar.set(v)
            val.set_text(text if text is not None else f"{round(v * 100)}%")
            (ctx.add_class if muted else ctx.remove_class)("muted")
        box.set = set_
        set_(icon, value, text)
        return box

    def link(self, text, cb=None):
        """An inline text link button."""
        b = Gtk.Button(label=text)
        b.set_can_focus(False)
        b.get_style_context().add_class("gk-link")
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_halign(Gtk.Align.START)
        if cb:
            b.connect("clicked", lambda _b: cb())
        return b

    def bubble(self, child=None, mine=False):
        """A chat message: a soft rounded box (your own messages tinted with the accent, `.error` class for failed
        ones). Content goes in `.inner` (a vertical box); returns the box."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        b.get_style_context().add_class("gk-bubble")
        if mine:
            b.get_style_context().add_class("mine")
        b.inner = b
        if child is not None:
            b.pack_start(child, False, False, 0)
        self.row_enter(b, "rowEnter", "rowEnterMs")
        return b

    def code_block(self, text):
        lb = self.label(text, "gk-code")
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        lb.set_line_wrap(bool(self.t["codeWrap"]))
        lb.set_selectable(bool(self.t["codeSelectable"]))
        return lb

    # ── terminals, diffs, markdown (agent front ends) ────────────────────
    def terminal(self, argv, cwd=None, env=None, on_exit=None, on_enter=None, on_activity=None, scrollback=20000, restart=True):
        """A real terminal (Vte) running argv in cwd, in the theme's ANSI colours and mono font. Nothing runs until
        .spawn(). env adds to the environment. Callbacks: on_exit(status), on_enter() when Enter is pressed (a prompt
        was sent; return True to hold the key back and send it later with .send_enter()), on_activity() at most
        twice a second while the output changes. With `restart`, Enter after the
        program exited starts it again. Ctrl+Shift+C / V copy / paste. Returns a box: .spawn(), .insert(text) (pasted,
        then focused), .feed(text) (shown, not sent), .term, .started, .dead, .pid. Without Vte it is an empty state."""
        try:
            gi.require_version("Vte", "2.91")
            from gi.repository import Vte
        except (ImportError, ValueError):
            box = self.empty("⌨", "No terminal here: this program was built without Vte")
            box.spawn = box.insert = box.feed = box.send_enter = lambda *_a: None
            box.term, box.started, box.dead, box.pid = None, False, True, None
            return box
        box = Gtk.Box()
        box.get_style_context().add_class("gk-terminal")
        term = Vte.Terminal()
        mono, size = mono_font()
        term.set_font(Pango.FontDescription(f"{mono} {size}"))
        term.set_scrollback_lines(scrollback)
        term.set_mouse_autohide(True)
        term.set_allow_hyperlink(True)
        box.pack_start(term, True, True, 0)
        box.pack_start(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=term.get_vadjustment()), False, False, 0)
        box.term, box.started, box.dead, box.pid = term, False, False, None
        last = [0]

        def rgba(role_or_hex):
            c = Gdk.RGBA()
            c.parse("#" + (self.c.get(role_or_hex) or role_or_hex))
            return c

        def recolor(_k=None):
            term.set_colors(rgba("fg"), rgba("bg"), [rgba(h) for h in load_ansi(self.c)])
        recolor()
        self.on_change(recolor, box)

        def spawned(_t, pid, err, *_a):
            box.pid = pid if pid and pid > 0 else None
            if box.pid is None:                          # could not start: Enter (with restart) tries again
                box.dead = True
                msg = err.message if err else "could not start"
                hint = " - press Enter to try again" if restart else ""
                term.feed(f"\r\n\x1b[2m[{os.path.basename(str(argv[0]))}: {msg}{hint}]\x1b[0m\r\n".encode())

        def spawn():
            box.dead, box.started = False, True
            envv = [f"{k}={v}" for k, v in {**os.environ, **(env or {})}.items()]
            term.spawn_async(Vte.PtyFlags.DEFAULT, str(cwd or os.getcwd()), [str(a) for a in argv], envv,
                             GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, spawned)

        def exited(_t, status):
            box.dead, box.pid = True, None
            hint = " - press Enter to start it again" if restart else ""
            term.feed(f"\r\n\x1b[2m[{os.path.basename(str(argv[0]))} exited ({status}){hint}]\x1b[0m\r\n".encode())
            if on_exit:
                on_exit(status)

        def key(_t, ev):
            enter = ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
            if box.dead and enter and restart:
                term.reset(True, True)
                spawn()
                return True
            cs = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
            if (ev.state & cs) == cs and ev.keyval in (Gdk.KEY_C, Gdk.KEY_c):
                term.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if (ev.state & cs) == cs and ev.keyval in (Gdk.KEY_V, Gdk.KEY_v):
                term.paste_clipboard()
                return True
            if enter and on_enter and not box.dead:
                return bool(on_enter())
            return False

        def changed(_t):
            now = GLib.get_monotonic_time()
            if on_activity and now - last[0] > 500000:
                last[0] = now
                on_activity()
        term.connect("child-exited", exited)
        term.connect("key-press-event", key)
        term.connect("contents-changed", changed)

        def insert(text):
            term.paste_text(text)
            term.grab_focus()
        box.spawn, box.insert = spawn, insert
        box.send_enter = lambda: term.feed_child(b"\r")
        box.feed = lambda text: term.feed(text.encode() if isinstance(text, str) else text)
        return box

    _ANSI_RE = None

    def diff_view(self, diff_text="", on_hunk=None, files=True):
        """A unified diff (git diff output) in the mono font: old / new line numbers in a dim gutter, added and removed
        lines tinted ok / error, hunk headers in info, one bold header per file (with +adds −dels when `files`).
        on_hunk(path, index, hunk_text) adds a small "Undo hunk" button to each hunk header.
        .set(diff_text), .files() -> [(path, adds, dels)], .scroll_to(path). Returns a scrolled window."""
        import re
        if Kit._ANSI_RE is None:
            Kit._ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_monospace(True)
        tv.set_left_margin(6)
        tv.set_right_margin(10)
        tv.set_wrap_mode(Gtk.WrapMode.CHAR if self.t["codeWrap"] else Gtk.WrapMode.NONE)
        tv.get_style_context().add_class("gk-diff")
        buf = tv.get_buffer()
        tags = {n: buf.create_tag(n) for n in ("add", "del", "hunk", "meta", "file", "gutter", "ctx")}
        st = {"files": [], "marks": {}, "text": ""}

        def rgba(role, a=1.0):
            r, g, b = self.rgb(role)
            return Gdk.RGBA(r, g, b, a)

        def paint(_k=None):
            tags["add"].set_property("foreground-rgba", rgba("ok"))
            tags["add"].set_property("paragraph-background-rgba", rgba("ok", 0.10))
            tags["del"].set_property("foreground-rgba", rgba("error"))
            tags["del"].set_property("paragraph-background-rgba", rgba("error", 0.10))
            tags["hunk"].set_property("foreground-rgba", rgba("info"))
            tags["hunk"].set_property("paragraph-background-rgba", rgba("info", 0.07))
            tags["meta"].set_property("foreground-rgba", rgba("dim"))
            tags["ctx"].set_property("foreground-rgba", rgba("sub"))
            tags["gutter"].set_property("foreground-rgba", rgba("dim", 0.75))
            tags["file"].set_property("foreground-rgba", rgba("fg"))
            tags["file"].set_property("weight", Pango.Weight.BOLD)
            tags["file"].set_property("paragraph-background-rgba", rgba("fg", 0.06))
            tags["file"].set_property("pixels-above-lines", 10)
            tags["file"].set_property("pixels-below-lines", 4)
        paint()
        self.on_change(paint, tv)

        def parse(text):
            """-> [(path, [lines of (kind, old_no, new_no, text)], adds, dels, hunks)]"""
            out, cur, old, new = [], None, 0, 0
            for line in Kit._ANSI_RE.sub("", text).splitlines():
                if line.startswith("diff --git "):
                    m = re.match(r"diff --git a/(.*) b/(.*)", line)
                    cur = [m.group(2) if m else line[11:], [], 0, 0, []]
                    out.append(cur)
                    continue
                if cur is None:                      # a bare hunk list without "diff --git" headers
                    cur = ["", [], 0, 0, []]
                    out.append(cur)
                if line.startswith(("+++ ", "--- ")):
                    if line.startswith("+++ ") and not cur[0]:
                        cur[0] = line[4:].removeprefix("b/")
                    continue
                if line.startswith("@@"):
                    m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", line)
                    old, new = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
                    cur[4].append([line])
                    cur[1].append(("hunk", None, None, line))
                elif line.startswith("+"):
                    cur[1].append(("add", None, new, line))
                    cur[2] += 1
                    new += 1
                elif line.startswith("-"):
                    cur[1].append(("del", old, None, line))
                    cur[3] += 1
                    old += 1
                elif line.startswith(" "):
                    cur[1].append(("ctx", old, new, line))
                    old, new = old + 1, new + 1
                else:
                    if cur[1] and not line.startswith(("index ", "similarity ")):
                        cur[1].append(("meta", None, None, line))
                    elif line.startswith(("new file", "deleted file", "Binary", "rename ")):
                        cur[1].append(("meta", None, None, line))
                    continue
                if cur[4] and not line.startswith("@@"):
                    cur[4][-1].append(line)
            return out

        def hunk_button(path, idx, body):
            b = self.button("Undo hunk", lambda: on_hunk(path, idx, body), "sm ghost")
            b.set_tooltip_text("Revert just this part of the change")
            return b

        def set_(text):
            st["text"] = text or ""
            buf.set_text("")
            st["marks"].clear()
            parsed = parse(st["text"])
            st["files"] = [(p, a, d) for p, _l, a, d, _h in parsed]
            end = buf.get_end_iter
            if not parsed:
                buf.insert_with_tags(end(), "No changes\n", tags["meta"])
                return
            for path, lines, adds, dels, hunks in parsed:
                st["marks"][path] = buf.create_mark(None, end(), True)
                if files:
                    buf.insert_with_tags(end(), f" {path or '(diff)'}   +{adds} −{dels}\n", tags["file"])
                hi = -1
                for kind, o, n, line in lines:
                    gut = f"{'' if o is None else o:>5} {'' if n is None else n:>5}  "
                    if kind == "hunk":
                        hi += 1
                        buf.insert_with_tags(end(), " " * 13, tags["gutter"], tags["hunk"])
                        buf.insert_with_tags(end(), line + "  ", tags["hunk"])
                        if on_hunk and hi < len(hunks):
                            w = hunk_button(path, hi, "\n".join(hunks[hi]) + "\n")
                            tv.add_child_at_anchor(w, buf.create_child_anchor(end()))
                            w.show_all()
                        buf.insert_with_tags(end(), "\n", tags["hunk"])
                        continue
                    if kind == "meta":
                        buf.insert_with_tags(end(), " " * 13 + line + "\n", tags["meta"])
                        continue
                    buf.insert_with_tags(end(), gut, tags["gutter"], tags[kind])
                    buf.insert_with_tags(end(), line[1:] + "\n", tags[kind])

        def scroll_to(path):
            m = st["marks"].get(path)
            if m:
                tv.scroll_to_mark(m, 0.0, True, 0.0, 0.0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        sw.get_style_context().add_class("gk-diff-frame")
        sw.set, sw.files, sw.scroll_to, sw.view = set_, lambda: list(st["files"]), scroll_to, tv
        set_(diff_text)
        return sw

    def md_inline(self, text):
        """Pango markup for one line of markdown: `code`, **bold**, *em* / _em_, [links](url); the rest escaped."""
        import re
        teal = "#" + self.c.get("teal", DEFAULT_COLORS.get("teal", "94e2d5"))
        parts = re.split(r"(`[^`\n]+`)", text)
        out = []
        for i, seg in enumerate(parts):
            if i % 2:
                out.append(f'<span font_family="monospace" foreground="{teal}">{GLib.markup_escape_text(seg[1:-1])}</span>')
                continue
            s = GLib.markup_escape_text(seg)
            s = re.sub(r"\[([^\]\n]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
            s = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", s)
            s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
            s = re.sub(r"(?<![\w])_([^_\n]+)_(?![\w])", r"<i>\1</i>", s)
            out.append(s)
        return "".join(out)

    def markdown(self, text="", stream=False):
        """Rendered markdown for agent replies and summaries: # headings, paragraphs, - / 1. lists, > quotes, ``` fenced
        code (code_block), | tables | as mono text, and inline `code`, **bold**, *em*, [links](url). Text is selectable.
        .set(text) re-renders; .append(chunk) adds streamed text (rendering is batched per frame; an unclosed fence
        shows as code while it grows; `stream` is accepted but no longer changes anything). Returns a vertical box."""
        import re
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=max(4, self.token("gap") // 2))
        box.get_style_context().add_class("gk-markdown")
        st = {"text": text or "", "queued": False}

        def para(markup, cls="gk-body"):
            lb = self.label("", cls)
            lb.set_markup(markup)
            lb.set_line_wrap(True)
            lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lb.set_ellipsize(Pango.EllipsizeMode.NONE)
            lb.set_selectable(True)
            lb.set_can_focus(False)
            lb.set_xalign(0.0)
            return lb

        def blocks(src):
            lines, i, out = src.split("\n"), 0, []
            while i < len(lines):
                ln = lines[i]
                if ln.lstrip().startswith("```"):
                    body, i = [], i + 1
                    while i < len(lines) and not lines[i].lstrip().startswith("```"):
                        body.append(lines[i])
                        i += 1
                    out.append(("code", "\n".join(body)))
                    i += 1
                    continue
                m = re.match(r"^(#{1,6})\s+(.*)", ln)
                if m:
                    out.append(("h", (len(m.group(1)), m.group(2))))
                elif re.match(r"^\s*([-*+]|\d+[.)])\s+", ln):
                    items = []
                    while i < len(lines) and re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[i]):
                        mm = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)", lines[i])
                        items.append((len(mm.group(1)) // 2, "•" if mm.group(2) in "-*+" else mm.group(2), mm.group(3)))
                        i += 1
                    out.append(("list", items))
                    continue
                elif ln.startswith(">"):
                    q = []
                    while i < len(lines) and lines[i].startswith(">"):
                        q.append(lines[i].lstrip("> "))
                        i += 1
                    out.append(("quote", " ".join(q)))
                    continue
                elif ln.lstrip().startswith("|"):
                    t = []
                    while i < len(lines) and lines[i].lstrip().startswith("|"):
                        if not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):
                            t.append(lines[i].strip())
                        i += 1
                    out.append(("code", "\n".join(t)))
                    continue
                elif ln.strip():
                    p = [ln]
                    while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(#{1,6}\s|```|>|\s*([-*+]|\d+[.)])\s|\s*\|)", lines[i + 1]):
                        i += 1
                        p.append(lines[i])
                    out.append(("p", " ".join(s.strip() for s in p)))
                i += 1
            return out

        def render():
            st["queued"] = False
            for c in box.get_children():
                box.remove(c)
            for kind, val in blocks(st["text"]):
                if kind == "code":
                    w = self.code_block(val)
                    w.set_selectable(True)
                elif kind == "h":
                    lvl, t = val
                    w = para(self.md_inline(t), "gk-h2" if lvl <= 2 else "gk-body")
                    if lvl > 2:
                        w.set_markup(f"<b>{self.md_inline(t)}</b>")
                elif kind == "list":
                    w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    for depth, mark, t in val:
                        row = Gtk.Box(spacing=6)
                        row.set_margin_start(4 + depth * 16)
                        row.pack_start(self.label(mark, "gk-md-bullet"), False, False, 0)
                        row.pack_start(para(self.md_inline(t)), True, True, 0)
                        w.pack_start(row, False, False, 0)
                elif kind == "quote":
                    w = self.quote(val)
                else:
                    w = para(self.md_inline(val))
                box.pack_start(w, False, False, 0)
            box.show_all()
            return False

        def set_(t):
            st["text"] = t or ""
            render()

        def append(chunk):
            st["text"] += chunk
            if not st["queued"]:
                st["queued"] = True
                GLib.idle_add(render)
        box.set, box.append, box.text = set_, append, lambda: st["text"]
        self.on_change(lambda _k: render(), box)
        render()
        return box

    # ── status bits ──────────────────────────────────────────────────────
    LINE_STATES = {"running": "accent", "waiting": "warn", "done": "ok", "failed": "error", "skipped": "dim", "": "dim"}

    def lines(self, rows, on_pick=None):
        """Numbered, code-like lines: an automation (a trigger, then one agent per line), a pipeline, a step list.
        rows: [{"kw": "WHEN"|"RUN"|..., "text", "arg"? (quoted task, mono), "chips"? [(text, kind)], "trig"? bool, "state"? }]
        (state: running waiting done failed skipped). on_pick(i) when a line is clicked. .set_state(i, state), .set_rows(rows).
        Web twin: gk-lines in tools/guikit/web."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.get_style_context().add_class("gk-lines")
        st = {"rows": [], "nums": []}

        def build(rows):
            for c in box.get_children():
                box.remove(c)
            st["rows"], st["nums"] = list(rows), []
            for i, r in enumerate(rows):
                line = Gtk.Box(spacing=self.token("gap"))
                num = self.label(str(i + 1), "gk-mono gk-chip " + ("r-accent2" if r.get("trig") else ""), 0.5)
                num.set_size_request(30, -1)
                num.set_valign(Gtk.Align.START)
                st["nums"].append(num)
                body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                head = Gtk.Box(spacing=8)
                kw = self.label(r.get("kw", ""), "gk-mono gk-caption", 0)
                kw.get_style_context().add_class("gk-accent" if not r.get("trig") else "gk-link")
                head.pack_start(kw, False, False, 0)
                t = self.label(r.get("text", ""), "gk-body", 0)
                t.set_ellipsize(Pango.EllipsizeMode.END)
                head.pack_start(t, False, False, 0)
                for text, kind in r.get("chips") or []:
                    head.pack_start(self.chip(text, kind), False, False, 0)
                body.pack_start(head, False, False, 0)
                if r.get("arg"):
                    a = self.label(r["arg"], "gk-mono gk-dim", 0)
                    a.set_ellipsize(Pango.EllipsizeMode.END)
                    body.pack_start(a, False, False, 0)
                card = self.card(body)
                line.pack_start(num, False, False, 0)
                line.pack_start(card, True, True, 0)
                if on_pick:
                    ev = Gtk.EventBox()
                    ev.add(line)
                    ev.connect("button-release-event", lambda _w, _e, i=i: (on_pick(i), False)[1])
                    self.sfx_hover_press(ev, None, "Row")
                    box.pack_start(ev, False, False, 0)
                else:
                    box.pack_start(line, False, False, 0)
                set_state(i, r.get("state", ""))
            box.show_all()

        def set_state(i, state):
            if i >= len(st["nums"]):
                return
            ctx = st["nums"][i].get_style_context()
            for role in set(self.LINE_STATES.values()) | {"accent2"}:
                ctx.remove_class("r-" + role)
            role = self.LINE_STATES.get(state or "", "dim") if state else ("accent2" if st["rows"][i].get("trig") else None)
            if role:
                ctx.add_class("r-" + role)
        box.set_state, box.set_rows = set_state, build
        build(rows)
        return box

    def calgrid(self, month, marks=None, today=None, selected=None, on_pick=None):
        """A month as a 7-column grid, Monday first (a calendar's month view).
        month "YYYY-MM"; marks {"YYYY-MM-DD": [{"label", "role"}]} (role: a palette role, up to 3 shown per day);
        today/selected "YYYY-MM-DD"; on_pick(date) when a day is clicked. .set_month(month, marks, selected).
        Web twin: gk.calgrid in tools/guikit/web."""
        import datetime as _dt
        grid = Gtk.Grid(column_homogeneous=True, row_spacing=4, column_spacing=4)
        grid.get_style_context().add_class("gk-calgrid")
        today = today or _dt.date.today().isoformat()

        def build(month, marks=None, selected=None):
            for c in grid.get_children():
                grid.remove(c)
            y, m = (int(x) for x in month.split("-")[:2])
            first = _dt.date(y, m, 1)
            start = first - _dt.timedelta(days=first.weekday())
            for i in range(7):
                grid.attach(self.label((start + _dt.timedelta(days=i)).strftime("%a"), "gk-caption gk-dim", 0.5), i, 0, 1, 1)
            for k in range(42):
                d = start + _dt.timedelta(days=k)
                if k == 35 and d.month != m:
                    break
                key = d.isoformat()
                cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                num = self.label(str(d.day), "gk-body" + (" gk-accent" if key == today else "") + ("" if d.month == m else " gk-dim"), 0)
                cell.pack_start(num, False, False, 0)
                ms = (marks or {}).get(key) or []
                for mk in ms[:3]:
                    c = self.chip(mk.get("label", ""), mk.get("role", "accent"))
                    c.set_ellipsize(Pango.EllipsizeMode.END)
                    c.set_max_width_chars(10)
                    c.set_halign(Gtk.Align.FILL)
                    cell.pack_start(c, False, False, 0)
                if len(ms) > 3:
                    cell.pack_start(self.label("+%d" % (len(ms) - 3), "gk-caption gk-dim", 0), False, False, 0)
                card = self.card(cell, clickable=bool(on_pick))
                card.inner.set_margin_start(6)
                card.inner.set_margin_end(6)
                card.inner.set_margin_top(4)
                card.inner.set_margin_bottom(4)
                card.set_size_request(-1, 64)
                if key == selected:
                    card.get_style_context().add_class("r-accent")
                    card.get_style_context().add_class("selected")
                if on_pick:
                    card.connect("button-release-event", lambda _w, _e, key=key: (on_pick(key), False)[1])
                grid.attach(card, k % 7, 1 + k // 7, 1, 1)
            grid.show_all()

        grid.set_month = build
        build(month, marks, selected)
        return grid

    def imagegrid(self, items, size=150, on_open=None):
        """Photos as square thumbnails in a flowing grid (a gallery).
        items: [{"path" (file) or "pixbuf", "label"?, "badge"? (e.g. "★")}]; on_open(i) when one is clicked.
        .set_items(items). Web twin: gk.imagegrid (+ gk.lightbox) in tools/guikit/web."""
        flow = Gtk.FlowBox(homogeneous=True, selection_mode=Gtk.SelectionMode.NONE, column_spacing=4, row_spacing=4,
                           min_children_per_line=2, max_children_per_line=12)
        flow.get_style_context().add_class("gk-imagegrid")

        def square(pb):
            w, h = pb.get_width(), pb.get_height()
            side = min(w, h)
            pb = pb.new_subpixbuf((w - side) // 2, (h - side) // 2, side, side)
            return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)

        def build(items):
            for c in flow.get_children():
                flow.remove(c)
            for i, it in enumerate(items):
                try:
                    pb = it.get("pixbuf") or GdkPixbuf.Pixbuf.new_from_file_at_scale(it["path"], size * 2, size * 2, True)
                    img = Gtk.Image.new_from_pixbuf(square(pb))
                except Exception:
                    img = Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DIALOG)
                    img.set_size_request(size, size)
                over = Gtk.Overlay()
                over.add(img)
                if it.get("badge"):
                    b = self.chip(it["badge"], "")
                    b.set_halign(Gtk.Align.END)
                    b.set_valign(Gtk.Align.START)
                    b.set_margin_top(4)
                    b.set_margin_end(4)
                    over.add_overlay(b)
                if it.get("label"):
                    over.set_tooltip_text(it["label"])
                ev = Gtk.EventBox()
                ev.add(over)
                if on_open:
                    ev.connect("button-release-event", lambda _w, _e, i=i: (on_open(i), False)[1])
                    self.hand(ev, "cardHandCursor")
                flow.add(ev)
            flow.show_all()

        flow.set_items = build
        build(items)
        return flow

    STATUS_ROLES = {"idle": "dim", "running": "accent", "waiting": "warn", "error": "error", "ok": "ok", "done": "ok", "review": "info"}

    def status_dot(self, state="idle", size=10):
        """A small round state light: idle (dim), running (accent, breathes), waiting (warn, blinks: it needs you),
        review (info), ok / done (ok), error. Motion follows `anims`. .set(state)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size + 6, size + 6)
        area.set_valign(Gtk.Align.CENTER)
        area.get_style_context().add_class("gk-status-dot")
        st = {"s": state, "tick": 0, "ph": 0.0, "last": 0}

        def draw(w, cr):
            a = w.get_allocation()
            role = self.STATUS_ROLES.get(st["s"], "dim")
            cx, cy, r = a.width / 2, a.height / 2, size / 2
            k = 1.0
            if st["s"] == "running":
                k = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(st["ph"] * 2 * math.pi / 1.6))
            elif st["s"] == "waiting":
                k = 1.0 if (st["ph"] % 1.0) < 0.6 else 0.25
            if st["s"] in ("running", "waiting"):
                cr.set_source_rgba(*self.rgb(role), 0.25 * k)
                cr.arc(cx, cy, r + 3 * k, 0, 2 * math.pi)
                cr.fill()
            cr.set_source_rgba(*self.rgb(role), max(0.35, k))
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.fill()
            return False

        def tick(w, clock):
            if st["s"] not in ("running", "waiting") or not self.t["anims"] or not w.get_mapped():
                st["tick"] = 0
                return False
            now = clock.get_frame_time()
            if now - st["last"] >= 66000:          # ~15 fps is plenty for a breathing dot
                st["ph"], st["last"] = now / 1e6, now
                w.queue_draw()
            return True

        def kick():
            if st["s"] in ("running", "waiting") and self.t["anims"] and not st["tick"]:
                st["tick"] = area.add_tick_callback(tick)

        def set_(s):
            st["s"] = s
            area.set_tooltip_text(s)
            kick()
            area.queue_draw()
        area.connect("draw", draw)
        area.connect("map", lambda _w: kick())
        area.set = set_
        area.set_tooltip_text(state)
        self.on_change(lambda _k: (kick(), area.queue_draw()), area)
        return area

    def diffstat(self, adds=0, dels=0, blocks=5):
        """+adds −dels with the little green / red block bar git uses. .set(adds, dels)."""
        box = Gtk.Box(spacing=6)
        box.get_style_context().add_class("gk-diffstat")
        la, ld = self.label("", "gk-diffstat-add gk-num"), self.label("", "gk-diffstat-del gk-num")
        bar = Gtk.DrawingArea()
        bar.set_size_request(blocks * 9, 10)
        bar.set_valign(Gtk.Align.CENTER)
        st = {"a": adds, "d": dels}

        def draw(_w, cr):
            a, d = st["a"], st["d"]
            tot = a + d
            na = round(blocks * a / tot) if tot else 0
            nd = min(blocks - na, round(blocks * d / tot)) if tot else 0
            if tot and a and not na:
                na = 1
            for i in range(blocks):
                role, al = ("ok", 1.0) if i < na else (("error", 1.0) if i < na + nd else ("fg", 0.12))
                cr.set_source_rgba(*self.rgb(role), al)
                cr.rectangle(i * 9, 1, 7, 8)
                cr.fill()
            return False
        bar.connect("draw", draw)

        def set_(a, d):
            st["a"], st["d"] = int(a or 0), int(d or 0)
            la.set_text(f"+{st['a']}")
            ld.set_text(f"−{st['d']}")
            bar.queue_draw()
        for w in (la, ld, bar):
            box.pack_start(w, False, False, 0)
        box.set = set_
        set_(adds, dels)
        self.on_change(lambda _k: bar.queue_draw(), box)
        return box

    def decision_bar(self, text, actions, reason=False):
        """A bar that asks for a decision: the question on the left, buttons on the right, optionally a reason field.
        actions: [(label, kind, cb)] with button kinds (one "primary"); cb(reason_text) when `reason`, else cb().
        .set_text(text), .busy(True) (disables the buttons, shows a spinner), .refuse() shakes it, .landed() flashes it,
        .reason (the entry or None)."""
        box = Gtk.Box(spacing=self.token("gap"))
        box.get_style_context().add_class("gk-decision")
        lb = self.label(text, "gk-body")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, True, True, 0)
        entry = self.field("", "Reason (optional, sent to the agent)") if reason else None
        if entry:
            entry.set_width_chars(16)
            box.pack_start(entry, False, False, 0)
        sp = self.spinner(False)
        sp.set_no_show_all(True)
        box.pack_start(sp, False, False, 0)
        btns = []
        for label, kind, cb in actions:
            b = self.button(label, (lambda c=cb: c(entry.get_text() if entry else None)) if reason else cb, kind)
            btns.append(b)
            box.pack_start(b, False, False, 0)

        def busy(on=True):
            for b in btns:
                b.set_sensitive(not on)
            (sp.show if on else sp.hide)()
            (sp.start if on else sp.stop)()
        box.set_text, box.busy, box.reason, box.buttons = lb.set_text, busy, entry, btns
        box.refuse, box.landed = (lambda: self.shake(box)), (lambda: self.flash(box, "ok"))
        return box

    # ── activity graph ───────────────────────────────────────────────────
    GRAPH_ROLES = {"agent": "accent", "subagent": "accent2", "delegate": "teal", "you": "peach", "shell": "warn",
                   "tool": "info", "file": "sub", "dir": "dim"}
    GRAPH_EDGES = {"spawn": "accent2", "read": "dim", "edit": "ok", "write": "ok", "delete": "error", "bash": "warn",
                   "tool": "info", "ask": "warn"}

    def graph(self, on_pick=None, on_activate=None, max_files=60, window=300):
        """A live picture of who touches what: actors (agent, subagent, delegate, you, shell, tool) on the left, laid
        out as a tree by `parent`, files on the right grouped by `cluster` (their directory). Edges carry what happened
        (spawn read edit write delete bash tool ask); each new one flashes, sends a spark along the line and fades
        over `window` seconds. Node state: running (breathes), waiting (blinks warn: it needs you), error, idle.
        Only the `max_files` most recently touched files are shown. Drag nodes, drag the background to pan, wheel to
        zoom, click picks (on_pick(key or None)), double-click activates (on_activate(key)).
        API: .node(key, label, kind, role=, parent=, badge=, glyph=, cluster=, tip=), .edge(a, b, kind, ts=) (records
        activity; `ts` = when it happened, epoch seconds, for replaying history: only fresh edges flash),
        .pulse(key), .state(key, s), .remove(key), .clear(), .select(key), .fit(), .set_window(sec), .nodes (read only)."""
        import math
        area = Gtk.DrawingArea()
        area.set_can_focus(True)
        area.get_style_context().add_class("gk-graph")
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        nodes, edges = {}, {}
        st = {"tick": 0, "sel": None, "hover": None, "zoom": 1.0, "ox": 0.0, "oy": 0.0, "drag": None, "win": float(window),
              "order": 0, "settle": 0, "last_draw": 0, "fit": True, "manual": False}
        ACTORS = ("agent", "you", "shell", "subagent", "delegate", "tool")
        now = lambda: GLib.get_monotonic_time() / 1e6  # noqa: E731

        def touch(key):
            n = nodes.get(key)
            if n:
                n["t"] = now()

        def node(key, label=None, kind="agent", role=None, parent=None, badge=None, glyph=None, cluster=None, tip=None):
            n = nodes.get(key)
            if n is None:
                st["order"] += 1
                n = nodes[key] = {"key": key, "label": key, "kind": kind, "role": None, "parent": None, "badge": None,
                                  "glyph": None, "cluster": None, "tip": None, "state": "idle", "pulse": [], "t": now(),
                                  "x": None, "y": None, "tx": 0.0, "ty": 0.0, "pin": None, "n": st["order"]}
                if kind != "file" and parent in nodes:
                    n["x"], n["y"] = nodes[parent]["x"], nodes[parent]["y"]
            for k, v in (("label", label), ("kind", kind), ("role", role), ("parent", parent), ("badge", badge),
                         ("glyph", glyph), ("cluster", cluster), ("tip", tip)):
                if v is not None:
                    n[k] = v
            if n["kind"] == "file" and not n["cluster"]:
                n["cluster"] = os.path.dirname(n["key"]) or "."
            if not st["manual"]:
                st["fit"] = True                  # keep everything in view until you pan or zoom yourself
            kick()
            return n

        def edge(a, b, kind="edit", role=None, ts=None):
            t = now() if ts is None else now() - max(0.0, GLib.get_real_time() / 1e6 - ts)
            for k in (a, b):
                if k not in nodes:
                    node(k, os.path.basename(k) or k, "file")["t"] = t     # replayed history: not fresh
            e = edges.setdefault((a, b, kind), {"n": 0, "t": 0.0, "role": role})
            e["n"] += 1
            e["t"] = max(e["t"], t)
            if role:
                e["role"] = role
            for k in (a, b):
                nodes[k]["t"] = max(nodes[k]["t"], t)
            if now() - t < 2:
                pulse(b, role or self.GRAPH_EDGES.get(kind, "accent"))
            kick()

        def pulse(key, role=None):
            n = nodes.get(key)
            if n and self.t["anims"] and not self.lite():
                n["pulse"] = [p for p in n["pulse"] if now() - p[0] < 1.0][-3:] + [(now(), role)]
            kick()

        def state(key, s):
            if key in nodes:
                nodes[key]["state"] = s
                kick()

        def remove(key):
            nodes.pop(key, None)
            for k in [k for k in edges if key in k[:2]]:
                edges.pop(k)
            if st["sel"] == key:
                st["sel"] = None
            kick()

        def clear():
            nodes.clear()
            edges.clear()
            st["sel"] = None
            st["fit"] = True
            kick()

        # layout: actors as a tree in columns by depth, files in directory groups to the right
        def visible():
            files = sorted((n for n in nodes.values() if n["kind"] not in ACTORS), key=lambda n: -n["t"])
            shown = {n["key"] for n in files[:max_files]}
            return [n for n in nodes.values() if n["kind"] in ACTORS or n["key"] in shown]

        def layout(vis):
            row, col = 46.0, 190.0
            actors = [n for n in vis if n["kind"] in ACTORS]
            keys = {n["key"] for n in actors}
            kids = {}
            for n in sorted(actors, key=lambda n: n["n"]):
                p = n["parent"] if n["parent"] in keys and n["parent"] != n["key"] else None
                kids.setdefault(p, []).append(n)
            y, depth_max = [0.0], [0]

            def place(n, d, seen):
                depth_max[0] = max(depth_max[0], d)
                ch = [c for c in kids.get(n["key"], []) if c["key"] not in seen]
                seen.add(n["key"])
                if not ch:
                    n["tx"], n["ty"] = d * col, y[0]
                    y[0] += row
                    return
                top = y[0]
                for c in ch:
                    place(c, d + 1, seen)
                n["tx"], n["ty"] = d * col, (top + y[0] - row) / 2
            seen = set()
            for n in kids.get(None, []):
                place(n, 0, seen)
                y[0] += row * 0.35
            for n in actors:                         # parent cycles: put leftovers at the bottom
                if n["key"] not in seen:
                    place(n, 0, seen)
            actors_h = y[0]
            files = [n for n in vis if n["kind"] not in ACTORS]
            groups = {}
            for n in sorted(files, key=lambda n: (n["cluster"] or "", n["label"])):
                groups.setdefault(n["cluster"] or "", []).append(n)
            fx0 = (depth_max[0] + 1) * col + 120
            fy, frow, gap = 0.0, 26.0, 22.0
            heads = []
            total = sum(len(g) * frow + gap + 18 for g in groups.values())
            per_col = max(actors_h, 520.0, total / max(1, math.ceil(total / 900.0)))
            cx = fx0
            for cl, g in groups.items():
                h = len(g) * frow + gap + 18
                if fy > 0 and fy + h > per_col:
                    fy, cx = 0.0, cx + 260
                heads.append((cl, cx, fy))
                fy += 18
                for n in g:
                    n["tx"], n["ty"] = cx, fy
                    fy += frow
                fy += gap
            # centre the shorter side against the taller
            span = max(actors_h, min(per_col, total))
            off_a = (span - actors_h) / 2
            off_f = (span - min(per_col, total)) / 2
            for n in actors:
                n["ty"] += off_a
            for n in files:
                n["ty"] += off_f
            st["heads"] = [(cl, x, yy + off_f) for cl, x, yy in heads]
            for n in vis:
                if n["pin"]:
                    n["tx"], n["ty"] = n["pin"]
                if n["x"] is None:
                    n["x"], n["y"] = n["tx"] - (40 if n["kind"] not in ACTORS else 0), n["ty"]
            return vis

        def bounds(vis):
            if not vis:
                return 0, 0, 1, 1
            xs = [n["tx"] for n in vis]
            ys = [n["ty"] for n in vis]
            return min(xs) - 60, min(ys) - 50, max(xs) + 240, max(ys) + 50

        def fit():
            st["fit"], st["manual"] = True, False
            kick()

        def to_screen(x, y):
            return x * st["zoom"] + st["ox"], y * st["zoom"] + st["oy"]

        def to_world(x, y):
            return (x - st["ox"]) / st["zoom"], (y - st["oy"]) / st["zoom"]

        def actor_r(n):
            return 17 if n["kind"] in ("agent", "you") else 12

        def role_of(n):
            return n["role"] or self.GRAPH_ROLES.get(n["kind"], "accent")

        def draw(w, cr):
            t = now()
            a = w.get_allocation()
            vis = layout(visible())
            if st["fit"] and vis:
                x0, y0, x1, y1 = bounds(vis)
                z = max(0.35, min(1.4, min(a.width / (x1 - x0), a.height / (y1 - y0))))
                st["zoom"], st["ox"], st["oy"] = z, (a.width - (x1 - x0) * z) / 2 - x0 * z, (a.height - (y1 - y0) * z) / 2 - y0 * z
                st["fit"] = False
            moving = False
            for n in vis:                            # glide towards the layout spot
                dx, dy = n["tx"] - n["x"], n["ty"] - n["y"]
                if abs(dx) + abs(dy) > 0.5 and self.t["anims"]:
                    n["x"] += dx * 0.2
                    n["y"] += dy * 0.2
                    moving = True
                else:
                    n["x"], n["y"] = n["tx"], n["ty"]
            cr.save()
            cr.translate(st["ox"], st["oy"])
            cr.scale(st["zoom"], st["zoom"])
            cr.select_font_face(self.font, 0, 0)
            # directory headings
            cr.set_font_size(10.5)
            for cl, x, y in st.get("heads", []):
                cr.set_source_rgba(*self.rgb("dim"), 0.9)
                cr.move_to(x - 6, y + 6)
                cr.show_text((cl if len(cl) < 34 else "…" + cl[-33:]).upper() if cl not in ("", ".") else "TOP LEVEL")
            shown = {n["key"] for n in vis}
            win = max(5.0, st["win"])
            live = False
            for (ka, kb, kind), e in edges.items():
                if ka not in shown or kb not in shown:
                    continue
                na, nb = nodes[ka], nodes[kb]
                age = t - e["t"]
                fresh = max(0.0, 1.0 - age / win)
                if fresh <= 0 and st["sel"] not in (ka, kb):
                    continue
                role = e["role"] or self.GRAPH_EDGES.get(kind, "accent")
                al = 0.12 + 0.6 * fresh + (0.25 if st["sel"] in (ka, kb) else 0)
                x0, y0 = na["x"] + (actor_r(na) if na["kind"] in ACTORS else 0), na["y"]
                x1, y1 = nb["x"] - (actor_r(nb) if nb["kind"] in ACTORS else 6), nb["y"]
                mx = (x0 + x1) / 2
                cr.move_to(x0, y0)
                cr.curve_to(mx, y0, mx, y1, x1, y1)
                cr.set_source_rgba(*self.rgb(role), min(1.0, al))
                flash = max(0.0, 1.0 - age / 0.8)
                cr.set_line_width(1.2 + min(3, math.log1p(e["n"]) * 0.7) + 2.5 * flash)
                cr.set_dash([4, 4] if kind == "read" else [])
                cr.stroke()
                cr.set_dash([])
                if age < 0.9 and self.t["anims"] and not self.lite():   # a spark running along the edge
                    live = True
                    s = min(1.0, age / 0.9)
                    u = 1 - s
                    px = u ** 3 * x0 + 3 * u * u * s * mx + 3 * u * s * s * mx + s ** 3 * x1
                    py = u ** 3 * y0 + 3 * u * u * s * y0 + 3 * u * s * s * y1 + s ** 3 * y1
                    cr.set_source_rgba(*self.rgb(role), 1.0 - s * 0.6)
                    cr.arc(px, py, 3.5, 0, 2 * math.pi)
                    cr.fill()
                if age < win:
                    live = live or age < 2
            for n in vis:
                role = role_of(n)
                x, y = n["x"], n["y"]
                for p0, prole in n["pulse"]:
                    age = t - p0
                    if age < 1.0:
                        live = True
                        rr = (actor_r(n) if n["kind"] in ACTORS else 7) + 22 * ease_out(age)
                        cr.set_source_rgba(*self.rgb(prole or role), 0.55 * (1 - age))
                        cr.set_line_width(2)
                        cr.arc(x, y, rr, 0, 2 * math.pi)
                        cr.stroke()
                if n["kind"] in ACTORS:
                    r = actor_r(n)
                    if n["state"] in ("running", "waiting") and self.t["anims"]:
                        live = True
                        k = 0.5 + 0.5 * math.sin(t * 2 * math.pi / (1.6 if n["state"] == "running" else 0.8))
                        hr = "warn" if n["state"] == "waiting" else role
                        cr.set_source_rgba(*self.rgb(hr), 0.18 + 0.22 * k)
                        cr.arc(x, y, r + 5 + 3 * k, 0, 2 * math.pi)
                        cr.fill()
                    cr.set_source_rgb(*self.rgb(role))
                    cr.arc(x, y, r, 0, 2 * math.pi)
                    cr.fill()
                    if n["state"] in ("waiting", "error"):
                        cr.set_source_rgb(*self.rgb("warn" if n["state"] == "waiting" else "error"))
                        cr.set_line_width(2.5)
                        cr.arc(x, y, r + 2, 0, 2 * math.pi)
                        cr.stroke()
                    g = n["glyph"] or (n["label"][:1].upper() if n["label"] else "?")
                    cr.set_source_rgb(*self.rgb("onAccent"))
                    cr.set_font_size(r * 0.95)
                    ext = cr.text_extents(g)
                    cr.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
                    cr.show_text(g)
                    cr.set_source_rgb(*self.rgb("fg"))
                    cr.set_font_size(12)
                    lab = n["label"] if len(n["label"]) < 26 else n["label"][:25] + "…"
                    ext = cr.text_extents(lab)
                    cr.move_to(x - ext.width / 2 - ext.x_bearing, y + r + 15)
                    cr.show_text(lab)
                    if n["badge"]:
                        cr.set_font_size(9.5)
                        be = cr.text_extents(str(n["badge"]))
                        bx, by = x + r * 0.6, y - r - 4
                        cr.set_source_rgb(*self.rgb("panel"))
                        self._round_rect(cr, bx - 3, by - be.height - 3, be.width + 8, be.height + 6, 6)
                        cr.fill()
                        cr.set_source_rgb(*self.rgb("sub"))
                        cr.move_to(bx + 1 - be.x_bearing, by)
                        cr.show_text(str(n["badge"]))
                else:
                    fresh = max(0.0, 1.0 - (t - n["t"]) / win)
                    cr.set_font_size(11.5)
                    lab = n["label"] if len(n["label"]) < 30 else n["label"][:29] + "…"
                    ext = cr.text_extents(lab)
                    cr.set_source_rgba(*self.rgb("fg"), 0.05 + 0.07 * fresh)
                    self._round_rect(cr, x - 4, y - 10, ext.x_advance + 26, 20, 10)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb(role), 0.5 + 0.5 * fresh)
                    cr.arc(x + 6, y, 3.5, 0, 2 * math.pi)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb("fg"), 0.55 + 0.45 * fresh)
                    cr.move_to(x + 15, y + 4)
                    cr.show_text(lab)
                if st["sel"] == n["key"] or st["hover"] == n["key"]:
                    cr.set_source_rgba(*self.rgb("accent"), 0.9 if st["sel"] == n["key"] else 0.45)
                    cr.set_line_width(2)
                    if n["kind"] in ACTORS:
                        cr.arc(x, y, actor_r(n) + 4, 0, 2 * math.pi)
                    else:
                        ext = cr.text_extents(n["label"][:30])
                        self._round_rect(cr, x - 6, y - 12, ext.x_advance + 30, 24, 12)
                    cr.stroke()
            cr.restore()
            if not vis:
                cr.set_source_rgba(*self.rgb("dim"), 1)
                cr.select_font_face(self.font, 0, 0)
                cr.set_font_size(13)
                msg = "Nothing happening yet: activity shows up here live"
                ext = cr.text_extents(msg)
                cr.move_to((a.width - ext.width) / 2, a.height / 2)
                cr.show_text(msg)
            st["animating"] = moving or live
            return False

        def tick(w, clock):
            ft = clock.get_frame_time()
            self._frame_seen(ft)
            # full rate while things move, ~20 fps for breathing / fading only
            if st.get("animating", True) or ft - st["last_draw"] > 50000:
                st["last_draw"] = ft
                w.queue_draw()
            if not st.get("animating", True) and not any(n["state"] in ("running", "waiting") for n in nodes.values()):
                st["settle"] += 1
                if st["settle"] > 3:
                    st["tick"] = 0
                    return False
            else:
                st["settle"] = 0
            return True

        def kick():
            area.queue_draw()
            st["animating"] = True
            if not st["tick"] and area.get_mapped():
                st["settle"] = 0
                st["tick"] = area.add_tick_callback(tick)

        def hit(ex, ey):
            wx, wy = to_world(ex, ey)
            best, bd = None, 1e9
            for n in visible():
                if n["x"] is None:
                    continue
                if n["kind"] in ACTORS:
                    d = math.hypot(wx - n["x"], wy - n["y"])
                    if d <= actor_r(n) + 4 and d < bd:
                        best, bd = n["key"], d
                elif n["x"] - 6 <= wx <= n["x"] + 8 + 7.2 * min(30, len(n["label"])) + 20 and abs(wy - n["y"]) <= 11:
                    best, bd = n["key"], 0
            return best

        def press(_w, ev):
            area.grab_focus()
            k = hit(ev.x, ev.y)
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                if k and on_activate:
                    on_activate(k)
                return True
            st["drag"] = {"key": k, "x": ev.x, "y": ev.y, "ox": st["ox"], "oy": st["oy"], "moved": False}
            return True

        def motion(_w, ev):
            d = st["drag"]
            if d:
                if abs(ev.x - d["x"]) + abs(ev.y - d["y"]) > 4:
                    d["moved"] = True
                if d["moved"] and d["key"] in nodes:
                    n = nodes[d["key"]]
                    n["pin"] = to_world(ev.x, ev.y)
                    n["x"], n["y"] = n["pin"]
                    kick()
                elif d["moved"]:
                    st["manual"] = True
                    st["ox"], st["oy"] = d["ox"] + ev.x - d["x"], d["oy"] + ev.y - d["y"]
                    area.queue_draw()
                return True
            k = hit(ev.x, ev.y)
            if k != st["hover"]:
                st["hover"] = k
                n = nodes.get(k)
                area.set_tooltip_text((n["tip"] or n["label"]) if n else None)
                area.queue_draw()
            return False

        def release(_w, ev):
            d, st["drag"] = st["drag"], None
            if d and not d["moved"]:
                select(d["key"], True)
            return True

        def scroll(_w, ev):
            ok, _dx, dy = ev.get_scroll_deltas()
            if not ok:
                dy = 1 if ev.direction == Gdk.ScrollDirection.DOWN else -1 if ev.direction == Gdk.ScrollDirection.UP else 0
            if not dy:
                return False
            z0 = st["zoom"]
            st["manual"] = True
            z = max(0.25, min(3.0, z0 * (0.9 if dy > 0 else 1.1)))
            wx, wy = to_world(ev.x, ev.y)
            st["zoom"] = z
            st["ox"], st["oy"] = ev.x - wx * z, ev.y - wy * z
            area.queue_draw()
            return True

        def key_(_w, ev):
            if ev.keyval in (Gdk.KEY_f, Gdk.KEY_F, Gdk.KEY_Home):
                for n in nodes.values():
                    n["pin"] = None
                fit()
                return True
            if ev.keyval == Gdk.KEY_Escape and st["sel"]:
                select(None, True)
                return True
            if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and st["sel"] and on_activate:
                on_activate(st["sel"])
                return True
            return False

        def select(key, notify=False):
            st["sel"] = key if key in nodes else None
            area.queue_draw()
            if notify and on_pick:
                on_pick(st["sel"])

        def set_window(sec):
            st["win"] = float(sec)
            kick()
        area.connect("draw", draw)
        area.connect("button-press-event", press)
        area.connect("button-release-event", release)
        area.connect("motion-notify-event", motion)
        area.connect("scroll-event", scroll)
        area.connect("key-press-event", key_)
        area.connect("map", lambda _w: kick())
        area.connect("size-allocate", lambda _w, _a: st.__setitem__("fit", st["fit"] or not st["manual"]))
        area.node, area.edge, area.pulse, area.state, area.remove, area.clear = node, edge, pulse, state, remove, clear
        area.select, area.fit, area.set_window, area.nodes = (lambda k: select(k)), fit, set_window, nodes
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    FLOW_ROLES = {"": "accent2", "ok": "ok", "warn": "warn", "bad": "error", "error": "error", "accent": "accent",
                  "muted": "dim", "info": "info", "teal": "teal", "peach": "peach", "link": "link"}
    FLOW_SHAPES = {"start": "accent", "end": "accent", "decision": "warn", "loop": "peach", "call": "link", "step": ""}

    def flowgraph(self, on_pick=None, on_activate=None):
        """A mermaid-style flowchart, laid out top-down automatically: decision trees, code paths, delegation chains.
        .set(nodes, edges) replaces it: nodes = [{id, label (may hold \\n), shape, role, count, tip}], shape one of
        step (box), start / end (stadium), decision (diamond), loop (hexagon), call (subroutine box); role ('' ok warn
        bad accent muted info link peach) overrides the shape's colour. edges = [{from, to, label, count, role}].
        Ranks come from the longest path, cycles (loops) are drawn as arrows back up the right side, long edges get
        routed through their own slots, and edge labels (yes / no) sit on the line. .highlight(ids) emphasises a path,
        .select(id), .center(id), .fit(), .clear(). Wheel scrolls (shift: sideways), ctrl+wheel or +/- zooms, drag
        pans, click picks (on_pick(id or None)), double-click / Enter activates (on_activate(id)), f fits, Home tops."""
        area = Gtk.DrawingArea()
        area.set_can_focus(True)
        area.get_style_context().add_class("gk-flowgraph")
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        FS, LH, HGAP, VGAP = 12.0, 16.0, 28.0, 54.0
        st = {"nodes": {}, "order": [], "edges": [], "back": [], "path": [], "pairs": set(), "sel": None, "hover": None,
              "zoom": 1.0, "ox": 0.0, "oy": 0.0, "drag": None, "manual": False, "fit_pending": False, "bw": 0.0, "bh": 0.0}
        probe = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))

        def measure(n):
            probe.select_font_face(self.font, 0, 0)
            probe.set_font_size(FS)
            lines = str(n.get("label") or n["id"]).split("\n")
            tw = max(probe.text_extents(s).x_advance for s in lines) if lines else 10
            th = LH * len(lines)
            shape = n.get("shape") or "step"
            if shape == "decision":
                w, h = tw * 1.25 + 2 * th + 20, th + 24 + min(tw * 0.15, 30)
            elif shape == "loop":
                w, h = tw + 44, th + 16
            elif shape in ("start", "end"):
                w, h = tw + th + 24, th + 14
            elif shape == "call":
                w, h = tw + 36, th + 16
            else:
                w, h = tw + 24, th + 16
            n["lines"], n["w"], n["h"] = lines, max(w, 56.0), h

        def layout():
            nodes, order = st["nodes"], st["order"]
            succ = {k: [] for k in order}
            for e in st["edges"]:
                succ[e["from"]].append(e["to"])
            # 1. break cycles: an edge to a node still on the DFS stack is a loop's way back
            state, back = {}, set()
            for root in order:
                if root in state:
                    continue
                stack = [(root, iter(succ[root]))]
                state[root] = 1
                while stack:
                    k, it = stack[-1]
                    nxt = next(it, None)
                    if nxt is None:
                        state[k] = 2
                        stack.pop()
                    elif state.get(nxt) == 1:
                        back.add((k, nxt))
                    elif nxt not in state:
                        state[nxt] = 1
                        stack.append((nxt, iter(succ[nxt])))
            fwd = [e for e in st["edges"] if (e["from"], e["to"]) not in back and e["from"] != e["to"]]
            st["back"] = [e for e in st["edges"] if (e["from"], e["to"]) in back or e["from"] == e["to"]]
            # 2. ranks by longest path (Kahn order over the forward edges)
            indeg = {k: 0 for k in order}
            fsucc = {k: [] for k in order}
            for e in fwd:
                indeg[e["to"]] += 1
                fsucc[e["from"]].append(e["to"])
            rank = {k: 0 for k in order}
            queue = [k for k in order if not indeg[k]]
            while queue:
                k = queue.pop(0)
                for t in fsucc[k]:
                    rank[t] = max(rank[t], rank[k] + 1)
                    indeg[t] -= 1
                    if not indeg[t]:
                        queue.append(t)
            # 3. long edges get a slot (dummy) on every rank they cross
            slots = {k: {"id": k, "w": nodes[k]["w"], "h": nodes[k]["h"], "real": True} for k in order}
            ups, downs = {k: [] for k in order}, {k: [] for k in order}
            STRAIGHT = ("", "no", "done", "else")
            # else / no / plain edges carry the spine straight down; yes-branches step off to the right
            fwd.sort(key=lambda e: (e.get("label") or "") not in STRAIGHT)
            straight = set()
            for e in fwd:
                a, b = e["from"], e["to"]
                chain = [a]
                for r in range(rank[a] + 1, rank[b]):
                    d = "~%s.%d" % (b, r)             # one shared lane per target: branches merge like mermaid's
                    if d not in slots:
                        slots[d] = {"id": d, "w": 4.0, "h": 0.0, "real": False}
                        rank[d], ups[d], downs[d] = r, [], []
                    chain.append(d)
                chain.append(b)
                e["chain"] = chain
                for i, (u, v) in enumerate(zip(chain, chain[1:])):
                    if v not in downs[u]:
                        downs[u].append(v)
                        ups[v].append(u)
                    if i or (e.get("label") or "") in STRAIGHT:
                        straight.add((u, v))
            nr = max(rank.values(), default=0) + 1
            rows = [[] for _ in range(nr)]
            seen = set()

            def visit(k):                     # DFS order keeps yes-branches left of no-branches
                if k in seen:
                    return
                seen.add(k)
                rows[rank[k]].append(k)
                for t in downs[k]:
                    visit(t)
            for k in order:
                visit(k)
            for k in slots:
                if k not in seen:
                    seen.add(k)
                    rows[rank[k]].append(k)
            pos = {}

            def number():
                for row in rows:
                    for i, k in enumerate(row):
                        pos[k] = i
            number()
            # 4. barycenter sweeps to cut crossings
            for sweep in range(6):
                down = sweep % 2 == 0
                rng = range(1, nr) if down else range(nr - 2, -1, -1)
                for r in rng:
                    links = ups if down else downs

                    def bary(k):
                        ks = links[k]
                        return sum(pos[x] for x in ks) / len(ks) if ks else pos[k]
                    rows[r].sort(key=lambda k: (bary(k), pos[k]))
                    for i, k in enumerate(rows[r]):
                        pos[k] = i
            # 5. x: pack, then pull each node toward the mean of its neighbours, keeping order and gaps

            def gap(a, b):                      # lanes sit closer to each other than boxes do
                return HGAP if slots[a]["real"] or slots[b]["real"] else 10.0
            x = {}
            for row in rows:
                cx, prev = 0.0, None
                for k in row:
                    cx += gap(prev, k) if prev else 0.0
                    x[k] = cx + slots[k]["w"] / 2
                    cx += slots[k]["w"]
                    prev = k
            for it in range(10):
                down = it % 2 == 0
                rng = range(nr) if down else range(nr - 1, -1, -1)
                for r in rng:
                    row = rows[r]
                    want = []
                    for k in row:
                        real = slots[k]["real"]
                        if down:
                            spine = [u for u in ups[k] if (u, k) in straight and slots[u]["real"] == real]
                            ks = spine[:1] or ups[k] or downs[k]
                        else:
                            # boxes never chase merge lanes (that drifts sideways forever); lanes follow boxes
                            spine = [v for v in downs[k] if (k, v) in straight and slots[v]["real"] == real]
                            ks = spine[:1] or [v for v in downs[k] if slots[v]["real"] or not real] or ups[k]
                        want.append(sum(x[n] for n in ks) / len(ks) if ks else x[k])
                    for i, k in enumerate(row):          # left to right: keep the gap
                        lo = (x[row[i - 1]] + (slots[row[i - 1]]["w"] + slots[k]["w"]) / 2 + gap(row[i - 1], k)) if i else -1e9
                        x[k] = max(want[i], lo)
                    for i in range(len(row) - 2, -1, -1):  # right to left: pull back toward the wish
                        k, nk = row[i], row[i + 1]
                        hi = x[nk] - (slots[nk]["w"] + slots[k]["w"]) / 2 - gap(k, nk)
                        x[k] = min(x[k], hi)
            minx = min((x[k] - slots[k]["w"] / 2 for k in slots), default=0.0)
            y, ry = 0.0, []
            for row in rows:
                rh = max([slots[k]["h"] for k in row] + [10.0])
                ry.append((y, rh))
                y += rh + VGAP
            for k, s in slots.items():
                top, rh = ry[rank[k]]
                s["x"], s["y"] = x[k] - minx - s["w"] / 2, top + (rh - s["h"]) / 2
                if s["real"]:
                    nodes[k].update(x=s["x"], y=s["y"], rank=rank[k])
            st["slots"], st["fwd"] = slots, fwd
            right = max((s["x"] + s["w"] for s in slots.values()), default=0.0)
            # 6. loops back: one lane per back edge, right of everything they pass
            for i, e in enumerate(st["back"]):
                a, b = nodes[e["from"]], nodes[e["to"]]
                lo, hi = min(a["rank"], b["rank"]), max(a["rank"], b["rank"])
                edge_r = max((n["x"] + n["w"] for n in nodes.values() if lo <= n["rank"] <= hi), default=right)
                e["lane"] = edge_r + 18 + 10 * (i % 6)
                right = max(right, e["lane"] + 8)
            st["bw"], st["bh"] = right, y - VGAP

        def fit(top=False):
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if W < 10 or H < 10 or not st["nodes"]:
                return
            bw, bh = st["bw"] + 40, st["bh"] + 40
            z_all = min(W / bw, H / bh)
            if z_all >= 0.55 and not top:
                z = min(z_all, 1.15)
                st["ox"], st["oy"] = (W - st["bw"] * z) / 2, (H - st["bh"] * z) / 2
            else:                                   # tall chart: readable size, start box centred at the top
                z = min(1.0, max(0.8, W / bw))
                first = st["nodes"].get(st["order"][0]) if st["order"] else None
                cx = (first["x"] + first["w"] / 2) if first else st["bw"] / 2
                st["ox"] = (W - st["bw"] * z) / 2 if st["bw"] * z <= W else W / 2 - cx * z
                st["oy"] = 20 * z
            st["zoom"], st["manual"] = z, False
            area.queue_draw()

        def center(key):
            n = st["nodes"].get(key)
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if not n or W < 10:
                return
            z = st["zoom"]
            sx, sy = st["ox"] + (n["x"] + n["w"] / 2) * z, st["oy"] + (n["y"] + n["h"] / 2) * z
            if not (40 < sx < W - 40 and 40 < sy < H - 40):
                st["ox"] += W / 2 - sx
                st["oy"] += H / 2 - sy
                st["manual"] = True
            area.queue_draw()

        def to_world(px, py):
            return (px - st["ox"]) / st["zoom"], (py - st["oy"]) / st["zoom"]

        def hit(px, py):
            wx, wy = to_world(px, py)
            for n in st["nodes"].values():
                if n["x"] <= wx <= n["x"] + n["w"] and n["y"] <= wy <= n["y"] + n["h"]:
                    return n["id"]
            return None

        def colour(role):
            return self.rgb(self.FLOW_ROLES.get(role or "", role or "accent2"))

        def outline(cr, n):
            x, y, w, h = n["x"], n["y"], n["w"], n["h"]
            shape = n.get("shape") or "step"
            if shape == "decision":
                cr.move_to(x + w / 2, y)
                cr.line_to(x + w, y + h / 2)
                cr.line_to(x + w / 2, y + h)
                cr.line_to(x, y + h / 2)
                cr.close_path()
            elif shape == "loop":
                d = 14
                cr.move_to(x + d, y)
                cr.line_to(x + w - d, y)
                cr.line_to(x + w, y + h / 2)
                cr.line_to(x + w - d, y + h)
                cr.line_to(x + d, y + h)
                cr.line_to(x, y + h / 2)
                cr.close_path()
            elif shape in ("start", "end"):
                self._round_rect(cr, x, y, w, h, h / 2)
            else:
                self._round_rect(cr, x, y, w, h, 5)

        def curve(cr, pts):
            cr.move_to(*pts[0])
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                dy = (y1 - y0) / 2
                cr.curve_to(x0, y0 + dy, x1, y1 - dy, x1, y1)

        def arrow(cr, x, y, ang):
            cr.move_to(x, y)
            cr.line_to(x - 9 * math.cos(ang - 0.42), y - 9 * math.sin(ang - 0.42))
            cr.line_to(x - 9 * math.cos(ang + 0.42), y - 9 * math.sin(ang + 0.42))
            cr.close_path()
            cr.fill()

        def label_pill(cr, text, lx, ly, alpha):
            cr.select_font_face(self.font, 0, 0)
            cr.set_font_size(10)
            ext = cr.text_extents(text)
            pw, ph = ext.x_advance + 10, 15
            self._round_rect(cr, lx - pw / 2, ly - ph / 2, pw, ph, 4)
            cr.set_source_rgba(*self.rgb("bg"), 0.92 * alpha)
            cr.fill()
            cr.set_source_rgba(*self.rgb("sub"), alpha)
            cr.move_to(lx - ext.x_advance / 2, ly + 3.5)
            cr.show_text(text)

        def draw(_w, cr):
            if st["fit_pending"]:
                st["fit_pending"] = False
                fit()
            nodes = st["nodes"]
            if not nodes:
                return False
            cr.translate(st["ox"], st["oy"])
            cr.scale(st["zoom"], st["zoom"])
            fg, acc = self.rgb("fg"), self.rgb("accent")
            lit = set(st["path"])
            labels = []

            def edge_style(e):
                on = (e["from"], e["to"]) in st["pairs"]
                count = e.get("count") or 0
                alpha = 1.0 if on else 0.6
                if lit and not on:
                    alpha *= 0.3
                cr.set_source_rgba(*(acc if on else colour(e.get("role") or "muted")), alpha)
                cr.set_line_width(1.4 + 0.8 * math.log1p(count) + (1.6 if on else 0))
                return alpha
            for e in st["fwd"]:
                a, b = nodes[e["from"]], nodes[e["to"]]
                slots = st["slots"]
                pts = [(a["x"] + a["w"] / 2, a["y"] + a["h"])]
                for d in e["chain"][1:-1]:
                    s = slots[d]
                    pts += [(s["x"] + s["w"] / 2, s["y"] - VGAP * 0.15), (s["x"] + s["w"] / 2, s["y"] + VGAP * 0.15)]
                end = (b["x"] + b["w"] / 2, b["y"])
                alpha = edge_style(e)
                curve(cr, pts + [(end[0], end[1] - 7)])
                cr.stroke()
                arrow(cr, end[0], end[1], math.pi / 2)     # the curve always lands vertically
                if e.get("label"):
                    x0, y0 = pts[0]
                    x1, y1 = pts[1] if len(pts) > 1 else end
                    labels.append((e["label"], x0 + (x1 - x0) * 0.42, y0 + min(22.0, (y1 - y0) * 0.42), alpha))
            for e in st["back"]:
                a, b = nodes[e["from"]], nodes[e["to"]]
                sx, sy = a["x"] + a["w"], a["y"] + a["h"] / 2
                tx, ty = b["x"] + b["w"], b["y"] + b["h"] / 2
                lx, r = e["lane"], 10.0
                alpha = edge_style(e)
                cr.move_to(sx, sy)
                cr.line_to(lx - r, sy)
                cr.curve_to(lx, sy, lx, sy, lx, sy - r)
                cr.line_to(lx, ty + r)
                cr.curve_to(lx, ty, lx, ty, lx - r, ty)
                cr.line_to(tx + 7, ty)
                cr.stroke()
                arrow(cr, tx, ty, math.pi)
                if e.get("label"):
                    labels.append((e["label"], lx, (sy + ty) / 2, alpha))
            for n in nodes.values():
                col = colour(n.get("role") or self.FLOW_SHAPES.get(n.get("shape") or "step", ""))
                dim = 0.3 if lit and n["id"] not in lit else 1.0
                sel = n["id"] == st["sel"]
                outline(cr, n)
                cr.set_source_rgba(*self.rgb("panel"), 0.96)
                cr.fill_preserve()
                cr.set_source_rgba(*col, (0.30 if n["id"] in lit else 0.16) * dim + (0.10 if n["id"] == st["hover"] else 0))
                cr.fill_preserve()
                cr.set_source_rgba(*(acc if sel or n["id"] in lit else col), 0.95 * dim)
                cr.set_line_width(2.6 if sel else 1.4)
                cr.stroke()
                if n.get("shape") == "call":
                    cr.set_line_width(1.2)
                    for vx in (n["x"] + 7, n["x"] + n["w"] - 7):
                        cr.move_to(vx, n["y"])
                        cr.line_to(vx, n["y"] + n["h"])
                    cr.stroke()
                cr.select_font_face(self.font, 0, 0)
                cr.set_font_size(FS)
                cr.set_source_rgba(*fg, dim)
                top = n["y"] + (n["h"] - LH * len(n["lines"])) / 2
                for i, line in enumerate(n["lines"]):
                    ext = cr.text_extents(line)
                    cr.move_to(n["x"] + (n["w"] - ext.x_advance) / 2, top + LH * i + 12)
                    cr.show_text(line)
                count = n.get("count") or 0
                if count:
                    cr.select_font_face(self.font, 0, 1)
                    cr.set_font_size(9.5)
                    badge = str(count)
                    bw = cr.text_extents(badge).x_advance + 10
                    self._round_rect(cr, n["x"] + n["w"] - bw / 2 - 4, n["y"] - 7, bw, 15, 7.5)
                    cr.set_source_rgba(*col, dim)
                    cr.fill()
                    cr.set_source_rgba(*self.rgb("onAccent"), dim)
                    cr.move_to(n["x"] + n["w"] - bw / 2 + 1, n["y"] + 4)
                    cr.show_text(badge)
            for text, lx, ly, alpha in labels:
                label_pill(cr, text, lx, ly, alpha)
            return False

        def set_(nodes, edges):
            old = set(st["nodes"])
            st["nodes"], st["order"] = {}, []
            for n in nodes or []:
                item = dict(n, label=n.get("label") or n["id"])
                measure(item)
                st["nodes"][n["id"]] = item
                st["order"].append(n["id"])
            st["edges"] = [dict(e) for e in (edges or []) if e.get("from") in st["nodes"] and e.get("to") in st["nodes"]]
            layout()
            if st["sel"] not in st["nodes"]:
                st["sel"] = None
            highlight([k for k in st["path"] if k in st["nodes"]])
            if not st["manual"] or old != set(st["nodes"]):
                st["fit_pending"] = True
            area.queue_draw()

        def highlight(ids):
            ids = [k for k in (ids or []) if k in st["nodes"]]
            st["path"] = ids
            st["pairs"] = set(zip(ids, ids[1:]))
            area.queue_draw()

        def select(key, notify=False):
            st["sel"] = key if key in st["nodes"] else None
            area.queue_draw()
            if notify and on_pick:
                on_pick(st["sel"])

        def clear():
            st.update(nodes={}, order=[], edges=[], back=[], fwd=[], path=[], pairs=set(), sel=None, hover=None)
            area.queue_draw()

        def zoom_at(px, py, factor):
            st["manual"] = True
            z = max(0.15, min(3.0, st["zoom"] * factor))
            wx, wy = to_world(px, py)
            st["zoom"] = z
            st["ox"], st["oy"] = px - wx * z, py - wy * z
            area.queue_draw()

        def press(_w, ev):
            area.grab_focus()
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                k = hit(ev.x, ev.y)
                if k and on_activate:
                    on_activate(k)
                return True
            st["drag"] = {"x": ev.x, "y": ev.y, "ox": st["ox"], "oy": st["oy"], "moved": False, "key": hit(ev.x, ev.y)}
            return True

        def motion(_w, ev):
            d = st["drag"]
            if d:
                if abs(ev.x - d["x"]) + abs(ev.y - d["y"]) > 4:
                    d["moved"] = True
                if d["moved"]:
                    st["manual"] = True
                    st["ox"], st["oy"] = d["ox"] + ev.x - d["x"], d["oy"] + ev.y - d["y"]
                    area.queue_draw()
                return True
            k = hit(ev.x, ev.y)
            if k != st["hover"]:
                st["hover"] = k
                n = st["nodes"].get(k)
                area.set_tooltip_text((n.get("tip") or n["label"]) if n else None)
                area.queue_draw()
            return False

        def release(_w, _ev):
            d, st["drag"] = st["drag"], None
            if d and not d["moved"]:
                select(d["key"], True)
            return True

        def scroll(_w, ev):
            ok, dx, dy = ev.get_scroll_deltas()
            if not ok:
                dx, dy = 0.0, (1.0 if ev.direction == Gdk.ScrollDirection.DOWN else -1.0 if ev.direction == Gdk.ScrollDirection.UP else 0.0)
            if ev.state & Gdk.ModifierType.CONTROL_MASK:
                if dy:
                    zoom_at(ev.x, ev.y, 0.9 if dy > 0 else 1.1)
                return True
            if ev.state & Gdk.ModifierType.SHIFT_MASK:
                dx, dy = dy, 0.0
            st["manual"] = True
            st["ox"] -= dx * 60
            st["oy"] -= dy * 60
            area.queue_draw()
            return True

        def key_(_w, ev):
            kv = ev.keyval
            W, H = area.get_allocated_width(), area.get_allocated_height()
            if kv in (Gdk.KEY_f, Gdk.KEY_F):
                fit()
            elif kv == Gdk.KEY_Home:
                fit(top=True)
            elif kv in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                zoom_at(W / 2, H / 2, 1.15)
            elif kv in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                zoom_at(W / 2, H / 2, 1 / 1.15)
            elif kv == Gdk.KEY_Escape and st["sel"]:
                select(None, True)
            elif kv in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and st["sel"] and on_activate:
                on_activate(st["sel"])
            else:
                return False
            return True

        def resized(_w, _a):
            if not st["manual"]:
                st["fit_pending"] = True

        area.connect("draw", draw)
        area.connect("button-press-event", press)
        area.connect("button-release-event", release)
        area.connect("motion-notify-event", motion)
        area.connect("scroll-event", scroll)
        area.connect("key-press-event", key_)
        area.connect("size-allocate", resized)
        area.set, area.highlight, area.clear, area.fit, area.center = set_, highlight, clear, fit, center
        area.select = lambda k: select(k)
        area.extent = lambda: (st["bw"], st["bh"], st["zoom"], st["ox"], st["oy"])
        area.boxes = lambda: {k: (n["x"], n["y"], n["w"], n["h"], n.get("rank")) for k, n in st["nodes"].items()}
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    @staticmethod
    def _round_rect(cr, x, y, w, h, r):
        import math
        r = min(r, h / 2, w / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def quote(self, text, who=""):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.get_style_context().add_class("gk-quote")
        lb = self.label(text, "gk-body")
        lb.set_line_wrap(True)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, False, False, 0)
        if who:
            box.pack_start(self.label("— " + who, "gk-caption"), False, False, 0)
        return box

    def fab(self, glyph="+", cb=None):
        """A round floating action button."""
        b = Gtk.Button(label=glyph)
        b.set_can_focus(False)
        b.get_style_context().add_class("gk-fab")
        if cb:
            b.connect("clicked", lambda _b: cb())
        return b

    def avatar_group(self, names, size=32):
        """Overlapping avatars."""
        box = Gtk.Box(spacing=0)
        box.get_style_context().add_class("gk-avatars")
        for n in names:
            box.pack_start(self.avatar(n, size), False, False, 0)
        return box

    def divider_label(self, text):
        """A hairline with small-caps text in the middle."""
        box = Gtk.Box(spacing=10)
        box.pack_start(self.divider(), True, True, 0)
        lb = self.label(text.upper(), "gk-divlabel", 0.5)
        lb.set_ellipsize(Pango.EllipsizeMode.NONE)
        box.pack_start(lb, False, False, 0)
        box.pack_start(self.divider(), True, True, 0)
        box.get_children()[0].set_valign(Gtk.Align.CENTER)
        box.get_children()[2].set_valign(Gtk.Align.CENTER)
        return box

    def selectable(self, child, selected=False, cb=None):
        """A card-like tile that shows a ring when selected (for choosing between presets, themes, ...). .select(bool)."""
        eb = Gtk.EventBox()
        eb.add(child)
        ctx = eb.get_style_context()
        ctx.add_class("gk-selectable")
        if selected:
            ctx.add_class("selected")
        eb.select = lambda v: (ctx.add_class if v else ctx.remove_class)("selected")
        if cb:
            eb.connect("button-release-event", lambda w, e: cb() if e.button == 1 else None)
        return eb

    # ── storage grids, drop zones, stat charts ───────────────────────────
    def slot(self, child=None, size=56, selected=False, cb=None, corners=None, tip=None):
        """A square storage / inventory slot (item boxes, hotbars, sprite pickers): `child` centred (an image, avatar,
        glyph label), up to four corner marks `corners={"tl": .., "tr": .., "bl": .., "br": ..}` (a str becomes a small
        label, `(text, "warn|accent")` a coloured one, or pass any widget such as kit.badge). Dashed when empty
        (child None). Click -> cb(); .select(bool); .drop(bool) lights it as a drop target."""
        ov = Gtk.Overlay()
        base = Gtk.Box()
        base.set_size_request(size, size)
        ov.add(base)
        if child is not None:
            child.set_halign(Gtk.Align.CENTER)
            child.set_valign(Gtk.Align.CENTER)
            ov.add_overlay(child)
        for pos, mark in (corners or {}).items():
            if mark in (None, ""):
                continue
            if not isinstance(mark, Gtk.Widget):
                text, cls = mark if isinstance(mark, tuple) else (mark, "")
                mark = self.label(str(text), "gk-slot-corner " + cls, 0.5)
            mark.set_halign(Gtk.Align.START if pos[1] == "l" else Gtk.Align.END)
            mark.set_valign(Gtk.Align.START if pos[0] == "t" else Gtk.Align.END)
            for side in ("start", "end", "top", "bottom"):
                getattr(mark, "set_margin_" + side)(3)
            ov.add_overlay(mark)
            ov.set_overlay_pass_through(mark, True)
        eb = Gtk.EventBox()
        eb.add(ov)
        ctx = eb.get_style_context()
        ctx.add_class("gk-slot")
        if child is None:
            ctx.add_class("empty")
        if selected:
            ctx.add_class("selected")
        eb.select = lambda v: (ctx.add_class if v else ctx.remove_class)("selected")
        eb.drop = lambda v: (ctx.add_class if v else ctx.remove_class)("drop")
        if tip:
            eb.set_tooltip_text(tip)
        if cb:
            eb.connect("button-release-event", lambda w, e: cb() if e.button == 1 else None)
            if child is not None:
                self.hand(eb, "rowHandCursor")
        return eb

    def slot_grid(self, slots, cols, spacing=None):
        """Lay slots (or any tiles) out `cols` wide, in reading order. Returns the Gtk.Grid."""
        sp = max(4, self.token("gap") // 2) if spacing is None else spacing
        g = Gtk.Grid(row_spacing=sp, column_spacing=sp)
        g.set_halign(Gtk.Align.CENTER)
        for i, w in enumerate(slots):
            g.attach(w, i % cols, i // cols, 1, 1)
        return g

    def flow(self, on_pick=None, per_line=30, homogeneous=True):
        """A wrapping, keyboard-navigable grid of tiles (Gtk.FlowBox, single selection) for pickers such as a dex or an
        icon set. Put kit.slot()s in it (with kit.slot_card for a caption): the selected child's slot gets the
        selection ring. on_pick(child) when the selection changes."""
        fb = Gtk.FlowBox()
        fb.get_style_context().add_class("gk-flow")
        fb.set_selection_mode(Gtk.SelectionMode.SINGLE)
        fb.set_homogeneous(homogeneous)
        fb.set_max_children_per_line(per_line)
        sp = max(4, self.token("gap") // 2)
        fb.set_row_spacing(sp)
        fb.set_column_spacing(sp)
        fb.set_valign(Gtk.Align.START)
        if on_pick:
            fb.connect("selected-children-changed", lambda w: [on_pick(c) for c in w.get_selected_children()[:1]])
        return fb

    def slot_card(self, slot, name="", dim=False):
        """A slot with a centred caption under it (a dex entry, a named item)."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        slot.set_halign(Gtk.Align.CENTER)                          # stays square in a wide flow cell
        col.pack_start(slot, False, False, 0)
        lb = self.label(name, "gk-slot-name" + (" dim" if dim else ""), 0.5)
        lb.set_max_width_chars(12)
        col.pack_start(lb, False, False, 0)
        col.slot, col.name = slot, lb
        return col

    def dock(self, style="pill", alpha=None, radius=None):
        """A taskbar / dock strip (a horizontal Box) for kit.layer_window bars: style "bar" (full width, top hairline) or
        "pill" (floating, rounded). alpha (0-100) / radius override panelAlpha / radius for this dock only (a bar's own
        settings), still in the theme's colours. Fill it with kit.dock_item, kit.dock_sep."""
        box = Gtk.Box(spacing=2)
        ctx = box.get_style_context()
        ctx.add_class("gk-dock")
        ctx.add_class(style)
        if alpha is not None or radius is not None:
            prov = Gtk.CssProvider()
            ctx.add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)

            def own(_k=None):
                css = ""
                if alpha is not None:
                    css += f"background-color: alpha(#{self.c['bg']}, {alpha / 100:.3f});"
                if radius is not None and style == "pill":
                    css += f"border-radius: {min(radius + 6, 99)}px;"
                prov.load_from_data(f".gk-dock {{ {css} }}".encode())
            own()
            self.on_change(own, box)
        return box

    def dock_sep(self):
        """The thin divider between groups in a dock (pinned apps | other open apps)."""
        sep = Gtk.Box()
        sep.get_style_context().add_class("gk-dock-sep")
        return sep

    def dock_item(self, icon, size=32, windows=0, cb=None, tip=None, focused=False, urgent=False, starting=False,
                  on_middle=None, on_menu=None):
        """An app button for a dock: the icon (a name or an absolute path) over one dot per open window (up to 3).
        focused: the dots stretch in the accent; urgent: error-coloured; no windows: the icon is dimmed;
        starting: the icon pulses until the app shows up. cb() on click, on_middle() on middle click,
        on_menu(event) on right click (e.g. kit.menu(items, event)). .drop(bool) lights it as a drop target."""
        btn = Gtk.Button()
        btn.set_can_focus(False)
        btn.set_relief(Gtk.ReliefStyle.NONE)
        ctx = btn.get_style_context()
        ctx.add_class("gk-dock-item")
        if icon and os.path.isabs(icon) and os.path.exists(icon):
            try:
                img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(icon, size, size, True))
            except GLib.Error:
                img = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
        else:
            img = Gtk.Image.new_from_icon_name(icon or "application-x-executable", Gtk.IconSize.DIALOG)
        img.set_pixel_size(size)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.pack_start(img, False, False, 0)
        dots = Gtk.Box(halign=Gtk.Align.CENTER)
        dots.get_style_context().add_class("gk-dock-dots")
        for _ in range(min(3, windows)):
            dots.pack_start(Gtk.Box(), False, False, 0)
        col.pack_start(dots, False, False, 0)
        btn.add(col)
        for on, cls in ((focused, "focused"), (urgent, "urgent"), (not windows, "dim"), (starting, "starting")):
            if on:
                ctx.add_class(cls)
        if tip:
            btn.set_tooltip_text(tip)
        if cb:
            btn.connect("clicked", lambda _b: cb())

        def press(_w, ev):
            if ev.type != Gdk.EventType.BUTTON_PRESS:
                return False
            if ev.button == 2 and on_middle:
                on_middle()
                return True
            if ev.button == 3 and on_menu:
                on_menu(ev)
                return True
            return False
        btn.connect("button-press-event", press)
        btn.drop = lambda v: (ctx.add_class if v else ctx.remove_class)("drop")
        return btn

    def dropzone(self, widget, on_drop, targets, action=None, on_hover=None):
        """Make `widget` accept drags of `targets` (a list of Gtk.TargetEntry): it lights up while something hovers over
        it and calls on_drop(data) when it lands. on_hover(bool) is told when a drag enters / leaves."""
        action = Gdk.DragAction.MOVE if action is None else action
        widget.drag_dest_set(Gtk.DestDefaults.ALL, targets, action)
        ctx = widget.get_style_context()
        ctx.add_class("gk-dropzone")

        def lit(v):
            (ctx.add_class if v else ctx.remove_class)("drop")
            if on_hover:
                on_hover(v)

        def motion(*_a):
            if not ctx.has_class("drop"):
                lit(True)
            return False
        widget.connect("drag-motion", motion)
        widget.connect("drag-leave", lambda *_a: lit(False))
        widget.connect("drag-data-received", lambda _w, _c, _x, _y, data, *_a: (lit(False), on_drop(data)))
        return widget

    def stat_bars(self, rows, top=1.0, auto=True, width=120):
        """Compact stat rows: label | bar | value | note. rows: [(label, value)], [(label, value, note)] or
        [(label, value, note, row_top)]; bars are value/top, coloured bad/warn/ok by how full they are when `auto`,
        accent otherwise. .set(rows)."""
        g = Gtk.Grid(column_spacing=10, row_spacing=5)

        def set_(rws):
            for c in g.get_children():
                g.remove(c)
            for i, r in enumerate(rws):
                lab, val = r[0], r[1]
                note = r[2] if len(r) > 2 else ""
                tp = r[3] if len(r) > 3 else top
                f = max(0.0, min(1.0, (val or 0) / tp)) if tp else 0.0
                g.attach(self.label(str(lab), "gk-statbar-label"), 0, i, 1, 1)
                grow = self.t["chartGrow"] and self.t["anims"]
                m = self.meter(0.0 if grow else f, ("ok" if f >= 0.66 else "warn" if f >= 0.4 else "bad") if auto else "")
                if grow:                                       # bars grow out one after another (chartGrow)
                    self.on_map(m, lambda m=m, f=f, i=i: GLib.timeout_add(int(self.ms(i * 45)), lambda: (
                        self.tween(m, 0.0, f, self.t["chartMs"], m.set_fraction, key="_gk_bar", ease=ease_out_q), False)[1]))
                m.set_size_request(width, -1)
                m.set_hexpand(True)
                m.set_valign(Gtk.Align.CENTER)
                g.attach(m, 1, i, 1, 1)
                g.attach(self.label(f"{val:g}" if isinstance(val, (int, float)) else str(val), "gk-statbar-val", 1.0), 2, i, 1, 1)
                if note not in (None, ""):
                    g.attach(self.label(str(note), "gk-statbar-note", 1.0), 3, i, 1, 1)
            g.show_all()
        set_(rows)
        g.set = set_
        return g

    def radar(self, values, labels, top=1.0, size=200, role="accent"):
        """A spider / radar chart (cairo, live colours): one axis per label, `values` scaled by `top`, a filled shape
        over three guide rings. Good for stat spreads (six stats, skill sets). .set(values, role=) morphs to the new shape;
        it grows out of the centre when first shown (chartGrow)."""
        import math
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area.set_halign(Gtk.Align.CENTER)
        grow = bool(self.t["chartGrow"] and self.t["anims"])
        st = {"v": list(values), "role": role, "k": 0.0 if grow else 1.0}
        if grow:
            self.on_map(area, lambda: self.tween(area, 0.0, 1.0, self.t["chartMs"], lambda v: (st.__setitem__("k", v), area.queue_draw()),
                                                 ease=ease_back(45), key="_gk_rg", min_dt=16))

        def pt(cx, cy, r, i, n):
            a = -math.pi / 2 + 2 * math.pi * i / n
            return cx + r * math.cos(a), cy + r * math.sin(a)

        def draw(w, cr):
            n = len(labels)
            if n < 3:
                return False
            a = w.get_allocation()
            fsz = max(9.0, size / 18)
            cx, cy = a.width / 2, a.height / 2
            r = min(a.width, a.height) / 2 - fsz * 2.6
            fg, col = self.rgb("fg"), self.rgb(st["role"])
            cr.set_line_width(1)
            for k in (1 / 3, 2 / 3, 1):
                for i in range(n + 1):
                    (cr.move_to if i == 0 else cr.line_to)(*pt(cx, cy, r * k, i % n, n))
                cr.set_source_rgba(*fg, 0.10 if k < 1 else 0.18)
                cr.stroke()
            for i in range(n):
                cr.move_to(cx, cy)
                cr.line_to(*pt(cx, cy, r, i, n))
            cr.set_source_rgba(*fg, 0.08)
            cr.stroke()
            vals = [st["k"] * max(0.0, min(1.0, (float(x or 0) / top) if top else 0.0)) for x in st["v"][:n]] + [0.0] * (n - len(st["v"]))
            for i in range(n + 1):
                (cr.move_to if i == 0 else cr.line_to)(*pt(cx, cy, r * max(vals[i % n], 0.02), i % n, n))
            cr.close_path()
            cr.set_source_rgba(*col, 0.28)
            cr.fill_preserve()
            cr.set_line_width(2)
            cr.set_line_join(1)
            cr.set_source_rgba(*col, 0.95)
            cr.stroke()
            for i in range(n):
                x, y = pt(cx, cy, r * max(vals[i], 0.02), i, n)
                cr.arc(x, y, 2.6, 0, 2 * math.pi)
                cr.fill()
            cr.select_font_face(self.font, 0, 1)
            cr.set_font_size(fsz)
            for i, lab in enumerate(labels):
                x, y = pt(cx, cy, r + fsz * 1.4, i, n)
                ext = cr.text_extents(str(lab))
                cr.set_source_rgba(*self.rgb("sub"), 1)
                cr.move_to(x - ext.width / 2 - ext.x_bearing, y - ext.height / 2 - ext.y_bearing)
                cr.show_text(str(lab))
            return False
        area.connect("draw", draw)

        def set_(vals, role=None):
            if role:
                st["role"] = role
            old, new = list(st["v"]), [float(x or 0) for x in vals]
            if not (self.t["chartGrow"] and self.t["anims"]) or len(old) != len(new):
                st["v"] = new
                area.queue_draw()
                return

            def morph(v):
                st["v"] = [a + (b - a) * v for a, b in zip(old, new)]
                area.queue_draw()
            self.tween(area, 0.0, 1.0, self.t["chartMs"], morph, ease=ease_back(30), key="_gk_rm", min_dt=16)
        area.set = set_
        self.on_change(lambda _k: area.queue_draw(), area)
        return area

    def spotlight(self, child, size=220, role="accent", strength=1.0):
        """A hero picture: `child` (an image, portrait, big glyph) over a soft radial glow in a palette role, like a
        product shot. Glow strength follows the `glow` token, a soft floor shadow the `shadow` token. The glow swells in
        when shown (heroEnter) and an image child floats (heroFloat, CSS class gk-float). .look(role) recolours it."""
        import math
        ov = Gtk.Overlay()
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        ov.add(area)
        grow = bool(self.t["heroEnter"] and self.t["anims"])
        st = {"role": role, "k": 0.0 if grow else 1.0}
        if grow:
            self.on_map(area, lambda: self.tween(area, 0.0, 1.0, self.t["openMs"] * 1.4, lambda v: (st.__setitem__("k", v), area.queue_draw()),
                                                 ease=ease_back(50), key="_gk_sg", min_dt=16))
        if isinstance(child, Gtk.Image):
            child.get_style_context().add_class("gk-float")

        def draw(w, cr):
            import cairo
            a = w.get_allocation()
            sk = max(st["k"], 0.0)
            cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 * (0.55 + 0.45 * sk)
            if self.t["shadow"]:                                   # the floor the picture stands on
                fy, fw = a.height / 2 + min(a.width, a.height) * 0.36, min(a.width, a.height) * 0.26 * (0.6 + 0.4 * sk)
                cr.save()
                cr.translate(cx, fy)
                cr.scale(1.0, 0.22)
                sh = cairo.RadialGradient(0, 0, 0, 0, 0, fw)
                sh.add_color_stop_rgba(0, 0, 0, 0, 0.45 * self.t["shadow"] / 100 * min(sk, 1.0))
                sh.add_color_stop_rgba(1, 0, 0, 0, 0)
                cr.set_source(sh)
                cr.arc(0, 0, fw, 0, 2 * math.pi)
                cr.fill()
                cr.restore()
            c = self.rgb(st["role"])
            k = strength * (0.18 + 0.32 * self.t["glow"] / 100) * min(sk, 1.0)
            grad = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
            grad.add_color_stop_rgba(0, *c, k)
            grad.add_color_stop_rgba(0.55, *c, k * 0.35)
            grad.add_color_stop_rgba(1, *c, 0)
            cr.set_source(grad)
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.fill()
            return False
        area.connect("draw", draw)
        child.set_halign(Gtk.Align.CENTER)
        child.set_valign(Gtk.Align.CENTER)
        ov.add_overlay(child)
        ov.set_halign(Gtk.Align.CENTER)

        def look(role):
            st["role"] = role
            area.queue_draw()
        ov.look = look
        self.on_change(lambda _k: area.queue_draw(), area)
        return ov

    def carousel(self, items, load, start=0, on_select=None, on_pick=None, card=(320, 180), spacing=235, gap=120,
                 sel_scale=1.3, keep=14, wrap=True):
        """A horizontal card carousel (the wallpaper picker): the selected card large in the middle, neighbours
        smaller, dimmed and fading out towards the edges; glides to the selection. load(item) -> GdkPixbuf or None
        runs on worker threads, only for cards near the selection (keep on each side). Scroll / click browse, a click
        on the selected card picks. on_select(i) after every move, on_pick(i). Returns the area with
        .move(delta, absolute=False) and .index(). Corners follow cardRadius, the shadow `shadow`, the border the
        accent role; without motion (anims off / lite) it jumps."""
        from concurrent.futures import ThreadPoolExecutor
        area = Gtk.DrawingArea()
        area.set_hexpand(True)
        area.set_vexpand(True)
        area.set_can_focus(True)
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        n = len(items)
        cw, ch = card
        st = {"sel": start, "pos": float(start), "last": None}
        tex, loading = {}, set()
        pool = ThreadPoolExecutor(max_workers=3)
        area.connect("destroy", lambda _w: pool.shutdown(wait=False, cancel_futures=True))

        def index():
            return st["sel"] % n if wrap else st["sel"]

        def bake(pb, f):
            """The picture cropped to the card at its largest drawn size, once (on the worker): painting a ready
            surface each frame instead of converting and scaling the pixbuf every time keeps the glide smooth."""
            w, h = max(1, round(cw * f)), max(1, round(ch * f))
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32 if pb.get_has_alpha() else cairo.FORMAT_RGB24, w, h)
            c = cairo.Context(surf)
            k = max(w / pb.get_width(), h / pb.get_height())
            c.translate(w / 2, h / 2)
            c.scale(k, k)
            Gdk.cairo_set_source_pixbuf(c, pb, -pb.get_width() / 2, -pb.get_height() / 2)
            c.get_source().set_filter(cairo.FILTER_GOOD)
            c.paint()
            surf.flush()
            return surf

        def fetch(i, f):
            try:
                pb = load(items[i])
                surf = bake(pb, f) if pb is not None else None
            except Exception:
                surf = None

            def done():
                loading.discard(i)
                if surf is not None:
                    tex[i] = surf
                    area.queue_draw()
                return False
            GLib.idle_add(done)

        def ensure():
            if not n:
                return
            want = {}
            for k in range(-keep, keep + 1):
                j = st["sel"] + k
                if wrap:
                    want.setdefault(j % n, abs(k))
                elif 0 <= j < n:
                    want.setdefault(j, abs(k))
            f = sel_scale * area.get_scale_factor()
            for i in sorted(want, key=want.get):
                if i not in tex and i not in loading:
                    loading.add(i)
                    pool.submit(fetch, i, f)
            for i in list(tex):
                far = min((i - st["sel"]) % n, (st["sel"] - i) % n) if wrap else abs(i - st["sel"])
                if far > keep + 10:
                    del tex[i]

        def move(delta, absolute=False):
            if not n:
                return
            sel = st["sel"]
            if absolute:
                new = delta % n if not wrap else sel - sel % n + delta % n
                if wrap and new - sel > n / 2:
                    new -= n
                elif wrap and sel - new > n / 2:
                    new += n
            else:
                new = sel + delta if wrap else max(0, min(n - 1, sel + delta))
            if new != sel:
                st["sel"] = new
                if not self.t["anims"] or self.lite():
                    st["pos"] = float(new)
                ensure()
                area.queue_draw()
                glide()
                if on_select:
                    on_select(index())

        def card_x(d, width):
            return width / 2 + d * spacing + (1 if d > 0 else -1 if d < 0 else 0) * min(abs(d), 1) * gap

        def tick(_w, clock):
            t = clock.get_frame_time()
            dt = 0.016 if st["last"] is None else min((t - st["last"]) / 1e6, 0.05)
            st["last"] = t
            diff = st["sel"] - st["pos"]
            if abs(diff) > 0.0005:
                st["pos"] += diff * min(1.0, dt * 11)
                if abs(st["sel"] - st["pos"]) < 0.0005:
                    st["pos"] = float(st["sel"])
                area.queue_draw()
                return GLib.SOURCE_CONTINUE
            st["tick"], st["last"] = 0, None              # settled: stop driving the frame clock until the next move
            return GLib.SOURCE_REMOVE

        def glide():
            if not st.get("tick"):
                st["tick"] = area.add_tick_callback(tick)

        def rounded(cr, x, y, w, h, r):
            r = min(r, w / 2, h / 2)
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()

        def draw(w, cr):
            if not n:
                return False
            a = w.get_allocation()
            pos, cy = st["pos"], a.height / 2
            rad = self.t["cardRadius"]
            lo, hi = int(pos // 1) - 5, int(pos // 1) + 7
            for i in sorted(range(lo, hi), key=lambda i: -abs(i - pos)):     # far first, selected last
                if not wrap and not 0 <= i < n:
                    continue
                d = i - pos
                ad = abs(d)
                if ad > 4.2:
                    continue
                near = max(0.0, 1.0 - ad)
                sc = 0.72 + (sel_scale - 0.72) * ease_out(near)
                alpha = max(0.0, min(1.0, 1.0 - 0.2 * ad)) * (1 - max(0.0, ad - 3.0))
                cr.save()
                cr.translate(card_x(d, a.width), cy)
                cr.scale(sc, sc)
                x0, y0 = -cw / 2, -ch / 2
                if near > 0.05 and self.t["shadow"]:                         # soft neutral shadow under the selection
                    for k in range(6, 0, -1):
                        rounded(cr, x0 - k * 2, y0 - k + 8, cw + k * 4, ch + k * 3, rad + k * 2)
                        cr.set_source_rgba(0, 0, 0, 0.05 * near * alpha * self.t["shadow"] / 100)
                        cr.fill()
                rounded(cr, x0, y0, cw, ch, rad)
                cr.save()
                cr.clip()
                surf = tex.get(i % n)
                if surf is None:
                    cr.set_source_rgba(*self.rgb("panel"), alpha)
                    cr.paint()
                else:
                    sw, sh = surf.get_width(), surf.get_height()
                    cr.save()
                    cr.scale(cw / sw, ch / sh)
                    cr.set_source_surface(surf, -sw / 2, -sh / 2)
                    cr.paint_with_alpha(alpha)
                    cr.restore()
                if near < 0.95:                                              # dim the ones in the background
                    cr.set_source_rgba(*self.rgb("bg"), 0.45 * (1 - near) * alpha)
                    cr.paint()
                cr.restore()
                rounded(cr, x0, y0, cw, ch, rad)
                cr.set_line_width((1.0 + near) / sc)
                cr.set_source_rgba(*self.rgb("accent" if near > 0.5 else "border"), (0.2 + 0.8 * near) * alpha)
                cr.stroke()
                cr.restore()
            return False
        area.connect("draw", draw)

        def click(w, e):
            w.grab_focus()
            pos = st["pos"]
            for i in range(int(pos // 1) - 5, int(pos // 1) + 7):
                d = i - pos
                half = cw * (sel_scale if abs(d) < 0.5 else 0.8) / 2
                if abs(e.x - card_x(d, w.get_allocated_width())) <= half:
                    if i == st["sel"]:
                        if on_pick:
                            on_pick(index())
                    else:
                        move(i % n if wrap else i, absolute=True)
                    return True
            return False
        area.connect("button-press-event", click)

        def scroll(_w, e):
            if e.direction == Gdk.ScrollDirection.SMOOTH:
                ok, dx, dy = e.get_scroll_deltas()
                v = dx + dy
                if abs(v) < 0.5:
                    return True
            else:
                v = 1 if e.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.RIGHT) else -1
            move(1 if v > 0 else -1)
            return True
        area.connect("scroll-event", scroll)
        area.move, area.index = move, index
        self.on_change(lambda _k: area.queue_draw(), area)
        ensure()
        return area

    def popup_window(self, app, title, width, height):
        """A bar popup. On a layer-shell compositor it is a layer surface (no window management, no compositor
        animation), placed by the GUIKIT_ANCHOR_* environment popup.py sets (beside the bar, next to the pill that
        was clicked; centred near the top when launched directly), with a transparent full-screen scrim behind it
        so a click anywhere else closes it. Otherwise it is an ordinary window (app_id mango-popup)."""
        layer = LayerShell is not None and LayerShell.is_supported() and not os.environ.get("GUIKIT_NO_LAYER")
        if os.environ.get("GUIKIT_ANCHOR_SIDE"):                  # launched by waybar-popup: note how it was set up
            try:
                with open(os.path.expanduser("~/.cache/waybar-popup.log"), "a") as f:
                    f.write(f"  {title}: layer={layer} shell={LayerShell is not None} "
                            f"supported={LayerShell.is_supported() if LayerShell else None} attach={os.environ.get('GUIKIT_ATTACH')}\n")
            except OSError:
                pass
        win = self.window(app, title, width, height, show=not layer)
        win.set_default_size(width, 1 if height <= 0 else height)
        win.connect("key-press-event", lambda w, e: (w.close(), True)[1] if e.keyval == Gdk.KEY_Escape else False)
        win._gk_popup = True
        win._gk_req_w = width
        win._gk_layer = layer
        win.connect("delete-event", lambda w, _e: self._popup_close(w))
        if layer:
            self._layer_setup(win, title)
        else:
            state = {"focused": False}

            def active(w, _p):
                if w.is_active():
                    state["focused"] = True
                elif state["focused"]:
                    GLib.timeout_add(120, lambda: (w.close() if not w.is_active() else None, False)[1])
            win.connect("notify::is-active", active)
        return win

    def _layer_setup(self, win, title):
        LS = LayerShell
        env = os.environ.get
        display = Gdk.Display.get_default()
        mon = None
        for i in range(display.get_n_monitors()):
            m = display.get_monitor(i)
            if m.get_geometry().x == int(env("GUIKIT_MON_X", "0")) and m.get_geometry().y == int(env("GUIKIT_MON_Y", "0")):
                mon = m
        mon = mon or display.get_monitor(0)
        geo = mon.get_geometry()

        scrim = Gtk.Window()                                 # behind the popup: any click on it closes the popup
        scrim.set_app_paintable(True)
        scrim.set_decorated(False)
        scrim.set_visual(scrim.get_screen().get_rgba_visual())
        LS.init_for_window(scrim)
        LS.set_namespace(scrim, "guikit-scrim")
        LS.set_layer(scrim, LS.Layer.OVERLAY)
        LS.set_monitor(scrim, mon)
        for edge in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(scrim, edge, True)
        LS.set_exclusive_zone(scrim, -1)

        def paint(_w, cr):
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0.004)               # never fully clear: a transparent pixel may not take clicks
            cr.paint()
            return True
        scrim.connect("draw", paint)
        scrim.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        scrim.connect("button-press-event", lambda *_: (win.close(), True)[1])
        scrim.show_all()

        win.set_visual(win.get_screen().get_rgba_visual())            # the rounded panel sits on a transparent surface
        win.set_app_paintable(True)
        win.get_style_context().add_class("gk-layer")
        LS.init_for_window(win)
        LS.set_namespace(win, "guikit-popup")
        LS.set_layer(win, LS.Layer.OVERLAY)
        LS.set_monitor(win, mon)
        LS.set_keyboard_mode(win, LS.KeyboardMode.EXCLUSIVE)
        LS.set_exclusive_zone(win, -1)                       # margins count from the screen edge, not from the bar's zone
        side = env("GUIKIT_ANCHOR_SIDE", "")
        off = int(env("GUIKIT_ANCHOR_OFF", "56"))
        pos = int(env("GUIKIT_ANCHOR_POS", "-1"))
        win._gk_place = lambda w, h: None
        if side == "left":
            LS.set_anchor(win, LS.Edge.LEFT, True)
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_margin(win, LS.Edge.LEFT, off)

            def place(w, h):
                LS.set_margin(win, LS.Edge.TOP, max(10, min(pos - h // 2, geo.height - h - 10)))
            win._gk_place = place
        elif side == "top":
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_anchor(win, LS.Edge.LEFT, True)
            LS.set_margin(win, LS.Edge.TOP, off)

            def place(w, h):
                LS.set_margin(win, LS.Edge.LEFT, max(10, min(pos - w // 2, geo.width - w - 10)))
            win._gk_place = place
        else:                                                # launched directly (a keybind): upper centre, launcher-like
            LS.set_anchor(win, LS.Edge.TOP, True)
            LS.set_margin(win, LS.Edge.TOP, int(geo.height * 0.12))
        win._gk_side = side
        attach = env("GUIKIT_ATTACH", "")
        if attach and side == attach:
            self._attach_setup(win, side, env("GUIKIT_ATTACH_COLOR", "1a110f"))

        def gone(_w):
            scrim.destroy()
        win.connect("destroy", gone)
        for sig in (15,):                                    # SIGTERM from popup.py: close with the fade
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda: (win.close(), False)[1])
        win.present_on_map = True

    def layer_window(self, app, title, layer="top", anchors=(), width=-1, height=-1, exclusive=False, keyboard=False,
                     monitor=None, margins=None, namespace=None):
        """A shell surface that is not a popup: a bar/dock (layer "top", anchored to an edge; exclusive=True reserves
        its space), a desktop widget (layer "background"/"bottom") or a full-screen cover ("overlay", all four anchors).
        anchors: any of "top" "bottom" "left" "right"; margins: {edge: px}; monitor: a Gdk.Monitor or an index.
        keyboard: False (none), True (on demand) or "exclusive". The panel sits on a transparent surface (gk-layer).
        Not mapped yet: show_all() it (run_app does). Without layer-shell (or with GUIKIT_NO_LAYER) it is an
        ordinary undecorated window of that size."""
        use = LayerShell is not None and LayerShell.is_supported() and not os.environ.get("GUIKIT_NO_LAYER")
        win = self.window(app, title, width, height, show=False)
        win._gk_layer = use
        if not use:
            return win
        LS = LayerShell
        win.set_visual(win.get_screen().get_rgba_visual())
        win.set_app_paintable(True)
        win.get_style_context().add_class("gk-layer")
        LS.init_for_window(win)
        LS.set_namespace(win, namespace or f"guikit-{GLib.get_prgname()}")
        LS.set_layer(win, {"background": LS.Layer.BACKGROUND, "bottom": LS.Layer.BOTTOM,
                           "top": LS.Layer.TOP, "overlay": LS.Layer.OVERLAY}[layer])
        if isinstance(monitor, int):
            monitor = Gdk.Display.get_default().get_monitor(monitor)
        if monitor is not None:
            LS.set_monitor(win, monitor)
        self.layer_place(win, anchors, margins)
        if exclusive is True:
            LS.auto_exclusive_zone_enable(win)
        else:
            LS.set_exclusive_zone(win, -1 if layer == "overlay" else int(exclusive or 0))
        modes = LS.KeyboardMode
        LS.set_keyboard_mode(win, modes.EXCLUSIVE if keyboard == "exclusive" else
                             getattr(modes, "ON_DEMAND", modes.NONE) if keyboard else modes.NONE)
        return win

    def layer_place(self, win, anchors=(), margins=None):
        """Move a kit.layer_window at run time (a desktop widget going to another corner): clears all four edges,
        then anchors `anchors` with `margins` ({edge: px}). Does nothing on the plain-window fallback."""
        if not getattr(win, "_gk_layer", False):
            return
        LS = LayerShell
        edges = {"top": LS.Edge.TOP, "bottom": LS.Edge.BOTTOM, "left": LS.Edge.LEFT, "right": LS.Edge.RIGHT}
        for e in edges.values():
            LS.set_anchor(win, e, False)
            LS.set_margin(win, e, 0)
        for a in anchors:
            LS.set_anchor(win, edges[a], True)
        for a, px in (margins or {}).items():
            LS.set_margin(win, edges[a], int(px))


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
                self.win.show_all()          # widgets added after kit.window() are still hidden; no_show_all ones stay so
            self.win.present()

    return App().run(argv[:1])


# ---- named themes: tools/guikit/themes/<name>.json = {token: int, ..., "colors": {role: "#rrggbb"}} ------------------
THEMES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "themes")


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
    keep = {k: v for k, v in cur.items() if k in ("font", "iconTheme", "palette")}    # fonts/icons are not part of a theme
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
    out = ["# Written by guikit (guikit-mango); sourced last by config.conf. Edit in ui-studio (Desktop) or settingsui, not here."]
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
        *(f"gap_{a}_{b}={int(t['wmGapInner' if a == 'inner' else 'wmGapOuter'])}" for a in ("inner", "outer") for b in ("horizontal", "vertical")),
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
        subprocess.run(["mmsg", "dispatch", "reload_config"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=5, check=False)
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


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "mango":
    # guikit.py mango [--watch | --print]: write ~/.config/mango/guikit.conf (and keep it in step with the theme files)
    if "--print" in sys.argv:
        print(mango_conf(), end="")
        raise SystemExit
    import time
    sync_mango()
    while "--watch" in sys.argv:          # ui.json is a store symlink (mtime 1970) so compare the result, not the files
        time.sleep(1)
        try:
            sync_mango()
        except (OSError, ValueError, KeyError) as e:
            print("guikit-mango:", e, file=sys.stderr)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "theme":
    print("themes:", ", ".join(list_themes())) if len(sys.argv) < 3 else (apply_theme(sys.argv[2]), print("applied", sys.argv[2]))
