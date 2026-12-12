"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="projects",
    title="Project",
    blurb="Keep track of which folders and WCID ranges belong to which project, "
          "and find numbers used twice",
    order=5,
    entry="panels.projects.view:build",
    requires=("projects", "handoff"),
    uses=("baseace", "filemenu", "places", "unsaved"),
)
