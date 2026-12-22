"""The small window of Duplicate on a recipe or a treasure table: the number the copy takes.

A recipe's file name and ids, and a treasure table's type, are numbers, so a copy needs one of its own.
Quest rows and EmoteScript files are copied by name (`core/questrows.py`'s `NameWindow`); this is the same
window with a number in place of the name. In `core`, as that one is, so the shell imports no panel's code.

The window writes nothing. OK answers the number, and the Explorer's right click (`RecipeFolder.duplicate`,
`TableFolder.duplicate`) opens the copy as a new tab, not saved, as New recipe's and New treasure table's
answers are: the file is made at Save, by the tab's own rules, and the original is never touched.

the words.
"""
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout
from core.roomy import button_row
from core import windowfit

TITLE = "Duplicate {noun}"
ASK = "{label} for the copy of {old}:"
ONE_LINE = "OK opens the copy as a tab, not saved. Nothing is written until Save; {old} is not touched."
WHY_EMPTY = "Type a number first: the box is empty."
OK, CANCEL = "OK", "Cancel"
MAX_NUMBER = 2_147_483_647


class NumberWindow(QDialog):
    """`noun` ("recipe", "wielded table", "death row"), `label` of the box ("Recipe id", "Treasure type"),
    `old` (what is copied, in words), `offer` (the number offered, or None) and its `said` sentence,
    `taken(n)` (why `n` cannot be used, or ""), `note` (an extra line, or ""). The answer is the number,
    or None."""

    def __init__(self, noun, label, old, offer, said, taken, note="", parent=None):
        super().__init__(parent)
        self.taken = taken
        self.answer = None
        self.setWindowTitle(TITLE.format(noun=noun).capitalize())
        v = QVBoxLayout(self)
        v.addWidget(QLabel(ASK.format(label=label, old=old)))
        self.box = QLineEdit("" if offer is None else str(offer))
        self.box.setValidator(QIntValidator(1, MAX_NUMBER, self))
        self.box.selectAll()
        v.addWidget(self.box)
        self.said = QLabel(said)
        self.said.setWordWrap(True)
        v.addWidget(self.said)
        if note:
            self.note = QLabel(note)
            self.note.setWordWrap(True)
            v.addWidget(self.note)
        v.addWidget(QLabel(ONE_LINE.format(old=old)))
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.why.setStyleSheet("color: #d9534f;")
        v.addWidget(self.why)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        v.addLayout(button_row(self.ok, self.cancel))
        self.box.textChanged.connect(lambda _t: self._check())
        windowfit.keep_room(self)
        self.resize(480, self.sizeHint().height())
        self._check()

    def number(self):
        text = self.box.text().strip()
        return int(text) if text.isdigit() else None

    def _check(self):
        n = self.number()
        why = WHY_EMPTY if n is None else self.taken(n)
        self.why.setText(why or "")
        self.ok.setEnabled(not why)
        return not why

    def _done(self):
        if self._check():
            self.answer = self.number()
            self.accept()


def ask_number(parent, noun, label, old, offer, said, taken, note=""):
    """Show the window; the number chosen, or None."""
    box = NumberWindow(noun, label, old, offer, said, taken, note, parent)
    box.exec()
    return box.answer
