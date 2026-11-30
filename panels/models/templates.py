"""The Templates tab: what is shown saved as a template, and the templates there
are, as a tree of folders that open and close - the author's own in his staging
folder, then the ones shipped with the toolkit, of which there are hundreds,
filed by kind and group. The box over the tree filters both.

A template is a ClothingBase as the CustomClothingBase mod's JSON, with the
weenie properties that go with it (core.dat.tailor). Saving writes to the
staging folder, which the server does not read; File ▸ "Put template on server" copies one
file into the mod's folder, where it is live at once, and asks first. "Use on
the open weenie" sets the template's properties on the weenie open in the
Weenie panel, as an edit not yet saved; "New weenie…" makes a new weenie with
them there.

Each row has a picture: a creature's Setup, anything else's inventory icon.
They are the panel's thumbnails - made by its worker, kept on disk, never
decoded here: the pane says which ids its rows on screen need (`thumbs_shown`)
and is told when one arrives (`refresh`).

The pane only lists and asks: the panel decides (panels/models/view.py), and
the files are written on its worker's thread. Rows are a fixed size.

Where templates are saved is the Folders menu's "Template staging folder"
(`core/places.py`): the line over the form names it, its path in the tooltip; the
tab's own "Staging folder…" button is gone.
"""
import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap

from core import rightclick
from core.fileact import FileRow
from core.roomy import Elided, Flow
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

PICTURE = 32
ROW = QSize(10, PICTURE + 4)
FOLDER = QSize(10, 24)
MINE, SHIPPED = "Your templates", "Shipped with the toolkit"
PROJECT = "Templates folder"          # the looks in the templates folder, between the two
TO_PROJECT = "Copy to the templates folder"
# what each place is, said where it is shown
FOLDER_TIPS = {
    MINE: "The looks you save here (Save as template, Apply to a weenie). They are kept in the staging "
          "folder named under the list (Documents\\ACToolkit\\staging unless you moved it); only "
          "\"Put template on server\" copies one to the game",
    PROJECT: "The looks in the templates folder (Documents\\ACToolkit\\Templates): the ones you chose "
             "to share with every project with \"Copy to the templates folder\"",
    SHIPPED: "Looks that come with the toolkit; they cannot be changed",
}
SAVE_TEMPLATE, PUBLISH = "Save template", "Put template on server"    # File's rows
PATH = Qt.UserRole + 2                # a folder row's place in the tree, as text
BARE = Qt.UserRole + 3                # a folder row's name without its count


def describe(t, state=""):
    """One template's row, when nothing files it under a folder."""
    n = t.note
    what = {"wearable": "wearable", "creature": "creature", "item": "item"}[n.kind]
    said = f"{n.name or '(no name)'}  -  {what}"
    if n.cloth:
        said += f", 0x{n.cloth:08X}"
    if t.problem:
        return f"{os.path.basename(t.path)}  -  cannot be read: {t.problem}"
    if t.shipped:
        return said + ("  (templates folder)" if t.shipped == "template project" else "  (shipped)")
    return said + (f"  ({state})" if state else "")


def filed(t):
    """Where a template sits in the tree: ([folders], the row's own name). A
    name written "Creature / Drudge: Drudge Prowler (192)" is filed under
    Creature, then Drudge; any other is filed under nothing."""
    name = t.note.name or ""
    head, sep, rest = name.partition(": ")
    if t.problem or not sep or " / " not in head or not rest:
        return [], None
    return [f.strip() for f in head.split(" / ")], rest


def thumb_of(t):
    """The id whose picture stands for a template: a creature's Setup, else
    the icon it names, else its ClothingBase (whose own icon is drawn), else
    its Setup. 0 when it has none of them."""
    n = t.note
    if t.problem:
        return 0
    if n.kind == "creature" and n.setup:
        return n.setup
    return n.icon or n.cloth or n.setup


class TemplatePane(QWidget):
    save_wanted = Signal(str, str)        # name, the id as typed
    open_wanted = Signal(object)          # a core.dat.tailor.Template
    use_wanted = Signal(object)
    publish_wanted = Signal(object)
    new_wanted = Signal(object)           # a new weenie with the template's look
    to_project_wanted = Signal(object)    # a staged template copied into the template project

    def __init__(self, parent=None):
        super().__init__(parent)
        self.templates = []               # every template listed, in order
        self.rows = {}                    # a template's path (or its place, unsaved) -> its row
        self.icon_of = lambda oid: None   # the panel's thumbnails: id -> QIcon or None
        blank = QPixmap(PICTURE, PICTURE)
        blank.fill(Qt.transparent)
        self.blank = QIcon(blank)         # until a row's picture is made: the names stay in line
        self.open_folders = {MINE, PROJECT, SHIPPED}   # the folders standing open, by their place
        # the staging folder by name, its path in the tooltip; the Folders menu's
        # "Template staging folder" sets it (the tab's own button is gone)
        # one line cut in the middle to the tab's width (a path is one long word), the
        # whole of it in the tooltip, which the panel sets
        self.staging_label = Elided()
        top = QHBoxLayout()
        top.addWidget(self.staging_label, 1)

        self.name = QLineEdit()
        self.name.setPlaceholderText("A name for what is shown")
        self.cid = QLineEdit()
        self.cid.setToolTip("The new ClothingBase's id, in hex. The next free one is offered")
        # Save template and Put on server are rows of File while this tab is shown; the panel offers them (`file_rows` in view.py)
        self.save = FileRow(SAVE_TEMPLATE, self, self._save_pressed,
                            tip="Save what is shown - the item or Setup with its colours and swaps - into the "
                            "staging folder, as a ClothingBase of its own, under the Name and ClothingBase above")
        form = QFormLayout()
        form.addRow("Name", self.name)
        form.addRow("ClothingBase", self.cid)
        # where the id offered came from: the current project's ClothingBase range, or the
        # highest in use
        self.cid_from = QLabel("")
        self.cid_from.setWordWrap(True)
        form.addRow("", self.cid_from)

        self.find = QLineEdit()
        self.find.setPlaceholderText("Filter templates: a name, a type, a WCID")
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self._filter)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIconSize(QSize(PICTURE, PICTURE))
        self.tree.currentItemChanged.connect(lambda *_a: self._picked())
        self.tree.itemDoubleClicked.connect(lambda item, _c: self.open.click() if self._of(item) else None)
        self.tree.itemExpanded.connect(lambda item: self._folded(item, True))
        self.tree.itemCollapsed.connect(lambda item: self._folded(item, False))
        self.open = QPushButton("Open")
        self.open.setToolTip("Show the template in the workshop, to look at or change")
        self.use = QPushButton("Use on the open weenie")
        self.use.setToolTip("Set the template's ClothingBase, PaletteTemplate and Shade (a creature's "
                            "Setup and PaletteBase too) on the weenie open in the Weenie panel. "
                            "Not saved until you save the weenie")
        self.publish = FileRow(PUBLISH, self, lambda: self._send(self.publish_wanted),
                               tip="Copy the picked template's staged file into the mod's folder: live on the "
                               "server at once")
        self.open.clicked.connect(lambda: self._send(self.open_wanted))
        self.use.clicked.connect(lambda: self._send(self.use_wanted))
        self.new = QPushButton("New weenie…")
        self.new.setToolTip("Make a new weenie with the template's look: a copy of the weenie the "
                            "template came from - or of the one open in the Weenie panel - under a "
                            "WCID and name you give, saved where you choose")
        self.new.clicked.connect(lambda: self._send(self.new_wanted))
        self.to_project = QPushButton(TO_PROJECT)
        self.to_project.clicked.connect(lambda: self._send(self.to_project_wanted))
        # a right click on a template: the tab's own buttons, and Put template on server (a row of
        # File on this tab), on the template picked (core/rightclick.py)
        rightclick.attach(self.tree, lambda _hit: [self.open, self.use, self.new, self.to_project, None,
                                                   self.publish])
        row = Flow()                      # four buttons: on two lines when the tab is narrow
        for b in (self.open, self.use, self.new, self.to_project):
            row.addWidget(b)
        self.said = QLabel("")
        self.said.setWordWrap(True)
        self.said.setTextInteractionFlags(Qt.TextSelectableByMouse)

        v = QVBoxLayout(self)
        v.addLayout(top)
        v.addLayout(form)
        v.addWidget(self.find)
        v.addWidget(self.tree, 1)
        v.addLayout(row)
        v.addWidget(self.said)
        self._picked()

    def _commit_edit(self):
        """Finish any text still being composed in the Name or ClothingBase box (an
        input method holds its last word apart from text() until it is committed)."""
        QGuiApplication.inputMethod().commit()

    def _save_pressed(self):
        """Save template reads the boxes as they are at the press, not as they
        were when last committed (desktop review, Odd 3: the first press once saved
        under the name the template was opened with)."""
        self._commit_edit()
        self.save_wanted.emit(self.name.text().strip(), self.cid.text().strip())

    # ---- the rows ---------------------------------------------------------------
    def _of(self, item):
        """A row's template, or None for a folder."""
        return item.data(0, Qt.UserRole) if item is not None else None

    def current(self):
        return self._of(self.tree.currentItem())

    def _send(self, signal):
        t = self.current()
        if t is not None:
            signal.emit(t)

    def _picked(self):
        t = self.current()
        ok = t is not None and not t.problem
        self.open.setEnabled(ok)
        self.use.setEnabled(ok)
        self.new.setEnabled(ok)
        self.publish.setEnabled(ok and not t.shipped and t.cloth is not None)
        mine = ok and not t.shipped and bool(t.path)
        self.to_project.setEnabled(mine)
        self.to_project.setToolTip(
            "Copy the picked template's file into the templates folder (Documents\\ACToolkit\\Templates), "
            "in its clothing mods folder. The staged file stays." if mine else
            "Pick one of your own templates first")

    def _folded(self, item, is_open):
        """A folder opened or closed by hand is remembered. The filter opens
        folders with the tree's signals held, so what it opens is not, and
        closes again when it is cleared."""
        place = item.data(0, PATH)
        if place:
            (self.open_folders.add if is_open else self.open_folders.discard)(place)

    def _folder(self, parent, place, name):
        item = QTreeWidgetItem(parent, [name])
        item.setData(0, PATH, place)
        item.setData(0, BARE, name)
        item.setSizeHint(0, FOLDER)
        font = item.font(0)
        font.setBold(True)
        item.setFont(0, font)
        return item

    def fill(self, templates, states):
        """`templates`: staged first, then shipped; `states`: {path: how a
        staged file stands against the server's}. Each goes under "Your
        templates" or "Shipped with the toolkit", then under the folders its
        name files it in. The row picked stays picked, the folders standing
        open stay open, and the filter stays on."""
        keep = self.current().path if self.current() is not None else None
        self.templates = list(templates)
        self.tree.blockSignals(True)
        self.tree.clear()
        self.rows, folders = {}, {}
        for top in (MINE, PROJECT, SHIPPED):
            folders[top] = self._folder(self.tree.invisibleRootItem(), top, top)
        for top, words in FOLDER_TIPS.items():
            folders[top].setToolTip(0, words)
        for k, t in enumerate(self.templates):
            under, name = filed(t)
            place = (PROJECT if t.shipped == "template project" and PROJECT in folders
                     else SHIPPED if t.shipped else MINE)
            parent = folders[place]
            for f in under:
                place += " / " + f
                if place not in folders:
                    folders[place] = self._folder(parent, place, f)
                parent = folders[place]
            state = states.get(t.path, "")
            text = describe(t, state) if name is None else name + (f"  ({state})" if state else "")
            item = QTreeWidgetItem(parent, [text])
            item.setData(0, Qt.UserRole, t)
            item.setSizeHint(0, ROW)
            item.setToolTip(0, f"{t.note.name}\n{t.path}" if t.path else t.note.name)
            item.setIcon(0, self.icon_of(thumb_of(t)) or self.blank)
            self.rows[t.path or k] = item
        for place, item in folders.items():
            n = self._count(item)             # the counts themselves are written by _filter, below
            item.setHidden(n == 0 and place not in (MINE, PROJECT))
        if keep in self.rows:
            self.tree.setCurrentItem(self.rows[keep])
        self.tree.blockSignals(False)
        self._filter(self.find.text())
        self._picked()

    def _count(self, item, shown=False):
        """The template rows under a folder: all of them, or only those the filter shows."""
        return sum((0 if shown and item.child(i).isHidden() else 1) if self._of(item.child(i)) is not None
                   else self._count(item.child(i), shown)
                   for i in range(item.childCount()))

    def _filter(self, text):
        """Show the rows holding every word typed, in any order - in their
        own name or the folders they are filed under - with the folders they
        are in standing open. With nothing typed, every row shows and the folders
        stand as they were left."""
        words = text.lower().split()

        def show(item):
            t = self._of(item)
            if t is not None:
                # its own row, and its whole name: the folders it is filed under
                hay = (item.text(0) + " " + (t.note.name or "")).lower()
                hit = all(w in hay for w in words)
                item.setHidden(not hit)
                return hit
            any_hit = False
            for i in range(item.childCount()):
                any_hit = show(item.child(i)) or any_hit
            if item.parent() is not None or item.data(0, PATH) not in (MINE, PROJECT):
                item.setHidden(not any_hit)
            return any_hit

        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            show(self.tree.topLevelItem(i))
        for item in self._folders():          # a folder's count is the rows it shows
            item.setText(0, f"{item.data(0, BARE)}  ({self._count(item, shown=True)})")
        for item in self._folders():
            item.setExpanded(bool(words) or item.data(0, PATH) in self.open_folders)
        self.tree.blockSignals(False)

    def _folders(self):
        out, todo = [], [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while todo:
            item = todo.pop()
            if self._of(item) is None:
                out.append(item)
                todo += [item.child(i) for i in range(item.childCount())]
        return out

    def shown(self):
        """The templates the filter leaves showing, in the order given."""
        return [t for k, t in enumerate(self.templates) if not self.rows[t.path or k].isHidden()]

    def row_text(self, t):
        """What a template's row says."""
        return next(item.text(0) for item in self.rows.values() if self._of(item) is t)

    def folder(self, place):
        """A folder's row by its place ("Shipped with the toolkit / Creature"), or None."""
        return next((item for item in self._folders() if item.data(0, PATH) == place), None)

    def pick(self, path):
        item = self.rows.get(path)
        if item is None:
            return False
        parent = item.parent()
        while parent is not None:          # a row picked is a row that can be seen
            parent.setExpanded(True)
            parent = parent.parent()
        self.tree.setCurrentItem(item)
        return True

    # ---- pictures ----------------------------------------------------------------
    def thumbs_shown(self):
        """The ids whose pictures the rows on screen need."""
        if not self.tree.isVisible():
            return []
        out, rect = [], self.tree.viewport().rect()
        item = self.tree.itemAt(rect.topLeft())
        while item is not None and self.tree.visualItemRect(item).top() <= rect.bottom():
            t = self._of(item)
            if t is not None and thumb_of(t):
                out.append(thumb_of(t))
            item = self.tree.itemBelow(item)
        return out

    def refresh(self, oid):
        """A picture has arrived: put it on the rows it stands for."""
        icon = self.icon_of(oid)
        if icon is None:
            return
        for item in self.rows.values():
            if thumb_of(self._of(item)) == oid:
                item.setIcon(0, icon)
