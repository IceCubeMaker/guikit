# guikit: making the code smaller

## Where it stands
- Split into `guikit.py` facade + `_gk/` package; committed and pushed as `bc57e46`.
- Contract: **no public API change**. Oracle: `/tmp/opencode/gk/equiv.py` compares the
  pre-split module (`/tmp/opencode/gk/guikit_orig.py`) for names, signatures, class attrs,
  token tables, helper outputs, byte-identical stylesheet and `mango_conf`.
- Visual checks: `/tmp/opencode/gk/snap.py` (graph/flow/markdown/card) and
  `rows.py` (row/list_row/setting/glass/pane) render offscreen to PNG; compare with
  GdkPixbuf pixel diff. `GUIKIT_THEME_DIR=/tmp/opencode/gk/theme` (anims 0) makes them static.

## Measured size economics (2026-12-10)
8,201 lines = 5,683 implementation + 1,003 setters/packing + 723 CSS literals + 341 docstrings.
~150 widgets/helpers → ~38 lines of real work each.

Builder sweep tried: `_w/_stack/_line/_drawing/_wrapped` in `kit/core.py` and a regex
converter (`/tmp/opencode/gk/sweep.py`) over all kit files.
Result: 40 sites converted removed ~110 lines, builders add ~96 → **net +31. Reverted.**

## Hand pass, measured (third experiment)
Converted `stat.py`'s compact factories (stat, meter, ring, spark, avatar, badge) to the builders:
594 -> 580 (-14), builders cost +44 -> net +30. The drawing-heavy widgets (portrait 120,
backdrop 146, glass 49, qr 65) have almost no setter noise, so the ratio is ~1.5 lines/widget.

Extrapolated over all ~150 widgets: ~-220 lines, minus +44 builders = ~-180 (2%).
**A "much smaller" library is not reachable by compaction; it needs feature cuts.**

## Decision
Mechanical conversion is exhausted (86 pack_start, 89 add_class, 3 centre pairs, 6 wrap pairs).
6–8% (−500..650 lines) requires **hand-rewriting ~100 widget factories** into the builder
style, ~5 lines saved per factory. Half-sweeping leaves mixed style, so do it file by file:

1. `stat.py` (594) → expect −80
2. `tiles.py` (630) → expect −80
3. `content.py` (391) → expect −50
4. `controls.py` (598) → expect −70
5. `lists.py` (459), `forms.py` (297), `agent.py` (428), `charts.py` (230) → expect −150 total

Verify after each file: `python3 -m unittest discover -s tests -t .`, the oracle, and a
pixel diff of that family's widgets. Then `nix build .#checks`.

## Gotchas
- The on-edit formatter reflows touched files at 88 cols; raw line counts are not comparable
  to the original wide style.
- `_w(w, **props)` unpacks tuples: `size_request=(w, h)`; `_stack/_line` pack with
  `expand=False` by default; `_wrapped` must not force WORD_CHAR unless the original did.
- Gdk constants must not be evaluated at import time (tests stub gi): build masks lazily.

## Stock-widget swap (done)
`date_picker` now uses Gtk.Calendar's own heading: custom header, `shift_month` and
handler-blocking sync removed, Today kept as a footer, same `.get_date()/.set_date(d)`/`cb`.
74 -> 34 lines; gains year navigation. Verified: click fires cb, set_date does not.
`accordion` -> Gtk.Expander was tried and REVERTED: the filled row and right-hand arrow are
part of the look (screenshots in /tmp/opencode/gk/stock_*.png). Remaining candidates and
their verdicts are in the chat: color_swatch (ColorChooserWidget, -40, stock look),
search (SearchEntry, -8, theme icon), avatar (HdyAvatar, new dep, fights tokens).

## Capability wave 1 (added)
- `kit.code_block(text, lang=None)` -> Pygments token walk into Pango spans, palette colours
  (Comment dim, Keyword accent, String ok, Number peach, Name.Function link, Name.Class teal,
  Name.Builtin info, Operator sub). Lazy import: no Pygments = plain escaped text. Plain blocks
  unchanged. NB: set can_focus(False) BEFORE set_markup or the label selects itself.
- `kit.svg(path, size=None)` -> GdkPixbuf at size (vector loader = crisp), missing file -> icon.
- `guikit.desktop_entry(path)` -> dict from a .desktop file via pyxdg; {} without pyxdg.
- flake devShell: pygments, pyxdg, librsvg/libheif/libavif/webp-pixbuf-loader.
- gui-apps.nix still needs: `p.pygments p.pyxdg` in the `py` withPackages list (+ loader cache
  wiring) before apps see highlighting/desktop entries; without them both degrade gracefully.
