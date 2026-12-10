"""The design tokens and the palette: every default, ui-studio's labels and help text for them,
the theme files on disk, and the small maths that turns tokens into spacing and colour.

This module is mostly data.  Nothing here touches a widget, so it is cheap to import and easy to test.
"""
import json
import os

from .base import THEME_DIR
from .proc import sh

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
# touch / mobile metrics (ui-studio shows them under Layout)
for _k, _d in {"touchSize": (44, "Smallest finger target (px)", 32, 72, "Layout",
                             "How big a touch target is allowed to be at its smallest"),
               "safeTop": (0, "Safe area, top (px)", 0, 80, "Layout", "Inset at the top of a full-screen mobile window (notch bar)"),
               "safeBottom": (0, "Safe area, bottom (px)", 0, 80, "Layout", "Inset at the bottom (gesture bar)"),
               "snackbarMs": (4000, "Snackbar stays (ms)", 1000, 10000, "Messages", "How long a snackbar stays before it hides itself"),
               "pullThreshold": (64, "Pull to refresh (px)", 20, 200, "Lists", "How far a list must be pulled down before it refreshes"),
               "breakpointCompact": (600, "Phone / tablet breakpoint (px)", 320, 900, "Layout", "Below this window width a layout is 'compact' (one pane)"),
               "breakpointMedium": (840, "Tablet / desktop breakpoint (px)", 600, 1200, "Layout", "Below this width a layout is 'medium' (two panes at most)")}.items():
    DEFAULT_TOKENS[_k], TOKEN_INFO[_k], TOKEN_HELP[_k] = _d[0], _d[1:5], _d[5]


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
