"""+ New ▸ Scripted fight… ▸ "From a fight file…": the window asking which fight file, the new fight's name and whether
its test levers come with it (`core/encounter/fightfile.py`). Nothing is made here: `ask` gives the answers back to
the tab (`fighttab.from_fight_file`), which makes the fight in its draft.

Top to bottom: "Fight file", a drop-down of the project's Fights folder's files (by
name), then under their own heading, "Starters, shipped with the toolkit", the starters (`core/encounter/fightstarters.py`,
read only, in its order; the heading cannot be picked), with "Browse…" beside it for any other file on disk; a line
saying what the file picked holds - a starter's own line first - or why it cannot be used (a newer format, a saved
encounter, a file that is not one); "Name of the new fight"; the tick "with its test
levers (N)", off, greyed when the file has none; Cancel and "Make", greyed until a file that can be used is picked and
a name typed.
"""
import os

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout)

from core.counting import counted
from core.encounter import fightfile as FF
from core.encounter import fightstarters as ST
from core.roomy import enable_row

TITLE = "From a fight file"
FILE, BROWSE, NAME = "Fight file:", "Browse…", "Name of the new fight:"
LEVERS = "with its test levers ({n})"
NO_LEVERS = "with its test levers (this file has none)"
MAKE = "Make"
HOLDS = "\"{name}\": {weenies} of its own, {made} made by a template, {events}; made again under new " \
        "WCIDs, its names changed from \"{name}\" to the name below."
NONE_HERE = "No fight file in this project's Fights folder yet: Browse… for one."
PICK = "Pick a fight file."
FILTER = "Fight files (*.json)"


class FightFilePick(QDialog):
    def __init__(self, where, parent=None, starters=None, pick=None, name=""):
        """`starters`: the folder of the shipped starters (`fightstarters.FOLDER` when None); `pick`: a file's path
        picked as it opens (the form's "Start from" buttons); `name`: the new fight's name, filled in."""
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.where = where
        self.kept = None
        self.lines = {}                  # path -> a starter's line
        col = QVBoxLayout(self)
        col.addWidget(QLabel(FILE))
        row = QHBoxLayout()
        self.files = QComboBox()
        self.browse = QPushButton(BROWSE)
        row.addWidget(self.files, 1)
        row.addWidget(self.browse)
        col.addLayout(row)
        self.holds = QLabel()
        self.holds.setWordWrap(True)
        col.addWidget(self.holds)
        col.addWidget(QLabel(NAME))
        self.name = QLineEdit()
        col.addWidget(self.name)
        self.levers = QCheckBox(NO_LEVERS)
        col.addWidget(self.levers)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.make = self.buttons.addButton(MAKE, QDialogButtonBox.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        col.addWidget(self.buttons)
        for path, _s in FF.listing(where):
            self.files.addItem(os.path.basename(path)[:-len(FF.EXT)], path)
        shipped = ST.listing(starters)
        if shipped:
            self.files.addItem(ST.HEADING, None)
            enable_row(self.files, self.files.count() - 1, False)   # a heading, never picked
            for path, _s, line in shipped:
                self.files.addItem(os.path.basename(path)[:-len(FF.EXT)], path)
                self.lines[path] = line
        first = self.files.findData(pick) if pick else -1
        if first < 0:
            first = next((i for i in range(self.files.count()) if self.files.itemData(i)), -1)
        self.files.setCurrentIndex(first)
        self.name.setText(name)
        self.files.currentIndexChanged.connect(lambda _i: self.show_file())
        self.browse.clicked.connect(self.pick_other)
        self.name.textChanged.connect(lambda _t: self._enable())
        self.show_file()

    def pick_other(self):
        path, _f = QFileDialog.getOpenFileName(self, TITLE, self.where or "", FILTER)
        if path:
            self.add_file(path)

    def add_file(self, path):
        """A file from anywhere on disk, picked in the drop-down."""
        i = self.files.findData(path)
        if i < 0:
            self.files.addItem(path, path)
            i = self.files.count() - 1
        self.files.setCurrentIndex(i)
        self.show_file()

    def show_file(self):
        path = self.files.currentData()
        self.kept = None
        if not path:
            self.holds.setText(NONE_HERE if self.files.count() == 0 else PICK)
        else:
            try:
                self.kept = FF.load(path)
            except ValueError as err:
                self.holds.setText(str(err))
        if self.kept is not None:
            s = self.kept
            own = [w for w in s.weenies if not w.get("test_only")]
            line = self.lines.get(path, "")
            self.holds.setText((line + "\n" if line else "") + HOLDS.format(
                name=s.name, weenies=counted(len(own), "weenie"), made=sum(1 for w in own if w.get("made_by")),
                events=counted(len(s.events), "event")))
        n = FF.levers(self.kept) if self.kept is not None else 0
        self.levers.setText(LEVERS.format(n=n) if n else NO_LEVERS)
        self.levers.setEnabled(bool(n))
        if not n:
            self.levers.setChecked(False)
        self._enable()

    def _enable(self):
        self.make.setEnabled(self.kept is not None and bool(self.name.text().strip()))

    def answer(self):
        return (self.files.currentData(), self.name.text().strip(), self.levers.isChecked())


def ask(parent, where, pick=None, name=""):
    """(path, name, with its test levers) or None for Cancel."""
    w = FightFilePick(where, parent, pick=pick, name=name)
    if w.exec() != QDialog.Accepted:
        return None
    return w.answer()
