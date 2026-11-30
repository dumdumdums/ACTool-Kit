"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="questevent",
    title="Quests/Events SQL Editor",
    blurb="Make or edit a quest row (its cooldown and how many times it can be solved) or an "
          "event row (its state and its start and end times), and save the .sql to import",
    order=52,
    entry="panels.questevent.view:build",
    requires=(),
    uses=("filemenu", "handoff", "projects", "unsaved"),
)
