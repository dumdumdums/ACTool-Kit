"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, INSPECTOR, MIDDLE, Part

PANEL = PanelSpec(
    id="treasure",
    title="Treasure tables",
    blurb="Build or edit a wielded-treasure table (what a creature spawns holding) or a "
          "death-treasure row (what it drops), see each chance as ACE rolls it, and save "
          "the .sql to import",
    order=50,
    entry="panels.treasure.tabletab:build",      # the registry wants one; only the parts are made (`parts`)
    requires=("lookups",),
    uses=("filemenu", "handoff", "places", "projects", "unsaved"),
    uses_opengl=True,                # the Inspector's Roll preview draws in 3D (core/look3d.py)
    # step 8 of the window's rebuild, piece 2: the Treasure table tab; step 14 took out the whole panel's code and
    # its row in the panel list
    parts=(
        # Explorer ▸ Treasure tables (from core): its wielded tables and its death rows, each a tab
        Part(CONTENT, "Wielded tables", "core.treasurerows:WieldedFolder"),
        Part(CONTENT, "Death rows", "core.treasurerows:DeathFolder"),
        Part(MIDDLE, "Treasure table", "panels.treasure.tabletab:build"),
        Part(INSPECTOR, "Inspector"),
    ),
)
