"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="recipes",
    title="Recipes",
    blurb="Crafting: what happens when one item is used on another - the roll, what "
          "is made and destroyed, the requirements, the changes, and which items it "
          "works on",
    order=50,
    entry="panels.recipes.view:build",
    requires=("lookups",),
    uses=("baseace", "filemenu", "handoff", "projects", "unsaved"),
)
