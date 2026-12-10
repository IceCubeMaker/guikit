"""Kit: one handle per program, built from the widgets in this package.

Each family of widgets is a mixin (so its file stays readable); Kit itself only fixes the order.
The public API is exactly `Kit(*args, **kw)` plus the methods the mixins provide."""
from .core import _Core
from .motion import _Motion
from .window import _Window
from .controls import _Controls
from .lists import _Lists
from .nav import _Nav
from .stat import _Stat
from .forms import _Forms
from .content import _Content
from .agent import _Agent
from .charts import _Charts
from .graph import _Graph
from .flow import _Flow
from .tiles import _Tiles
from .layers import _Layers
from .monitor import _Monitor
from .mobile import _Mobile


class Kit(_Core, _Motion, _Window, _Controls, _Lists, _Nav, _Stat, _Forms, _Content, _Agent, _Charts, _Graph, _Flow, _Tiles, _Layers, _Monitor, _Mobile):
    """Per-program handle on the shared style: tokens, palette, live reload and animation helpers."""
