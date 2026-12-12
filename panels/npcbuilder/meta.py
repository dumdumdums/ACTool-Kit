"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import HEADINGS, INSPECTOR, MIDDLE, Part

PANEL = PanelSpec(
    id="npcs",
    title="NPC Builder",
    blurb="Make the look of an NPC of any race - body, face, colours - and save it as a new "
          "NPC in the current project",
    order=45,
    entry="panels.npcbuilder.npctab:build",     # the registry wants one; only the parts are made (`parts`)
    requires=("projects",),
    uses=("filemenu", "handoff", "lookups", "places", "unsaved"),
    uses_opengl=True,                # the 3D view (core/look3d.py)
    # step 4 of the window's rebuild, piece 1: a new NPC a tab (`npctab.py`), its Preview in the
    # right pane (made by the tab)
    # piece 2: Look, Clothes, Actions and Many on a saved NPC's weenie tab (`savedtab.py`), lent by the shell
    # step 7, piece 4: out of the panel list - its hand-offs go to those tabs, and nothing opens it whole;
    # step 14, piece 8: the whole panel's own code taken out
    parts=(Part(MIDDLE, "NPC", "panels.npcbuilder.npctab:build"), Part(INSPECTOR, "Preview"),
           Part(HEADINGS, "NPC", "panels.npcbuilder.savedtab:build")),
)
