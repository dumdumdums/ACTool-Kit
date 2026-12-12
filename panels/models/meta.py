"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, TOOL, Part

PANEL = PanelSpec(
    id="models",
    title="Appearance editor",
    blurb="Look at any Setup or model from the dat in 3D; swap a part's model "
          "and try textures on it",
    order=40,
    entry="panels.models.apptab:build",      # the registry wants one; only the parts are made (`parts`)
    uses=("filemenu", "handoff", "lookups", "places", "projects", "unsaved"),
    uses_opengl=True,
    # step 10 of the window's rebuild, piece 1: the Appearance editor as a tab of its own (`apptab.py`),
    # Tools' row for this panel; and Explorer ▸ Clothing mods, the open project's clothing mods folder
    # (piece 2, from core): a double click opens that tab with the look shown. Step 14 took out the
    # whole panel's code and its row in the panel list
    parts=(Part(CONTENT, "Clothing mods", "core.clothingfolder:ClothingFolder"),
           Part(TOOL, "Appearance editor", "panels.models.apptab:build")),
)
