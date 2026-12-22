"""Right-click menus made from a panel's own rows. Qt widgets only; no panel's code.


A right-click menu here holds nothing of its own. Each row is a thing the panel
already has - a button, a row of File or Edit (`core.fileact.FileRow`), a row of a
drop-down - and the menu shows it with its words, its greying and its tooltip, and
runs it as clicking it does (`click()` for a button, `trigger()` for an action), so
it asks the same questions and does exactly what the button or menu row does. There
is never a second copy of what a row does.

A panel attaches a menu to a list, table or tree:

    rightclick.attach(self.view, self._right_rows)

    def _right_rows(self, hit):
        # hit: the index right-clicked, or None for empty space
        if hit is None:
            return [self.add_b]                  # only what needs no row
        return [self.remove_b, None, self.up_b, self.down_b]

`rows(hit)` gives, each time the menu opens, the rows in order: a button, a QAction
(a FileRow, a drop-down's row), `(source, role)` to show the key File shows for that
role ("save" Ctrl+S, "reload" F5; `core.filemenu.ROLE_KEYS`), `Row(source, ...)` for
the rarer cases, a `QMenu` of the panel's own shown as a submenu (the Plan tab's
"Group ▸", the same menu its Group… button opens, filled as it opens), or None for a line. `from_rows(self.file_rows, self.save_as, ...)`
picks File's (or Edit's) own rows with their roles, asking the panel's `file_rows()`
first so their tooltips are what File would show.

What a row shows:
- a row that does not apply here is left out, not greyed: a QAction set
  `setVisible(False)`, or a button hidden on the panel (it, or a box it is in, below
  what it shares with the list clicked). `Row(source, shown=True)` offers a button
  that lives on another page of the same panel and acts on this list too;
- a row that applies but has nothing to act on now is greyed, with its own tooltip;
- a row whose button or action is a tick shows ticked as it is (the Plan's "Completed" and "Tested in
  game", which are the Inspector's own tick boxes; a box partly ticked shows unticked);
- no rows, no menu: nothing appears where nothing applies.

A right click on a row picks that row first, as a left click does; on a row already
among those picked, the selection is kept (several picked stay picked); on empty
space the selection is left as it is and `rows(None)` says what needs no row.

A view that is not a list (a picture of parts, a 3D view, a canvas) is given a menu
the same way: it has no rows to pick, so `rows(None)` is all that is asked, and a
list whose click does something (a left click on a texture puts it on) is attached
with `pick=False`: its right click picks nothing, and `rows(hit)` still says where.
`when=fn` holds a menu back while `fn()` is false (a 3D view panned by a right drag
must not open a menu on letting go).

The menu opens at the click, moved by `core.windowfit.fit` to stay inside the
screen's available area, and is kept on the view (`view.right_menu`) where it is
made: a suite reads its actions there (`menu_at`, which builds without showing) and
never pops it up modally. While it is open its rows' greying and tooltips are read
again every `REFRESH_MS` (a weenie picked by the click arrives a moment later).

the menu is built afresh on each click from what `rows(hit)`
gives; keys are shown as File and Edit show them, and run nothing of their own.
"""
from PySide6.QtCore import QItemSelectionModel, QModelIndex, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QAbstractScrollArea, QMenu, QWidget

from . import windowfit
from .filemenu import ROLE_KEYS

RIGHT = "_right_rows"      # the attribute a view keeps its `rows` under
REFRESH_MS = 150           # how often an open menu reads its rows' greying again


class Row:
    """A row given more than its source: the `role` whose key is shown, other `words`
    (when a button's own are a symbol), or `shown=True` for a button on another page
    of the panel that acts on this list too (`Row(split, shown=True)`); `bold=True` makes
    it the menu's default row, drawn bold (a double click's own action: "Open")."""
    __slots__ = ("source", "role", "words", "shown", "bold")

    def __init__(self, source, role=None, words=None, shown=None, bold=False):
        self.source, self.role, self.words, self.shown, self.bold = source, role, words, shown, bold


def _row(item):
    """A Row for whatever `rows()` gave; a pair of words and a function stays a pair
    (an existing menu's own rows, kept as they were)."""
    if isinstance(item, Row):
        return item
    if isinstance(item, tuple):
        first, second = item
        if isinstance(first, str):
            return item
        return Row(first, role=second)
    return Row(item)


def _shown_beside(widget, view):
    """Whether a button is shown where the list is: neither it nor any box it is in,
    below what it shares with the list, is hidden."""
    w = widget
    while w is not None and not w.isAncestorOf(view) and w is not view:
        # hidden by the panel's own hand: a widget not yet shown, in a panel not yet shown,
        # is hidden too, without being hidden on purpose
        if w.isHidden() and w.testAttribute(Qt.WA_WState_ExplicitShowHide):
            return False
        w = w.parentWidget()
    return True


def applies(row, view):
    """Whether a row is offered at all (a row off its tab or state is left out)."""
    if isinstance(row, tuple):
        return True
    if row.shown is not None:
        return bool(row.shown)
    src = row.source
    if isinstance(src, QAction):
        return src.isVisible()
    if isinstance(src, QAbstractButton):
        return _shown_beside(src, view)
    return True


def words_of(row):
    if isinstance(row, tuple):
        return row[0]
    if isinstance(row.source, QMenu):
        return row.words if row.words is not None else row.source.title()
    return row.words if row.words is not None else row.source.text()


def keys_of(row):
    """The key shown beside a row, as File shows it, or ""."""
    if isinstance(row, tuple):
        return ""
    keys = ROLE_KEYS.get(row.role) if row.role else None
    if keys:
        return QKeySequence(keys).toString(QKeySequence.NativeText)
    own = row.source.shortcut() if hasattr(row.source, "shortcut") else None
    return own.toString(QKeySequence.NativeText) if own is not None and not own.isEmpty() else ""


def run(source):
    """Run a row as clicking its button or menu row does: Qt itself runs nothing while
    the button or action is greyed."""
    if isinstance(source, QAbstractButton):
        source.click()
    else:
        source.trigger()


def from_rows(listing, *sources):
    """[(source, role)] for these rows of File or Edit, in the order given, each with
    the role the panel gives it there; `listing` (the panel's `file_rows` or
    `edit_rows`) is asked first, so greying and tooltips are as File shows them."""
    given = {}
    for item in (listing() or ()):
        if item is None:
            continue
        act, role = item if isinstance(item, tuple) else (item, None)
        given[id(act)] = role
    return [(s, given.get(id(s))) for s in sources]


def _sync(act):
    """Read a menu row's greying and tooltip again from its source."""
    src = act.source
    if src is None:
        return
    act.setEnabled(src.isEnabled())
    act.setToolTip(src.toolTip() or act.words)
    if isinstance(src, (QAbstractButton, QAction)) and src.isCheckable():     # a tick: shown ticked as it is
        on = src.checkState() == Qt.Checked if isinstance(src, QAbstractButton) else src.isChecked()
        act.setCheckable(True)
        act.setChecked(on)


def build(items, parent):
    """A QMenu of the rows that apply, or None when none does. Each menu action keeps
    `source` (the button or action it runs; None for an old menu's own pair),
    `words` and `role`."""
    menu = QMenu(parent)
    menu.setToolTipsVisible(True)
    rows = []
    for item in items or ():
        if item is None:
            rows.append(None)
            continue
        row = _row(item)
        if applies(row, parent):
            rows.append(row)
    shown = []
    for row in rows:                       # a line only between rows, never first, last or twice
        if row is None:
            if shown and shown[-1] is not None:
                shown.append(None)
            continue
        shown.append(row)
    while shown and shown[-1] is None:
        shown.pop()
    if not shown:
        menu.deleteLater()
        return None
    for row in shown:
        if row is None:
            menu.addSeparator()
            continue
        if not isinstance(row, tuple) and isinstance(row.source, QMenu):    # a submenu: the panel's own
            act = menu.addMenu(row.source)
            act.words, act.source, act.role = words_of(row), None, None
            continue
        words, keys = words_of(row), keys_of(row)
        act = menu.addAction(f"{words}\t{keys}" if keys else words)
        act.words = words
        if isinstance(row, tuple):
            act.source, act.role, act.slot = None, None, row[1]
            act.triggered.connect(lambda _c=False, fn=row[1]: fn())
            act.setToolTip(words)
            continue
        act.source, act.role = row.source, row.role
        if row.bold:
            f = act.font()
            f.setBold(True)
            act.setFont(f)
            menu.setDefaultAction(act)
        _sync(act)
        act.triggered.connect(lambda _c=False, s=row.source: run(s))
    return menu


def add(menu, items, parent=None):
    """Add rows to a menu a panel already builds itself (the Project panel's weenie
    table): a line, then the rows that apply, as `build` makes them."""
    more = build(items, parent or menu.parentWidget())
    if more is None:
        return []
    menu.addSeparator()
    acts = list(more.actions())
    for a in acts:
        menu.addAction(a)
    menu._more = more                       # the rows' own menu lives as long as this one
    return [a for a in acts if not a.isSeparator()]


def pick(view, index):
    """Pick the row right-clicked, as a left click does: one already picked keeps the
    selection; any other is picked alone."""
    sm = view.selectionModel()
    if sm is None:
        return
    rows = view.selectionBehavior() == QAbstractItemView.SelectRows
    picked = sm.isRowSelected(index.row(), index.parent()) if rows else sm.isSelected(index)
    if picked:
        return
    if view.selectionMode() == QAbstractItemView.NoSelection:
        sm.setCurrentIndex(index, QItemSelectionModel.NoUpdate)
        return
    flags = QItemSelectionModel.ClearAndSelect
    if rows:
        flags |= QItemSelectionModel.Rows
    sm.setCurrentIndex(index, flags)


def attach(view, rows, pick=True, when=None):
    """Give a list, table, tree or other widget a right-click menu of `rows(hit)` (module
    docstring). `pick=False`: a click on a row picks nothing; `when`: asked before a
    menu is built, a false answer shows none."""
    setattr(view, RIGHT, rows)
    view.right_pick = pick
    view.right_when = when
    view.right_menu = None
    view.setContextMenuPolicy(Qt.CustomContextMenu)
    view.customContextMenuRequested.connect(lambda pos, v=view: show(v, pos))
    return view


def attached(widget):
    """Every widget under `widget` (itself included) given a menu by `attach`."""
    views = [widget] + widget.findChildren(QWidget)
    return [v for v in views if getattr(v, RIGHT, None) is not None and hasattr(v, "right_menu")]


def rows_at(view, hit):
    """What the menu would hold for `hit` (an index, or None for empty space), without
    picking anything: [menu action] of a menu built and let go."""
    menu = build(getattr(view, RIGHT)(hit), view)
    return [] if menu is None else [a for a in menu.actions() if not a.isSeparator()]


def menu_at(view, pos):
    """Pick the row under `pos` (the viewport's point) and build its menu, kept on the
    view as `right_menu`; None where nothing applies. Not shown."""
    return menu_for(view, view.indexAt(pos) if isinstance(view, QAbstractItemView) else None)


def viewport(view):
    """The widget a click's point is in: a list's viewport, or the widget itself."""
    return view.viewport() if isinstance(view, QAbstractScrollArea) else view


def menu_for(view, index):
    """`menu_at` for an index (None, or one not valid, is empty space): what a right
    click on that row does, for a view a suite has not laid out on screen."""
    hit = index if index is not None and index.isValid() else None
    if hit is not None:
        if getattr(view, "right_pick", True):
            pick(view, hit)
        hit = QModelIndex(hit)
    fn = getattr(view, RIGHT)
    old = view.right_menu
    view.right_menu = menu = build(fn(hit), view)
    if old is not None and old is not menu:
        old.deleteLater()
    if menu is not None:
        menu.again = lambda: fn(hit)
    return menu


def refresh(menu):
    """Read every row's greying and tooltip again, the panel asked first."""
    again = getattr(menu, "again", None)
    if again is not None:
        try:
            again()
        except Exception:
            pass
    for act in menu.actions():
        if not act.isSeparator() and getattr(act, "source", None) is not None:
            _sync(act)


def pop(menu, at):
    """Show the menu at a global point (a suite replaces this to see where)."""
    menu.popup(at)


def show(view, pos):
    """The right click itself: pick, build, and show at the click kept on screen."""
    when = getattr(view, "right_when", None)
    if when is not None and not when():
        return None
    menu = menu_at(view, pos)
    if menu is None:
        return None
    at = viewport(view).mapToGlobal(pos)
    where = windowfit.fit(at, menu.sizeHint(), windowfit.area_at(at, view)).topLeft()
    timer = QTimer(menu)
    timer.setInterval(REFRESH_MS)
    timer.timeout.connect(lambda m=menu: refresh(m))
    menu.aboutToHide.connect(timer.stop)
    timer.start()
    pop(menu, where)
    return menu
