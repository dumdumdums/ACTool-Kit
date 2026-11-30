"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="weenie",
    title="Weenies",
    blurb="Open, edit and save weenie .sql files",
    order=10,
    entry="panels.weenie.view:build",
    uses=("drafts", "filemenu", "handoff", "lookups", "places", "projects", "unsaved"),
    uses_opengl=True,                # the Look tab draws in 3D (core/look3d.py)
)
