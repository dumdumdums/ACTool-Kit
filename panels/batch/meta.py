"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import HEADINGS, Part

PANEL = PanelSpec(
    id="batch",
    title="Batch maker",
    blurb="Make many copies of one weenie, each with its own WCID and the numbered "
          "parts of its text counted up",
    order=70,
    entry="panels.batch.ontab:build",      # the registry wants one; only the heading's maker is made (`parts`)
    uses=("filemenu", "lookups", "places", "projects", "unsaved"),
    # step 12 of the window's rebuild, piece 1: the Batch maker as a heading of a weenie's tab
    # (`ontab.py`), lent by the shell; piece 2: the panel is out of the panel list - nothing opens it
    # whole; step 14 took out its whole-panel code (the class stays: the heading is made of it)
    parts=(Part(HEADINGS, "Batch maker", "panels.batch.ontab:build"),),
)
