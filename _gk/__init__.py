"""guikit internals.

Everything lives in a module of its own so each file stays readable; ../guikit.py copies this whole
namespace back to the top level, so `guikit.Kit`, `guikit.bg`, `guikit.DEFAULT_TOKENS` are unchanged.
"""
from . import app, base, css, kit, proc, tokens, util  # noqa: F401
from .css import base as css_base, build as css_build, element as css_element  # noqa: F401
from .css import extras as css_extras, juice as css_juice, scope as css_scope  # noqa: F401
from .kit import Kit  # noqa: F401

# The flat namespace guikit.py re-exports: environment, helpers, tokens, processes, stylesheet, app glue.
_MODULES = (base, util, tokens, proc, css, css_base, css_build, css_element, css_extras, css_juice, css_scope, app)
for _m in _MODULES:
    for _name, _value in vars(_m).items():
        if not _name.startswith("__"):
            globals().setdefault(_name, _value)
del base, util, tokens, proc, css, app, kit, css_base, css_build, css_element, css_extras, css_juice, css_scope
# the copied modules leave their own imports behind; drop those too
del _m, _name, _value, _MODULES
