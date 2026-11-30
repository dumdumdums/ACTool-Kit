"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="models",
    title="Appearance editor",
    blurb="Look at any Setup or model from the dat in 3D; swap a part's model "
          "and try textures on it",
    order=40,
    entry="panels.models.view:build",
    uses=("filemenu", "handoff", "places", "projects", "unsaved"),
    uses_opengl=True,
)
