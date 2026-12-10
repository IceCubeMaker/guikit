"""Restricting a stylesheet to one subtree (ui-studio previews widgets without restyling the window)."""
import re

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
