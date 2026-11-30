"""A list of the templates (the files in the templates folder) of one kind, for any panel to show.

It is in `core` because four panels show it and a
panel may import nothing else.

What it does is small on purpose:

* the files by name, with a search box, read again when the projects change, when
  the templates folder is read again, and each time it is shown;
* **Use a copy** (and a double click): the panel is handed the path and makes its
  own copy under an id of the current project - the template is not touched;
* **Edit this template**: the panel is handed the path to open the file itself.

Nothing here reads a file's contents or writes anything; a folder is listed on the
window thread (a walk of one small folder). A panel that can hold only some of the
templates gives `blocked(path)` -> why not, or "": a template it cannot hold is listed
greyed with the reason on hover, never hidden; the panel reads what it needs of the file itself.
"""
import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import rightclick, templateproject
from .roomy import Flow

USE, EDIT = "Use a copy", "Edit this template"
ROW = QSize(120, 22)


class TemplateList(QWidget):
    use = Signal(str)        # the path of the template to copy
    edit = Signal(str)       # the path of the template to open itself

    def __init__(self, projects, kind, ext=".sql", noun="template", parent=None, edit=True):
        super().__init__(parent)
        self.editing = edit           # False: no "Edit this template" (a template that is no file to open)
        self.projects, self.kind, self.ext, self.noun = projects, kind, ext, noun
        self.items = []
        self.blocked = None           # a panel's: path -> why it cannot hold that template ("" it can)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QWidget()
        flow = Flow(bar)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Find a template by name")
        self.search.setMinimumWidth(150)
        self.use_b = QPushButton(USE)
        self.use_b.setToolTip(f"Start a new {noun} from the picked template, in the current project. "
                              "The template itself is not changed.")
        self.edit_b = QPushButton(EDIT)
        self.edit_b.setToolTip("Open the picked template's own file, to change the template itself.")
        for w in (self.search, self.use_b, self.edit_b):
            flow.addWidget(w)
        if not edit:
            self.edit_b.hide()
        lay.addWidget(bar)
        self.note = QLabel("")
        self.note.setWordWrap(True)      # a long line is read whole, not cut (test pass 3, F27)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        lay.addWidget(self.note)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        lay.addWidget(self.list, 1)
        self.search.textChanged.connect(lambda _t: self._show())
        self.list.itemSelectionChanged.connect(self._picked)
        self.list.itemDoubleClicked.connect(lambda _i: self._send(self.use))
        self.use_b.clicked.connect(lambda _c=False: self._send(self.use))
        self.edit_b.clicked.connect(lambda _c=False: self._send(self.edit))
        # a right click on a template: Use a copy, and Edit this template where it is offered
        # (core/rightclick.py)
        self.more = lambda: []          # rows a page adds after these (the Quest builder's Rename…, Remove…)
        rightclick.attach(self.list, lambda hit: [self.use_b, self.edit_b] + list(self.more())
                          if hit is not None else [])
        if projects is not None:
            projects.listen(self._changed)
            if hasattr(projects, "watch_scans"):
                projects.watch_scans(self._scanned)
        self.refresh()

    def _changed(self, _what):
        self.refresh()

    def _scanned(self, _scan):
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        """List the templates again."""
        self.items = templateproject.files(self.projects, self.kind, self.ext)
        self._show()

    def _show(self):
        keep = self.picked()
        want = self.search.text().strip().casefold()
        self.list.blockSignals(True)
        self.list.clear()
        for title, path in self.items:
            if want and want not in title.casefold():
                continue
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            why = self.blocked(path) if self.blocked is not None else ""
            if why:                   # greyed, not hidden: it cannot be picked, the reason is on hover
                item.setFlags(item.flags() & ~(Qt.ItemIsEnabled | Qt.ItemIsSelectable))
                item.setToolTip(f"{why}\n{path}")
            item.setSizeHint(ROW)
            self.list.addItem(item)
            if path == keep:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        if not self.items:
            where = templateproject.folder(self.projects, self.kind)
            said = (f"No {self.noun} templates yet"
                    + (f" (they go in {os.path.basename(where)})" if where else "")
                    + ": save one with \"Save as template…\"")
        else:
            shown = self.list.count()
            said = (f"{shown} of " if shown != len(self.items) else "") + \
                f"{len(self.items)} {self.noun} template{'s' if len(self.items) != 1 else ''}"
        self.note.setText(said)
        self.note.setToolTip(said)
        self._picked()

    def picked(self):
        """The path of the template picked, or None."""
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item is not None and item.isSelected() else None

    def pick(self, title):
        """Pick the row with this title; whether it is shown."""
        for i in range(self.list.count()):
            if self.list.item(i).text() == title:
                self.list.setCurrentRow(i)
                return True
        return False

    def titles(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def _picked(self):
        on = self.picked() is not None
        self.use_b.setEnabled(on)
        self.edit_b.setEnabled(on)

    def _send(self, signal):
        path = self.picked()
        if path is not None:
            signal.emit(path)
