"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="treasure",
    title="Treasure tables",
    blurb="Build or edit a wielded-treasure table (what a creature spawns holding) or a "
          "death-treasure row (what it drops), see each chance as ACE rolls it, and save "
          "the .sql to import",
    order=50,
    entry="panels.treasure.view:build",
    requires=("lookups",),
    uses=("filemenu", "handoff", "projects", "unsaved"),
)
