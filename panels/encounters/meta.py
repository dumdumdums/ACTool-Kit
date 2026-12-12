"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, INSPECTOR, MIDDLE, TOOL, TOOL_PANE, Part

PANEL = PanelSpec(
    id="encounters",
    title="Encounters",
    blurb="Read a folder as one encounter: the tree of what spawns what, who sends "
          "and hears each signal, the events, what will not work, and test levers; "
          "and build one node by node, as boxes joined by lines",
    order=55,
    entry="panels.encounters.fighttab:build",      # the registry wants one; only the parts are made (`parts`)
    requires=("handoff",),
    uses=("baseace", "filemenu", "lookups", "places", "projects", "unsaved"),
    uses_opengl=True,                # the AoE hot spots tab's Graphic (core/graphic3d.py)
    # step 6 of the window's rebuild: each piece's parts a line of its own. Step 14 took out the whole
    # panel and its row in the panel list
    parts=(
        # piece 1, the Scripted fight tab: Explorer ▸ Scripted fights (built as the window starts, so
        # from core), a top generator's spawn tree a tab (`fighttab.py`), and that tab's right pane
        Part(CONTENT, "Scripted fights", "core.scriptedfights:ScriptedFightFolder"),
        Part(MIDDLE, "Scripted fight", "panels.encounters.fighttab:build"),
        Part(INSPECTOR, "Inspector"),
        # piece 3, the Quest tab: Explorer ▸ Quests (from core), a quest a tab (`questtab.py`), its own middle part
        Part(CONTENT, "Quests", "core.questfolder:QuestFolder"),
        Part(MIDDLE, "Quest", "panels.encounters.questtab:build"),
        # AoE hot spots as a tab of its own (`aoetab.py`), a row of the Explorer and of Tools, and + New ▸
        # AoE hot spots…
        Part(TOOL, "AoE hot spots", "panels.encounters.aoetab:build"),
        # piece 4: Events and signals, a read-only tab of its own from Tools (`eventstab.py`)
        Part(TOOL, "Events and signals", "panels.encounters.eventstab:build"),
        # piece 4: Test levers, a tool pane: a heading of the right pane beside the open tab's own (`levertool.py`)
        Part(TOOL_PANE, "Test levers", "panels.encounters.levertool:build"),
    ),
)
