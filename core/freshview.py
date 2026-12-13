"""What a tab's widgets keep of the thing they showed, put back as a freshly built tab has it.

The Library's preview tab gives its widgets the next item clicked rather than build a tab again. A tab's own fill puts the new item's values in every row; what no
fill touches is how the widgets were left: a table's picked rows and current cell, how far a list or a box is
scrolled. A freshly built tab has none of it, so `reset` puts each back: every pick and current cell gone,
every scroll bar at its start. (A text box's cursor is not one of them: a box given new words puts its cursor
at their start, and one not given new words is not the item's.) A tab
calls it on its own roots once the new item is shown, after putting back what only it knows (which page shows,
a search box's words); `keep` are widgets whose own state is not the item's and is left as it is (the weenie
tab's Emotes library, whose first row a fresh tab picks).
"""
from PySide6.QtWidgets import QAbstractItemView, QAbstractScrollArea


def reset(roots, keep=()):
    """Picks, current cells and scroll bars under each of `roots` as a freshly built tab has them,
    leaving whatever is under one of `keep` alone. How many widgets it changed."""
    changed = 0

    def kept(w):
        return any(k is w or k.isAncestorOf(w) for k in keep)
    for root in roots:
        if root is None:
            continue
        for view in root.findChildren(QAbstractItemView):
            pick = view.selectionModel()
            if pick is None or kept(view):
                continue
            if pick.hasSelection() or pick.currentIndex().isValid():
                pick.clear()
                changed += 1
        for area in root.findChildren(QAbstractScrollArea):
            if kept(area):
                continue
            for bar in (area.verticalScrollBar(), area.horizontalScrollBar()):
                if bar.value() != bar.minimum():
                    bar.setValue(bar.minimum())
                    changed += 1
    return changed
