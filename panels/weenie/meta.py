"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, INSPECTOR, MIDDLE, Part

PANEL = PanelSpec(
    id="weenie",
    title="Weenies",
    blurb="Open, edit and save weenie .sql files",
    order=10,
    entry="panels.weenie.weenietab:build",      # the registry wants one; only the parts are made (`parts`)
    uses=("drafts", "filemenu", "handoff", "lookups", "places", "projects", "unsaved"),
    uses_opengl=True,                # the Look tab draws in 3D (core/look3d.py)
    # step 2 of the window's rebuild, piece 1: Explorer ▸ Weenies (built as the window starts,
    # so from core), a weenie a tab, and that tab's Preview in the right pane (made by the
    # tab, `weenietab.py`). Step 14 took out the whole panel's list and its row in the panel
    # list
    parts=(Part(CONTENT, "Weenies", "core.weenie.explorer:WeenieFolder"),
           Part(MIDDLE, "Weenie", "panels.weenie.weenietab:build"),
           Part(INSPECTOR, "Preview")),
)
