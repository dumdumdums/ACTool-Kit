"""A plan row's status, and the plan's counts by status ("Home and Plan", piece 7): the one place both the Plan tab
(`panels/plan/rows.py`, its Status column and legend) and the Home tab (`panels/home/`, its card "The plan") take
them from, so the two never work a status out two ways. No panel imports another; this is in core for that.

The four statuses: Planned (not made), Placeholder (made, its file still what Make
or the encounter builder wrote: `core.planfacts.Worked.placeholder`), In progress (made, edited, not ticked
Completed) and Completed (ticked Completed; the tick wins over made). Their dots: Planned the
palette's secondary grey, the others a fixed colour that reads on Night and Light.

`made_items` and `folders_of` are what the Plan tab hands `core.planfacts.work_out`: which rows are made (from the
scans in hand, `Projects.made_wcids` and `who_has`: no folder is walked) and the folders the project index reads.
"""
from dataclasses import dataclass

from PySide6.QtGui import QColor

from . import theme
from .projectmodel import ProjectError

PLANNED, PLACEHOLDER, PROGRESS, COMPLETED = "planned", "placeholder", "progress", "completed"
ORDER = (PLANNED, PLACEHOLDER, PROGRESS, COMPLETED)
STATUS_WORDS = {PLANNED: "Planned", PLACEHOLDER: "Placeholder", PROGRESS: "In progress", COMPLETED: "Completed"}
LEGEND = {PLANNED: "a row only, its WCID held", PLACEHOLDER: "its file made, not edited yet",
          PROGRESS: "edited, not marked completed", COMPLETED: "you ticked Completed"}
DOT_COLOURS = {PLACEHOLDER: "#3d8bd9", PROGRESS: "#d9930d", COMPLETED: "#2e9e4f"}


def status_of(row, made, worked=None):
    """PLANNED (not made), PLACEHOLDER (made, its file still what was written: `worked.placeholder`), PROGRESS
    (made, edited, not ticked Completed) or COMPLETED (ticked Completed)."""
    if row.completed:
        return COMPLETED
    if not made:
        return PLANNED
    return PLACEHOLDER if worked is not None and worked.placeholder else PROGRESS


def dot_colour(key, palette):
    return theme.secondary_colour(palette) if key == PLANNED else QColor(DOT_COLOURS[key])


def made_items(projects, name, plan):
    """{WCID: the project's Item of its weenie file} for the plan's made rows (reference files aside)."""
    if plan is None or not name:
        return {}
    try:
        have = projects.made_wcids(name)
    except ProjectError:
        return {}
    out = {}
    for wcid in plan.wcids() & have:
        item = next((i for i in projects.who_has(wcid)
                     if i.project == name and not getattr(i, "reference", False)), None)
        if item is not None:
            out[wcid] = item
    return out


def folders_of(projects, name):
    """The project's folders, as the project index reads them."""
    try:
        p = projects.registry.get(name) if name else None
    except ProjectError:
        p = None
    return [f for f in p.folders if f] if p is not None else []


@dataclass
class Tally:
    """The plan's weenie rows counted: by status (`counts`, every key of ORDER), how many are made, how many
    of the Completed ones are ticked Tested in game."""
    rows: int
    made: int
    counts: dict
    tested: int

    @property
    def not_made(self):
        return self.rows - self.made


def tally(rows, made, worked=None):
    """Tally `rows` (the plan's weenie rows); `made` the WCIDs (or {WCID: Item}) of the made ones, `worked`
    {WCID: Worked} as `core.planfacts.work_out` gives it."""
    worked = worked or {}
    counts = dict.fromkeys(ORDER, 0)
    for r in rows:
        counts[status_of(r, r.wcid in made, worked.get(r.wcid))] += 1
    done = sum(1 for r in rows if r.wcid in made)
    return Tally(len(rows), done, counts, sum(1 for r in rows if r.completed and r.tested))
