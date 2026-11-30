"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="encounters",
    title="Encounters",
    blurb="Read a folder as one encounter: the tree of what spawns what, who sends "
          "and hears each signal, the events, what will not work, and test levers; "
          "and build one node by node, as boxes joined by lines",
    order=55,
    entry="panels.encounters.view:build",
    requires=("handoff",),
    uses=("baseace", "filemenu", "lookups", "places", "projects", "unsaved"),
    uses_opengl=True,                # the AoE Hot Spots Generators page's Graphic tab (core/graphic3d.py)
)
