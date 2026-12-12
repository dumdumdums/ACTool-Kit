"""The panel contract.

Lives in `core` rather than `shell` on purpose: if the spec lived in the shell then
every panel would import the shell to declare itself, and the isolation rule would be
violated by the very first panel - as it was, and as tests/test_isolation.py caught.
Both sides depend on core; neither depends on the other. For the same reason the
panes a panel may offer parts to are named in `core/panes.py`, not in the shell.
"""
import importlib
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class PanelSpec:
    """What the shell needs to list a panel without importing its code."""
    id: str
    title: str
    blurb: str = ""
    order: int = 100
    # dotted path to the widget factory, e.g. "panels.weenie.view:build"
    entry: str = ""
    # names of core services the panel needs; the shell refuses to open it without them
    requires: tuple = ()
    # names of the services it reaches for but can work without (core/services.py's KNOWN);
    # a panel is handed only what it lists here and in requires
    uses: tuple = ()
    # draws with OpenGL (a QOpenGLWidget): the shell then makes its window an
    # OpenGL one from the start, see shell/window.py
    uses_opengl: bool = False
    # the parts it offers to the window's shared panes, each a core.panes.Part naming its
    # pane; none (every panel today), and it opens whole as a tab (core/panes.py)
    parts: tuple = ()
    _factory: Optional[Callable] = field(default=None, repr=False)

    def load(self):
        """Import the panel's widget factory. Raises if the panel is broken."""
        if self._factory is None:
            mod_name, _, attr = self.entry.partition(":")
            mod = importlib.import_module(mod_name)
            self._factory = getattr(mod, attr or "build")
        return self._factory
