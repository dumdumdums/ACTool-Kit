"""The New NPC window (step 4 of the window's rebuild, piece 1 and
Dec 2 "good", the canvas boards "New-NPC-window" and "NPC-open"). In `core` because the
frame opens it (+ New ▸ NPC…, File ▸ New ▸ NPC…, the New tab's NPC… row), and the shell
imports no panel's code.

It asks three things and writes nothing: the NPC's name, its race and male or female. Its
answer, {"name", "race", "sex"}, goes to the frame, which opens a tab "New NPC: <name>" with
it (`panels/npcbuilder/npctab.py`, the NPC Builder's middle part); the tab picks that race and
sex once its dat is read. The WCID is chosen at Save, as the NPC Builder always chose it. Each
NPC is a tab of its own, so nothing on screen is forgotten and nothing is asked.

**The races** are listed before any dat is read (reading one takes the NPC Builder's worker
about a second, too long for a small window): `RACES`, character creation's races in the
order a dat has them (HeritageGroup 1-11, `core.enums` HeritageGroup; the Olthoi left out, as
the NPC Builder leaves them out, `core.npc.OLTHOI`), named as a real dat's CharGen names them
(the stock NPCs' heritage words in the NPC Builder's notes), then the Anekshay
(`core.npcanekshay.ANEKSHAY`). A race the dat open does not have is not refused here: the tab
starts on the dat's first race instead and says so.

the window's words; the name may be left empty (the NPC Builder's own
rule: Save asks for a name), Create always lit; the race list a drop-down, Aluvian first; Male
picked to start.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QVBoxLayout, QWidget)

from core.npcanekshay import ANEKSHAY

TITLE = "New NPC"
CREATE, CANCEL = "Create and open as a tab", "Cancel"
NAME_HINT = "What players see, e.g. Ilsa the Weaver"
NOTE = "The WCID is chosen when the NPC is saved. Each new NPC opens as a tab of its own."
MALE, FEMALE = 1, 2                     # Gender (core.enums): what the NPC Builder's sexes are keyed by
# (HeritageGroup or the Anekshay's id, name): HeritageGroup.cs 1-11, the Olthoi (12, 13) left out
RACES = ((1, "Aluvian"), (2, "Gharu'ndim"), (3, "Sho"), (4, "Viamontian"), (5, "Umbraen"), (6, "Gear Knight"),
         (7, "Tumerok"), (8, "Lugian"), (9, "Empyrean"), (10, "Penumbraen"), (11, "Undead"), (ANEKSHAY, "Anekshay"))


def race_name(rid):
    return next((n for r, n in RACES if r == rid), "")


class NewNpcForm(QWidget):
    """Name, race and male or female, then Cancel and Create. `made` carries the answer."""
    made = Signal(object)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setPlaceholderText(NAME_HINT)
        form.addRow("Name", self.name)
        self.race = QComboBox()
        for rid, words in RACES:
            self.race.addItem(words, rid)
        form.addRow("Race", self.race)
        sexes = QWidget()
        sl = QHBoxLayout(sexes)
        sl.setContentsMargins(0, 0, 0, 0)
        self.sex = QButtonGroup(self)
        for sid, words in ((MALE, "Male"), (FEMALE, "Female")):
            b = QRadioButton(words)
            self.sex.addButton(b, sid)
            sl.addWidget(b)
        sl.addStretch(1)
        self.sex.button(MALE).setChecked(True)
        form.addRow("", sexes)
        v.addLayout(form)
        note = QLabel(NOTE)
        note.setWordWrap(True)
        v.addWidget(note)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel_btn = QPushButton(CANCEL)
        self.cancel_btn.clicked.connect(lambda _c=False: self.cancelled.emit())
        self.create_btn = QPushButton(CREATE)
        self.create_btn.setDefault(True)
        self.create_btn.clicked.connect(lambda _c=False: self.made.emit(self.answer()))
        row.addWidget(self.cancel_btn)
        row.addWidget(self.create_btn)
        v.addLayout(row)
        self.name.returnPressed.connect(self.create_btn.click)

    def answer(self):
        return {"name": " ".join(self.name.text().split()), "race": self.race.currentData(),
                "sex": self.sex.checkedId()}


class NewNpcWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.answer = None
        self.form = NewNpcForm(self)
        lay = QVBoxLayout(self)
        lay.addWidget(self.form)
        self.form.made.connect(self._made)
        self.form.cancelled.connect(self.reject)
        self.resize(420, self.sizeHint().height())

    def _made(self, got):
        self.answer = got
        self.accept()


def ask_new(parent):
    """Show the New NPC window; its answer, or None."""
    box = NewNpcWindow(parent)
    box.exec()
    return box.answer
