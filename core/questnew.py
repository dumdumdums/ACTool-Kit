"""The New quest window (step 6 of the window's rebuild, piece 3, and his answers of
Dec 2). In `core` because the frame opens it (+ New ▸ Quest…, File ▸ New ▸ Quest…, the New tab's
row), and the shell imports no panel's code.

It asks three things and writes nothing: the NPC who gives the quest (one search across the current
project's creatures and Base ACE's weenies), the quest's kind (the Actions tab's words,
`core.encounter.quests.QUEST_KINDS`) and its name (one CamelCase word, `npcaction.quest_name`). Its
answer, {"npc", "kind", "name", "project"}, goes to the frame, which opens a Quest tab with it
(`panels/encounters/questtab.py`); there the NPC is checked as today's Quest builder checks it (not
a creature, a vendor), and if it already has a quest, how the new one joins it is asked after, as
today. "New NPC…" keeps the kind and the name typed: the window closes and
answers {"new_npc": True, "kind", "name", "project"}; the frame opens the New NPC window and its tab, and once
that NPC is saved a new Quest tab opens with it, as if it had been picked here (`Frame._new_npc_for_quest`).

the words; the project's creatures listed at once and Base ACE's once something
is typed (as the New weenie window); Create always lit, saying what is missing when pressed.
"""
import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from core import npcaction as D
from core.encounter import model as M
from core.encounter.quests import QUEST_KINDS

TITLE = "New quest"
CREATE, CANCEL, NEW_NPC = "Create and open as a tab", "Cancel", "New NPC…"
NEW_NPC_TIP = "Make the NPC first: the New NPC window opens, and once it is saved the quest starts with it, with this kind and name"
WHO = "The NPC who gives it"
SEARCH_HINT = "Search the project's creatures and Base ACE by WCID or name"
NAME_HINT = "One word, e.g. FindTheCrystal"
OWN_MARK, BASE_MARK = "this project", "Base ACE"
BASE_LIMIT = 200
TYPE_MORE = "Type a WCID or a name to search Base ACE too."
NOTHING_FOUND = "Nothing matches: try fewer words, or a WCID."
NO_PROJECT = "Pick a project first: a quest is written into the current project's folders."
NEED_NPC = "Pick the NPC who gives the quest."
NEED_NAME = "Give the quest a name: one word, e.g. FindTheCrystal."
NOTE = "Nothing is written until the tab's Save. If the NPC already gives a quest, the tab asks how the new one joins it."


def own_rows(projects, name):
    """[(wcid, name, path)] of the project's creatures, by WCID."""
    if projects is None or not name:
        return []
    try:
        items = projects.survey.listed(name)
    except Exception:              # noqa: BLE001 - a project not scanned lists nothing of its own
        return []
    out, seen = [], set()
    for it in items:
        f = getattr(it, "found", it)
        if f.wcid in seen or f.type not in M.CREATURE_TYPES:
            continue
        seen.add(f.wcid)
        out.append((int(f.wcid), f.name or f.class_name or "", os.path.normpath(f.path)))
    return sorted(out)


class NewQuestForm(QWidget):
    """The NPC, the kind and the name, then Cancel, New NPC… and Create. `made` carries the answer."""
    made = Signal(object)
    cancelled = Signal()

    def __init__(self, projects, parent=None):
        super().__init__(parent)
        self.projects = projects
        self.project = projects.current() if projects is not None else None
        self._own = None
        self.picked = None                 # (wcid, name)
        head = QLabel(WHO)
        f = head.font()
        f.setBold(True)
        head.setFont(f)
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        self.results = QListWidget()
        self.results.setMinimumHeight(140)
        self.more = QLabel(TYPE_MORE)
        self.more.setEnabled(False)
        self.new_npc = QPushButton(NEW_NPC)
        self.new_npc.setToolTip(NEW_NPC_TIP)
        self.kind = QComboBox()
        for key, words in QUEST_KINDS:
            self.kind.addItem(words, key)
        self.name = QLineEdit()
        self.name.setPlaceholderText(NAME_HINT)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.addRow("Kind", self.kind)
        form.addRow("Name", self.name)
        self.note = QLabel(NOTE)
        self.note.setWordWrap(True)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.cancel = QPushButton(CANCEL)
        self.create = QPushButton(CREATE)
        self.create.setDefault(True)
        row = QHBoxLayout()
        row.addWidget(self.new_npc)
        row.addStretch(1)
        row.addWidget(self.cancel)
        row.addWidget(self.create)
        v = QVBoxLayout(self)
        v.addWidget(head)
        v.addWidget(self.search)
        v.addWidget(self.results, 1)
        v.addWidget(self.more)
        v.addLayout(form)
        v.addWidget(self.note)
        v.addWidget(self.why)
        v.addLayout(row)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.fill)
        self.search.textChanged.connect(lambda _t: self._timer.start())
        self.results.currentItemChanged.connect(lambda cur, _o: self._pick(cur))
        self.new_npc.clicked.connect(lambda _c=False: self.made.emit(self.new_npc_answer()))
        self.cancel.clicked.connect(lambda _c=False: self.cancelled.emit())
        self.create.clicked.connect(lambda _c=False: self.try_create())
        self.name.returnPressed.connect(self.create.click)
        self.why.setText("" if self.project else NO_PROJECT)
        self.why.setVisible(bool(self.why.text()))
        self.fill()

    def own(self):
        if self._own is None:
            self._own = own_rows(self.projects, self.project)
        return self._own

    def matches(self, words):
        """[(wcid, name, mark)] for the search's words: the project's creatures, then Base ACE's
        weenies once something is typed."""
        words = [w.casefold() for w in str(words or "").split()]
        out = [(w, n, OWN_MARK) for w, n, _p in self.own() if all(x in f"{w} {n}".casefold() for x in words)]
        if words:
            from core import baseace
            lib = baseace.library()
            if lib is not None:
                mine = {w for w, _n, _m in out}
                out += [(int(w), n or "", BASE_MARK) for w, n in lib.search("weenies", " ".join(words), BASE_LIMIT)
                        if int(w) not in mine]
        return out

    def fill(self):
        words = self.search.text()
        got = self.matches(words)
        keep = self.picked
        blocked = self.results.blockSignals(True)
        self.results.clear()
        for wcid, name, mark in got:
            it = QListWidgetItem(f"{wcid}  {name}    · {mark}")
            it.setData(Qt.UserRole, (wcid, name))
            self.results.addItem(it)
            if keep is not None and keep[0] == wcid:
                self.results.setCurrentItem(it)
        self.results.blockSignals(blocked)
        self.more.setText(TYPE_MORE if not words.strip() else (NOTHING_FOUND if not got else ""))
        self.more.setVisible(bool(self.more.text()))

    def _pick(self, item):
        self.picked = item.data(Qt.UserRole) if item is not None else None

    def answer(self):
        return {"npc": self.picked[0] if self.picked else None, "kind": self.kind.currentData(),
                "name": D.quest_name(self.name.text()), "project": self.project or ""}

    def new_npc_answer(self):
        """New NPC…: the kind and the name typed, for the quest that waits for its NPC."""
        got = self.answer()
        return {"new_npc": True, "kind": got["kind"], "name": got["name"], "project": got["project"]}

    def try_create(self):
        """Create: the answer, or what is missing said under the form."""
        got = self.answer()
        why = NO_PROJECT if not self.project else NEED_NPC if not got["npc"] else NEED_NAME if not got["name"] else ""
        self.why.setText(why)
        self.why.setVisible(bool(why))
        if why:
            return None
        self.made.emit(got)
        return got


class NewQuestWindow(QDialog):
    def __init__(self, projects, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.answer = None
        self.form = NewQuestForm(projects, self)
        lay = QVBoxLayout(self)
        lay.addWidget(self.form)
        self.form.made.connect(self._made)
        self.form.cancelled.connect(self.reject)
        self.resize(480, 460)

    def _made(self, got):
        self.answer = got
        self.accept()


def ask_new(parent, projects):
    """Show the New quest window; its answer, or None."""
    box = NewQuestWindow(projects, parent)
    box.exec()
    return box.answer
