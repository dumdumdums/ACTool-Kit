"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import HEADINGS, TOOL, Part

PANEL = PanelSpec(
    id="icons",
    title="Icon Editor",
    blurb="Browse the icons and textures in the client's portal dat",
    order=30,
    entry="panels.icons.ontab:build",      # the registry wants one; only the heading's and the tab's makers are made (`parts`)
    uses=("filemenu", "places"),
    # step 11 of the window's rebuild, piece 1: the Icon Editor as a heading of a weenie's tab
    # (`ontab.py`), lent by the shell; piece 2: with no weenie tab shown, Tools ▸ Icon Editor opens it
    # as a tab of its own, for browsing (`icontab.py`), and the panel is out of the panel list - nothing
    # opens it whole; step 14 took out its whole-panel code (the class stays: the heading and the tab are made of it)
    parts=(Part(HEADINGS, "Icon Editor", "panels.icons.ontab:build"),
           Part(TOOL, "Icon Editor", "panels.icons.icontab:build")),
)
