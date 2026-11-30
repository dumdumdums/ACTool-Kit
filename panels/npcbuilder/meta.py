"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="npcs",
    title="NPC Builder",
    blurb="Make the look of an NPC of any race - body, face, colours - and save it as a new "
          "NPC in the current project",
    order=45,
    entry="panels.npcbuilder.view:build",
    requires=("projects",),
    uses=("filemenu", "handoff", "lookups", "places", "unsaved"),
    uses_opengl=True,                # the 3D view (core/look3d.py)
)
