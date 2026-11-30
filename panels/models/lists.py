"""The Appearance editor's id lists: `Ids`, the list model every Library and Donor
list shows (fixed row sizes, filtered, favourites first), `id_list`, its view, and
`FavouriteTools`, the star and "Favourites only" under a list. Moved from view.py
as they were.
"""
from PySide6.QtCore import QAbstractListModel, QModelIndex, QSize, Qt
from PySide6.QtWidgets import QCheckBox, QListView, QMenu, QPushButton
from core import rightclick
from core.roomy import Flow
from .common import ICON, ROW, THUMB_ROLE


class Ids(QAbstractListModel):
    """A filtered list of keys - ids, or anything `thumb` turns into the id whose
    picture a row shows - every row the same size."""

    def __init__(self, label=None, matches=None, icon=None, size=ROW, thumb=None):
        super().__init__()
        self.icon = icon
        self.size = size
        self.thumb = thumb or (lambda k: k)
        self.decorate = None          # key -> a picture of its own for that row, or None
        self.plain = None             # a size: rows are plain text of that height, no picture space
        self.all, self.shown = [], []
        self.label = label or (lambda i: f"0x{i:08X}")
        self.matches = matches or (lambda i, t: t.replace("0x", "") in f"{i:08x}")
        self.favourites = None        # a Favourites: its ids are starred
        self.only_favourites = False  # and, when set, the only rows listed
        self.text = ""
        self._by_thumb = None         # picture id -> rows shown with it, made when first asked

    def set_plain(self, size):
        """Rows of plain text of this size (a QSize), no room for a picture - or,
        with None, rows with a picture of the usual size."""
        if size != self.plain:
            self.beginResetModel()
            self.plain = size
            self.endResetModel()

    def set_ids(self, ids):
        self.beginResetModel()
        self.all = list(ids)
        self.shown = list(ids)
        self._by_thumb = None
        self.endResetModel()

    def filter(self, text):
        t = self.text = text.strip().lower()
        favs = self.favourites if self.only_favourites else None
        self.beginResetModel()
        self.shown = [i for i in self.all if (not t or self.matches(i, t))
                      and (favs is None or i in favs)]
        self._by_thumb = None
        self.endResetModel()

    def show_favourites(self, on):
        self.only_favourites = bool(on)
        self.filter(self.text)

    def toggle_favourite(self, oid):
        """Star a row, or take its star away; listing favourites alone, an
        unstarred row leaves the list."""
        on = self.favourites.toggle(oid)
        if self.only_favourites and not on:
            self.filter(self.text)
        else:
            self.changed_label(oid)
        return on

    def changed_label(self, oid):
        row = self.row_of(oid)
        if row >= 0:
            self.dataChanged.emit(self.index(row, 0), self.index(row, 0))

    def changed(self, oid):
        """Redraw every row whose picture is this id's. Which rows those are is
        worked out once a listing (44,000 weenie rows are not walked a picture)."""
        if self._by_thumb is None:
            self._by_thumb = {}
            for row, key in enumerate(self.shown):
                self._by_thumb.setdefault(self.thumb(key), []).append(row)
        for row in self._by_thumb.get(oid, ()):
            self.dataChanged.emit(self.index(row, 0), self.index(row, 0))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.shown)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.DisplayRole:
            key = self.shown[index.row()]
            text = self.label(key)
            return self.favourites.mark(key, text) if self.favourites is not None else text
        if role == Qt.UserRole:
            return self.shown[index.row()]
        if role == Qt.ToolTipRole:       # a name the column cuts is whole here
            return self.data(index)
        if role == THUMB_ROLE:
            return self.thumb(self.shown[index.row()])
        if role == Qt.DecorationRole and self.icon is not None and self.plain is None:
            key = self.shown[index.row()]
            return (self.decorate and self.decorate(key)) or self.icon(self.thumb(key))
        if role == Qt.SizeHintRole:
            return self.size if self.plain is None else self.plain
        return None

    def row_of(self, oid):
        try:
            return self.shown.index(oid)
        except ValueError:
            return -1


def id_list(model):
    view = QListView()
    view.setUniformItemSizes(True)
    view.setIconSize(QSize(ICON, ICON))
    view.setModel(model)
    return view


class FavouriteTools(Flow):
    """Under a list's search: "Favourites only", and a button that stars the
    row picked; a right click on a row does the same. The star shows on the
    button while the picked row is a favourite."""

    def __init__(self, model, view, after=None, more=None):
        super().__init__()
        self.model, self.view = model, view
        # the panel's own buttons a right click offers beside the star, by the row clicked
        # (None for empty space): the effect libraries' (core/rightclick.py)
        self.more = more or (lambda _hit: [])
        self.after = after or (lambda oid: None)    # a star changed: other lists showing it redraw
        self.only = QCheckBox("Favourites only")
        self.only.setToolTip("List only the starred rows")
        self.only.toggled.connect(model.show_favourites)
        self.star = QPushButton("\u2605 Favourite")
        self.star.setCheckable(True)
        self.star.setToolTip("Star the row picked, to find it again with Favourites only "
                             "(a right click on a row does the same)")
        self.star.setEnabled(False)
        self.star.clicked.connect(lambda _on: self.toggle(view.currentIndex()))
        view.selectionModel().currentChanged.connect(lambda *_a: self.sync())
        model.modelReset.connect(self.sync)
        view.setContextMenuPolicy(Qt.CustomContextMenu)
        view.customContextMenuRequested.connect(self._menu)
        self.addWidget(self.only)
        self.addWidget(self.star)

    def toggle(self, index):
        if index.isValid():
            oid = index.data(Qt.UserRole)
            self.model.toggle_favourite(oid)
            self.after(oid)
        self.sync()

    def sync(self):
        index = self.view.currentIndex()
        self.star.setEnabled(index.isValid())
        self.star.setChecked(index.isValid() and index.data(Qt.UserRole) in self.model.favourites)

    def menu_for(self, index):
        """The right click's menu for a row (an index, or one not valid for empty space), or
        None when nothing applies: the star row for a row, then the panel's own buttons
        that apply (`more`, left out when hidden); a row with more offered is picked first,
        as a left click picks it, so they act on it."""
        valid = index is not None and index.isValid()
        extra = list(self.more(index if valid else None) or ())
        if valid and rightclick.build(extra, self.view) is not None:
            rightclick.pick(self.view, index)
        if not valid:
            return rightclick.build(extra, self.view)
        menu = QMenu(self.view)
        on = index.data(Qt.UserRole) in self.model.favourites
        act = menu.addAction("Remove from favourites" if on else "Add to favourites")
        act.triggered.connect(lambda: self.toggle(index))
        rightclick.add(menu, extra, self.view)
        return menu

    def _menu(self, pos):
        menu = self.menu_for(self.view.indexAt(pos))
        if menu is not None:
            menu.popup(self.view.viewport().mapToGlobal(pos))
