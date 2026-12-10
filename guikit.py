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

import os
import sys

# `python3 -I guikit.py theme` (the guikit-theme command) runs with no path of its own,
# so make the package next to this file importable before anything else.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gk  # noqa: E402

# one flat namespace: every name the package defines, exactly as when this was a single file
globals().update({k: v for k, v in vars(_gk).items() if not k.startswith("__")})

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
