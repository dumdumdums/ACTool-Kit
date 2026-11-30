"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="batch",
    title="Batch maker",
    blurb="Make many copies of one weenie, each with its own WCID and the numbered "
          "parts of its text counted up",
    order=70,
    entry="panels.batch.view:build",
    requires=("handoff",),
    uses=("filemenu", "lookups", "places", "projects", "unsaved"),
)
