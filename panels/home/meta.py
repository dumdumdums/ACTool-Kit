"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="home",
    title="Home",
    blurb="Start a project, plan it, and see at a glance where it is",
    order=6,
    entry="panels.home.view:build",
    requires=("projects",),
    uses=("filemenu", "handoff", "lookups"),
    # "Home and Plan", piece 7: opened whole as a tab by the icon bar's Home, first, above Plan
    # (`shell/framewords.py`, `ICON_TABS`), one tab, following the top bar's current project
)
