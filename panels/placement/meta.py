"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, HEADINGS, INSPECTOR, MIDDLE, TOOL, Part

PANEL = PanelSpec(
    id="placement",
    title="Landblock editor",
    blurb="A dungeon's floor plan from the cell dat, with what landblock instances "
          "and generator rows place on it, filled from Base ACE's landblock files; "
          "place, move and turn them, and save them as ACE writes them. And a generator "
          "laid out on its own, with no landblock",
    order=60,
    entry="panels.placement.surftab:build",      # the registry wants one; only the parts are made (`parts`)
    requires=("lookups",),
    uses=("baseace", "filemenu", "handoff", "places", "projects", "unsaved"),
    # step 5 of the window's rebuild, piece 1: Explorer ▸ Landblocks (built as the window starts,
    # so from core), a landblock file a tab (`lbtab.py`), and that tab's right pane (made by the
    # tab: Weenies, To place, Traps, Inspector). Step 14 took out the whole panel and its row in
    # the panel list: a landblock with no file opens from Library ▸ Base ACE ▸
    # Landblocks or Dereth Surface
    parts=(Part(CONTENT, "Landblocks", "core.landblock.landblockfolder:LandblockFolder"),
           Part(MIDDLE, "Landblock", "panels.placement.lbtab:build"),
           Part(INSPECTOR, "Inspector"),
           # piece 3: the Relative placement generator as a heading of a generator's weenie tab
           # (`gentab.py`), lent by the shell
           Part(HEADINGS, "Relative placement generator", "panels.placement.gentab:build"),
           # piece 4: Dereth Surface as a tab of its own (`surftab.py`), a row of the Explorer after
           # Landblocks and of Tools
           Part(TOOL, "Dereth Surface", "panels.placement.surftab:build")),
)
