"""The browser's group chooser: a drop-down whose list folds.

The browser shows 21 main groups and 47 subgroups of the shipped icon sort (69
entries with "all groups"; the six groups that are no icon are left out). As one
flat drop-down that is a list the height of the screen, opened over the whole page.
Here the same choice is a drop-down whose popup is a tree: each main group that has
subgroups is a row that folds and unfolds, shut at first, so the opened list is 22
rows and no more; a group with no subgroups is one row that is simply picked. Under a
folding group its own first row, "All of <group>", picks the whole group, and a
click on the group's own row only folds or unfolds it (it never picks, so the
popup stays open). The popup is no taller than `MAX_ROWS` rows and scrolls inside.

It is still one `QComboBox`: `currentData()` is `None` for "all groups" or the
`(main, sub)` the old entries held (`sub` `None` for a whole group), and
`currentIndexChanged` fires when the pick changes. Two things a combo does not do
with a tree are done here: the closed box's arrow keys, wheel and typed letters
walk the picks in order (Qt walks the top-level rows only, which would jump out of
a group), and the closed box shows "Weapons: Melee  (1,234)" in full where the
item itself is just "Melee  (1,234)".

Enter on a folder folds it, but Qt closes a combo's popup on any Enter however the
key is handled, so the popup is opened again where it was.

Nothing here reads the icon sort: `load` is given `sort.menu()`'s rows.
"""
from PySide6.QtCore import QEvent, QModelIndex, QPersistentModelIndex, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QComboBox, QStyle, QStyleOptionComboBox,
                               QStylePainter, QTreeView)

from core.dat import iconcats

MAX_ROWS = 24                    # the popup's tallest, in rows; more scroll inside it
FOLDER = Qt.UserRole + 1         # True on a row that folds and picks nothing
LABEL = Qt.UserRole + 2          # what the closed box shows for a pick
NAME = Qt.UserRole + 3           # the lower-case name a typed letter looks for

ALL = "all groups"


def _count(n):
    return f"{n:,}"


class _Tree(QTreeView):
    """The popup's list: no header, no editing, a click on a folder row folds it."""

    def __init__(self, box):
        super().__init__()
        self.box = box
        self.setHeaderHidden(True)
        self.setEditTriggers(QTreeView.NoEditTriggers)
        self.setExpandsOnDoubleClick(False)
        self.setUniformRowHeights(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setIndentation(16)
        self.clicked.connect(self._clicked)

    def _clicked(self, index):
        if index.data(FOLDER):
            self.setExpanded(index, not self.isExpanded(index))


class GroupBox(QComboBox):
    folded = Signal()            # a group was opened or shut by the person

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = QStandardItemModel(self)
        self._tree = _Tree(self)
        self.setModel(self._model)
        self.setView(self._tree)
        # installed after the combo's own, so it is asked first: Enter on a folder
        # must fold it, where the combo's would take it for a pick
        self._tree.installEventFilter(self)
        self.setMaxVisibleItems(MAX_ROWS)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setIconSize(QSize(0, 0))            # no icons: their room is not wanted
        self.setMinimumContentsLength(18)
        self._picks = []         # every pickable item, in the order they are listed
        self._folders = {}       # main group -> its folder item
        self._loading = False
        self._typed = ""
        self._reopen = None      # a folder Enter folded: the popup is opened again there
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(1000)
        self._typing.timeout.connect(lambda: setattr(self, "_typed", ""))
        self._tree.expanded.connect(self._fold_changed)
        self._tree.collapsed.connect(self._fold_changed)
        self.load([])

    # ---- filling -------------------------------------------------------------
    def load(self, menu, left_out=(), open_mains=(), choice=None):
        """Fill from `sort.menu()` rows `(main, count, [(sub, count)])`.

        Groups in `left_out` are skipped. `open_mains` are unfolded, and `choice`
        (a `(main, sub)`, or `None` for "all groups") is picked if it is there -
        its group is unfolded too. No signal goes out: the caller refilters.
        """
        self._loading = True
        was = self.blockSignals(True)
        self._model.clear()
        self._picks = []
        self._folders = {}
        self._add(self._model.invisibleRootItem(), ALL, None, ALL, ALL)
        for main, n, subs in menu:
            if main in left_out:
                continue
            whole = f"{main}  ({_count(n)})"
            if not subs:
                self._add(self._model.invisibleRootItem(), whole, (main, None), whole, main)
                continue
            folder = QStandardItem(whole)
            folder.setFlags(Qt.ItemIsEnabled)
            folder.setData(True, FOLDER)
            if main in iconcats.GROUP_HELP:
                folder.setToolTip(iconcats.GROUP_HELP[main])
            self._model.invisibleRootItem().appendRow(folder)
            self._folders[main] = folder
            self._add(folder, f"All of {main}  ({_count(n)})", (main, None), whole, main)
            for sub, c in subs:
                self._add(folder, f"{sub}  ({_count(c)})", (main, sub),
                          f"{main}: {sub}  ({_count(c)})", sub)
        for main in self._folders:
            self._tree.setExpanded(self._folders[main].index(), main in open_mains)
        self._pick(self._item_for(choice) or self._picks[0])
        self._loading = False
        self.blockSignals(was)
        self.updateGeometry()

    def _add(self, parent, text, data, label, name):
        item = QStandardItem(text)
        item.setData(data, Qt.UserRole)
        item.setData(label, LABEL)
        item.setData(name.lower(), NAME)
        if name in iconcats.GROUP_HELP:
            item.setToolTip(iconcats.GROUP_HELP[name])
        parent.appendRow(item)
        self._picks.append(item)
        return item

    def _item_for(self, choice):
        for item in self._picks:
            if item.data(Qt.UserRole) == choice:
                # the same pick appears twice for a folding group (its row, none)
                return item
        return None

    # ---- what is picked ------------------------------------------------------
    def choice(self):
        """`None` for all groups, else `(main, sub)`."""
        return self.currentData(Qt.UserRole)

    def set_choice(self, choice):
        """Pick `choice` (unfolding its group); false if there is no such entry."""
        item = self._item_for(choice)
        if item is None:
            return False
        self._pick(item)
        return True

    def _pick(self, item):
        index = item.index()
        parent = index.parent()
        if parent.isValid():
            self._tree.setExpanded(parent, True)
        # a combo reads a row of its root: point the root at the item's parent
        self.setRootModelIndex(parent)
        self.setCurrentIndex(index.row())
        self.setRootModelIndex(QModelIndex())
        self._tree.setCurrentIndex(index)
        self.update()

    def current_label(self):
        return str(self.currentData(LABEL) or ALL)

    def open_mains(self):
        """The groups unfolded now, in list order."""
        return [m for m, f in self._folders.items()
                if self._tree.isExpanded(f.index())]

    def pick_texts(self):
        """Every pickable row's own text, in order (what a person can choose)."""
        return [i.text() for i in self._picks]

    # ---- the popup -----------------------------------------------------------
    def visible_rows(self):
        """How many rows the popup lists now: the top level, and what is unfolded."""
        n = 0
        for r in range(self._model.rowCount()):
            n += 1
            index = self._model.index(r, 0)
            if self._tree.isExpanded(index):
                n += self._model.rowCount(index)
        return n

    def popup_height(self):
        """The list's own height: its rows, up to `MAX_ROWS`."""
        row = self._tree.visualRect(self._model.index(0, 0)).height() or self._tree.sizeHintForRow(0)
        return min(self.visible_rows(), MAX_ROWS) * row

    def showPopup(self):
        parent = self.view().currentIndex().parent()
        if parent.isValid():
            self._tree.setExpanded(parent, True)
        super().showPopup()
        self._fit()

    def _fit(self, again=True):
        """The popup's size: its rows up to `MAX_ROWS`, wide enough for its widest.

        The container around the list adds arrows once the list needs scrolling,
        and only after it has been resized, so a second pass settles the height.
        """
        box = self._tree.window()
        if box is self.window() or not box.isVisible():
            return
        width = max(self.width(), self._tree.sizeHintForColumn(0) + 2 * self._tree.frameWidth()
                    + self._tree.indentation() + 24)
        short = self.popup_height() - self._tree.viewport().height()
        box.resize(QSize(width, box.height() + short))
        self._tree.scrollTo(self._tree.currentIndex())
        if again:
            QTimer.singleShot(0, lambda: self._fit(False))

    def _fold_changed(self, *_a):
        if not self._loading:
            self._fit()
            self.folded.emit()

    def eventFilter(self, watched, event):
        """Enter on a folder folds it. The combo closes its popup on any Enter, wherever
        the key was meant to go, so the popup is opened again where it was."""
        if watched is self._tree and event.type() == QEvent.KeyPress \
                and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            index = self._tree.currentIndex()
            if index.isValid() and index.data(FOLDER):
                self._tree.setExpanded(index, not self._tree.isExpanded(index))
                self._reopen = QPersistentModelIndex(index)
                QTimer.singleShot(0, self._reopen_popup)
                return True
        return super().eventFilter(watched, event)

    def _reopen_popup(self):
        index, self._reopen = self._reopen, None
        if index is not None and index.isValid():
            if not self._tree.window().isVisible():
                self.showPopup()
            self._tree.setCurrentIndex(QModelIndex(index))

    # ---- the closed box ------------------------------------------------------
    def sizeHint(self):
        hint = super().sizeHint()
        wide = self.fontMetrics().averageCharWidth() * 30 + 40
        return QSize(max(hint.width(), wide), hint.height())

    def paintEvent(self, _event):
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter.drawComplexControl(QStyle.CC_ComboBox, option)
        room = self.style().subControlRect(QStyle.CC_ComboBox, option,
                                           QStyle.SC_ComboBoxEditField, self)
        option.currentText = self.fontMetrics().elidedText(
            self.current_label(), Qt.ElideRight, max(10, room.width() - 6))
        painter.drawControl(QStyle.CE_ComboBoxLabel, option)

    def _step(self, by):
        at = next((i for i, p in enumerate(self._picks) if p.index() == self._current()), 0)
        to = max(0, min(len(self._picks) - 1, at + by))
        if to != at:
            self._pick(self._picks[to])

    def _current(self):
        return self._tree.currentIndex()

    def keyPressEvent(self, event):
        key = event.key()
        steps = {Qt.Key_Down: 1, Qt.Key_Up: -1, Qt.Key_PageDown: 5, Qt.Key_PageUp: -5}
        if key in steps:
            self._step(steps[key])
            event.accept()
        elif key == Qt.Key_Home:
            self._step(-len(self._picks))
            event.accept()
        elif key == Qt.Key_End:
            self._step(len(self._picks))
            event.accept()
        elif key in (Qt.Key_Space, Qt.Key_F4, Qt.Key_Return, Qt.Key_Enter):
            super().keyPressEvent(event)
        elif event.text() and event.text().isprintable() and not event.modifiers() & (
                Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            self._type_ahead(event.text())
            event.accept()
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        if self.hasFocus():
            self._step(-1 if event.angleDelta().y() > 0 else 1)
        event.accept()

    def _type_ahead(self, text):
        """Letters typed within a second narrow to the next pick that starts with them."""
        self._typed += text.lower()
        self._typing.start()
        start = next((i for i, p in enumerate(self._picks)
                      if p.index() == self._current()), 0)
        # one letter moves on to the next match; more narrow from where it is
        first = start + 1 if len(self._typed) == 1 else start
        for p in self._picks[first:] + self._picks[:first]:
            if p.data(NAME).startswith(self._typed):
                self._pick(p)
                return
