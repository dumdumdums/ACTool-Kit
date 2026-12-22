"""The Scripted fight tab's "Try it in game" view (piece 9 of the scripted fight rebuild; his drawing, board 5, Dec 18):
the lines he types in game for the open fight, worked out by `core/encounter/fighttry.py` from its files and records.

**The toolkit sends nothing to a server, and this page writes nothing**: opening it, looking and copying change no
file, no record and no Undo step (`tests/test_fight_try.py` holds them). The one change it offers is "Make a test lever
for each signal of this fight": ticked, one step of the draft (`fighttry.make_levers`, through the lever maker's own
`levers.make_lever`), written on Save as every draft change is; unticked, the levers it made and Save has not written
are taken out (another step).

A third page of the tab's stack, beside "In order" and "As boxes", with its own button at the top of the tab. Top to bottom: the two lines of the drawing and "Every command here was read in ACE, not tried
in game"; a line when the draft holds changes not saved; the table "To do | Type in game | What you should see", each
line to type a read-only field with its own "Copy", the row's note under its To do; "Copy every line"; "A test lever"
and its tick, the fight's signals each with its lever or "none yet"; "What misleads a try".
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QApplication, QCheckBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from core import projectfolders
from core.encounter import fighttry as FT
from core.roomy import scrolling

from .fightwhen import read_weenie
from .questform import Dim

COPY, COPY_TIP = "Copy", "Copy this line, to paste in the game's chat"
COPY_ALL_TIP = "Copy every line of the table, one a line, in order"
COPIED = "Copied: {line}"
COPIED_ALL = "Copied {n} lines."
HAS_LEVER = "{signal}: {wcid} {name}"
NEW_LEVER = "{signal}: {wcid} {name} (not saved yet)"
NO_LEVER = "{signal}: none yet"
LEVER_TIP = ("Ticked: a lever for each signal with none, in the draft, written on Save. Unticked: the ones made here "
             "and not saved are taken out.")
ALL_SAVED_TIP = "Every signal of this fight has its lever in the project."


def _bold(text, parent=None):
    lab = QLabel(text, parent)
    f = QFont(lab.font())
    f.setBold(True)
    lab.setFont(f)
    return lab


def _wrapping(text, parent=None):
    lab = QLabel(text, parent)
    lab.setWordWrap(True)
    lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    lab.setMinimumWidth(60)             # a wrapped label's least width: the table's columns share the rest
    return lab


class FightTry(QWidget):
    """The view. `tab` is the Scripted fight tab: its builder, encounter, records and placed reading are read; the
    draft is changed only by the lever tick."""

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.got = None                 # the fighttry.Try shown
        self.fields = []                # [QLineEdit] every line to type, in order
        self.copy_buttons = []
        page = QWidget()
        self.page = page
        self.body = QVBoxLayout(page)
        self.body.setContentsMargins(12, 10, 12, 10)
        self.body.setSpacing(8)
        self.heading = _bold(FT.TITLE, page)
        self.body.addWidget(self.heading)
        self.intro = _wrapping(FT.INTRO, page)
        self.body.addWidget(self.intro)
        self.read_note = Dim(FT.READ_ONLY, page, lambda: page.palette().window().color())
        self.body.addWidget(self.read_note)
        self.unsaved = _wrapping(FT.UNSAVED, page)
        self.unsaved.setStyleSheet("QLabel { color: #8a5a00; }")
        self.body.addWidget(self.unsaved)
        self.table = QWidget(page)
        self.grid = QGridLayout(self.table)
        self.grid.setContentsMargins(0, 4, 0, 4)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(10)
        for c, s in ((0, 3), (1, 4), (2, 4)):
            self.grid.setColumnStretch(c, s)
        self.body.addWidget(self.table)
        row = QHBoxLayout()
        self.copy_all = QPushButton(FT.COPY_ALL, page)
        self.copy_all.setToolTip(COPY_ALL_TIP)
        self.copy_all.clicked.connect(lambda *_a: self.copy_every())
        row.addWidget(self.copy_all)
        row.addStretch(1)
        self.body.addLayout(row)
        self.lever_head = _bold(FT.LEVER_HEAD, page)
        self.body.addWidget(self.lever_head)
        self.lever_tick = QCheckBox(page)
        self.lever_tick.clicked.connect(self.tick_levers)
        self.body.addWidget(self.lever_tick)
        self.lever_note = Dim(FT.LEVER_NOTE, page, lambda: page.palette().window().color())
        self.lever_note.setWordWrap(True)
        self.body.addWidget(self.lever_note)
        self.lever_list = QVBoxLayout()
        self.lever_list.setSpacing(2)
        self.body.addLayout(self.lever_list)
        self.lever_labels = []
        self.misleads_head = _bold(FT.MISLEADS_HEAD, page)
        self.body.addWidget(self.misleads_head)
        self.misleads = _wrapping("\n".join("\u2022 " + m for m in FT.MISLEADS), page)
        self.body.addWidget(self.misleads)
        self.body.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolling(page))

    # ---- what the tab gives ------------------------------------------------------------
    def _quest_files(self):
        """{quest folded: file stem} of the project's quests folder (read, never written)."""
        import os
        project = self.tab.builder.project_now()
        folder = projectfolders.folder_for(project, projectfolders.QUESTS) if project is not None else None
        try:
            names = os.listdir(folder) if folder else []
        except OSError:
            names = []
        return {os.path.splitext(n)[0].casefold(): os.path.splitext(n)[0] for n in names
                if n.casefold().endswith(".sql")}

    def work_out(self):
        b, enc = self.tab.builder, self.tab.enc
        if enc is None or b.root is None or b.tree is None:
            return None
        return FT.work_out(enc, b.root, self.tab.made_records(), lambda w: read_weenie(b.draft, enc, w),
                           lambda w: self.tab.name_of(w), FT.spot_of(b.place.placed, b.root), self._quest_files(),
                           bool(b.unsaved_now()), b.placeholder_wcids(enc))

    # ---- drawing -----------------------------------------------------------------------
    def refresh(self):
        self.got = self.work_out()
        if self.got is None:
            return False
        self.unsaved.setVisible(self.got.unsaved)
        self._fill_table()
        self._fill_levers()
        return True

    def _fill_table(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.fields, self.copy_buttons = [], []
        for c, words in enumerate(FT.COLUMNS):
            self.grid.addWidget(_bold(words, self.table), 0, c)
        for i, r in enumerate(self.got.rows, 1):
            todo = QWidget(self.table)
            tl = QVBoxLayout(todo)
            tl.setContentsMargins(0, 0, 0, 0)
            tl.setSpacing(2)
            tl.addWidget(_wrapping(f"{r.number} \u00b7 {r.todo}", todo))
            if r.note:
                note = Dim(r.note, todo, lambda: self.page.palette().window().color())
                note.setWordWrap(True)
                note.setMinimumWidth(60)
                tl.addWidget(note)
            self.grid.addWidget(todo, i, 0, Qt.AlignTop)
            lines = QWidget(self.table)
            ll = QVBoxLayout(lines)
            ll.setContentsMargins(0, 0, 0, 0)
            ll.setSpacing(3)
            for text in r.lines:
                h = QHBoxLayout()
                f = QLineEdit(text, lines)
                f.setReadOnly(True)
                f.setCursorPosition(0)
                f.setMinimumWidth(120)
                b = QPushButton(COPY, lines)
                b.setToolTip(COPY_TIP)
                b.clicked.connect(lambda *_a, t=text: self.copy_line(t))
                h.addWidget(f, 1)
                h.addWidget(b)
                ll.addLayout(h)
                self.fields.append(f)
                self.copy_buttons.append(b)
            self.grid.addWidget(lines, i, 1, Qt.AlignTop)
            self.grid.addWidget(_wrapping(r.see, self.table), i, 2, Qt.AlignTop)
        self.copy_all.setEnabled(bool(self.fields))

    def _fill_levers(self):
        for lab in self.lever_labels:
            lab.hide()
            lab.deleteLater()
        self.lever_labels = []
        levers = self.got.levers
        self.lever_tick.setText(FT.LEVER_TICK.format(n=len(levers)) if levers else FT.NO_SIGNALS)
        missing = [x for x in levers if x.wcid is None]
        made = [x for x in levers if x.new]
        self.lever_tick.setChecked(bool(levers) and not missing)
        self.lever_tick.setEnabled(bool(levers) and (bool(missing) or bool(made)) and not self.tab.builder.read_only())
        self.lever_tick.setToolTip(LEVER_TIP if self.lever_tick.isEnabled() or not levers else ALL_SAVED_TIP)
        for x in levers:
            words = (NO_LEVER.format(signal=x.signal) if x.wcid is None else
                     (NEW_LEVER if x.new else HAS_LEVER).format(signal=x.signal, wcid=x.wcid, name=x.name))
            lab = QLabel(words, self.page)
            self.lever_list.addWidget(lab)
            self.lever_labels.append(lab)

    # ---- copying (writes nothing) ------------------------------------------------------
    def copy_line(self, text):
        QApplication.clipboard().setText(text)
        self.tab.tell_line(COPIED.format(line=text))
        return text

    def copy_every(self):
        text = self.got.every_line() if self.got is not None else ""
        QApplication.clipboard().setText(text)
        self.tab.tell_line(COPIED_ALL.format(n=len(text.splitlines())))
        return text

    # ---- the test levers: the one change, a step of the draft ----------------------------
    def tick_levers(self, on):
        b = self.tab.builder
        if self.got is None or b.read_only():
            return None
        if b.draft is None and not b._open_draft():
            self._fill_levers()
            return None
        if on:
            missing = [x.signal for x in self.got.levers if x.wcid is None]
            said = b._edit(FT.make_levers, b.root, missing) if missing else None
        else:
            said = b._edit(FT.take_levers, b.root)
        self.refresh()
        return said
