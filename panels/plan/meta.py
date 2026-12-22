"""Panel metadata. Deliberately importable without pulling in Qt or the panel's code."""
from core.panel import PanelSpec

PANEL = PanelSpec(
    id="plan",
    title="Plan",
    blurb="Lay out the weenies a project needs before you build them, each row holding its WCID",
    order=6,
    entry="panels.plan.view:build",
    requires=("projects",),
    uses=("filemenu", "handoff", "lookups"),
    # "Home and Plan", piece 2: opened whole as a tab by the icon bar's Plan
    # (`shell/framewords.py`, `ICON_TABS`), one tab, following the top bar's current project
)
