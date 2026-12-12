"""The New treasure table window: + New ▸ Treasure table…, File ▸ New ▸ and the New tab's row (step 8 of
the window's rebuild, piece 2, the drawing "TreasureNew", "looks good", and Dec 3, "go").

One small window, "New treasure table": Kind (a wielded table or a death row); Start from (Empty, One
of your templates, A Base ACE table: for the last two a search box and a list appear under them -
templates of that kind, or Base ACE's wielded tables, or its death rows for a death row, a row each
reading "[type] [the first weenies it gives]", a death row's what it rolls); Treasure type, a box
filled with the next free type and under it the sentence saying why (`core.treasurerows.offer_type`,
the Treasure tables panel's own; with no type to offer the box is empty and the sentence says why);
"OK opens the tab, not saved. Nothing is written until Save."; OK and Cancel. Its answer is opened by
the window as a Treasure table tab (`panels/treasure/tabletab.py`), which makes the copy: a copy takes
the new type, never the one of the table it was copied from.

In `core`, as `core.questrows.ask_name` is, so the shell imports no panel's code. Where the work
happens: on screen - the shipped library's 300 wielded tables are summarised when Base ACE is first
picked for a wielded table (a few milliseconds), the 275 death rows read from the shipped words
(`core/weenie/deathwords.py`), and the templates are the files of one folder.

Each kind has its one line beside it and an "i" after them opens the longer help (`show_help`, also the
Treasure table tab's walkthrough, item 36; the wording).

OK greyed, saying why, while Start from wants a pick and none is made; the type box
refilled with the kind's offer when the kind changes. OK greyed while the type box is empty.
"""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QIntValidator, QPalette
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton, QToolButton,
                               QVBoxLayout, QWidget)

from core import projectfolders as PF
from core import theme
from core.sharedpanes import INFO_SIZE, info_pixmap
from core import templateproject
from core import treasurerows as TR
from core.weenie import deathwords
from core.weenie import treasuretables as tt

TITLE = "New treasure table"
KIND, START, TYPE = "Kind", "Start from", "Treasure type"
WIELDED_WORDS, DEATH_WORDS = "Wielded table", "Death row"
EMPTY, TEMPLATE, BASE = "empty", "template", "base"
EMPTY_WORDS, TEMPLATE_WORDS, BASE_WORDS = "Empty", "One of your templates", "A Base ACE table"
SEARCH_HINT = "Search by type or by what it gives"
OK_LINE = "OK opens the tab, not saved. Nothing is written until Save."
OK, CANCEL = "OK", "Cancel"
PICK_ONE = "Pick a table in the list to start from."
EMPTY_TYPE = "Type a Treasure type first: the box is empty."
NO_TEMPLATES = "No {noun} templates yet: File ▸ Save as template… on a {noun} keeps one."
NO_MATCH = "Nothing matches the search."
LIST_MAX = 400

# What each kind is, as ACE's code does it (ACEmulator/ACE @ aadedb3, ACE.Server unless said: `Creature.cs:63-76, 120-130`
# and `Creature_Equipment.cs:731-768` roll a wielded table on every creature made; `WorldObject_Equipment.cs:
# 153-176` makes its items with no DestinationType, so `Creature_Death.cs:666-685` does not move them to the
# corpse; `Creature_Death.cs:24, 430-436, 648-664` roll a death row at death onto the corpse;
# `ACE.Database/WorldDatabaseWithEntityCache.cs:818-832` reads the first row of a death type only).
# the wording.
WIELDED_LINE = "Specific items, rolled on every spawn into the creature's inventory, then equipped."
DEATH_LINE = "A random-loot profile, rolled when the creature dies; the items go on its corpse."
HELP_TITLE = "Wielded tables and death rows"
HELP_TIP = "What a wielded table and a death row are"
HELP_TEXT = (
    "Wielded table (treasure_wielded)\n"
    "A list of specific weenies, each with a chance, grouped into sets and sub-items. A creature points at "
    "one with WieldedTreasureType (DID 32). It is rolled every time the creature is created - every "
    "spawn - and what it gives goes into the creature's inventory; ACE then equips what it can. By ACE's "
    "code these items do not go to the corpse when the creature dies.\n\n"
    "Death row (treasure_death)\n"
    "A random-loot profile: a tier, and for each of items, magic items and mundane items a chance and "
    "a smallest and largest count. A creature points at one with DeathTreasureType (DID 35). ACE's loot generator "
    "rolls it when the creature dies, and the items go on its corpse. Only the first row of a treasure "
    "type is used.")


def info_button(parent):
    """The "i" (`core.sharedpanes.info_pixmap`, the top bar's) as a button opening the longer help."""
    b = QToolButton(parent)
    b.setAutoRaise(True)
    b.setIcon(QIcon(info_pixmap(theme.frame_colours()["text"])))
    b.setIconSize(QSize(INFO_SIZE, INFO_SIZE))
    b.setToolTip(HELP_TIP)
    b.setAccessibleName(HELP_TIP)
    b.clicked.connect(lambda _c=False, w=b: show_help(w.window()))
    return b


def show_help(parent):
    """The longer help, read-only, with Close: opened over `parent`, not waited on. Returns it."""
    box = QMessageBox(QMessageBox.Information, HELP_TITLE, HELP_TEXT, QMessageBox.Close, parent)
    box.setTextInteractionFlags(Qt.TextSelectableByMouse)
    box.setAttribute(Qt.WA_DeleteOnClose)
    box.open()
    return box


def templates(projects, kind):
    """[(title, path)] of the templates of a kind of table; [] with none (or no folder for it)."""
    folder = PF.TREASUREWIELD if kind == TR.WIELDED else PF.TREASUREDEATH
    try:
        return templateproject.files(projects, folder)
    except Exception:   # noqa: BLE001 - a library it cannot place has none
        return []


def base_lines(kind, names=None):
    """[(type, "[type] [what it gives]")] of Base ACE's tables of a kind, by type."""
    if kind == TR.DEATH:
        got = deathwords.table()
        return [(t, f"{t} {deathwords.words_of_row(got[t])}") for t in sorted(got)]
    lib = tt.library()
    return [(t, f"{t} {tt.summary(lib[t], names or {})}") for t in sorted(lib)]


class NewTableWindow(QDialog):
    """Kind, Start from (and its list), Treasure type with its sentence; OK and Cancel. `answer` once OK."""

    def __init__(self, projects, names=None, parent=None):
        super().__init__(parent)
        self.projects, self.names = projects, names or {}
        self.answer = None
        self._lines = {}                 # (kind, start): [(key, words)], made when first shown
        self.setWindowTitle(TITLE)
        v = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        kinds = QWidget()
        kl = QGridLayout(kinds)
        kl.setContentsMargins(0, 0, 0, 0)
        self.wielded = QRadioButton(WIELDED_WORDS)
        self.death = QRadioButton(DEATH_WORDS)
        self.wielded.setToolTip("A treasure_wielded table: what a creature spawns holding (its WieldedTreasureType)")
        self.death.setToolTip("A treasure_death row: what a creature drops when it dies (its DeathTreasureType)")
        self.kind_group = QButtonGroup(self)
        self.kind_lines = {}
        for n, (b, words) in enumerate(((self.wielded, WIELDED_LINE), (self.death, DEATH_LINE))):
            self.kind_group.addButton(b)
            kl.addWidget(b, n, 0)
            said = QLabel(words)            # what the kind is, in one line beside it
            pal = said.palette()            # muted, as the Use window's "has [type] now" (core/usewindow.py)
            pal.setColor(QPalette.WindowText, theme.secondary_colour(pal))
            said.setPalette(pal)
            said.setWordWrap(True)
            self.kind_lines[b] = said
            kl.addWidget(said, n, 1)
        self.info = info_button(self)
        kl.addWidget(self.info, 0, 2, Qt.AlignTop)
        kl.setColumnStretch(1, 1)
        self.wielded.setChecked(True)
        form.addRow(KIND, kinds)
        starts = QWidget()
        sl = QVBoxLayout(starts)
        sl.setContentsMargins(0, 0, 0, 0)
        self.start_group = QButtonGroup(self)
        self.starts = {}
        for key, words in ((EMPTY, EMPTY_WORDS), (TEMPLATE, TEMPLATE_WORDS), (BASE, BASE_WORDS)):
            b = QRadioButton(words)
            self.starts[key] = b
            self.start_group.addButton(b)
            sl.addWidget(b)
        self.starts[EMPTY].setChecked(True)
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        sl.addWidget(self.search)
        self.list = QListWidget()
        self.list.setMinimumHeight(160)
        self.list.setUniformItemSizes(True)
        sl.addWidget(self.list)
        self.list_said = QLabel("")
        self.list_said.setWordWrap(True)
        sl.addWidget(self.list_said)
        form.addRow(START, starts)
        types = QWidget()
        tl = QVBoxLayout(types)
        tl.setContentsMargins(0, 0, 0, 0)
        self.type_box = QLineEdit()
        self.type_box.setValidator(QIntValidator(1, 2_147_483_647, self))
        self.type_box.setToolTip("treasure_Type: the number a weenie's WieldedTreasureType or DeathTreasureType "
                                 "names. A copy takes this type, never the one it was copied from")
        tl.addWidget(self.type_box)
        self.type_said = QLabel("")
        self.type_said.setWordWrap(True)
        tl.addWidget(self.type_said)
        form.addRow(TYPE, types)
        v.addLayout(form)
        line = QLabel(OK_LINE)
        line.setWordWrap(True)
        v.addWidget(line)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        v.addWidget(self.why)
        row = QHBoxLayout()
        row.addStretch(1)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.ok)
        row.addWidget(self.cancel)
        v.addLayout(row)
        self.kind_group.buttonToggled.connect(lambda _b, on: on and self._kind_changed())
        self.start_group.buttonToggled.connect(lambda _b, on: on and self._fill())
        self.search.textChanged.connect(lambda _t: self._fill())
        self.list.currentItemChanged.connect(lambda *_a: self._check())
        self.type_box.textChanged.connect(lambda _t: self._check())
        self.list.itemDoubleClicked.connect(lambda _i: self._done())
        self._kind_changed()
        self.resize(520, self.sizeHint().height())

    def kind(self):
        return TR.DEATH if self.death.isChecked() else TR.WIELDED

    def start(self):
        return next(k for k, b in self.starts.items() if b.isChecked())

    def _kind_changed(self):
        t, said = TR.offer_type(self.projects, self.kind())
        self.offered = t
        self.type_box.setText("" if t is None else str(t))
        self.type_said.setText(said)
        self._fill()

    def lines(self):
        """[(key, words)] the list holds for the kind and start picked, before the search."""
        key = (self.kind(), self.start())
        if key[1] == EMPTY:
            return []
        got = self._lines.get(key)
        if got is None:
            if key[1] == BASE:
                got = base_lines(key[0], self.names)
            else:
                got = templates(self.projects, key[0])
                got = [(path, title) for title, path in got]
            self._lines[key] = got
        return got

    def _fill(self):
        start = self.start()
        listing = start != EMPTY
        grown = listing != self.list.isVisibleTo(self)
        self.search.setVisible(listing)
        self.list.setVisible(listing)
        self.list_said.setVisible(listing)
        self.list.clear()
        if listing:
            words = [w for w in self.search.text().lower().split() if w]
            got = self.lines()
            shown = [(k, t) for k, t in got if all(w in t.lower() for w in words)]
            for k, text in shown[:LIST_MAX]:
                it = QListWidgetItem(text)
                it.setData(Qt.UserRole, k)
                it.setToolTip(text)
                self.list.addItem(it)
            if not got:
                noun = "wielded table" if self.kind() == TR.WIELDED else "death row"
                self.list_said.setText(NO_TEMPLATES.format(noun=noun))
            elif not shown:
                self.list_said.setText(NO_MATCH)
            else:
                self.list_said.setText(f"{len(shown):,} shown" + (f"; the first {LIST_MAX}: search to narrow"
                                                                  if len(shown) > LIST_MAX else ""))
        if grown:                        # the list shown or hidden: the window as tall as it needs, once laid out
            QTimer.singleShot(0, self._fit)
        self._check()

    def _fit(self):
        self.layout().activate()
        self.resize(self.width(), max(self.minimumSizeHint().height(), self.layout().sizeHint().height()))

    def picked(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def _check(self):
        why = PICK_ONE if self.start() != EMPTY and self.picked() is None else ""
        if not why and not self.type_box.text().strip():
            why = EMPTY_TYPE
        self.why.setText(why)
        self.ok.setEnabled(not why)
        return not why

    def answer_now(self):
        """The answer as the tab takes it."""
        text = self.type_box.text().strip()
        t = int(text) if text.isdigit() and int(text) > 0 else None
        name = self.projects.current() if self.projects is not None else None
        return {"kind": self.kind(), "start": self.start(), "from": self.picked(), "type": t,
                "said": self.type_said.text() if t == self.offered else "", "project": name or ""}

    def _done(self):
        if self._check():
            self.answer = self.answer_now()
            self.accept()


def ask_new(parent, projects, names=None):
    """Show the window; its answer (a dict for the Treasure table tab's `new`), or None."""
    box = NewTableWindow(projects, names, parent)
    box.exec()
    return box.answer
