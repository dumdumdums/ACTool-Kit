"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="icons",
    title="Icon Editor",
    blurb="Browse the icons and textures in the client's portal dat",
    order=30,
    entry="panels.icons.view:build",
    uses=("filemenu", "handoff", "places"),
)
