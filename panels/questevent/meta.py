"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec
from core.panes import CONTENT, INSPECTOR, MIDDLE, Part

PANEL = PanelSpec(
    id="questevent",
    title="Quests/Events SQL Editor",
    blurb="Make or edit a quest row (its cooldown and how many times it can be solved) or an "
          "event row (its state and its start and end times), and save the .sql to import",
    order=52,
    entry="panels.questevent.rowtab:build",      # the registry wants one; only the parts are made (`parts`)
    requires=(),
    uses=("filemenu", "handoff", "projects", "unsaved"),
    # step 7 of the window's rebuild: the Quest row and Event tabs; step 14 took out the whole panel's code and
    # its row in the panel list
    parts=(
        # piece 1, the Quest row tab: Explorer ▸ Quests ▸ Quest rows (from core), a quest row a tab
        Part(CONTENT, "Quest rows", "core.questrows:QuestRowFolder"),
        Part(MIDDLE, "Quest row", "panels.questevent.rowtab:build"),
        Part(INSPECTOR, "Inspector"),
        # piece 2, the Event tab: Explorer ▸ Events (from core), an event a tab
        Part(CONTENT, "Events", "core.questrows:EventFolder"),
        Part(MIDDLE, "Event", "panels.questevent.rowtab:build_event"),
    ),
)
