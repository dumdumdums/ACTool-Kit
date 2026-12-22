"""The Plan tab ("Home and Plan", piece 2, on the mock-up): the current project's
plan, its Weenies table.

Its Inspector (`inspector.py`, piece 4) is the window's right pane while it is shown (`side()`), the marks
saved at once. Opened by the icon bar's Plan as one tab in the middle (`shell/framewords.py`, `ICON_TABS`), it follows the
top bar's current project (`Projects.listen`). Top to bottom: "Plan: <project>", the line under it, a strip
of sub tabs (Weenies, Other things, Left to do, Completed and Notes: `others.py` and `notes.py`), the row of buttons with the count line at its right end, and the table (`rows.py`).

**Where the work happens.** The plan is small and is read and written on the window's thread
(`Projects.plan`, `save_plan`). Which rows are made comes from `Projects.made_wcids` and the project's
own scans (`Projects.who_has`), so no folder is walked here; a Starts from weenie's name from the corpus
index (`lookups`), else a project's file of that WCID. The tab reads the plan again when the current
project changes, when it is shown, and when a folder is read again (`watch_scans`), unless a cell is
being typed in.

**Saved at once**: every change is written to Plan.json as it is made, so a planned
WCID is held the moment its row is added; there is no Modified state and nothing to Save.

The buttons in the mock-up's order: Add rows…, Start from…, Make picked (the row's primary button), Make all
not made (N), Open weenie, Group…, Remove, a thin line, Import CSV… and Export CSV… (`csvtab.py`, `core.plancsv`), then the count line. A
right click shows only rows the screen already has (`core/rightclick.py`).

**Start from… and Make** (piece 3): Start from… (or a double click on a row's Starts from cell) opens the
"Start from…" window (`startfrom.py`) for the rows picked, and its one choice goes on all of them. Make picked
and Make all not made (N) write rows as weenie files by `core.planmake` (a copy of the weenie each starts
from, or the encounter builder's stub for "A blank placeholder"); a row whose Starts from is "Not picked yet"
is not made, and one warning names those rows and offers to open Start from… for them.
The tab reads the plan again after, so the rows read as made, and the status line says how many were.

**What it works out** (piece 5; `core.planfacts`): which ticked needs a made row has, the Status's count and
"Placeholder", Seen, the "Left to do" sub tab and the Inspector's "Where it ended up". Never saved: worked out
from the files each time it is shown. **Where that work happens**: every file of the project is read on the
project index's own thread (`core.references.shared()`, the one the weenie tabs' References use: each file read
again only when its time or size changes, and a weenie's facts read with it), and what rows start from outside
the project on `planfacts.shared_sources()`'s; the tab only looks them up
(`planfacts.work_out`, dictionaries) when a read comes in (`_facts_in`) or the table is filled again. Until a
read is in, a row reads "Reading the project…" as the other tabs do.
"""
import json
import os

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QAction, QFont, QFontMetrics, QKeySequence, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHeaderView, QInputDialog, QLabel, QMenu, QMessageBox, QPushButton, QSpinBox,
                               QStackedWidget, QTableView, QTreeView, QVBoxLayout, QWidget)

import html

from core import fileact, projectplan
from core import plancsv, planfacts, planmake, planother, planstatus, prompts, references, rightclick, safewrite
from core.encounter import stubs
from core.handoff import NO_WEENIE_TAB
from core.weenie.explorer import DUPLICATE, DUPLICATE_TIP, RENAME, RENAME_TIP
from core.projectmodel import KINDS, ProjectError, kind_name, shown
from core.fileact import FileRow
from core.projectplan import PlanError, add_new
from core.roomy import Elided, Flow, loose, narrow, scrolling

from . import csvtab
from .history import History
from . import inspector as I
from . import startfrom
from . import tablelook
from .lines import SubTabBar
from .notes import NotesPage
from .others import OthersPage, divider
from .rows import (COMPLETED, DASH, HIDDEN, KIND_C, LEGEND, NAME_C, NO_KIND, NOTE_C, PLACEHOLDER, PLANNED, PROGRESS,
                   SEEN, STARTS_C, STATUS_C, STATUS_WORDS, WCID_C, PlanDelegate, PlanModel, dot_colour, plural,
                   seen_of, starts_words)
from core.sharedpanes import eye_pixmap

PID = "plan"
HEADING = "Plan: {name}"
HEADING_NONE = "Plan"
INTRO = ("Lay out the weenies this project needs before you build them. Each row holds its WCID, so nothing "
         "else takes it. Make writes a row as a placeholder weenie you edit later, blank or started from a "
         "weenie you pick. Pick a row to say where it goes, tick what it needs and mark it completed in the "
         "Inspector.")
# the sub tabs, in the mock-up's order
SUB_TABS = ("Weenies", "Other things", "Left to do", "Completed", "Notes")
WEENIES_I, OTHERS_I, LEFT_I, COMPLETED_I, NOTES_I = range(5)
# Left to do
LEFT_INTRO = ("Worked out from the project's files, never typed: everything ticked in the plan that is not there "
              "yet. A double click opens the weenie where it is fixed.")
LEFT_COLUMNS = ("WCID", "Name", "Still needs", "Fixed in")
LEFT_COUNT = "{things} left on {weenies}"
LEFT_NOT_MADE = "{weenies} not made yet"
LEFT_NOTHING = "Nothing left to do on the made weenies"
LEFT_UNMADE = "Not made yet, so nothing to check: {rows}."
LEFT_MAKE = "Make them on Weenies"
FIXED_IN = {"Look": "The Appearance editor", "Icon": "The Icon Editor", "Emotes": "Its Emotes tab",
            "Generator": "Its Generator tab, or a generator that names it", "Placed": "The Landblock editor",
            "Loot": "Its Creates tab, or a treasure type on its Data ID tab", "Recipe": "A Recipe tab",
            "Quest": "Its Emotes tab", "Event": "Its Emotes tab"}
OUTLINE_NEEDS = ("Emotes", "Quest", "Event")     # opened on its Emotes tab (the hand-off's Outline)
SEEN_LEGEND = (("seen", "Seen: players can see it"), ("hidden", "Hidden from players"))
NOT_MADE_LEGEND = f"{DASH} Not made yet"
COMPLETED_INTRO = ("The weenies you have ticked Completed in the Inspector. Untick it there, or press Not completed "
                   "here, and the weenie goes back to the list as it was. A double click opens the weenie.")
NOT_COMPLETED = "Not completed"
NOT_COMPLETED_TIP = "Untick Completed on the picked weenies: they go back to the list as they were"
COMPLETED_COUNT = "{done} of {weenies} completed · {tested} tested in game"
COMPLETED_COLUMNS = ("WCID", "Name", "Kind", "Group", "Where", "Tested in game")
YES, NOT_YET = "Yes", "Not yet"
LEGEND_WORDS = ((PLANNED, "Planned"), (PLACEHOLDER, "Placeholder"), (PROGRESS, "In progress"), (COMPLETED, "Completed"))
ADD, OPEN, GROUP, REMOVE = "Add rows…", "Open weenie", "Group…", "Remove"
START, MAKE_PICKED, MAKE_ALL = "Start from…", "Make picked", "Make all not made ({n})"
MAKE_ROW, MAKE_GROUP = "Make", "Make all in group"
MADE = "Made {weenies}."
REMOVE_ROW = "Remove from the plan"
GROUP_ROW = "Group"
NEW_GROUP, NO_GROUP_ROW = "New group…", "No group"
RENAME_GROUP, REMOVE_GROUP = "Rename group…", "Remove group"
GROUP_UP, GROUP_DOWN = "Move group up", "Move group down"
# the words the mock-up did not draw
NO_PROJECT = "No project is open: pick one in the top bar to lay out its plan."
ADD_TIP = "Add rows to the plan, each on the project's next free WCID"
OPEN_TIP = "Open the picked rows' weenies (a row is made once its weenie file is in the project)"
OPEN_NONE_TIP = "Open weenie: none of the picked rows is made yet"
GROUP_TIP = "Put the picked rows in a group"
REMOVE_TIP = "Take the picked rows out of the plan (Delete). No weenie file is touched"
ADD_TITLE, ADD_HOW_MANY, ADD_KIND = "Add rows", "How many rows:", "Kind (if you know it):"
NEW_GROUP_TITLE, NEW_GROUP_ASK = "New group", "The new group's name:"
RENAME_TITLE, RENAME_ASK = "Rename group", "The group's new name:"
ADDED = "Added {rows} to the plan: WCID {wcids}."
REMOVE_TITLE = "Take out of the plan"
REMOVE_ASK_ONE = ("Take this row out of the plan? It holds {what}, and Edit \u25b8 Undo brings it back.\n\n{rows}\n\n"
                  "No weenie file is touched.")        #; the words mine
REMOVE_ASK_MANY = ("Take these rows out of the plan? {n} of them hold {what}, and Edit \u25b8 Undo brings them back.\n\n{rows}\n\n"
                   "No weenie file is touched.")
KIND_BECAME = " The row's Kind is now {kind}."
KIND_BECAME_MANY = " The rows' Kind is now {kind}."
UNDO_TIP, REDO_TIP = "Undo: take back the last change to the plan", "Redo: make the last change undone again"
NO_UNDO, NO_REDO = "Nothing to undo: the plan is as it was when it was opened", "Nothing to redo"
UNDONE = "The last change to the plan is undone: {what}."          # the wording follows the Quest tab's; mine
REDONE = "The last change to the plan is made again: {what}."
MADE_STAY = " The files Make wrote are still there."              # mine
NOT_OVER = ("Plan.json was changed from outside the Plan tab, so this change was not made: the plan is read again. "
            "Make the change again.")
OUTSIDE = ("The plan's file was changed from outside the Plan tab: its undo history is dropped, so that no older "
           "state is written over the newer file.")                  # mine
REMOVED = "Took {rows} out of the plan. No weenie file was touched."
GROUPED = "Put {rows} in {group}."
UNGROUPED = "Put {rows} in no group."
GROUP_GONE = "Removed the group {group}: its rows are in no group now."
TAKEN_FILE = "WCID {wcid} is taken: {file} has it."
TAKEN_PLAN = "WCID {wcid} is taken: the plan of {project} holds it."
NO_OPENER = "No weenie tab can open it in this window."
MAX_ADD = 500
START_TIP = "Choose what the picked rows start from: a weenie of this project, a template, Base ACE's, or a blank placeholder"
MAKE_TIP = "Write the picked rows as weenie files, each from what it starts from"
MAKE_NONE_TIP = "Make picked: every picked row is made already"
MAKE_ALL_TIP = "Write every row not made yet as a weenie file, each from what it starts from"
MAKE_TITLE = "Make"
UNPICKED_ONE = ("This row was not made, as what it starts from is not picked yet: {rows}.\n\n"
                "Choose what it starts from first.")
UNPICKED_MANY = ("These rows were not made, as what they start from is not picked yet: {rows}.\n\n"
                 "Choose what they start from first.")
UNPICKED_GO, UNPICKED_NOT = "Choose with Start from…", "Not now"
NOT_MADE = "Not made: {rows}."
STARTS_SET = "{rows} now {verb} from {what}."


def build(services):
    return PlanTab(services)


def _span(wcids):
    """'70001-70003' for a run, else the numbers with commas."""
    w = sorted(wcids)
    if len(w) > 1 and w[-1] - w[0] == len(w) - 1:
        return f"{w[0]}–{w[-1]}"
    return ", ".join(str(n) for n in w)


class AddRows(QDialog):
    """Add rows…: how many, and a kind if he knows it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(ADD_TITLE)
        form = QFormLayout(self)
        self.count = QSpinBox()
        self.count.setRange(1, MAX_ADD)
        self.kind = narrow(QComboBox())
        self.kind.addItems([NO_KIND] + [shown(k) for k in KINDS])
        form.addRow(ADD_HOW_MANY, self.count)
        form.addRow(ADD_KIND, self.kind)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def answer(self):
        return self.count.value(), kind_name(self.kind.currentText()) if self.kind.currentText() else ""


def _ask_rows(parent):
    """(count, kind) or None: Add rows…'s question (a suite replaces `PlanTab.ask_rows`)."""
    dlg = AddRows(parent)
    return dlg.answer() if dlg.exec() == QDialog.Accepted else None


def _ask_unpicked(parent, text):
    """Make's one warning: True when he asks to open Start from… for the rows it names."""
    box = prompts.warning_box(parent, MAKE_TITLE, text)       # the theme's outline sign, never Qt's yellow one
    go = box.addButton(UNPICKED_GO, QMessageBox.AcceptRole)
    box.setDefaultButton(box.addButton(UNPICKED_NOT, QMessageBox.RejectRole))
    box.exec()
    return box.clickedButton() is go


def _ask_remove(parent, text):
    """Delete's question for rows that hold something typed: True to take them out (`core.prompts`)."""
    yes, _never = prompts.show(parent, REMOVE_TITLE, text, ("Take out", "Keep"))
    return yes


def _joined(words):
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else words[0]


def _row_words(row):
    return f"{row.wcid} {row.name}".strip()


def _ask_text(parent, title, question, text=""):
    got, ok = QInputDialog.getText(parent, title, question, text=text)
    return got if ok and got.strip() else None


class PlanTab(QWidget):
    side_open = True                # the window's right pane (the Inspector) opens by itself while this tab is shown

    def __init__(self, services):
        super().__init__()
        self.projects = services.get("projects")
        self.handoff = services.get("handoff")
        self.lookups = services.get("lookups")
        self.filemenu = services.get("filemenu")
        self.ask_rows = _ask_rows
        self.ask_text = _ask_text
        self.ask_start = startfrom.ask          # the "Start from…" window (a suite answers for him)
        self.ask_unpicked = _ask_unpicked
        self.ask_remove = _ask_remove
        self.pick_save, self.pick_open = csvtab.pick_save, csvtab.pick_open     # the CSV file pickers
        self.ask_import = csvtab.ask_import                                     # what an import would do, and OK
        self.plan, self.name, self.said = None, None, ""
        self.history, self._hname = History(), None      # Undo and Redo: the session only
        self._build_edit(services)
        self.folded = set()             # the groups folded (by name; None is No group)
        self._heading_hit = None        # the group a heading's right click was on
        self.worked = {}                # WCID -> what was worked out (`planfacts.Worked`), never saved
        self.left_rows = []             # Left to do's rows: (plan row, Check)
        self.refs = references.shared()             # the project's files, read on its own thread
        self.refs.hold(self)
        self.refs.changed.connect(self._facts_in)
        self.sources = planfacts.shared_sources()   # what rows start from outside the project
        self.sources.changed.connect(self._facts_in)
        self._build()
        self.projects.listen(self._heard)
        self.projects.watch_scans(self._scanned)
        if self.filemenu is not None:
            self.filemenu.set_source_current(PID)
        if self.handoff is not None and hasattr(self.handoff, "accept_make_all"):
            self.handoff.accept_make_all(self.make_all)       # the Home tab's "Make all not made (N)"
        self.reload()

    # ---- the screen ------------------------------------------------------------------------
    def _build(self):
        inner = QWidget()
        lay = QVBoxLayout(inner)
        self.heading = Elided()
        f = QFont(self.heading.font())
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * 1.3)
        self.heading.setFont(f)
        lay.addWidget(self.heading)
        self.intro = loose(tablelook.Dim(INTRO))
        self.intro.setWordWrap(True)
        lay.addWidget(self.intro)
        self.note = loose(QLabel())       # no project, or a plan that cannot be read
        self.note.setWordWrap(True)
        self.note.hide()
        lay.addWidget(self.note)
        self.sub_tabs = SubTabBar()
        self.sub_pages = QStackedWidget()
        for title in SUB_TABS:
            self.sub_tabs.addTab(title)
        self.sub_tabs.currentChanged.connect(self.sub_pages.setCurrentIndex)
        self.sub_tabs.currentChanged.connect(lambda _i: self._sync())
        lay.addWidget(self.sub_tabs)
        lay.addWidget(self.sub_pages, 1)
        self.sub_pages.addWidget(self._weenies_page())
        self.others = OthersPage(self)
        self.sub_pages.addWidget(self.others)
        self.sub_pages.addWidget(self._left_page())
        self.sub_pages.addWidget(self._completed_page())
        self.notes = NotesPage(self)
        self.sub_pages.addWidget(self.notes)
        self.inspector = I.PlanInspector()
        self.inspector.on_need, self.inspector.on_flag = self.mark_need, self.mark_flag
        self.inspector.on_field, self.inspector.on_group = self.mark_field, self.mark_group
        self.inspector.on_open = self.open_path
        self.inspector.on_other_group, self.inspector.on_other_completed = self._other_group, self.others.mark_completed
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolling(inner))     # the whole tab scrolls when the window is small

    def _button(self, words, tip, run):
        b = QPushButton(words)
        b.setToolTip(tip)
        if run is not None:
            b.clicked.connect(lambda _c=False: run())
        return b

    def csv_buttons(self, row, import_run, export_run):
        """Import CSV… and Export CSV… added to a button row (Weenies' and Other things'), each running its own."""
        imp = self._button(csvtab.IMPORT, csvtab.IMPORT_TIP, import_run)
        exp = self._button(csvtab.EXPORT, csvtab.EXPORT_TIP, export_run)
        row.addWidget(imp)
        row.addWidget(exp)
        return imp, exp

    def _weenies_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 0)
        row = self.button_row = Flow()
        self.add_b = self._button(ADD, ADD_TIP, self.add_rows)
        self.start_b = self._button(START, START_TIP, self.start_picked)
        self.make_b = self._button(MAKE_PICKED, MAKE_TIP, self.make_picked)
        self.make_b.setDefault(True)            # the row's primary button
        self.make_all_b = self._button(MAKE_ALL.format(n=0), MAKE_ALL_TIP, self.make_all)
        self.open_b = self._button(OPEN, OPEN_TIP, self.open_picked)
        self.group_b = self._button(GROUP, GROUP_TIP, None)
        self.group_menu = QMenu(GROUP_ROW, self)
        self.group_menu.aboutToShow.connect(self._fill_group_menu)
        self.group_b.setMenu(self.group_menu)
        self.remove_b = self._button(REMOVE, REMOVE_TIP, self.remove_picked)
        # the Explorer's own Rename… and Duplicate for one made row's weenie (the hand-off runs the shell's
        # `rename_weenie` and `new_weenie`, the same methods the Explorer's right click runs)
        self.rename_act = QAction(RENAME, self)
        self.rename_act.setToolTip(RENAME_TIP)
        self.rename_act.triggered.connect(lambda _c=False: self.rename_picked())
        self.duplicate_act = QAction(DUPLICATE, self)
        self.duplicate_act.setToolTip(DUPLICATE_TIP)
        self.duplicate_act.triggered.connect(lambda _c=False: self.duplicate_picked())
        self.buttons = (self.add_b, self.start_b, self.make_b, self.make_all_b, self.open_b, self.group_b,
                        self.remove_b)
        for b in self.buttons:
            row.addWidget(b)
        self.divider = divider()                # a thin line, then Import CSV… and Export CSV…
        row.addWidget(self.divider)
        self.import_b, self.export_b = self.csv_buttons(row, lambda: self.import_csv("weenies"),
                                                        lambda: self.export_csv("weenies"))
        self.counts = QLabel()
        self.counts.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.add_filling(self.counts)
        lay.addLayout(row)

        fm = QFontMetrics(self.font())
        self.model = PlanModel(int(fm.height() * 1.85) + 4, self)      # two lines: Status's second line
        self.model.edit = self._edited
        tree = self.table = QTreeView()
        tree.setHeader(tablelook.Header(Qt.Horizontal, tree))
        tree.setModel(self.model)
        tree.setItemDelegate(PlanDelegate(tree))
        tree.setUniformRowHeights(True)
        tree.setRootIsDecorated(False)
        tree.setItemsExpandable(True)
        tree.setExpandsOnDoubleClick(False)
        tree.setIndentation(0)
        tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        tree.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        tree.setMinimumHeight(fm.height() * 10)
        head = tree.header()
        head.setStretchLastSection(True)
        head.setSectionResizeMode(QHeaderView.Interactive)
        for col, letters in ((WCID_C, 9), (NAME_C, 22), (KIND_C, 14), (STARTS_C, 12), (NOTE_C, 12)):
            head.resizeSection(col, fm.horizontalAdvance("M") * letters // 2 + 16)
        # Status whole at the program's starting size with the Inspector open (friction 7, Dec 19): the dot, the word
        # and the longest count; the room comes from Starts from and Note, which he can still drag wider
        head.resizeSection(STATUS_C, max(6, fm.height() // 2) + 6 + fm.horizontalAdvance("Placeholder 1/2") + 16)
        tree.clicked.connect(self._clicked)
        tree.doubleClicked.connect(self._double_clicked)
        tree.selectionModel().selectionChanged.connect(lambda *_: self._sync())
        self.delete_act = QAction(REMOVE, tree)
        self.delete_act.setShortcut(QKeySequence.Delete)
        self.delete_act.setShortcutContext(Qt.WidgetShortcut)
        self.delete_act.triggered.connect(lambda _c=False: self.remove_b.click())
        tree.addAction(self.delete_act)
        self.rename_group_act = QAction(RENAME_GROUP, self)
        self.rename_group_act.triggered.connect(lambda _c=False: self.rename_group(self._heading_hit))
        self.remove_group_act = QAction(REMOVE_GROUP, self)
        self.remove_group_act.triggered.connect(lambda _c=False: self.remove_group(self._heading_hit))
        self.group_up_act = QAction(GROUP_UP, self)
        self.group_up_act.triggered.connect(lambda _c=False: self.move_group(self._heading_hit, -1))
        self.group_down_act = QAction(GROUP_DOWN, self)
        self.group_down_act.triggered.connect(lambda _c=False: self.move_group(self._heading_hit, 1))
        self.make_group_act = QAction(MAKE_GROUP, self)
        self.make_group_act.triggered.connect(lambda _c=False: self.make_group(self._heading_hit))
        rightclick.attach(tree, self._right_rows)
        lay.addWidget(tree, 1)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        lay.addWidget(self.legend)
        seen = self.seen_legend = Flow()        # Seen's eyes, drawn as the column draws them, and the dash
        self.seen_legend_eyes, self.seen_legend_words = [], []
        for key, words in SEEN_LEGEND:
            eye, label = QLabel(), QLabel(words)
            eye.setProperty("seen", key)
            self.seen_legend_eyes.append(eye)
            self.seen_legend_words.append(label)
            seen.addWidget(eye)
            seen.addWidget(label)
        self.seen_legend_words.append(QLabel(NOT_MADE_LEGEND))
        seen.addWidget(self.seen_legend_words[-1])
        lay.addLayout(seen)
        return page

    def _left_page(self):
        """The Left to do sub tab: every ticked need of a made row that is not there yet, worked out."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 0)
        self.left_intro = loose(QLabel(LEFT_INTRO))
        self.left_intro.setWordWrap(True)
        lay.addWidget(self.left_intro)
        self.left_counts = QLabel()
        lay.addWidget(self.left_counts)
        fm = QFontMetrics(self.font())
        table = self.l_table = QTableView()
        table.setHorizontalHeader(tablelook.Header(Qt.Horizontal, table))
        table.setShowGrid(False)
        table.setItemDelegate(tablelook.RowDelegate(table))
        self.l_model = QStandardItemModel(0, len(LEFT_COLUMNS), self)
        self.l_model.setHorizontalHeaderLabels(LEFT_COLUMNS)
        table.setModel(self.l_model)
        table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(fm.height() + 10)
        table.horizontalHeader().setStretchLastSection(True)
        for col, letters in ((0, 9), (1, 22), (2, 12)):
            table.setColumnWidth(col, fm.horizontalAdvance("M") * letters // 2 + 16)
        table.setMinimumHeight(fm.height() * 8)
        table.doubleClicked.connect(lambda i: self.fix_left(i.row()))
        table.selectionModel().selectionChanged.connect(lambda *_: self._inspect())
        self.l_open_act = QAction(OPEN, self)
        self.l_open_act.triggered.connect(lambda _c=False: self.fix_left(self.l_table.currentIndex().row()))
        rightclick.attach(table, self._right_left)
        lay.addWidget(table, 1)
        self.left_unmade = loose(QLabel())
        self.left_unmade.setWordWrap(True)
        lay.addWidget(self.left_unmade)
        self.left_make = QLabel(f'<a href="weenies">{html.escape(LEFT_MAKE)}</a>')
        self.left_make.setTextFormat(Qt.RichText)
        self.left_make.linkActivated.connect(lambda _l: self.sub_tabs.setCurrentIndex(WEENIES_I))
        lay.addWidget(self.left_make)
        return page

    def _completed_page(self):
        """The Completed sub tab: the weenies ticked Completed, in a table of their own."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 6, 0, 0)
        self.completed_intro = loose(QLabel(COMPLETED_INTRO))
        self.completed_intro.setWordWrap(True)
        lay.addWidget(self.completed_intro)
        row = Flow()
        self.c_open_b = self._button(OPEN, OPEN_TIP, lambda: self.open_rows(self.completed_picked()))
        self.c_not_b = self._button(NOT_COMPLETED, NOT_COMPLETED_TIP, self.not_completed)
        row.addWidget(self.c_open_b)
        row.addWidget(self.c_not_b)
        self.c_counts = QLabel()
        self.c_counts.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.add_filling(self.c_counts)
        lay.addLayout(row)
        fm = QFontMetrics(self.font())
        table = self.c_table = QTableView()
        table.setHorizontalHeader(tablelook.Header(Qt.Horizontal, table))
        table.setShowGrid(False)
        table.setItemDelegate(tablelook.RowDelegate(table))
        self.c_model = QStandardItemModel(0, len(COMPLETED_COLUMNS), self)
        self.c_model.setHorizontalHeaderLabels(COMPLETED_COLUMNS)
        table.setModel(self.c_model)
        table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(fm.height() + 10)
        table.horizontalHeader().setStretchLastSection(True)
        for col, letters in ((0, 9), (1, 22), (2, 14), (3, 18), (4, 18)):
            table.setColumnWidth(col, fm.horizontalAdvance("M") * letters // 2 + 16)
        table.setMinimumHeight(fm.height() * 8)
        table.selectionModel().selectionChanged.connect(lambda *_: self._sync())
        table.doubleClicked.connect(lambda i: self.open_rows(self._completed_row(i.row())))
        rightclick.attach(table, self._right_completed)
        lay.addWidget(table, 1)
        return page

    # ---- reading -------------------------------------------------------------------------
    def _heard(self, what):
        self.reload()

    def _scanned(self, _scan):
        if self.table.state() != QAbstractItemView.EditingState:
            self.reload()

    def showEvent(self, event):
        super().showEvent(event)
        if self.table.state() != QAbstractItemView.EditingState:
            self.reload()

    def reload(self):
        """The current project's plan read again, the project's files asked for (only what changed is read, on
        the index's thread), and the table filled from it."""
        if getattr(self, "notes", None) is not None:
            self.notes.flush()             # what was typed goes to the plan it was typed in, before it changes
        self.name = self.projects.current()
        self.plan = self.projects.plan(self.name) if self.name else None
        self._sync_history()
        folders = self.folders()
        if folders:
            self.refs.ask(folders)
        self.refill()

    def folders(self):
        """The current project's folders, as the index reads them (`core.planstatus`, the Home tab's too)."""
        return planstatus.folders_of(self.projects, self.name)

    def reading(self):
        """Whether anything the tab works out is still being read (a suite waits for this to be False)."""
        return (self.refs.busy or self.sources.busy
                or any(w.state == "reading" for w in self.worked.values()))

    def work_out(self):
        """What the files say of each row, from the readers as they are now: kept in `worked`, never saved."""
        rows = self.plan.weenies if self.plan is not None and not self.plan.broken else []
        if not rows:
            return {}
        return planfacts.work_out(rows, self.model.made, self.projects, self.name, self.folders(), self.refs,
                                  self.sources, self.lookups, self.name_of, stubs.recorded())

    def _facts_in(self):
        """A reader's read came in: Status, Seen, Left to do and the Inspector drawn again (no plan read)."""
        if self.plan is None:
            return
        self.worked = self.work_out()
        self.model.set_worked(self.worked)
        self._fill_left()
        self.others.refill()
        self._inspect()

    def made(self):
        """{WCID: the project's Item of its weenie file} for the plan's made rows (`core.planstatus`, the Home
        tab's too)."""
        return planstatus.made_items(self.projects, self.name, self.plan)

    def name_of(self, wcid):
        """A Starts from weenie's name: the corpus index's, else a project's file of that WCID."""
        names = getattr(self.lookups, "weenie_names", None) or {}
        if wcid in names:
            return names[wcid]
        item = next(iter(self.projects.who_has(wcid)), None)
        return item.found.name if item is not None else ""

    def refill(self):
        sm, csm = self.table.selectionModel(), self.c_table.selectionModel()
        # by the rows the tables hold (the plan may just have been read again: new row objects)
        picked = {r.wcid for r in (self.model.row_at(i) for i in sm.selectedRows(0)) if r is not None}
        c_picked = {self.c_model.index(i.row(), 0).data(Qt.UserRole).wcid for i in csm.selectedRows(0)}
        self.model.fill(self.plan, self.made(), self.name_of)
        self.worked = self.work_out()
        self.model.set_worked(self.worked)
        self._fill_left()
        self._lay_headings()
        self.pick(picked)
        self._fill_completed(c_picked)
        self.others.refill()
        self.notes.show_plan()
        self._sync()

    def _fill_completed(self, picked=()):
        """The Completed table from the plan: the rows ticked Completed, their words the Weenies table's."""
        m = self.c_model
        m.removeRows(0, m.rowCount())
        rows = [r for r in (self.plan.weenies if self.plan is not None else []) if r.completed]
        for r in rows:
            w = self.model.words(r)
            cells = [w[WCID_C], w[NAME_C], w[KIND_C], r.group or "", r.where, YES if r.tested else NOT_YET]
            items = [QStandardItem(c) for c in cells]
            for it in items:
                it.setEditable(False)
            items[0].setData(r, Qt.UserRole)
            m.appendRow(items)
        sm = self.c_table.selectionModel()
        for i, r in enumerate(rows):
            if r.wcid in picked:
                sm.select(m.index(i, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)

    def _fill_left(self):
        """Left to do from what was worked out: a row a missing need of a made row not ticked Completed."""
        m = self.l_model
        m.removeRows(0, m.rowCount())
        rows = [r for r in (self.plan.weenies if self.plan is not None and not self.plan.broken else [])
                if not r.completed]
        self.left_rows = []
        reading = False
        for r in rows:
            w = self.worked.get(r.wcid)
            if not self.model.is_made(r) or w is None:
                continue
            if w.state == "reading":
                reading = True
                continue
            for c in w.missing:
                self.left_rows.append((r, c))
                words = self.model.words(r)
                items = [QStandardItem(x) for x in (words[WCID_C], words[NAME_C], c.need, FIXED_IN.get(c.need, ""))]
                for it in items:
                    it.setEditable(False)
                items[2].setToolTip(c.line())
                m.appendRow(items)
        unmade = [r for r in rows if not self.model.is_made(r)]
        weenies = len({id(r) for r, _c in self.left_rows})
        if reading:
            line = planfacts.READING
        elif self.left_rows:
            line = LEFT_COUNT.format(things=plural(len(self.left_rows), "thing"), weenies=plural(weenies, "weenie"))
        else:
            line = LEFT_NOTHING
        if unmade:
            line += " · " + LEFT_NOT_MADE.format(weenies=plural(len(unmade), "weenie"))
        self.left_counts.setText(line)
        self.left_unmade.setText(LEFT_UNMADE.format(rows=", ".join(_row_words(r) for r in unmade)) if unmade else "")
        self.left_unmade.setVisible(bool(unmade))
        self.left_make.setVisible(bool(unmade))

    def fix_left(self, n):
        """A Left to do row opened: its weenie, on its Emotes tab for Emotes, Quest and Event where the hand-off
        can (Outline), else as Open weenie opens it. What the opener said."""
        if not 0 <= n < len(self.left_rows):
            return ""
        row, check = self.left_rows[n]
        item = self.model.made.get(row.wcid)
        if item is None:
            return ""
        if self.handoff is None:
            return self.say(NO_OPENER)
        if check.need in OUTLINE_NEEDS and hasattr(self.handoff, "send_outline"):
            said = self.handoff.send_outline({"wcid": row.wcid, "path": item.found.path})
            if said != NO_WEENIE_TAB:
                return said
        return self.handoff.send_open_file(item.found.path)

    def _right_left(self, hit):
        if hit is None:
            return []
        self.l_table.setCurrentIndex(hit)
        return [rightclick.Row(self.l_open_act, bold=True)]

    def open_path(self, path):
        """A weenie file opened (the Inspector's "Made by" link)."""
        if self.handoff is None:
            return self.say(NO_OPENER)
        return self.handoff.send_open_file(path)

    def _lay_headings(self):
        for i in self.model.heading_rows():
            at = self.model.index(i, 0)
            self.table.setFirstColumnSpanned(i, at.parent(), True)
            self.table.setExpanded(at, self.model.tops[i][1] not in self.folded)

    def _sync(self):
        """The heading, the note, the count line and the buttons' greying, from what is in hand."""
        usable = self.plan is not None and not self.plan.broken
        self.heading.setText(HEADING.format(name=self.name) if self.name else HEADING_NONE)
        say = NO_PROJECT if not self.name else (self.plan.broken if self.plan is not None else "")
        self.note.setText(say)
        self.note.setVisible(bool(say))
        rows = self.plan.weenies if self.plan is not None else []
        made = sum(1 for r in rows if self.model.is_made(r))
        done = [r for r in rows if r.completed]
        self.c_counts.setText(COMPLETED_COUNT.format(done=len(done), weenies=plural(len(rows), "weenie"),
                                                     tested=sum(1 for r in done if r.tested)))
        self.legend.setText("   ".join(
            f'<span style="color:{dot_colour(k, self.palette()).name()}">●</span> {w}: {LEGEND[k]}'
            for k, w in LEGEND_WORDS))
        size = max(12, self.legend.fontMetrics().height())
        for eye in self.seen_legend_eyes:
            eye.setPixmap(eye_pixmap(self.palette().color(self.foregroundRole()), size,
                                     seen=eye.property("seen") == SEEN))
        self.counts.setText(" · ".join((plural(len(rows), "row"), f"{made} made",
                                             f"{len(rows) - made} to make",
                                             f"{sum(1 for r in rows if r.completed)} completed")))
        picked = self.picked()
        self.add_b.setEnabled(usable)
        self.start_b.setEnabled(usable and bool(picked))
        self.make_b.setEnabled(usable and any(not self.model.is_made(r) for r in picked))
        self.make_b.setToolTip(MAKE_TIP if self.make_b.isEnabled() or not picked else MAKE_NONE_TIP)
        self.make_all_b.setText(MAKE_ALL.format(n=len(rows) - made))
        self.make_all_b.setEnabled(usable and made < len(rows))
        self.open_b.setEnabled(usable and any(self.model.is_made(r) for r in picked))
        self.open_b.setToolTip(OPEN_TIP if self.open_b.isEnabled() or not picked else OPEN_NONE_TIP)
        one = len(picked) == 1 and self.model.is_made(picked[0]) and self.handoff is not None
        self.rename_act.setEnabled(usable and one)
        self.duplicate_act.setEnabled(usable and one)
        self.group_b.setEnabled(usable and bool(picked))
        self.group_menu.menuAction().setEnabled(usable and bool(picked))
        self.remove_b.setEnabled(usable and bool(picked))
        self.table.setEnabled(usable)
        self.c_table.setEnabled(usable)
        self.import_b.setEnabled(usable)
        self.export_b.setEnabled(usable and bool(rows))
        self.others.sync()
        marked = self.completed_picked()
        self.c_open_b.setEnabled(usable and any(self.model.is_made(r) for r in marked))
        self.c_not_b.setEnabled(usable and bool(marked))
        self._inspect()

    # ---- picking -------------------------------------------------------------------------
    def picked(self):
        """The plan rows picked, in the plan's order."""
        if self.plan is None:
            return []
        sm = self.table.selectionModel()
        rows = {id(r) for r in (self.model.row_at(i) for i in sm.selectedRows(0)) if r is not None}
        return [r for r in self.plan.weenies if id(r) in rows]

    def completed_picked(self):
        """The rows picked on the Completed tab, in the plan's order."""
        sm = self.c_table.selectionModel()
        rows = {id(self.c_model.index(i.row(), 0).data(Qt.UserRole)) for i in sm.selectedRows(0)}
        return [r for r in (self.plan.weenies if self.plan is not None else []) if id(r) in rows]

    def _completed_row(self, n):
        r = self.c_model.index(n, 0).data(Qt.UserRole)
        return [r] if r is not None else []

    def marked(self):
        """The rows the Inspector works on: those picked on the sub tab shown."""
        i = self.sub_tabs.currentIndex()
        if i == COMPLETED_I:
            return self.completed_picked()
        if i == LEFT_I:
            return self.left_picked()
        return self.picked()

    def left_picked(self):
        """The plan rows of the rows picked on Left to do, in the plan's order."""
        sm = self.l_table.selectionModel()
        ids = {id(self.left_rows[i.row()][0]) for i in sm.selectedRows(0) if i.row() < len(self.left_rows)}
        return [r for r in (self.plan.weenies if self.plan is not None else []) if id(r) in ids]

    def pick(self, wcids):
        """Pick the rows of these WCIDs, and nothing else."""
        sm = self.table.selectionModel()
        sm.clearSelection()
        first = True
        for r in self.plan.weenies if self.plan is not None else []:
            if r.wcid in wcids:
                at = self.model.index_of(r)
                flags = QItemSelectionModel.Select | QItemSelectionModel.Rows
                if first:
                    sm.setCurrentIndex(at, flags)
                    first = False
                else:
                    sm.select(at, flags)

    def _clicked(self, index):
        head = self.model.heading_at(index)
        if head is None:
            return
        group = head[1]
        if group in self.folded:
            self.folded.discard(group)
        else:
            self.folded.add(group)
        self.table.setExpanded(index, group not in self.folded)

    def _double_clicked(self, index):
        row = self.model.row_at(index)
        if row is not None and index.column() == STARTS_C:
            self.start_from([row])
        elif row is not None and self.model.is_made(row) and index.column() != NOTE_C:
            self.open_rows([row])

    # ---- the right click -----------------------------------------------------------------
    def _right_rows(self, hit):
        if hit is None:
            return [self.add_b]
        head = self.model.heading_at(hit)
        if head is not None:
            self._heading_hit = head[1]
            self.make_group_act.setEnabled(any(not self.model.is_made(r) for r in self._group_rows(head[1])))
            if head[1] is None:            # No group is no group of the plan's: nothing to rename
                return [self.make_group_act]
            self.group_up_act.setEnabled(self._group_beside(head[1], -1) is not None)
            self.group_down_act.setEnabled(self._group_beside(head[1], 1) is not None)
            return [self.rename_group_act, self.remove_group_act, None, self.group_up_act, self.group_down_act, None,
                    self.make_group_act]
        return [rightclick.Row(self.open_b, bold=True), self.start_b, rightclick.Row(self.make_b, words=MAKE_ROW),
                self.rename_act, self.duplicate_act, None, self.group_menu, None,
                rightclick.Row(self.inspector.completed_box, shown=True),
                rightclick.Row(self.inspector.tested_box, shown=True),
                None, rightclick.Row(self.remove_b, words=REMOVE_ROW)]

    def _right_completed(self, hit):
        if hit is None:
            return []
        return [rightclick.Row(self.c_open_b, bold=True), self.c_not_b]

    # ---- changing ------------------------------------------------------------------------
    def say(self, text):
        self.said = text
        if self.filemenu is not None:
            self.filemenu.say(PID, text)
        return text

    def save(self, what="a change", made=None):
        """Write the plan now; a refusal, the disk's included, is said, and the plan read again. A
        Plan.json changed from outside since it was read (Get the latest, another program) is never
        gone over: the change made here is refused, the file read again and that said. What was written is one step of
        the undo history, named `what`; Make's own (`made`, {WCID: fingerprint}) is none."""
        if self._outside():
            return self._refuse(NOT_OVER)
        try:
            self.projects.save_plan(self.name, self.plan)
        except PlanError as exc:
            self.say(str(exc))
            self.reload()
            return False
        except OSError as exc:
            return self._refuse(safewrite.why(exc, self.projects.plan_path(self.name)))
        if made is not None:
            self.history.made(self.plan.text(), made)
        else:
            self.history.push(self.plan.text(), what)
        self._light_edit()
        return True

    def _outside(self):
        """Whether Plan.json holds something other than this tab last read or wrote."""
        disk = self.projects.plan(self.name)
        return not disk.broken and self._hname == self.name and disk.text() != self.history.now()

    def _refuse(self, words):
        """A change not written: the plan as its file has it again, and why said after it."""
        self.plan = None                       # the notes being typed go nowhere: their box is set from the file
        self.reload()
        self.say(words)
        return False

    # ---- Undo and Redo -----------------------------------------------------------------------
    def _build_edit(self, services):
        self.undo_row = FileRow("Undo", self, self.undo, tip=NO_UNDO, enabled=False)
        self.redo_row = FileRow("Redo", self, self.redo, tip=NO_REDO, enabled=False)
        fileact.offer(services, PID, self.file_rows, None, self.edit_rows)

    def file_rows(self):
        return []                      # the Plan's own File rows are the shell's

    def edit_rows(self):
        """Undo (Ctrl+Z) and Redo (Ctrl+Y), lit when there is a step, their tips saying so."""
        self._light_edit(tell=False)
        return [(self.undo_row, "undo"), (self.redo_row, "redo")]

    def _light_edit(self, tell=True):
        h = self.history
        for row, can, tip, none in ((self.undo_row, h.can_undo(), UNDO_TIP, NO_UNDO),
                                    (self.redo_row, h.can_redo(), REDO_TIP, NO_REDO)):
            row.setEnabled(can)
            row.setToolTip(tip if can else none)
        if tell and self.filemenu is not None:
            self.filemenu.changed(PID)

    def _sync_history(self):
        """The history follows the plan as read: the same project and the same text as the last state, or it is
        dropped (a project switch; Plan.json changed by something other than a step here: a weenie renamed or
        renumbered carries its row, `Projects.carry_plan`), with a line when there were steps to lose."""
        h, plan = self.history, self.plan
        if plan is None or plan.broken:
            h.clear()
            self._hname = None
        elif self._hname != self.name:
            h.reset(plan.text())
            self._hname = self.name
        elif h.now() != plan.text():
            if h.steps():
                self.say(OUTSIDE)
            h.reset(plan.text())
        self._light_edit()

    def undo(self):
        return self._step(-1)

    def redo(self):
        return self._step(1)

    def _step(self, direction):
        """One step back or forward: the earlier state written to Plan.json (the only file written; no
        weenie file or any other is touched, Make's included). Whether it was done."""
        self.notes.flush()                     # what was typed is a step of its own first
        h = self.history
        if self.plan is None or self.plan.broken:
            return False
        if not (h.can_undo() if direction < 0 else h.can_redo()):
            self.say((NO_UNDO if direction < 0 else NO_REDO) + ".")
            return False
        disk = self.projects.plan(self.name)
        if disk.broken or disk.text() != h.now():       # changed under the history: never write over it
            self.reload()
            return False
        text, what, before_make = h.peek(direction)
        try:
            plan = projectplan.from_json(json.loads(text))
            plan.existed = True
            self.projects.save_plan(self.name, plan)
        except (PlanError, ValueError) as exc:
            self.say(str(exc))
            self.reload()
            return False
        except OSError as exc:
            return self._refuse(safewrite.why(exc, self.projects.plan_path(self.name)))
        h.move(direction, plan.text())
        self.plan = plan
        self.refill()
        self.say((UNDONE if direction < 0 else REDONE).format(what=what) + (MADE_STAY if before_make else ""))
        self._light_edit()
        return True

    def add_rows(self):
        if self.plan is None or self.plan.broken:
            return []
        got = self.ask_rows(self)
        if not got:
            return []
        count, kind = got
        try:
            rows = add_new(self.plan, self.projects, self.name, count, kind=kind or None)
        except (PlanError, ProjectError) as exc:
            self.say(str(exc))
            return []
        if not self.save(f"adding {plural(len(rows), 'row')}"):
            return []
        self.refill()
        self.pick({r.wcid for r in rows})
        self.say(ADDED.format(rows=plural(len(rows), "row"), wcids=_span(r.wcid for r in rows)))
        return rows

    def open_rows(self, rows):
        made = [self.model.made[r.wcid] for r in rows if self.model.is_made(r)]
        if not made:
            return ""
        if self.handoff is None:
            return self.say(NO_OPENER)
        said = ""
        for item in made:
            said = self.handoff.send_open_file(item.found.path)
        return said

    def open_picked(self):
        return self.open_rows(self.picked())

    def _made_path(self):
        """The file of the one made row picked, or None."""
        rows = self.picked()
        if len(rows) != 1 or not self.model.is_made(rows[0]) or self.handoff is None:
            return None
        return self.model.made[rows[0].wcid].found.path

    def rename_picked(self):
        """The Explorer's Rename… on the picked made row's weenie; the plan's row follows a new WCID
        (`Projects.carry_plan`, run by the Rename… itself)."""
        path = self._made_path()
        if path is None or not hasattr(self.handoff, "send_rename_weenie"):
            return ""
        return self.say(self.handoff.send_rename_weenie(path))

    def duplicate_picked(self):
        """The Explorer's Duplicate on the picked made row's weenie: the New weenie window starting from it."""
        path = self._made_path()
        if path is None or not hasattr(self.handoff, "send_new_weenie_window"):
            return ""
        return self.say(self.handoff.send_new_weenie_window(path))

    def remove_picked(self):
        rows = self.picked()
        if not rows or self.plan is None:
            return 0
        held = [r for r in rows if r.note.strip() or r.group or r.needs]
        if held:
            what = [w for w, on in (("a Note", any(r.note.strip() for r in held)),
                                    ("a Group", any(r.group for r in held)),
                                    ("ticks", any(r.needs for r in held))) if on]
            text = (REMOVE_ASK_ONE.format(what=_joined(what), rows=_row_words(rows[0])) if len(rows) == 1 else
                    REMOVE_ASK_MANY.format(n=len(held), what=_joined(what),
                                           rows="\n".join(_row_words(r) for r in rows[:10])
                                           + ("\n…" if len(rows) > 10 else "")))
            if not self.ask_remove(self, text):
                return 0
        try:
            for r in rows:
                self.plan.remove(r)
        except PlanError as exc:
            self.say(str(exc))
            return 0
        if self.save(f"taking {plural(len(rows), 'row')} out"):
            self.refill()
            self.say(REMOVED.format(rows=plural(len(rows), "row")))
        return len(rows)

    # ---- the Inspector's marks -----------------------------------------------------------
    def side(self):
        """The window's right pane while this tab is shown (`shell/frameside.py`)."""
        return self.inspector

    def _inspect(self):
        """The Inspector shows the rows picked on the sub tab shown."""
        at = self.sub_tabs.currentIndex()
        if at == OTHERS_I:
            return self.others.inspect()
        if at == NOTES_I:
            return self.inspector.show_notes()
        rows = self.marked() if self.plan is not None and not self.plan.broken else []
        self.inspector.show_rows(rows, lambda r: self.model.words(r)[KIND_C], self.name_of,
                                 self.plan.groups if self.plan is not None else [], self.model.is_made,
                                 lambda r: self.model.words(r)[NAME_C])
        seen, ended = None, None
        if len(rows) == 1:
            r = rows[0]
            seen = seen_of(self.model.is_made(r), self.worked.get(r.wcid))
            folders = self.folders()
            if folders and self.refs.kept.has_read(folders):
                ended = planfacts.ended_up(r.wcid, self.refs.kept, folders)
            elif folders:
                ended = "reading"
        self.inspector.show_facts(seen if seen in (SEEN, HIDDEN) else None, ended)

    def _change(self, rows, change, what="a change"):
        """`change(row)` on each row, then saved at once and every table read again; a refusal is said.
        `what` names the undo step. Whether it was done."""
        if not rows or self.plan is None or self.plan.broken:
            return False
        try:
            for r in rows:
                change(r)
        except PlanError as exc:
            self.say(str(exc))
            self.reload()
            return False
        if not self.save(what):
            return False
        self.refill()
        return True

    def mark_need(self, need, on):
        rows = self.marked()
        return self._change(rows, lambda r: self.plan.tick(r, need, on),
                            f"{'ticking' if on else 'unticking'} {need} on {plural(len(rows), 'row')}")

    def mark_flag(self, key, on):
        """Tested in game or Completed ("tested", "completed") on the rows picked."""
        rows = self.marked()
        return self._change(rows, lambda r: self.plan.set_fields(r, **{key: bool(on)}),
                            f"{'ticking' if on else 'unticking'} {key} on {plural(len(rows), 'row')}")

    def mark_field(self, key, text):
        """Where or Level typed in the Inspector, on every row picked."""
        if key == "level":
            text = text.strip()
        rows = self.marked()
        return self._change(rows, lambda r: self.plan.set_fields(r, **{key: text}),
                            f"changing {key} on {plural(len(rows), 'row')}")

    def mark_group(self, group):
        """The Inspector's Group list: a group, `I.NEW_GROUP` (asks for its name) or None (no group)."""
        rows = self.marked()
        if group == I.NEW_GROUP:
            self.new_group(rows)
            self._inspect()
            return
        self.set_group(group, rows)

    def not_completed(self):
        """Not completed: untick Completed on the rows picked on the Completed tab."""
        rows = self.completed_picked()
        return self._change(rows, lambda r: self.plan.set_fields(r, completed=False),
                            f"taking {plural(len(rows), 'row')} off Completed")

    # ---- Start from… and Make ---------------------------------------------------------------
    def start_picked(self):
        return self.start_from(self.picked())

    def start_from(self, rows):
        """The "Start from…" window for `rows`; its one choice written into each one's Starts from."""
        if not rows or self.plan is None or self.plan.broken:
            return False
        got = self.ask_start(self, self.projects, self.name, rows, self.name_of)
        if got is None:
            return False
        kind = getattr(got, "kind", "")
        followed = [r for r in rows if kind and r.kind != kind]      # the row's Kind follows the weenie
        try:
            for r in rows:
                self.plan.set_fields(r, starts_from=got)
                if kind:
                    self.plan.set_fields(r, kind=kind)
        except PlanError as exc:
            self.say(str(exc))
            self.reload()
            return False
        if not self.save(f"choosing what {plural(len(rows), 'row')} start{'s' if len(rows) == 1 else ''} from"):
            return False
        self.refill()
        self.say(STARTS_SET.format(rows=plural(len(rows), "row"), verb="starts" if len(rows) == 1 else "start",
                                   what=starts_words(got, self.name_of))
                 + ((KIND_BECAME if len(rows) == 1 else KIND_BECAME_MANY).format(kind=shown(kind)) if followed else ""))
        return True

    def _group_rows(self, group):
        if self.plan is None:
            return []
        if group is None:
            return [r for r in self.plan.weenies if r.group not in self.plan.groups]
        return [r for r in self.plan.weenies if r.group == group]

    def make_picked(self):
        return self.make_rows(self.picked())

    def make_all(self):
        return self.make_rows(list(self.plan.weenies) if self.plan is not None else [])

    def make_group(self, group):
        return self.make_rows(self._group_rows(group))

    def make_rows(self, rows):
        """Make the rows not made yet (`core.planmake`): the tab read again, how many were made said on the
        status line with any not made for another reason, and one warning naming the rows whose Starts from
        is not picked yet, offering Start from… for them. How many were made."""
        if self.plan is None or self.plan.broken:
            return 0
        rows = [r for r in rows if not self.model.is_made(r)]
        if not rows:
            return 0
        if self._outside():                # before any file is written: the rows may not be the plan's now
            self._refuse(NOT_OVER)
            return 0
        done = planmake.make(self.projects, self.name, rows, set(self.model.made), self.lookups)
        if done.made:          # what Make wrote, kept in the rows ("Placeholder" while the file is that); each file
            for r, _path in done.made:            # told to the scans read the plan again, so by WCID
                now = self.plan.row_of(r.wcid) if self.plan is not None else None
                if now is not None:
                    now.made_as = r.made_as
            if self.save(made={r.wcid: r.made_as for r, _p in done.made if r.made_as}):
                self.refill()
        words = ""
        if done.made or done.skipped:            # each file written was told to the scans: the tab read again (_scanned)
            words = MADE.format(weenies=plural(len(done.made), "weenie"))
            if done.skipped:
                words += " " + NOT_MADE.format(rows="; ".join(f"{_row_words(r)} ({why})" for r, why in done.skipped))
            self.say(words)
        if done.unpicked:
            names = ", ".join(_row_words(r) for r in done.unpicked)
            text = (UNPICKED_ONE if len(done.unpicked) == 1 else UNPICKED_MANY).format(rows=names)
            if self.ask_unpicked(self, text):
                keep = [self.plan.row_of(r.wcid) for r in done.unpicked]
                keep = [r for r in keep if r is not None]
                if self.start_from(keep):         # picked: the rows are made now, from what they start from
                    told = self.said
                    more = self.make_rows(keep)
                    self.say(" ".join(t for t in (words, told, self.said if self.said != told else "") if t))
                    return len(done.made) + more
        return len(done.made)

    def _fill_group_menu(self):
        m = self.group_menu
        m.clear()
        for g in (self.plan.groups if self.plan is not None else []):
            m.addAction(g).triggered.connect(lambda _c=False, g=g: self.set_group(g))
        m.addSeparator()
        m.addAction(NEW_GROUP).triggered.connect(lambda _c=False: self.new_group())
        m.addAction(NO_GROUP_ROW).triggered.connect(lambda _c=False: self.set_group(None))

    def set_group(self, group, rows=None):
        rows = self.picked() if rows is None else rows
        if not rows or self.plan is None:
            return False
        try:
            for r in rows:
                self.plan.set_fields(r, group=group)
        except PlanError as exc:
            self.say(str(exc))
            self.reload()
            return False
        if not self.save(f"putting {plural(len(rows), 'row')} in {group}" if group else
                         f"taking {plural(len(rows), 'row')} out of their group"):
            return False
        self.refill()
        words = plural(len(rows), "row")
        self.say(GROUPED.format(rows=words, group=rows[0].group) if group else UNGROUPED.format(rows=words))
        return True

    def new_group(self, rows=None):
        rows = self.picked() if rows is None else rows
        name = self.ask_text(self, NEW_GROUP_TITLE, NEW_GROUP_ASK)
        return self.set_group(name, rows) if name else False

    def rename_group(self, group):
        if group is None or self.plan is None:
            return False
        name = self.ask_text(self, RENAME_TITLE, RENAME_ASK, group)
        if not name:
            return False
        try:
            self.plan.rename_group(group, name)
        except PlanError as exc:
            self.say(str(exc))
            return False
        if group in self.folded:
            self.folded.discard(group)
            self.folded.add(name.strip())
        if self.save(f"renaming the group {group} to {name.strip()}"):
            self.refill()
            return True
        return False

    def _group_beside(self, group, step):
        """The place `group` moves to, up (-1) or down (1), or None at that end."""
        groups = self.plan.groups if self.plan is not None else []
        at = groups.index(group) + step if group in groups else -1
        return at if 0 <= at < len(groups) else None

    def move_group(self, group, step):
        """Move group up or down: past the heading next to it, one step of Undo."""
        at = self._group_beside(group, step)
        if at is None:
            return False
        try:
            self.plan.move_group(group, at)
        except PlanError as exc:
            self.say(str(exc))
            return False
        if self.save(f"moving the group {group} {'up' if step < 0 else 'down'}"):
            self.refill()
            return True
        return False

    def remove_group(self, group):
        if group is None or self.plan is None:
            return False
        try:
            self.plan.remove_group(group)
        except PlanError as exc:
            self.say(str(exc))
            return False
        self.folded.discard(group)
        if self.save(f"taking the group {group} away"):
            self.refill()
            self.say(GROUP_GONE.format(group=group))
            return True
        return False

    def _edited(self, row, column, value):
        """A cell typed in (`PlanModel.setData`): the plan's rule applied and saved, or said why not."""
        value = "" if value is None else str(value)
        try:
            if column == WCID_C:
                if not self._free_wcid(row, value):
                    return False
                self.plan.set_wcid(row, value, made=set(self.model.made))
            elif column == NAME_C:
                self.plan.set_fields(row, name=value)
            elif column == KIND_C:
                self.plan.set_fields(row, kind=kind_name(value) if value else "")
            elif column == NOTE_C:
                self.plan.set_fields(row, note=value)
            else:
                return False
        except PlanError as exc:
            self.say(str(exc))
            return False
        words = {WCID_C: "WCID", NAME_C: "Name", KIND_C: "Kind", NOTE_C: "Note"}[column]
        if not self.save(f"typing the {words} of {row.name or 'WCID ' + str(row.wcid)}"):
            return False
        self.model.redo(row, self.name_of)
        self._sync()
        return True

    def _other_group(self, group):
        """The Inspector's Group list on the Other things tab."""
        if group == I.NEW_GROUP:
            self.others.new_group()
            self._inspect()
            return
        self.others.set_group(group)

    # ---- CSV ----------------------------------------------------------------------------------
    def export_csv(self, which):
        """Export CSV…: this tab's table, every row, to a file he picks. The path written, or None."""
        if self.plan is None or self.plan.broken:
            return None
        if which == "others":
            table, what = plancsv.other_rows(self.plan.others), "other things"
        else:
            table = plancsv.weenie_rows(self.plan.weenies, lambda r: (self.model.words(r)[NAME_C], self.model.words(r)[KIND_C]))
            what = "weenies"
        path = self.pick_save(self, csvtab.file_name(self.name, what))
        if not path:
            return None
        try:
            plancsv.write(path, table)
        except OSError as exc:
            self.say(f"The CSV was not written: {exc.strerror or exc}.")
            return None
        self.say(f"Wrote {plural(len(table) - 1, 'row')} to {os.path.basename(path)}.")
        return path

    def import_csv(self, which):
        """Import CSV…: a file he picks, what it would do shown first (rows added, rows changed, every line it
        cannot take with its number and why), nothing changed until he confirms; then only the lines it can take
        go in. Whether anything was changed."""
        if self.plan is None or self.plan.broken:
            return False
        start = os.path.dirname(getattr(self, "last_csv", "") or "") or ""
        path = self.pick_open(self, start)
        if not path:
            return False
        self.last_csv = path
        try:
            with open(path, "rb") as fh:
                text = plancsv.decode(fh.read())
        except OSError as exc:
            self.say(f"The CSV was not read: {exc.strerror or exc}.")
            return False
        if which == "others":
            def run(plan):
                return plancsv.run_others(plan, text)
            noun = "row"
        else:
            made = set(self.model.made)

            def run(plan):
                return plancsv.run_weenies(plan, text, made, self._taken_why)
            noun = "row"
        res = plancsv.preview(self.plan, run)
        can = not res.refused and bool(res.adds or res.changes)
        lines = res.lines(noun)
        if not can and not res.refused:
            lines.insert(1, "Nothing in it would add or change a row.")
        went = self.ask_import(self, path, lines, can)
        if not (can and went):
            self.say(res.refused or "Nothing was imported.")
            return False
        done = run(self.plan)
        if not self.save(f"importing {os.path.basename(path)}"):
            return False
        self.refill()
        words = f"Imported {os.path.basename(path)}: added {plural(done.adds, 'row')}, changed {done.changes}"
        if done.problems:
            words += f", {plural(len(done.problems), 'line')} not taken"
        self.say(words + ".")
        return True

    def _taken_why(self, wcid):
        """A sentence when a file of any project, or another project's plan, has this WCID; else ''."""
        item = next((i for i in self.projects.who_has(wcid) if not getattr(i, "reference", False)), None)
        if item is not None:
            return TAKEN_FILE.format(wcid=wcid, file=os.path.basename(item.found.path))
        held = self.projects.planned_by(wcid)
        if held is not None and held[0] != self.name:
            return TAKEN_PLAN.format(wcid=wcid, project=held[0])
        return ""

    def _free_wcid(self, row, value):
        """a WCID typed onto a row must be one no file and no other plan has."""
        try:
            wcid = int(str(value).strip().replace(",", ""))
        except ValueError:
            return True                        # the plan's own rule says what is wrong with it
        if wcid == row.wcid:
            return True
        why = self._taken_why(wcid)
        if why:
            self.say(why)
            return False
        return True
