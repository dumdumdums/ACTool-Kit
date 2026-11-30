"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="placement",
    title="Landblock editor",
    blurb="A dungeon's floor plan from the cell dat, with what landblock instances "
          "and generator rows place on it, filled from Base ACE's landblock files; "
          "place, move and turn them, and save them as ACE writes them. And a generator "
          "laid out on its own, with no landblock",
    order=60,
    entry="panels.placement.view:build",
    requires=("lookups",),
    uses=("baseace", "filemenu", "handoff", "places", "projects", "unsaved"),
)
