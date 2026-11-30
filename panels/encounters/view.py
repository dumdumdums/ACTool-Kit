"""The Encounters panel: a folder of weenies read as one encounter.

All the logic is in `core/encounter/` (the model, the wiring check, the levers);
this is the window on it.

* Left, the spawn tree: each root (a generator nothing in the folder spawns) and
  what it spawns, with how many, the event it follows, what it hears and what it
  sends; then the weenies nothing here spawns (levers, mostly).
* Right, in pages: Details of the weenie picked, Signals, Events, Problems (the
  wiring check, and a note for each placeholder still to make), Levers (the lever
  maker), and Build (`build.py`: an encounter built node by node as boxes joined
  by lines, over a draft of new and changed weenies). While a draft is open,
  every page shows the folder with the draft applied, and the tree marks what is
  new or changed. The tab row runs across the panel's whole width and never moves
  (`_Tabs`); under it the folder pages sit beside the tree list, and the Complex
  Encounter page has the whole width to itself, as another layer of one stack. The
  tree list is not filled while that page is shown: its canvas is the tree there,
  and the list is filled again only when next shown.
  **The panel opens on the Quest builder page**, every time: no page is remembered between runs.

**Where the work happens.** Reading the folder runs on a worker thread (`_Reader`,
posted to a named slot with `QMetaObject.invokeMethod`: a plain call would run on
the thread drawing the window). The window gets the finished Encounter and fills
the tree and tables from it; a table's `data()` only returns what it holds, every
row with a fixed size hint. Making a lever's SQL is small and done when asked.

**Nothing is fixed for him.** Problems are listed; the only things that write are
File ▸ "Generate the test levers" on the Levers page, after he has seen every file with its whole
path and said yes, never replacing a file that is there but the stop-all lever's own
when he chooses "One lever to stop all events", and "Write the files…" on the Build
page, after he has seen every file and said yes. "Open in the Weenie panel" goes through the handoff.

Every question the user is asked goes through one of five methods (`ask_folder`,
`ask_yes`, `ask_text`, `ask_choice`, `ask_lever_fill`), so a test can replace them.
"""
import os
import threading

from PySide6.QtCore import (QAbstractTableModel, QMetaObject, QModelIndex, QObject, QSize, Qt,
                            QThread, Signal, Slot)
from PySide6.QtGui import QAction, QBrush, QColor, QCursor, QFont, QFontMetrics, QPalette, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QInputDialog, QLabel, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSplitter, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
                               QTableView, QTabBar, QTreeView,
                               QVBoxLayout, QWidget)

from core.fileact import RELOAD, FileRow, changed, offer
from core import baseace as baseace_mod, places as places_mod, projectfolders, rightclick, settings, sqlcolour, weenielist
from core import projects as pj
from core.encounter import quests as eq
from core.encounter import levers as lv
from core.encounter import model as em
from core.encounter import wiring
from core.projects import LEVERS, NO_PROJECT
from core.weenie.index import names_said
from core.weenie.sqlread import SqlParseError
from core.elidedlines import LinesLabel
from core.roomy import Flow, Stack, loose, narrow

from .build import Builder
from .patterns import PATTERNS_TAB, PatternPage
from .quests import QUESTS_TAB, QuestPage

K = "panel.encounters."
BUILD_TAB, LEVERS_TAB = "Complex Encounter", "Test levers"
WHOLE = Qt.UserRole + 7             # a list row's first item: the whole row in words (`row_words`)
SIDE_MOST = 0.4                     # the most of the width the list is widened to for its names
TREE_WHOLE_HINT = "Select a row: all of it is shown here."


FACTS = Qt.UserRole + 8             # a list row's first item: its facts in one short line (`facts_line`), "" for none
ROW2_LEAST = 38                     # the least height of a row with a line of facts under its name


def two_lines(metrics):
    """The height of a row that holds a name and a line of facts in a font of these metrics."""
    return max(ROW2_LEAST, 2 * metrics.lineSpacing() + 6)


def facts_line(how, event, hears, sends):
    """A row's other facts in one short line for under its name: only those it has,
    in the columns' order, "" for none. `hears` and `sends` are the words to show, shortened
    already; the whole of them is on hover and in the box under the list."""
    bits = [how] if how else []
    for words, value in (("event", event), ("hears", hears), ("sends", sends)):
        if value:
            bits.append(f"{words} {value}")
    return " \u00b7 ".join(bits)


class _TwoLines(QStyledItemDelegate):
    """Draws a row of the list: its name and, under it, dimmer, its line of facts."""

    def sizeHint(self, option, index):
        return index.data(Qt.SizeHintRole) or ROW

    def paint(self, painter, option, index):
        facts = index.data(FACTS)
        if not facts:
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        name, opt.text = opt.text, ""
        style = opt.widget.style() if opt.widget is not None else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)   # the row's ground and selection
        chosen = bool(opt.state & QStyle.State_Selected)
        pal = opt.palette
        r = opt.rect.adjusted(4, 1, -2, -1)
        half = r.height() // 2
        painter.save()
        try:
            painter.setFont(opt.font)
            painter.setPen(pal.color(QPalette.HighlightedText if chosen else QPalette.Text))
            painter.drawText(r.x(), r.y(), r.width(), half, Qt.AlignLeft | Qt.AlignVCenter,
                             opt.fontMetrics.elidedText(name, Qt.ElideRight, r.width()))
            base = QFont(opt.widget.font() if opt.widget is not None else opt.font)
            painter.setFont(base)
            painter.setPen(pal.color(QPalette.HighlightedText if chosen else QPalette.PlaceholderText))
            painter.drawText(r.x(), r.y() + half, r.width(), r.height() - half, Qt.AlignLeft | Qt.AlignVCenter,
                             QFontMetrics(base).elidedText(facts, Qt.ElideRight, r.width()))
        finally:
            painter.restore()


def row_words(label, how, event, hears, sends):
    """A row of the list on the left in whole words, a line a fact, empty ones left out."""
    lines = [label.strip()]
    for words, value in (("How many", how), ("Event", event), ("Hears", ", ".join(hears)),
                         ("Sends", ", ".join(sends))):
        if value:
            lines.append(f"{words}: {value}")
    return "\n".join(lines)
LEVERS_BUTTON = "Generate Test Levers for Project"
LEVERS_WRITE = "Generate the test levers"     # Test levers' row of File
# a right click on a row of Events or Signals (R85, R86): the proposals' words
LEVER_FOR_EVENT = LEVERS_BUTTON + " (for this event)"
LEVER_FOR_SIGNAL = LEVERS_BUTTON + " (for this signal)"
# rows of File while a page of the folder is shown
OPEN_FOLDER, OPEN_PROJECT = "Open folder\u2026", "Open the current project's folders"
ROW = QSize(120, 22)
LIST_MOST = 30              # lines of files a question lists; the tab lists all
WIDE_ROWS = 2000            # rows measured for a column that fits its names
HIGHLIGHT = QColor(255, 214, 102)

# the Levers page's "One lever for" choices; the three "new" ones and the stop-all lever his
TYPED, EVERY_SIGNAL, EVERY_EVENT = "the names typed", "every signal in the folder", "every event in the folder"
NEW_SIGNAL, NEW_EVENT, STOP_ALL = "every new signal", "every new event", "one lever to stop all events"
FOR_CHOICES = (TYPED, EVERY_SIGNAL, NEW_SIGNAL, EVERY_EVENT, NEW_EVENT, STOP_ALL)
FOR_TIPS = {
    TYPED: "A lever for each name typed under Names.",
    EVERY_SIGNAL: "A lever for each signal the folder's weenies send or listen for.",
    NEW_SIGNAL: "A lever for each signal in the project folder that no lever there sends yet.",
    EVERY_EVENT: "A lever for each event the folder's weenies start, stop, ask about or follow.",
    NEW_EVENT: "A lever for each event in the project folder that has no lever doing the action chosen below "
               "(starting it, or stopping it). The stop-all lever does not count.",
    STOP_ALL: "One lever that stops every event in the project folder. Made if the folder has none; if it has "
              "one, only the events it does not stop yet are added to it.",
}
# what "When used, it will" offers for each choice, its default first
KINDS_FOR = {TYPED: (lv.SIGNAL, lv.START, lv.STOP, lv.STOP_SEVERAL),
             EVERY_SIGNAL: (lv.SIGNAL,), NEW_SIGNAL: (lv.SIGNAL,),
             EVERY_EVENT: (lv.START, lv.STOP, lv.STOP_SEVERAL), NEW_EVENT: (lv.START, lv.STOP),
             STOP_ALL: (lv.STOP_SEVERAL,)}
KIND_GREYED = "Choose what the lever is for under \"One lever for\" first."
KIND_TIP = ("What using the lever does: its Use emote sends a signal (LocalSignal), starts an event "
            "(StartEvent) or stops one (StopEvent).")


class Rows(QAbstractTableModel):
    """A table of ready-made rows; `keys` holds what each row stands for."""

    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.headers = list(headers)
        self.rows, self.keys = [], []
        self.tips = None

    def set_rows(self, rows, keys, tips=None):
        """`tips`: a hover for each row where it is not the cell's own words (the ACE words of a
        problem said plainly), else None."""
        self.beginResetModel()
        self.rows, self.keys = [tuple(r) for r in rows], list(keys)
        self.tips = list(tips) if tips is not None else None
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.ToolTipRole and self.tips is not None and self.tips[index.row()]:
            return self.tips[index.row()]
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return self.rows[index.row()][index.column()]
        if role == Qt.SizeHintRole:
            return ROW
        return None


def others_said(others):
    """The kinds of the files that are not weenies, once each, for the top line:
    "quests, treasure tables"."""
    return ", ".join(sorted({w for _p, kind in others for w in kind.split(", ")}))


def _table(model, whole=()):
    """A table of the model. The columns in `whole` are as wide as their names need (so a pane
    dragged wider shows them whole, and a narrower one scrolls); the last takes what is left."""
    view = QTableView()
    view.setModel(model)
    view.setSelectionBehavior(QAbstractItemView.SelectRows)
    view.setSelectionMode(QAbstractItemView.SingleSelection)
    view.setEditTriggers(QAbstractItemView.NoEditTriggers)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(ROW.height())
    view.horizontalHeader().setStretchLastSection(True)
    if whole:
        # the model answers every size with a fixed ROW (width 120), so "resize to contents" would give 120:
        # the width is measured here, from the words, each time the rows change (the user may still drag it)
        def fit_columns():
            fm, pad = view.fontMetrics(), 2 * view.style().pixelMetric(QStyle.PM_FocusFrameHMargin) + 14
            for col in whole:
                head = model.headerData(col, Qt.Horizontal) or ""
                widest = max([fm.horizontalAdvance(str(head)) + 12]
                             + [fm.horizontalAdvance(str(r[col])) for r in model.rows[:WIDE_ROWS]])
                view.setColumnWidth(col, widest + pad)
        model.modelReset.connect(fit_columns)
        fit_columns()
    view.setWordWrap(False)
    view.setTextElideMode(Qt.ElideRight)
    return view


class _Reader(QObject):
    """Reads the folders when asked. Touches no widget: results cross to the GUI
    thread as queued signals."""
    progress = Signal(int, int)
    done = Signal(object)
    shelved = Signal(object)
    quests_read = Signal(int, object)

    def __init__(self):
        super().__init__()
        self.folders = []
        self.cancel = False
        self.stock = {}
        self.quest_job = None               # (token, weenie folders, quest folders) for the quest builder
        self.quest_cancel = False
        self.quest_idle = threading.Event()   # set while no quest read is under way
        self.quest_idle.set()

    @Slot()
    def read_quests(self):
        """The quest builder's project (`core.encounter.quests.read_project`), with
        Base ACE's library for names and copies. `quest_idle` is clear while it reads,
        so a save can wait for it to let go of every file first."""
        token, folders, qfolders = self.quest_job
        try:
            got = eq.read_project(folders, qfolders, lib=baseace_mod.library(),
                                  should_stop=lambda: self.quest_cancel)
        except Exception as err:            # a folder that vanished mid-read, say
            got = eq.Reading(unread=[("", str(err))])
        finally:
            self.quest_idle.set()
        self.quests_read.emit(token, got)

    @Slot()
    def shelve(self):
        """Base ACE's weenies with their kinds, for the Add window's lists
        (`core.weenielist.base_rows`): about 1.6s for the whole library the first time,
        then read back from the cache folder (0.06 s), so a folder read asked for after it
        on this thread no longer waits the 1.6 s on every opening."""
        try:
            rows = weenielist.base_rows(self.stock, should_stop=lambda: self.cancel,
                                        cache_root=settings.cache_dir("encounters"))
        except Exception:                   # a library that will not read: the names alone, found under All
            rows = sorted((int(w), str(n), "", weenielist.BASE) for w, n in self.stock.items())
        self.shelved.emit(rows)

    @Slot()
    def read(self):
        folders = list(self.folders)
        try:
            got = em.read_folder(folders, on_progress=lambda d, t: self.progress.emit(d, t),
                                 should_stop=lambda: self.cancel,
                                 cache_root=settings.cache_dir("encounters"))
        except Exception as err:            # a folder that vanished mid-read, say
            got = em.Encounter(folders, complete=False)
            got.unread.append(("", str(err)))
        self.done.emit(got)


def _short(names, most=3):
    names = list(dict.fromkeys(names))
    if len(names) <= most:
        return ", ".join(names)
    return ", ".join(names[:most]) + f" +{len(names) - most}"


class _Tabs(QTabBar):
    """The panel's one row of tabs. It holds no pages: each tab names a page, and the
    panel (`on_show`) says where that page is shown. It answers what a QTabWidget
    does (`addTab(page, label)`, `setCurrentWidget`, `currentWidget`, `indexOf`,
    `currentChanged`), so the panel and its suites are as they were, but it sits
    across the panel's whole width above everything the pages are shown in, so it
    stays where it is when the page changes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setExpanding(False)
        self.on_show = None
        self._pages = []                  # the pages, in tab order
        self.currentChanged.connect(self._changed)

    def addTab(self, page, label):
        self._pages.append(page)
        return super().addTab(label)

    def indexOf(self, page):
        return self._pages.index(page) if page in self._pages else -1

    def currentWidget(self):
        i = self.currentIndex()
        return self._pages[i] if 0 <= i < len(self._pages) else None

    def setCurrentWidget(self, page):
        self.setCurrentIndex(self.indexOf(page))

    def _changed(self, index):
        if self.on_show is not None and 0 <= index < len(self._pages):
            self.on_show(self._pages[index])


class EncountersPanel(QWidget):
    def __init__(self, services):
        super().__init__()
        self.handoff = services.get("handoff")
        self.projects = services.get("projects")
        self.baseace = services.get("baseace")     # base ACE's weenie folders: what a copy is made from
        # the portal dat, for the Patterns page's touch shapes: the Folders menu's (core/places.py)
        self.places = services.get("places") or places_mod.Places(self.baseace)
        lookups = services.get("lookups")
        self.lookups = lookups
        self.stock = getattr(lookups, "weenie_names", {}) or {}
        self._rebasing = False              # the folders are read again under an open draft (`catch_up`)
        self.enc = None                     # what is shown: the folder, with the draft if one is open
        self.base = None                    # the folder as read
        self.findings = []
        self.items = {}                     # wcid -> [QStandardItem] (column 0) in the tree
        self.lit = []                       # the items highlighted now
        self._listed = None                 # the encounter the tree list was filled from
        self.plan = None                    # the levers previewed
        self.said = ""
        self.folders = []
        self._thread = self._reader = self._live = None   # _live: the reader whose word is taken
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)   # a window closed, or a suite ended: no thread left running
        self._busy = False
        self.weenies = None                 # base ACE's weenies with their kinds, once the reader has them
        self._shelving = False
        self._telling = None                # while this panel tells of its own save: which page wrote it
        self.stale = False                  # a folder read here changed since (`_folder_told`)
        self.follow_due = False             # the current project changed and its folders are not read yet (`follow_project`)
        self.following = False              # the read under way is the new project's (the Build page's label says so)
        self._restart = False               # the read under way is for a project no longer current: drop it, read again
        self._lstart_auto = ""              # the first WCID the lever form was given by itself
        self._lfolder = ""                  # a folder for the levers picked by hand ("Another folder…")
        self._lever_extra = []              # levers written since the folder was read, read back
        self._lever_set = None              # (One lever for, Names) as a right click last set them
        if self.projects is not None:
            self.projects.listen(self._project_changed)     # before the Build page's: it names what this has read

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        bar = QWidget()
        flow = Flow(bar)
        self.buttons = {}
        # Open folder…, the current project's folders and Reload from disk are rows of File
        # while a page of the folder is shown; "Build…" is gone (his)
        for key, label, tip, slot in (
                ("folder", OPEN_FOLDER, "Read every weenie and event file under a folder", self.choose_folder),
                ("project", OPEN_PROJECT, "Read every folder of the current project (the Project menu's)",
                 self.read_project),
                ("again", RELOAD, "Read the same folders again, and the Quest builder's project with them",
                 self.read_again)):
            self.buttons[key] = FileRow(label, self, slot, tip=tip, section="open")
        for key, label, tip, slot in (
                ("open", "Open in the Weenie panel", "Open the picked weenie in the Weenie panel",
                 self.open_in_weenie_panel),
                ("levers", LEVERS_BUTTON, "Make test levers for a signal or an event, or for every "
                 "signal in the folder", self.show_levers)):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            flow.addWidget(b)
            self.buttons[key] = b
        outer.addWidget(bar)
        # two whole lines at most, then "…", the whole text in its tooltip (core/elidedlines.py)
        self.status = LinesLabel("Choose a folder of weenies to read it as one encounter.", 2)
        outer.addWidget(self.status)
        # where ACE's own weenies come from, always shown: the library or a Base ACE folder
        self.base_line = loose(QLabel(""))
        self.base_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        outer.addWidget(self.base_line)
        self._base_changed()
        if self.baseace is not None:
            self.baseace.listen(self._base_changed)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.hide()
        outer.addWidget(self.progress)

        below = QVBoxLayout()               # the tab row and what it shows, touching as a tab widget's do
        below.setSpacing(0)
        outer.addLayout(below, 1)
        self.pages = _Tabs()
        below.addWidget(self.pages)
        self.stack = Stack()                # layer 0: the tree list and the folder pages; 1: Complex Encounter
        below.addWidget(self.stack, 1)
        self.split = QSplitter(Qt.Horizontal)
        self.folder_pages = Stack()
        self.tmodel = QStandardItemModel(0, 5, self)
        self.tmodel.setHorizontalHeaderLabels(["Weenie", "How many", "Event", "Hears", "Sends"])
        self.tree = QTreeView()
        self.tree.setModel(self.tmodel)
        # a right click on the weenie tree: Open in the Weenie panel on a row, Reload from disk
        # (File's row, with its key) on a row or empty space (core/rightclick.py)
        # a lever's row also offers the events and signals it works
        self._jump_acts = {}
        rightclick.attach(self.tree, lambda hit: ([self.buttons["open"]] if hit is not None else [])
                          + self._lever_jumps(hit)
                          + rightclick.from_rows(self.file_rows, self.buttons["again"]))
        # one narrow column: each row's other facts are a dim line under its name, so the list
        # needs no sideways scroll. The model keeps its five columns; four are not shown.
        self.tree.setItemDelegateForColumn(0, _TwoLines(self.tree))
        # two lines of the list's own font, however tall the system draws it
        self.row2 = QSize(ROW.width(), two_lines(self.tree.fontMetrics()))
        for col in range(1, 5):
            self.tree.setColumnHidden(col, True)
        self.tree.header().setStretchLastSection(False)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tree.selectionModel().currentChanged.connect(lambda cur, _p: self._tree_picked(cur))
        # the list and, under it, the selected row in whole words: the list is a narrow side
        # pane, and its five columns do not fit in it
        self.tree_whole = QPlainTextEdit()
        self.tree_whole.setReadOnly(True)
        self.tree_whole.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.tree_whole.setPlaceholderText(TREE_WHOLE_HINT)
        self.tree_whole.setFixedHeight(self.tree_whole.fontMetrics().lineSpacing() * 6 + 12)
        self.tree_whole.setToolTip("Everything the list says of the row selected, whatever its width cuts off")
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.tree, 1)
        sl.addWidget(self.tree_whole)
        self.split.addWidget(side)

        self._beside = []               # (label, page) of the pages shown beside the tree list
        # details
        page = QWidget()
        pl = QVBoxLayout(page)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.details.setPlaceholderText("Pick a box to see its details")
        pl.addWidget(self.details)
        self._folder_tab(page, "Details")
        # signals
        page = QWidget()
        pl = QVBoxLayout(page)
        self.smodel = Rows(["Signal", "Sent by", "Heard by"])
        self.sview = _table(self.smodel)
        self.sview.selectionModel().currentChanged.connect(lambda cur, _p: self._signal_picked(cur))
        # a right click on a signal: a test lever for it (R86; core/rightclick.py); empty space, no menu
        self.lever_for_signal = QAction(LEVER_FOR_SIGNAL, self)
        self.lever_for_signal.triggered.connect(lambda _c=False: self.lever_for_row(self.sview, lv.SIGNAL))
        rightclick.attach(self.sview, lambda hit: self._lever_row(self.sview, lv.SIGNAL, hit))
        pl.addWidget(self.sview)
        self._folder_tab(page, "Signals")
        # events
        page = QWidget()
        pl = QVBoxLayout(page)
        self.emodel = Rows(["Event", "Started by", "Stopped by", "Generators following it",
                            "Asked by", "Event file"])
        self.eview = _table(self.emodel)
        self.eview.selectionModel().currentChanged.connect(lambda cur, _p: self._event_picked(cur))
        # a right click on an event: a test lever for it (R85)
        self.lever_for_event = QAction(LEVER_FOR_EVENT, self)
        self.lever_for_event.triggered.connect(lambda _c=False: self.lever_for_row(self.eview, lv.START))
        rightclick.attach(self.eview, lambda hit: self._lever_row(self.eview, lv.START, hit))
        pl.addWidget(self.eview)
        self._folder_tab(page, "Events")
        # problems
        page = QWidget()
        pl = QVBoxLayout(page)
        # notes (facts that are often meant) are hidden until ticked, remembered
        self.show_notes = QCheckBox("Show notes")
        self.show_notes.setToolTip("Notes are facts that are often meant (a generator that waits to be told, "
                                   "rows that only fill when others are gone). Errors and warnings are always shown.")
        self.show_notes.setChecked(bool(settings.load_value(K + "show notes", False, cast=bool)))
        self.show_notes.toggled.connect(self._notes_toggled)
        pl.addWidget(self.show_notes)
        self.pmodel = Rows(["Level", "Kind", "What"])
        self.pview = _table(self.pmodel, whole=(0, 1))   # Level and Kind whole ("signal nobody here hears")
        self.pview.doubleClicked.connect(self._problem_opened)
        rightclick.attach(self.pview, self._problem_rows)
        self.pview.selectionModel().currentChanged.connect(lambda cur, _p: self._problem_picked(cur))
        pl.addWidget(self.pview)
        self._folder_tab(page, "Problems")
        # levers
        self.lever_page = self._lever_page()
        self._folder_tab(self.lever_page, LEVERS_TAB)
        self.builder = Builder(self, Rows, _table)
        self.quests = QuestPage(self, Rows, _table)
        self.patterns = PatternPage(self)
        # the row of tabs, left to right: the three builders, then the folder's
        # pages. Test levers, which he did not name, is last.
        beside = dict(self._beside)
        for label, tab_page in ((QUESTS_TAB, self.quests), (BUILD_TAB, self.builder), (PATTERNS_TAB, self.patterns),
                                ("Events", beside["Events"]), ("Signals", beside["Signals"]),
                                ("Problems", beside["Problems"]), ("Details", beside["Details"]),
                                (LEVERS_TAB, beside[LEVERS_TAB])):
            self.pages.addTab(tab_page, label)
        # closing the window asks about the draft with every panel's work (core/unsaved.py)
        if services.get("unsaved") is not None:
            services["unsaved"].register("Encounters", self.unsaved_work, self.save_unsaved,
                                         self.discard_unsaved)
        # File's rows follow the page shown (core/filemenu.py)
        self._lever_tab = beside[LEVERS_TAB]
        offer(services, "encounters", self.file_rows, self.unsaved_work, self.edit_rows)
        self.split.addWidget(self.folder_pages)
        self.split.setStretchFactor(1, 1)
        self.stack.addWidget(self.split)
        self.stack.addWidget(self.builder)
        self.stack.addWidget(self.quests)
        self.stack.addWidget(self.patterns)
        self.pages.on_show = self._show_page
        self.pages.currentChanged.connect(lambda *_: self._page_changed())
        self.pages.currentChanged.connect(lambda *_: changed(services, "encounters"))
        # the panel opens on the Quest builder: it is the first tab, so the row
        # shows it already, and only its layer needs showing (its read starts when shown)
        self._show_page(self.quests)                    # the Quest builder's layer at the start
        settings.restore_splitter(self.split, K + "split")
        self.split.splitterMoved.connect(lambda *_: settings.keep_splitter(self.split, K + "split"))

        last = settings.load_value(K + "folders", [])
        if isinstance(last, str):
            last = [last]
        last = [f for f in (last or []) if f and os.path.isdir(f)]
        if last:
            self.read(last)
        if self.projects is not None and hasattr(self.projects, "watch_scans"):
            self.projects.watch_scans(self._folder_told)    # a save in any panel (`Projects.wrote`)

    # ---- the questions put to the user ------------------------------------
    def ask_folder(self, title, start=""):
        path = QFileDialog.getExistingDirectory(self, title, start)
        return path or None

    def ask_yes(self, question):
        return QMessageBox.question(self, "Encounters", question) == QMessageBox.Yes

    def ask_text(self, title, default=""):
        text, ok = QInputDialog.getText(self, "Encounters", title, text=default)
        return text.strip() if ok and text.strip() else None

    def ask_clash(self, question):
        """A new weenie's WCID is taken since: "write" as it is, "renumber" (the draft's clashing
        weenies take the next free numbers, rows and all), or None for Cancel."""
        m = QMessageBox(QMessageBox.Question, "Encounters", question, parent=self)
        re = m.addButton("Renumber the draft", QMessageBox.AcceptRole)
        w = m.addButton("Write as it is", QMessageBox.DestructiveRole)
        m.addButton(QMessageBox.Cancel)
        m.setDefaultButton(re)
        m.exec()
        got = m.clickedButton()
        return "renumber" if got is re else "write" if got is w else None

    def ask_place_save(self, question, save_words):
        """Before "Place in the Landblock editor…" with work not written: True to write it
        first (`save_words` on the button), False for Cancel."""
        m = QMessageBox(QMessageBox.Question, "Encounters", question, parent=self)
        yes = m.addButton(save_words, QMessageBox.AcceptRole)
        m.setDefaultButton(yes)
        m.addButton(QMessageBox.Cancel)
        m.exec()
        return m.clickedButton() is yes

    def ask_lever_fill(self, question, add, replace):
        """A right click's lever would replace what the Test levers form holds: "add"
        (`add` is the Add button's words, or None when adding means nothing),
        "replace" (`replace`, its button's words), or None for Cancel."""
        m = QMessageBox(QMessageBox.Question, "Encounters", question, parent=self)
        a = m.addButton(add, QMessageBox.AcceptRole) if add else None
        r = m.addButton(replace, QMessageBox.DestructiveRole)
        c = m.addButton(QMessageBox.Cancel)
        m.setDefaultButton(c)
        m.exec()
        got = m.clickedButton()
        return "add" if a is not None and got is a else "replace" if got is r else None

    def ask_choice(self, title, options):
        """Which of these: a menu at the pointer. The index picked, or None."""
        menu = QMenu(self)
        head = menu.addAction(title)
        head.setEnabled(False)
        menu.addSeparator()
        acts = [menu.addAction(text) for text in options]
        got = menu.exec(QCursor.pos())
        return acts.index(got) if got in acts else None

    def _base_changed(self):
        """Say where Base ACE's weenies are read from (the built-in library, or the
        Base ACE folder set in Folders \u25b8 Other folders). The whole line is the tooltip:
        a folder's path can be longer than the panel is wide."""
        if self.baseace is None:
            text = "Base ACE: not available here"
        else:
            said = self.baseace.said(baseace_mod.WEENIES)
            text = "Base ACE" + said[len("Base ACE"):] if said.startswith("Base ACE") else said
        self.base_line.setText(text)
        self.base_line.setToolTip(text)

    def say(self, text):
        self.said = text
        self.status.setText(text)

    # ---- reading -----------------------------------------------------------
    def choose_folder(self):
        start = self.folders[0] if self.folders else ""
        folder = self.ask_folder("Folder of the encounter's weenies", start)
        if folder:
            self.read([folder])

    def read_again(self):
        """File ▸ Reload from disk: the folders read here, and the Quest builder's project with them -
        one press for the whole panel."""
        if self.quests.reading is not None or self.quests.isVisible():
            self.quests.stale = True
            self.quests.catch_up()
        if not self.folders:
            return self.say("Choose a folder first.")
        self.read(self.folders)

    # ---- saves, here and in other panels ------------------------------------------------
    def tell_saved(self, paths, by=None):
        """Tell the project scans of files this panel wrote (`Projects.wrote`, the one door
        every panel's saves go through). `by` is the page that wrote them and reads them
        again itself ("build" or "quests"): it is not sent to read them a second time."""
        if self.projects is None or not paths:
            return
        self._telling = by or "levers"
        try:
            self.projects.wrote(*paths)
        finally:
            self._telling = None

    def reread(self, name):
        """Read a project's folders from disk now, before this panel writes under numbers it
        worked out earlier (`Projects.reread`), with no read started on the reader's thread
        because of it: that thread could hold a file the write is about to replace."""
        if self.projects is None or not hasattr(self.projects, "reread"):
            return []
        self._telling = "all"
        try:
            return self.projects.reread(name)
        finally:
            self._telling = None

    def _folder_told(self, scan):
        """A folder was told of a save (any panel's) or read again: where it is, holds or lies
        inside a folder read here, the lists follow - the folders read again now if the panel
        is shown, else when it is next shown, and never over a draft (its lists follow once it
        is written or discarded); the Quest builder reads its project again the same way."""
        if self._telling == "all":
            return                          # its own read before writing: nothing new to follow
        if self._telling != "quests":
            self.quests.folder_told(scan)
        if self._telling == "build" or not any(_overlaps(scan.folder, f) for f in self.folders):
            return
        self.stale = True
        self.catch_up()

    def catch_up(self):
        """Read the folders again when they changed since they were read, the panel is shown,
        nothing is being read and no draft is open. What the Complex Encounter page shows
        stays as it was (a blank page stays blank)."""
        if self.follow_due and not self._busy and self.isVisible() and self.builder.draft is None:
            self.follow_project()           # the project changed while hidden, or under a draft since gone
            return
        if not self.stale or not self.folders or self._busy or not self.isVisible():
            return
        if self.builder.draft is not None:
            # a draft stays: the folders are read again under it, so what it listens for, sends and
            # hears is checked against the whole project as it is now (a set another page just wrote)
            self._rebasing = True
            self._start_read(self.folders)
            return
        blank = self.builder.blank
        if self.read(self.folders):
            self.builder.blank = blank

    def showEvent(self, event):
        super().showEvent(event)
        self.catch_up()

    def read_project(self):
        """Read every folder of the current project, the Project menu's."""
        name = self.projects.current() if self.projects is not None else None
        if not name:
            return self.say(NO_PROJECT + " to read its folders.")
        folders = list(self.projects.registry.get(name).folders)
        if not folders:
            return self.say(f"The project \"{name}\" has no folders yet.")
        self.read(folders)

    def _ensure_worker(self):
        if self._thread is not None:
            return
        self._reader = self._live = _Reader()
        self._thread = QThread(self)
        self._reader.moveToThread(self._thread)
        self._reader.progress.connect(self._progress)
        self._reader.done.connect(self._done)
        self._reader.shelved.connect(self._shelved)
        self._reader.quests_read.connect(self._quests_read)
        self._thread.start()

    def _forget_draft(self):
        """Let go of the open draft, asking first when it holds anything (Reading a folder
        forgets the draft). False when he said no, and the draft stays."""
        if self.builder.draft is not None:
            if not self.builder.draft.empty and not self.ask_yes(
                    "Reading a folder forgets the draft, which has not been written. Read anyway?"):
                return False
            self.builder.draft = None
            self.builder._enable()
        return True

    def read(self, folders):
        """Read the folders on the worker thread; the tree fills when it is done.
        False when nothing was started."""
        if self._busy:
            self.say("Still reading; wait for it to finish.")
            return False
        if not self._forget_draft():
            return False
        self._start_read(folders)
        return True

    def _start_read(self, folders):
        self.folders = list(folders)
        self.stale = False
        self.follow_due = False
        if not self._rebasing:
            self.builder.blank = False          # a folder read shows its tree again
        settings.save_value(K + "folders", self.folders)
        self._ensure_worker()
        self._busy = True
        self._reader.folders = list(folders)
        self._reader.cancel = False
        self.say(f"Reading {', '.join(folders)}…")
        self.progress.setRange(0, 0)
        self.progress.show()
        QMetaObject.invokeMethod(self._reader, "read", Qt.QueuedConnection)

    # ---- the current project changed ------------------------------------------------------
    def _project_changed(self, what):
        """The Project menu chose another project: read its folders now."""
        if what != "current":
            return
        self.follow_due = True
        self.follow_project()
        if getattr(self, "patterns", None) is not None and self.patterns.isVisible():
            self.patterns.refresh()     # its project line and WCIDs: the page works them out when shown

    def figures_note(self):
        """What the Build page's project label adds so that it never names one project over
        another's figures: reading the new project's folders, or not yet read."""
        if getattr(self, "builder", None) is None or self.builder.draft is not None:
            return ""                       # the draft's own project is named, and its folders are what is shown
        if self.following and self._busy:
            return " (reading its folders…)"
        if self.follow_due:
            return " (its folders are not read yet)"
        return ""

    def follow_project(self):
        """Read the current project's folders at once, on the worker thread, and show nothing of
        the last project's meanwhile. With a draft open, the draft question is asked first, as
        for any read, and a No leaves the draft, its project and its figures as they were (the
        project is read when the draft is written or discarded; an empty draft is let go, as a
        read does). "No project" reads nothing. A panel not shown reads it when next shown. A read under way for the last project is stopped and dropped."""
        if not self.follow_due or self.projects is None:
            return False
        self.builder._name_project()
        if not self.isVisible():
            return False
        name = self.projects.current()
        if not name:                        # "No project" names none, so nothing is shown under a name
            self.follow_due = False
            self.builder._name_project()
            return False
        project = self.projects.registry.find(name)
        folders = list(project.folders) if project is not None else []
        d = self.builder.draft
        if d is not None and d.own_project == name:     # back to the draft's own project: what is shown is its
            self.follow_due = False
            self.builder._name_project()
            return False
        if not self._forget_draft():
            return False
        self.following = True
        self._forget_plan()
        if self.lstart.text() == self._lstart_auto:
            self.lstart.setText("")          # the last project's first number, given by itself
        self._lfolder = ""                  # a folder picked by hand was for the last project
        self._clear_shown()
        if not folders:
            self.follow_due = self.following = False
            self.say(f"The project \"{name}\" has no folders yet.")
            self.builder.refresh_gate()
            return True
        if self._busy:
            self._restart = True            # `_done` drops what is being read and comes back here
            self._reader.cancel = True
            self.say(f"Reading the folders of {name}…")
        else:
            self._start_read(folders)
        self.builder.refresh_gate()
        return True

    def _clear_shown(self):
        """Nothing of the last folders shown: no tree, lists, counts or boxes."""
        self.base = self.enc = None
        self.findings = []
        self.folders = []
        self.items, self.lit, self._listed = {}, [], None
        self.tmodel.removeRows(0, self.tmodel.rowCount())
        for m in (self.smodel, self.emodel, self.pmodel):
            m.set_rows([], [])
        self.details.setPlainText("")
        self._fill_problems()
        self.builder.root, self.builder.opened = None, set()
        self.builder.blank = False
        self.builder._draw()

    @property
    def reading(self):
        return self._busy

    def _progress(self, done, total):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)

    def _done(self, enc):
        if self.sender() is not self._live:
            return          # from a worker that has been stopped: asking for the weenies now would start another
        self._busy = False
        self.progress.hide()
        if self._restart:                   # read for a project that is no longer the current one: dropped
            self._restart = self._rebasing = False
            self.follow_due = True
            self.follow_project()
            return
        self.following = False
        self.base = enc
        d = self.builder.draft
        if self._rebasing and d is not None:
            d.rebase(enc)                   # the draft laid over the folder as it is now
        self._rebasing = False
        self.builder.refresh()
        self.need_weenies()
        self.catch_up()                     # a save told while this was read: read again

    def need_weenies(self):
        """Ask the reader's thread for base ACE's weenies once (the Add window's
        lists): after the first folder read, or when a list wants them first."""
        if self.weenies is not None or self._shelving:
            return
        self._ensure_worker()
        self._shelving = True
        self._reader.stock = dict(self.stock)
        QMetaObject.invokeMethod(self._reader, "shelve", Qt.QueuedConnection)

    def _shelved(self, rows):
        if self.sender() is not None and self.sender() is not self._live:
            return          # from a worker that has been stopped
        self._shelving = False
        self.weenies = rows
        self.builder.weenies_arrived(rows)
        self.quests.weenies_arrived(rows)
        self.patterns.weenies_arrived(rows)

    def read_quests(self, token, folders, quest_folders):
        """Read a project's quests on the reader's thread (the Quest builder page's);
        the page hears `read_done(token, reading)`."""
        self._ensure_worker()
        r = self._reader
        r.quest_job = (token, list(folders), list(quest_folders))
        r.quest_cancel = False
        r.quest_idle.clear()
        QMetaObject.invokeMethod(r, "read_quests", Qt.QueuedConnection)

    def stop_quest_read(self, seconds=5):
        """Stop a quest read under way and wait for it to let go of its files (Windows will
        not replace a file a reader holds). True when none is under way now."""
        r = self._reader
        if r is None:
            return True
        r.quest_cancel = True
        return r.quest_idle.wait(seconds)

    def _quests_read(self, token, reading):
        if self.sender() is not self._live:
            return          # from a worker that has been stopped
        self.quests.read_done(token, reading)

    def stop(self):
        """End the worker and wait for it. A result it had queued is dropped (`_done` takes
        only the current reader's word): it used to ask for base ACE's weenies, which started
        a new thread that nothing stopped. Safe to call again; a later read starts a new one."""
        self.builder.stop()
        self.quests.place.finish()
        self.patterns.stop_reading()
        if self._reader is not None:
            self._reader.cancel = True
            self._reader.quest_cancel = True
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()             # until it has really ended: every read looks at a cancel flag between files
            self._thread = None
        self._live = None                   # the reader is kept, so what it sent is known for what it is
        self._busy = self._shelving = False
        self.progress.hide()

    # ---- showing -------------------------------------------------------------
    def show_encounter(self, enc):
        self.enc = enc
        self.findings = (wiring.check(enc, self.stock, unread=True) + self.builder.placeholder_findings(enc)
                         + self.builder.counter_findings())
        if self.pages.currentWidget() is not self.builder:
            self._show_list()            # hidden behind the canvas, the list is filled when next shown
        self._fill_signals()
        self._fill_events()
        self._fill_problems()
        self.details.setPlainText("")
        c = em.counts(enc)
        bad = sum(1 for f in self.findings if f.level != wiring.NOTE)
        self.say(f"{c['weenies']:,} weenies, {c['generators']:,} generators in {c['roots']:,} "
                 f"tree(s), {c['signals']:,} signals, {c['events']:,} events; "
                 + (f"{bad:,} problem(s) to look at." if bad else "no problems found.")
                 + (f" {len(enc.unread):,} weenie file(s) could not be read (see the Problems tab)." if enc.unread else "")
                 + (f" {len(enc.others):,} file(s) are not weenie files ({others_said(enc.others)}), left alone."
                    if enc.others else "")
                 + (f" {len(enc.landblocks):,} landblock file(s), read by the Landblock editor{names_said(enc.landblocks)}."
                    if enc.landblocks else "")
                 + ("" if enc.complete else " Reading was stopped part-way."))
        self._problems_title()
        self._lever_extra = []              # the folder read holds them now
        self._lever_defaults()
        self._stop_all_line()

    def _row(self, node):
        enc = self.enc
        p = enc.part(node.wcid)
        if p is None:
            label = f"{node.wcid} (not in this folder)"
        else:
            label = f"{node.wcid} {p.name}"
        d = self.builder.draft
        mark = None
        if d is not None and node.wcid in d.weenies:
            mark = "new" if node.wcid in d.new else "changed"
            label += f"  ({mark})"
        if node.cycle:
            label += "  (spawns its own ancestor: not followed)"
        if node.cut:
            label += "  (tree too large: not shown)"
        first = QStandardItem(label)
        first.setData(node.wcid, Qt.UserRole)
        first.setData(ROW, Qt.SizeHintRole)
        if node.missing or node.cycle or mark:
            f = QFont()
            f.setItalic(node.missing or node.cycle)
            f.setBold(bool(mark))
            first.setFont(f)
        how = node.spawn.count_text if node.spawn is not None else ""
        event = hears = sends = ""
        if p is not None:
            if p.event:
                event = p.event if p.bound else f"{p.event} (not followed)"
            hears = _short([u.name for u in p.hears if u.name])
            sends = _short([u.name for u in p.sends])
        row = [first] + [QStandardItem(t) for t in (how, event, hears, sends)]
        # the whole row in words, whatever the list's width cuts off: on hover, and under the
        # list for the row selected (`row_words`)
        facts = facts_line(how, event, hears, sends)
        first.setData(facts, FACTS)
        if facts:
            first.setData(self.row2, Qt.SizeHintRole)
        whole = row_words(label, how, event, [u.name for u in p.hears if u.name] if p is not None else [],
                          [u.name for u in p.sends] if p is not None else [])
        first.setData(whole, WHOLE)
        for it in row:
            it.setToolTip(whole)
        self.items.setdefault(node.wcid, []).append(first)
        for child in node.children:
            first.appendRow(self._row(child))
        return row

    def _fill_tree(self):
        self.items, self.lit = {}, []
        self.tree_whole.setPlainText("")
        self.tmodel.removeRows(0, self.tmodel.rowCount())
        root = self.tmodel.invisibleRootItem()
        for node in self.enc.roots:
            root.appendRow(self._row(node))
        if self.enc.loose:
            group = QStandardItem(f"Not spawned by anything here ({len(self.enc.loose)})")
            group.setData(None, Qt.UserRole)
            group.setData(ROW, Qt.SizeHintRole)
            for w in self.enc.loose:
                group.appendRow(self._row(em.Node(w)))
            root.appendRow([group] + [QStandardItem("") for _ in range(4)])
            # the group's words across the whole list, not cut at its first column
            self.tree.setFirstColumnSpanned(self.tmodel.rowCount() - 1, QModelIndex(), True)
        self.tree.expandToDepth(1)
        self.tree.setColumnWidth(0, self.names_width())
        self.fit_side()

    def fit_side(self):
        """Widen the list's side of the divider to its names when they would be cut, to at
        most `SIDE_MOST` of the width: never narrower than he left it."""
        sizes = self.split.sizes()
        total = sum(sizes)
        want = min(self.names_width() + self.tree.verticalScrollBar().sizeHint().width() + 8,
                   int(total * SIDE_MOST))
        if total > 0 and sizes[0] < want:
            self.split.setSizes([want, total - want])

    def names_width(self):
        """The Weenie column's width: its widest name, or line of facts, with its indent, so
        neither is cut. Worked out from the
        words, since every row's size hint is fixed (`ROW`, `row2`) and Qt's own fit reads
        that; the box under the list says the row whole."""
        fm, indent = self.tree.fontMetrics(), self.tree.indentation()
        bold = QFont(self.tree.font())
        bold.setBold(True)
        bm = QFontMetrics(bold)
        widest = fm.horizontalAdvance(self.tmodel.horizontalHeaderItem(0).text()) + 16
        for items in self.items.values():
            for it in items:
                depth, up = 1, it.parent()
                while up is not None:
                    depth, up = depth + 1, up.parent()
                m = bm if it.font().bold() else fm
                words = max(m.horizontalAdvance(it.text()), fm.horizontalAdvance(it.data(FACTS) or ""))
                widest = max(widest, depth * indent + words + 12)
        return widest

    def _fill_signals(self):
        enc = self.enc
        sigs = sorted(enc.signals.values(), key=lambda s: s.key)
        rows = [(s.name,
                 "; ".join(f"{enc.label(u.wcid)} {u.occasion}" for u in s.senders) or "nothing here",
                 "; ".join(enc.label(u.wcid) for u in s.hearers) or "nothing here") for s in sigs]
        self.smodel.set_rows(rows, [s.key for s in sigs])

    def _fill_events(self):
        enc = self.enc
        evs = sorted(enc.events.values(), key=lambda e: e.key)

        def who(uses):
            return "; ".join(f"{enc.label(u.wcid)} {u.occasion}" for u in uses) or "nothing here"
        rows = []
        for e in evs:
            gens = "; ".join(enc.label(w) for w in e.bound) or "none here"
            if e.defined:
                d = e.defined[0]
                defined = f"{d.state_name}: {os.path.basename(d.path)}"
            else:
                defined = "no event file here"
            rows.append((e.name, who(e.starts), who(e.stops), gens, who(e.asks), defined))
        self.emodel.set_rows(rows, [e.key for e in evs])

    def _fill_problems(self):
        """The Problems list: errors and warnings, and the notes only while "Show notes" is
        ticked; the keys are places in `findings`, whatever is hidden."""
        show = self.show_notes.isChecked()
        keep = [i for i, f in enumerate(self.findings) if show or f.level != wiring.NOTE]
        self.pmodel.set_rows([(self.findings[i].level, self.findings[i].kind, self.findings[i].text) for i in keep],
                             keep, [self.findings[i].tip for i in keep])
        self._problems_title()

    def _problems_title(self):
        """"Problems (N)" counts errors and warnings only, as the line over the panel does;
        the tick says how many notes there are."""
        notes = sum(1 for f in self.findings if f.level == wiring.NOTE)
        bad = len(self.findings) - notes
        self.show_notes.setText(f"Show notes ({notes:,})" if notes else "Show notes")
        self.pages.setTabText(self.pages.indexOf(self.pview.parentWidget()),
                              f"Problems ({bad:,})" if bad else "Problems")

    def _notes_toggled(self, on):
        settings.save_value(K + "show notes", bool(on))
        self._fill_problems()

    # ---- picking -------------------------------------------------------------
    def current_wcid(self):
        idx = self.tree.currentIndex()
        if not idx.isValid():
            return None
        w = self.tmodel.itemFromIndex(idx.siblingAtColumn(0)).data(Qt.UserRole)
        return w if isinstance(w, int) else None

    def label(self, wcid):
        if self.enc is not None and wcid in self.enc.parts:
            return self.enc.label(wcid)
        name = self.stock.get(wcid)
        return f"{wcid} {name}" if name else str(wcid)

    def name_of(self, wcid):
        p = self.enc.part(wcid) if self.enc is not None else None
        return p.name if p is not None else self.stock.get(wcid, "")

    def show_build(self):
        self.pages.setCurrentWidget(self.builder)

    def _folder_tab(self, page, label):
        """A page that is shown beside the tree list; its tab is added with the rest, in the
        row's order, once every page is made."""
        self.folder_pages.addWidget(page)
        self._beside.append((label, page))

    def _show_page(self, page):
        """Show the page a tab names: the Complex Encounter page and the Quest builder
        each in a layer of its own, any other beside the tree list. The tab row is in
        none of them, so it does not move."""
        if page is self.quests or page is self.patterns:
            self.stack.setCurrentWidget(page)
            return
        if page is self.builder:
            self.stack.setCurrentWidget(self.builder)
        else:
            self.folder_pages.setCurrentWidget(page)
            self.stack.setCurrentWidget(self.split)

    def _page_changed(self):
        """The tree list is filled when it is shown, and not while the Complex Encounter
        page, whose canvas is the tree there, covers it."""
        if self.pages.currentWidget() is not self.builder:
            self._show_list()

    def _show_list(self):
        """Fill the tree list from what is shown now, unless it already is: on a
        large folder that is the slow part of a refresh, and while the Build page
        hides the list every edit there would pay for it unseen."""
        if self.enc is not None and self._listed is not self.enc:
            self._fill_tree()
            self._listed = self.enc

    def after_write(self, text):
        """The draft was written: read the folders again, as they are now."""
        if self.follow_due:                 # the project changed under the draft: its folders, not the draft's
            self.catch_up()
        else:
            self.read(self.folders)
        self.say(text)

    def _tree_picked(self, idx):
        if self.enc is None or not idx.isValid():
            return
        first = self.tmodel.itemFromIndex(idx.siblingAtColumn(0))
        self.tree_whole.setPlainText(first.data(WHOLE) or first.text())
        w = first.data(Qt.UserRole)
        if isinstance(w, int):
            self.details.setPlainText(self.describe(w))

    def select_wcid(self, wcid):
        """Make the first place this weenie appears in the tree the current one."""
        items = self.items.get(wcid)
        if not items:
            return False
        idx = items[0].index()
        self.tree.scrollTo(idx)
        self.tree.setCurrentIndex(idx)
        return True

    def highlight(self, wcids):
        """Mark every place these weenies appear in the tree."""
        for it in self.lit:
            it.setData(None, Qt.BackgroundRole)
        self.lit = []
        brush = QBrush(HIGHLIGHT)
        for w in wcids:
            for it in self.items.get(w, ()):
                it.setData(brush, Qt.BackgroundRole)
                self.lit.append(it)
                parent = it.parent()
                while parent is not None:
                    self.tree.expand(parent.index())
                    parent = parent.parent()
        if self.lit:
            self.tree.scrollTo(self.lit[0].index())

    def _signal_picked(self, idx):
        if not idx.isValid():
            return
        s = self.enc.signals[self.smodel.keys[idx.row()]]
        self.highlight([u.wcid for u in s.senders + s.hearers])

    def _event_picked(self, idx):
        if not idx.isValid():
            return
        e = self.enc.events[self.emodel.keys[idx.row()]]
        self.highlight(e.bound + [u.wcid for u in e.starts + e.stops + e.asks])

    # ---- a lever's row in the weenie tree: show the event or signal it works ----
    def _lever_targets(self, wcid):
        """[(is_signal, name)] a lever's Use sets start or stop (events) or send (signals),
        in that order, one each; [] for a weenie that is not a lever or works none."""
        part = self.enc.parts.get(wcid) if self.enc is not None else None
        if part is None or not lv.is_lever(part):
            return []
        out, seen = [], set()
        for uses, is_signal in ((part.starts, False), (part.stops, False), (part.sends, True)):
            for u in lv._on_use(uses):
                key = (is_signal, (em.signal_key if is_signal else em.event_key)(u.name))
                if key not in seen:
                    seen.add(key)
                    out.append((is_signal, u.name))
        return out

    def _lever_jumps(self, hit):
        """The right click on a lever's row of the weenie tree: "Show this event" or "Show this
        signal", or, for a lever with several targets, one row each ("Show event X"). Only for the
        row clicked; nothing on empty space or on a weenie that is not a lever."""
        if hit is None or not hit.isValid():
            return []
        w = self.tmodel.itemFromIndex(hit.siblingAtColumn(0)).data(Qt.UserRole)
        targets = self._lever_targets(w) if isinstance(w, int) else []
        rows = []
        for is_signal, name in targets:
            kind = "signal" if is_signal else "event"
            words = f"Show this {kind}" if len(targets) == 1 else f"Show {kind} \"{name}\""
            act = self._jump_acts.get((is_signal, name))
            if act is None:
                act = self._jump_acts[(is_signal, name)] = QAction(self)
                act.triggered.connect(lambda _c=False, s=is_signal, n=name: self.show_thing(s, n))
            act.setText(words)
            act.setToolTip(f"Show the {kind} \"{name}\" on the {'Signals' if is_signal else 'Events'} page.")
            rows.append(act)
        return rows

    def show_thing(self, is_signal, name):
        """Show the Signals or Events page with that signal or event picked."""
        if self.enc is None:
            return False
        view, model, table = ((self.sview, self.smodel, self.enc.signals) if is_signal
                              else (self.eview, self.emodel, self.enc.events))
        key = (em.signal_key if is_signal else em.event_key)(name)
        if key not in model.keys or key not in table:
            self.say(f"\"{name}\" is not in the {'Signals' if is_signal else 'Events'} list.")
            return False
        self.pages.setCurrentWidget(view.parentWidget())
        idx = view.model().index(model.keys.index(key), 0)
        view.setCurrentIndex(idx)
        view.scrollTo(idx)
        return True

    # ---- a test lever for the row right-clicked (R85, R86) ---------------------
    def _row_thing(self, view, idx):
        """The name of the signal or event on that row of Signals or Events, or None."""
        if self.enc is None or idx is None or not idx.isValid():
            return None
        if view is self.sview:
            keys, table = self.smodel.keys, self.enc.signals
        else:
            keys, table = self.emodel.keys, self.enc.events
        if not 0 <= idx.row() < len(keys) or keys[idx.row()] not in table:
            return None
        return table[keys[idx.row()]].name

    def _lever_kind_for(self, is_signal):
        """The action a right click's lever is given when nothing typed is kept: a signal
        is sent; an event keeps the form's start or stop, else starts (the form's default)."""
        if is_signal:
            return lv.SIGNAL
        cur = self.lkind.currentData() if self.lfor.currentIndex() >= 0 else None
        return cur if cur in (lv.START, lv.STOP) else lv.START

    def _lever_row(self, view, kind, hit):
        """The right click on Signals or Events: one row, on a row only. Greyed, saying
        why, when the folder already has a lever doing that action for it (the form's
        own "new" rule, `levers.new_names`)."""
        name = self._row_thing(view, hit)
        if name is None:
            return []
        is_signal = kind == lv.SIGNAL
        act = self.lever_for_signal if is_signal else self.lever_for_event
        action = self._lever_kind_for(is_signal)
        key = em.signal_key if is_signal else em.event_key
        _new, passed = lv.new_names(self.enc, action, self._lever_extra, self.lprefix.text())
        have = next((why for n, why in passed if key(n) == key(name)), None)
        act.setEnabled(have is None)
        act.setToolTip(have if have is not None else
                       f"Show the Test levers page set to make a lever that will "
                       f"{lv.KIND_LABEL[action].lower()} \"{name}\". Nothing is written until "
                       f"File \u25b8 {LEVERS_WRITE}.")
        return [act]

    def lever_for_row(self, view, kind):
        """Set the Test levers form to make a lever for the signal or event picked, show
        it and preview; nothing is written. Names typed there, or another "One lever for"
        chosen, are not lost without asking (add to them, replace them, or cancel)."""
        name = self._row_thing(view, view.currentIndex())
        if name is None:
            return False
        is_signal = kind == lv.SIGNAL
        key = em.signal_key if is_signal else em.event_key
        source = self.lfor.currentText() if self.lfor.currentIndex() >= 0 else None
        cur = self.lkind.currentData() if source is not None else None
        text = self.lnames.text()
        typed = [n.strip() for n in text.split(",") if n.strip()]
        ours = self._lever_set == (source, text)          # what a right click set, untouched since
        others = [] if ours else [n for n in typed if key(n) != key(name)]
        fits = source in (None, TYPED) and (cur is None or (cur == lv.SIGNAL) == is_signal)
        lost = source not in (None, TYPED)
        plain = self._lever_kind_for(is_signal)
        if not others and not lost:
            names, action = [name], (cur if source == TYPED and fits else plain)
        else:
            if lost:
                q = (f"The Test levers page is set for {source} "
                     f"(\"{lv.KIND_LABEL.get(cur, '')}\").\n\nReplace that with a lever for \"{name}\"?")
                add, replace = None, "Replace it"
            elif fits:
                q = (f"The Test levers page holds names typed already: {', '.join(typed)}.\n\n"
                     f"Add \"{name}\" to them, or replace them with it?")
                add, replace = f"Add \"{name}\"", "Replace them"
            else:
                q = (f"The Test levers page holds names typed already, for a lever that will "
                     f"{lv.KIND_LABEL.get(cur, '').lower()}: {', '.join(typed)}.\n\n"
                     f"Replace them with a lever for \"{name}\"?")
                add, replace = None, "Replace them"
            answer = self.ask_lever_fill(q, add, replace)
            if answer is None:
                self.say("Nothing was changed on the Test levers page.")
                return False
            if answer == "add":
                names = typed if any(key(n) == key(name) for n in typed) else typed + [name]
                action = cur if source == TYPED else plain
            else:
                names, action = [name], plain
        self.lfor.setCurrentIndex(FOR_CHOICES.index(TYPED))
        self.lkind.setCurrentIndex(max(0, self.lkind.findData(action)))
        self.lnames.setText(", ".join(names))
        self._lever_set = (TYPED, self.lnames.text())
        self._lever_defaults()
        self.show_levers()
        self.preview_levers()
        return True

    def _problem_picked(self, idx):
        if not idx.isValid():
            return
        f = self.findings[self.pmodel.keys[idx.row()]]
        self.highlight(f.wcids)
        if f.wcids:
            self.select_wcid(f.wcids[0])

    def _problem_rows(self, hit):
        """The Problems table's right click (core/rightclick.py): on a row about a weenie,
        "Open in the Weenie panel" (the button's own: the click picked the weenie in the tree);
        on a row about a file that could not be read, the same words for what a double click
        does, opening that file. Nothing on empty space or on any other row."""
        if hit is None or not 0 <= hit.row() < len(self.pmodel.keys):
            return []
        f = self.findings[self.pmodel.keys[hit.row()]]
        if f.wcids:
            return [self.buttons["open"]]
        if f.files:
            return [(self.buttons["open"].text(), self._open_problem_file)]
        return []

    def _open_problem_file(self):
        """The right click's row for a file that could not be read: a double click's action on the
        row the click picked."""
        self._problem_opened(self.pview.currentIndex())

    def _problem_opened(self, idx):
        """Double-click on a row about a file that could not be read opens that file in the
        Weenie panel, where its text can be fixed; any other row is only picked."""
        if not idx.isValid():
            return
        f = self.findings[self.pmodel.keys[idx.row()]]
        if f.wcids or not f.files:
            return
        if self.handoff is None:
            return self.say("The Weenie panel cannot be reached from here.")
        self.say(self.handoff.send_open_file(f.files[0]) or f"Opened {os.path.basename(f.files[0])} in the Weenie panel.")

    def describe(self, wcid):
        """The Details page for one weenie: plain text, made when it is picked."""
        enc = self.enc
        p = enc.part(wcid)
        if p is None:
            parents = enc.spawned_by.get(wcid, [])
            name = self.stock.get(wcid)
            return (f"WCID {wcid} is not in this folder"
                    + (f"; it is the Base ACE weenie {name}." if name else ".")
                    + "".join(f"\nSpawned by {enc.label(w)} (row {s.row + 1})" for w, s in parents))
        type_name = {v: k for k, v in em.ENUMS["WeenieType"].items()}.get(p.type, str(p.type))
        out = [f"{p.wcid} {p.name}", f"Class name: {p.class_name}", f"Type: {type_name} ({p.type})",
               f"File: {p.path}"]
        if p.is_generator:
            out.append("")
            out.append(f"Generator: InitGeneratedObjects {p.init_generated or 0}, "
                       f"MaxGeneratedObjects {p.max_generated or 0}, "
                       f"RegenerationInterval {p.regen_interval or 0}")
            for s in p.spawns:
                if s.treasure:
                    what = f"treasure type {s.wcid}"
                elif s.placeholder:
                    what = "placeholder slot"
                else:
                    what = enc.label(s.wcid) if s.wcid in enc.parts else (
                        f"{s.wcid} {self.stock.get(s.wcid, '(not in this folder)')}")
                out.append(f"  row {s.row + 1}: {what}  {s.count_text}, probability {s.probability}")
        if p.event:
            state = "followed" if p.bound else "NOT followed: GeneratorTimeType is not Event"
            out.append(f"\nEvent: {p.event} ({state})")
        parents = enc.spawned_by.get(wcid, [])
        if parents:
            out.append("")
            out += [f"Spawned by {enc.label(w)} (row {s.row + 1})" for w, s in parents]
        if p.hears:
            hearing = ("HearLocalSignals on, radius " + str(p.hear_radius or 0)) if p.hear_on \
                else "HearLocalSignals is off"
            out.append(f"\nHears ({hearing}):")
            out += [f"  \"{u.name}\"" if u.name else "  (a set with no quest)" for u in p.hears]
        for label, uses in (("Sends", p.sends), ("Starts", p.starts), ("Stops", p.stops),
                            ("Asks about", p.asks)):
            if uses:
                out.append(f"\n{label}:")
                out += [f"  \"{u.name}\" {u.occasion}" for u in uses]
        mine = wiring.for_wcid(self.findings, wcid)
        if mine:
            out.append("\nProblems:")
            out += [f"  [{f.level}] {f.text}" for f in mine]
        return "\n".join(out)

    # ---- the window closing: asked by the shell with every panel's work ---------
    def file_rows(self):
        """File's rows for the page shown (core/filemenu.py): the Complex Encounter page's,
        the Quest builder's or the AoE Hot Spots Generators page's; on the folder's pages
        (Events, Signals, Problems, Details, Test levers) Open folder… (Ctrl+O), Open the
        current project's folders and Reload from disk (F5), and on Test levers its
        Generate the test levers (Ctrl+S)."""
        page = self.pages.currentWidget()
        if page is self.builder or page is self.quests:
            return page.file_rows()
        if page is self.patterns:
            w = self.patterns.write_button
            return [(w, "save")]
        b = self.buttons
        b["again"].setEnabled(bool(self.folders))
        b["again"].setToolTip("Read the same folders again, and the Quest builder's project with them"
                              if self.folders else "Open a folder first")
        rows = [(b["folder"], "open"), b["project"], (b["again"], "reload")]
        if page is self._lever_tab:
            if not self.lwrite.isEnabled():
                self.lwrite.setToolTip("Nothing to write yet: Preview the levers first")
            else:
                self.lwrite.setToolTip("Write the levers previewed into their folder (\"Another folder…\" picks another)")
            rows.append((self.lwrite, "save"))
        return rows

    def edit_rows(self):
        """Edit's rows for the page shown: the Complex Encounter page's Undo
        and Discard changes…, the Quest builder's Discard changes…; none elsewhere."""
        page = self.pages.currentWidget()
        if page is self.builder or page is self.quests:
            return page.edit_rows()
        return []

    def unsaved_work(self):
        """The Build page's draft, by how many files it would write, and typing in
        its script pane not applied (which Save all cannot apply for him)."""
        out = []
        d = self.builder.draft
        if d is not None and not d.empty:
            n = len(d.changes())
            if n:
                out.append(f"a draft of {n} file{'s' if n != 1 else ''} (project {d.own_project})")
        pane = self.builder.script
        if pane.dirty and pane.wcid is not None:
            out.append(f"script typed for {pane.label or pane.wcid}, not applied "
                       "(Apply is his, so Save all skips it)")
        sql = self.builder.sqlpane
        if sql.dirty and sql.wcid is not None:
            out.append(f"SQL typed for {sql.label or sql.wcid}, not applied "
                       "(Save all skips it)")
        out += self.quests.unsaved_work()
        out += self.patterns.unsaved_work()
        return out

    def save_unsaved(self):
        """Save all: the draft written as "Write the files…" writes it - the list
        of files shown and a yes asked, as always; [what was not written]."""
        out = []
        d = self.builder.draft
        if d is not None and not d.empty and d.changes():
            if not self.builder.write():
                out.append("the draft was not written: " + (self.builder.words.toPlainText().strip()
                                                            or "see the Build page"))
        pane = self.builder.script
        if pane.dirty and pane.wcid is not None:
            out.append(f"script typed for {pane.label or pane.wcid} not applied: Apply it on the "
                       "Build page")
        sql = self.builder.sqlpane
        if sql.dirty and sql.wcid is not None:
            out.append(f"SQL typed for {sql.label or sql.wcid} not applied: mend it on the Build page's SQL tab")
        if self.quests.dirty and not self.quests.save():
            out.append("the quest was not saved: " + (self.quests.said or "see the Quest builder page"))
        if self.patterns.dirty and not self.patterns.write():
            out.append("the pattern was not written: " + (self.patterns.said or "see the AoE Hot Spots Generators page"))
        return out

    def discard_unsaved(self):
        """Discard all: the draft and the typing are let go (nothing was written)."""
        self.builder.draft = None
        self.builder.script.dirty = False
        self.builder.sqlpane.drop_typing()
        self.quests.discard(ask=False)
        self.patterns.discard()

    def open_in_weenie_panel(self):
        wcid = self.current_wcid()
        if wcid is None:
            return self.say("Pick a weenie in the tree first.")
        if self.handoff is None:
            return self.say("The Weenie panel cannot be reached from here.")
        said = self.handoff.send_open_weenie(wcid)
        self.say(said or f"Opened {wcid} in the Weenie panel.")

    # ---- levers --------------------------------------------------------------
    def _lever_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.lfor = narrow(QComboBox(), 10)
        for t in FOR_CHOICES:
            self.lfor.addItem(t)
            self.lfor.setItemData(self.lfor.count() - 1, FOR_TIPS[t], Qt.ToolTipRole)
        self.lfor.setPlaceholderText("Choose…")
        self.lfor.setCurrentIndex(-1)
        form.addRow("One lever for", self.lfor)
        self.lkind = narrow(QComboBox(), 10)
        form.addRow("When used, it will", self.lkind)
        self.lnames = QLineEdit()
        self.lnames.setPlaceholderText("Signal or event names, separated by commas")
        form.addRow("Names", self.lnames)
        self.lstart = QLineEdit()
        self.lstart.setPlaceholderText("First WCID")
        form.addRow("First WCID", self.lstart)
        self.lprefix = QLineEdit(lv.PREFIX)
        form.addRow("Name starts with", self.lprefix)
        self.ladmin = QCheckBox("Seen only in admin vision (Visibility)")
        self.ladmin.setToolTip("Visibility (bool 18) True: ACE sends the lever only to a player "
                               "with /adminvision on")
        self.ladmin.setChecked(bool(settings.load_value(K + "admin", True, cast=bool)))
        self.ladmin.toggled.connect(lambda on: settings.save_value(K + "admin", bool(on)))
        form.addRow("", self.ladmin)
        col.addLayout(form)
        bar = QWidget()
        flow = Flow(bar)
        self.lpreview = QPushButton("Preview")
        self.lpreview.setToolTip("Show what would be written, writing nothing")
        self.lpreview.clicked.connect(lambda _=False: self.preview_levers())
        flow.addWidget(self.lpreview)
        # a row of File while this tab is shown
        # "Generate the test levers", once "Write the files…"
        self.lwrite = FileRow(LEVERS_WRITE, self, lambda: self.write_levers(), enabled=False,
                              tip="Write the levers previewed into their folder (\"Another folder…\" picks another)")
        self.lfolder_btn = QPushButton("Another folder…")
        self.lfolder_btn.setToolTip("Write the levers into a folder you pick, not the project's Levers folder")
        self.lfolder_btn.clicked.connect(lambda _=False: self.choose_lever_folder())
        flow.addWidget(self.lfolder_btn)
        col.addWidget(bar)
        self.lstopall = loose(QLabel(""))
        self.lstopall.setWordWrap(True)
        self.lstopall.setVisible(False)
        col.addWidget(self.lstopall)
        self.lnote = QLabel("")
        self.lnote.setWordWrap(True)
        self.lnote.setFixedHeight(40)
        col.addWidget(self.lnote)
        self.lmodel = Rows(["WCID", "File", "What it does"])     # the files, then what is skipped
        self.lview = _table(self.lmodel)
        self.lview.setMinimumHeight(80)
        self.lview.selectionModel().currentChanged.connect(lambda cur, _p: self._lever_picked(cur))
        col.addWidget(self.lview, 1)
        self.lsql = QPlainTextEdit()
        self.lsql.setReadOnly(True)
        self.lsql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.lsql.setMinimumHeight(80)
        sqlcolour.attach(self.lsql)
        col.addWidget(self.lsql, 1)
        for w in (self.lkind, self.lfor):
            w.currentIndexChanged.connect(lambda *_: self._forget_plan())
        for w in (self.lnames, self.lstart, self.lprefix):
            w.textChanged.connect(lambda *_: self._forget_plan())
        self.ladmin.toggled.connect(lambda *_: self._forget_plan())
        self._lever_for_chosen()
        self.lfor.currentIndexChanged.connect(lambda *_: self._lever_for_chosen())
        self.lprefix.textChanged.connect(lambda *_: self._stop_all_line())
        return page

    def _lever_for_chosen(self):
        """"When used, it will" follows "One lever for": greyed, saying why on hover,
        until a choice is made; then only the actions that fit it, its default first
        (a typed name keeps the action chosen when it can)."""
        source = self.lfor.currentText() if self.lfor.currentIndex() >= 0 else None
        was = self.lkind.currentData()
        self.lkind.blockSignals(True)
        self.lkind.clear()
        kinds = KINDS_FOR.get(source, ())
        for k in kinds:
            self.lkind.addItem(lv.KIND_LABEL[k], k)
        if source == TYPED and was in kinds:
            self.lkind.setCurrentIndex(kinds.index(was))
        self.lkind.blockSignals(False)
        self.lkind.setEnabled(bool(kinds))
        self.lkind.setToolTip(KIND_TIP if kinds else KIND_GREYED)
        self._forget_plan()

    def show_levers(self):
        self.pages.setCurrentWidget(self.lever_page)

    def _own_project(self):
        """(the next free WCID for a lever, the project's name): from the project's
        Levers band where it has one, else its Controllers band."""
        if self.projects is None or not self.folders:
            return None, None
        return lv.start_number(self.projects, self.folders[0], kind=LEVERS)

    def _lever_defaults(self):
        if self.lstart.text().strip():
            return
        wcid, _name = self._own_project()
        if wcid is not None:
            self.lstart.setText(str(wcid))
            self._lstart_auto = self.lstart.text()

    def _forget_plan(self):
        self.plan = None
        self.lwrite.setEnabled(False)

    def _lever_folder(self):
        """Where the levers go: a folder picked with "Another folder…" since the project
        last changed, else the current project's Levers folder, else the last folder
        written into, else the first folder read."""
        if self._lfolder:
            return self._lfolder
        _name, into = projectfolders.for_current(self.projects, projectfolders.WEENIES, LEVERS)
        return into or settings.load_value(K + "lever folder", "") or (self.folders[0] if self.folders else "")

    def choose_lever_folder(self):
        _name, into = projectfolders.for_current(self.projects, projectfolders.WEENIES, LEVERS)
        start = self._lever_folder()
        made = projectfolders.make_for_dialog(into) if into and start == into else []
        folder = self.ask_folder("Folder to write the levers into", start)
        projectfolders.unmake(made)
        if folder:
            self._lfolder = folder
            self._forget_plan()
            self._lever_say(f"The levers will be written into {folder}. Preview to see them.")

    def _lever_taken(self):
        return {p.wcid: f"{p.wcid} {p.name}" for p in self._lever_extra}

    def preview_levers(self):
        """Make the levers asked for, list them with their whole paths and what is
        skipped and why, write nothing."""
        self._forget_plan()
        if self.lfor.currentIndex() < 0:
            return self._lever_say("Choose what the levers are for under \"One lever for\".")
        kind = self.lkind.currentData()
        source = self.lfor.currentText()
        try:
            start = int(self.lstart.text().strip())
            if start <= 0:
                raise ValueError
        except ValueError:
            return self._lever_say("Give the first WCID, a whole number above 0.")
        passed = []                     # [(name, why)] signals or events that have their lever
        if source == TYPED:
            names = [n.strip() for n in self.lnames.text().split(",") if n.strip()]
            if not names:
                return self._lever_say("Type a signal or event name.")
        elif self.enc is None:
            return self._lever_say("Read a folder first.")
        elif source == EVERY_SIGNAL:
            names = lv.every_signal(self.enc)
        elif source == NEW_SIGNAL:
            names, passed = lv.new_names(self.enc, lv.SIGNAL, self._lever_extra, self.lprefix.text())
        elif source == NEW_EVENT:
            names, passed = lv.new_names(self.enc, kind, self._lever_extra, self.lprefix.text())
        elif source == STOP_ALL:
            names = lv.every_event(self.enc)
        else:
            names = lv.every_event(self.enc)
        if not names:
            return self._lever_say("The folder has none." if not passed else
                                   "Nothing to make: every one already has its lever.", passed)
        _w, own = self._own_project()
        try:
            if source == STOP_ALL:
                plan = lv.stop_all(self.enc, start, self._lever_extra, self.projects, own,
                                   prefix=self.lprefix.text(), admin_only=self.ladmin.isChecked(),
                                   lookups=self.lookups, taken=self._lever_taken())
                if not plan.levers:
                    part, _m = lv.not_stopped(self.enc, self._lever_extra, self.lprefix.text())
                    return self._lever_say("Nothing to make: the stop-all lever already stops every event.",
                                           [(None, f"{part.wcid} {part.name} already stops every event")])
            else:
                plan = lv.plan(kind, names, start, self.projects, self.enc, own, prefix=self.lprefix.text(),
                               admin_only=self.ladmin.isChecked(), lookups=self.lookups, taken=self._lever_taken())
                held = lv.find_stop_all(lv.lever_parts(self.enc, self._lever_extra), self.lprefix.text())
                if held is not None:        # the stop-all lever is made and updated by its own choice alone
                    same = [x for x in plan.levers if x.name.casefold() == (held.name or "").casefold()]
                    plan.levers = [x for x in plan.levers if x not in same]
                    passed = passed + [(x.name, f"{held.wcid} {held.name} is already there: the stop-all lever, "
                                        f"changed only by \"One lever to stop all events\"") for x in same]
                    if not plan.levers:
                        return self._lever_say("Nothing to make.", passed)
        except (ValueError, OSError, SqlParseError) as err:
            return self._lever_say(str(err))
        folder = self._lever_folder()
        if not folder:
            return self._lever_say("Read a folder or choose one with \"Another folder…\" first.")
        plan.folder = folder
        plan.passed = passed
        self.plan = plan
        levers, skipped = plan.levers, plan.skipped
        draft = self.builder.draft
        unsaved = set(lv.sent_only_unsaved(self.enc, [t for x in levers if x.kind == lv.SIGNAL for t in x.targets],
                                           draft.held() if draft is not None else ()))
        rows = [(str(x.wcid), x.path or os.path.join(folder, x.filename),
                 x.what + (" (sent only by the unsaved draft)" if unsaved & set(x.targets) else ""))
                for x in levers]
        rows += [("", "", f"Skipped: {why}") for _n, why in passed]
        self.lmodel.set_rows(rows, list(range(len(levers))) + [None] * len(passed))
        made = sum(1 for x in levers if x.before is None)
        note = f"{made} lever(s) to write" + (", 1 to update" if made < len(levers) else "") + \
            (f", {len(passed)} skipped (listed below)" if passed else "") + "."
        if unsaved:
            note += (f" {len(unsaved)} signal(s) are sent only by the unsaved draft, so nothing sends "
                     f"them until it is written: {', '.join(sorted(unsaved)[:5])}.")
        if skipped:
            note += " Numbers passed over: " + "; ".join(f"{w} ({why})" for w, why in skipped[:5])
            if len(skipped) > 5:
                note += f" and {len(skipped) - 5} more"
            note += "."
        self._lever_say(note)
        self.lwrite.setEnabled(True)
        if levers:
            self.lview.setCurrentIndex(self.lmodel.index(0, 0))
        return levers

    def _lever_say(self, text, passed=()):
        """Say it on the tab; with no plan the list shows only what was skipped and why."""
        self.lnote.setText(text)
        self.said = text
        if self.plan is None:
            self.lmodel.set_rows([("", "", f"Skipped: {why}") for _n, why in passed], [None] * len(passed))
            self.lsql.setPlainText("")

    def _lever_picked(self, idx):
        if idx.isValid() and self.plan is not None:
            key = self.lmodel.keys[idx.row()]
            self.lsql.setPlainText(self.plan.levers[key].sql if key is not None else "")

    def _stop_all_line(self):
        """One plain line when the folder's stop-all lever does not stop every event."""
        part, missing = (lv.not_stopped(self.enc, self._lever_extra, self.lprefix.text())
                         if self.enc is not None else (None, []))
        if part is None or not missing:
            self.lstopall.setText("")
            self.lstopall.setVisible(False)
            return
        n = len(missing)
        text = (f"The stop-all lever {part.wcid} {part.name} does not stop {n} event{'s' if n != 1 else ''} "
                f"of this folder: {', '.join(missing[:6])}{' and more' if n > 6 else ''}. To add them, choose "
                f"\"One lever to stop all events\" and write.")
        self.lstopall.setText(text)
        self.lstopall.setToolTip(text)
        self.lstopall.setVisible(True)

    def _lever_list(self):
        """The plan as the question lists it: each file with its whole path, then what is skipped."""
        lines = [f"{'Update' if x.before is not None else 'New'}: {x.path or os.path.join(self.plan.folder, x.filename)}"
                 f" ({x.what})" for x in self.plan.levers]
        lines += [f"Skipped: {why}" for _n, why in self.plan.passed]
        if len(lines) > LIST_MOST:
            lines = lines[:LIST_MOST] + [f"…and {len(lines) - LIST_MOST} more, all listed on the tab."]
        return "\n".join(lines)

    def write_levers(self):
        if self.plan is None:
            return self._lever_say("Preview the levers first.")
        folder = self.plan.folder
        if not self.ask_yes("Write these lever files?\n\n" + self._lever_list()):
            return self._lever_say("Nothing was written.")
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as err:
            return self._lever_say(f"Not written: {folder} could not be made ({err.strerror or err}).")
        settings.save_value(K + "lever folder", folder)
        written, skipped = lv.write_levers(self.plan.levers, folder)
        for path in written:            # read back as the folder's reader reads them, until it reads again
            kind, got = em.read_one(path)
            if kind == em.PART:
                self._lever_extra = [p for p in self._lever_extra if p.wcid != got.wcid] + [got]
        self.tell_saved(written)
        self._forget_plan()
        text = f"Wrote {len(written)} lever file(s) into {folder}."
        if skipped:
            text += " Not written: " + "; ".join(f"{os.path.basename(p)} ({why})" for p, why in skipped)
        self.lnote.setText(text)
        self._stop_all_line()
        self.say(text)


def _overlaps(a, b):
    """Whether one of two folders is the other or lies inside it."""
    a, b = pj.norm(a).rstrip(os.sep), pj.norm(b).rstrip(os.sep)
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def build(services):
    return EncountersPanel(services)
