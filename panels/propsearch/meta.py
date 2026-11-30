"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="propsearch",
    title="Property search",
    blurb="Find the weenies in a folder that have, or lack, a property, or whose "
          "value for it is a given number, name or text",
    order=75,
    entry="panels.propsearch.view:build",
    uses=("baseace", "filemenu", "handoff", "lookups", "projects"),
)
