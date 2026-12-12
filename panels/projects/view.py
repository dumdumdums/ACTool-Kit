"""The Projects tab: which folders and which WCID ranges belong to which project,
and what is wrong with them.

All the logic is in `core/projects.py` (the registry, the scan, every question);
this is the window on it. The registry is the "projects" service, so another panel
can ask it the same questions without importing this one.

**What is on screen**: the project list on the left with "+ New project…" at its foot,
and on the right two headings only, **Folders** and **Ranges**, one status line under them.
Everything else done to a project, a folder or a range is a right click: a project's
(`_project_rows`), a folder's (`_folder_rows`), a range's on the map (`map_actions`) and in the
table (`table_actions`); a file's in the Explorer (`core/fileact.py`, `project_rows`) and a
treasure table's "Edited on purpose" on its own tab. Rescan and Export weenie list as .csv… are
File's (Reload from disk, F5; Ctrl+S).

**Where the work happens.** Reading a project's folders is on a worker thread
(`_Scanner`, handed its whole list of folders at once, the current project's
first, posted to a named slot with `QMetaObject.invokeMethod`: a plain call would run
on the thread drawing the window). It uses the Weenie panel's folder index and its on-disk cache, so a folder
read before costs a stat per file. The window gets one finished folder at a time
and a progress count while a folder is read. The lists are filled from a `Survey`
already in hand; a model's `data()` only returns what it holds, with a fixed size
hint for every row.

The Folders list is built from the paths in the scans (`Survey.tree`), never by walking the
disk here. The events, quests, recipes and treasure files the scan classified
(`core/projectsql.py`) count in it, and base ACE's own recipe ids and treasure types, which the
same worker reads (`_Scanner.read_base`, `core/projectbase.py`) when the panel opens and when the
base ACE folder changes and the `projects` service keeps (`Projects.set_base`), are skipped by
every next free id. Recipe id ranges and wielded treasure type ranges are set on the Ranges page
under "Numbers:", with the same map, table and right click as WCIDs: they are not WCIDs, each is
a number space of its own, and they are not drawn on the map as WCIDs are (core/projects.py says why).

**Nothing is fixed for him.** Problems are listed, with where they are. The only
things this panel changes are the project list (kept in the toolkit's own data
folder), a folder he asked it to make (New folder, New subfolder), and a `.csv` he
chose the name of (Export). The panel lists no problems itself (step 13): `problems()` hands
them to the bottom dock, and `dock_changed` says they may have changed.

**The Ranges page** is a map of the WCID space over a table of the same things:
every project's ranges on one folded number line (`core/rangemap.py` decides what
is shown and why the line is folded; `rangeview.py` paints it), the stock ACE-World
numbers greyed, and under it each range, its bands and the free stretches between.
Picking in the map picks in the table and the other way. The map is laid out when
the survey, its size or its view changes (`Space` is built once a survey, from the
survey in hand, on the window's thread: README has the timings) and a paint only
draws. Bands - a range divided by kind - are the registry's (`core/projects.py`);
"Split into bands…" and a band's "Change…" only gather what he types. A right
click on the map (`map_actions`, which a test calls without a popup) offers what is
under the point: a run of a project's weenies outside its ranges can be brought in
by `add_wcids_to_ranges`. A project with a Controllers band and no Levers band (a band of
"Controllers and levers" from before levers had a kind loads as Controllers) is offered
"Split off a Levers band…" on that band: he says where the Levers part starts, nothing renumbers.

Every question the user is asked - a name, a folder, a range, a band, a yes or no, a
file to write - goes through one method of the panel (`ask_text`, `ask_folder`,
`ask_range`, `ask_bands`, `ask_band`, `ask_treasure_bands`, `ask_choice`, `confirm`,
`save_path`, `tell`, `show_menu`), and so does the one thing that reaches outside it (`bin`,
which moves a project's folder to the system's bin, and `show_folder`), so a test can replace them.

**Where the code is** (the Landblock editor's split, #446, and the Weenie panel's,
#458, the pattern). This file holds `ProjectsPanel` - `__init__` and the `_build_*`
methods it calls in turn (every widget built, every `ask_*` hook and `bin` and `show_folder`
a test replaces), the questions put to
the user, `say`, `current` and `_need_project`, and `_confirm_new_project` - and
`build`. The panel's other methods are in mixins beside it, each one job, moved whole
and unchanged: `scanning.py` (`Scanning`, with the worker `_Scanner`: folders and base
ACE read on the worker thread, the progress and sum-up said, the worker stopped at
close), `managing.py` (`Managing`:
projects made, adopted, renamed and deleted, their folders, the current project and its
template, a project picked), `ranges.py` (`Ranges`: ranges, "All ranges…",
the Ranges page's map and table and their right clicks, bands, the project list's right click,
the next free number), `otherranges.py` (`OtherRanges`: treasure type bands, the next free recipe
id and treasure type), `showing.py` (`Showing`: `refresh`, the Folders list, the problems held
for the dock) and `files.py` (`Files`: reference marks on a folder, a new subfolder, WCIDs
claimed into ranges, the `.csv` export). The dialogs behind the number questions are
`questions.py`; the words, constants, table model and small helpers they share `common.py`; the
map `rangeview.py`. Every name they define is imported here too, so `panels.projects.view` still
answers for each.
"""
import os

from PySide6.QtCore import QModelIndex, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QAction, QColor, QDesktopServices, QPalette
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHeaderView,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMenu, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSplitter, QTreeWidget,
                               QVBoxLayout, QWidget)

from core import baseace, baselib, baseupdate
from core import safewrite
from core.fileact import RELOAD, FileRow, offer
from core import rightclick
from core.handoff import FOLDER_ROWS
from core import projectblocks
from core import prompts
from core import projects as pj
from core import settings
from core import windowfit
from core.roomy import Flow, Pages, loose

from .rangeview import BandDialog, BandsDialog, Elided, RangeMap, legend

# The panel's other modules (this docstring says which holds what). Every name they
# define, and every name imported above, is still answered for by `panels.projects.view`.
from .common import (K, EXCLUDE, KEEP, DELETE_PROJECT, NEW_PROJECT, SHOW_FOLDERS, HIDE_FOLDERS, NEW_PROJECT_PROMPT,
                     MORE_RANGE_PROMPT, RANGE_NOTE, NO_CURRENT, ROW, CLAIM_APART, EXPORT, Item, RowsModel, _table)
from .questions import (range_lines, range_note, RangeDialog, stock_use_text, hardcoded_use_text, AdoptDialog,
                        TreasureBandsDialog)
from .scanning import Scanning
from .managing import Managing
from .ranges import Ranges
from .otherranges import OtherRanges
from .showing import Showing
from .files import Files


class ProjectsPanel(Scanning, Managing, Ranges, OtherRanges, Showing, Files, QWidget):
    dock_changed = Signal()               # its problems may have changed (the bottom dock, `problems()`)

    def __init__(self, services):
        super().__init__()
        self._dock_rows = []              # what `problems()` answers, set by `_show_problems`
        self.projects = services["projects"]
        self.handoff = services["handoff"]
        self.handoff.accept_new_project(self.new_project)    # the Project menu's "New project…"
        self.handoff.accept_folder_action(self.folder_from_menu)    # the Project menu's Folders rows
        self.said = ""                    # the last thing said in the status line
        self.shown = None                 # the project open on the right
        self._pending, self._busy = [], False
        self._joinable = set()              # norm(folder) of those waiting that a read under way may serve
        self._thread = None
        self._handed = []                  # folders handed to the worker and not yet answered for (`_pump`)
        self._own = False                  # True while this panel keeps its own read (`_scan_done`)
        self._summed = None                # the sum-up last said, which a save told elsewhere updates
        self._told_timer = QTimer(self)    # a save told elsewhere: one refresh for a burst of them
        self._told_timer.setSingleShot(True)
        self._told_timer.setInterval(0)
        self._told_timer.timeout.connect(self._refresh_told)
        self.baseace = services.get("baseace")
        self.places = services.get("places")    # the server content folder, for New project and Adopt
        self.unsaved = services.get("unsaved")  # every panel's unsaved work, asked before files are moved
        self._base_asked = None            # what the worker is reading for base ACE, or None
        if self.baseace is not None:
            self.baseace.listen(self._base_changed)
        if self.places is not None and hasattr(self.places, "listen"):
            self.places.listen(self._place_changed)     # the client portal dat set or changed: its ClothingBase ids

        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        self.split = QSplitter(Qt.Horizontal)
        outer.addWidget(self.split)

        self._build_project_list()

        right = QWidget()
        col = QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        # the panel's first line while no project is current
        self.no_current = loose(QLabel(NO_CURRENT))
        self.no_current.setWordWrap(True)
        _f = self.no_current.font()
        _f.setBold(True)
        self.no_current.setFont(_f)
        self.no_current.hide()
        col.addWidget(self.no_current)
        self.buttons = {"new": self.new_project_btn}          # key -> what a click does: an Item of a menu, or a plain button

        item = self._build_project_rows(services)

        self._build_folders_page(item)
        self._build_ranges_page()
        col.addWidget(self.pages, 1)
        self._build_status_line(col)
        self.split.addWidget(right)
        self.split.setStretchFactor(1, 1)
        settings.restore_splitter(self.split, K + "split")
        self.split.splitterMoved.connect(lambda *_: settings.keep_splitter(self.split, K + "split"))

        if self.projects.registry.load_note:
            self.say(self.projects.registry.load_note)
        if self.projects.registry.join_note:
            # his ranges joined as the list was read: said once, and
            # kept in front of what the reading that follows says (`_lead`)
            self._result = self.projects.registry.join_note
            self.projects.registry.join_note = ""
            self.say(self._result)
        self.projects.listen(self._project_changed)
        if hasattr(self.projects, "watch_scans"):
            self.projects.watch_scans(self._folder_told)     # a save in any panel (`Projects.wrote`)
        self.refresh()
        self.rescan(everything=False)
        self.read_base()

    def _build_project_list(self):
        """The left: the projects, and "+ New project…" at the foot."""
        # left: the projects, and "+ New project…" at the foot; everything else
        # done to a project is its right click
        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(0, 0, 0, 0)
        self.plist = QListWidget()
        self.plist.setUniformItemSizes(True)
        self.plist.currentItemChanged.connect(lambda *_: self._picked_by_hand())
        self.plist.itemDoubleClicked.connect(self.make_current_by_hand)
        lay.addWidget(self.plist)
        rightclick.attach(self.plist, self._project_rows)
        self.new_project_btn = QPushButton(NEW_PROJECT)
        self.new_project_btn.setToolTip(
            "Make a project: with a server content folder set, its folder is made inside it, with the sub "
            "folders AC Toolkit makes in it (shown before anything is made); without one, it asks for the server "
            "content folder first")
        self.new_project_btn.clicked.connect(lambda _c=False: self.new_project())
        lay.addWidget(self.new_project_btn)
        self.split.addWidget(left)

    def _build_project_rows(self, services):
        """The project's right-click rows, File's rows, and the two things that reach outside the panel; gives back `item`, which makes a row of a menu."""
        def item(key, label, tip, slot, menu):
            act = Item(label, menu)
            act.setToolTip(tip)
            act.triggered.connect(lambda _=False, s=slot: s())
            menu.addAction(act)
            self.buttons[key] = act

        # the right clicks' rows: each is a thing the panel does, kept as a row with no button on
        # screen (core/rightclick.py shows it with its words, its greying and its tooltip)
        pmenu = QMenu("Project", self)
        pmenu.setToolTipsVisible(True)
        for key, label, tip, slot in (
                ("rename", "Rename…", "Change the picked project's name", self.rename_project),
                ("remove", DELETE_PROJECT, "Take the project out of the list; its folders and files "
                 "stay as they are unless you also send them to the bin", self.remove_project),
                ("adopt", "Adopt the content folder…", "Make a project of each folder in the server "
                 "content folder that holds a sql or json folder; nothing on disk changes",
                 self.adopt_content),
                ("intocontent", "Move into the content folder…", "Choose a project and move its files "
                 "into its own folder in the server content folder, sorted into the sub folders AC Toolkit "
                 "makes (sql\\weenies, sql\\landblocks, …), so the server and the Decal plugin can "
                 "load it; shown before anything moves", self.move_into_content),
                ("current", "Make this the current project", "Every panel saves new things into the "
                 "project picked here, as choosing it in the Project menu does", self.make_current)):
            item(key, label, tip, slot, pmenu)
        self.project_menu = pmenu
        # Rescan is File ▸ Reload from disk (F5), the one name for every re-read
        self.buttons["rescan"] = FileRow(RELOAD, self, lambda: self.rescan(),
                                         tip="Read every assigned folder again", section="open")
        # the export is a row of File,
        # Ctrl+S since it is the one thing here File offers
        self.buttons["export"] = FileRow(EXPORT, self, self.export_list,
                                         tip="Write the picked project's weenies to a .csv file")
        offer(services, "projects", self.file_rows)
        # the two things that reach outside the panel, replaced by a test
        self.bin = safewrite.trash
        self.show_folder = lambda folder: QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        return item

    def _build_folders_page(self, item):
        """The Pages, and their Folders heading: Assign… and New folder…, then the project's folders."""
        # two headings only: Folders and Ranges
        self.pages = Pages()
        # Folders: Assign… and New folder…, then the project's folders with what is in them
        page = QWidget()
        pl = QVBoxLayout(page)
        fbar = QWidget()
        fflow = Flow(fbar)
        fmenu = QMenu("Folders", self)
        fmenu.setToolTipsVisible(True)
        for key, words, tip in FOLDER_ROWS:
            slot = {"assign": self.assign_folder, "newfolder": self.new_folder,
                    "unassign": self.unassign_folder, "move": self.move_folder,
                    "delfolder": self.delete_folder}[key]
            if key in ("assign", "newfolder"):
                b = QPushButton(words)
                b.setToolTip(tip)
                b.clicked.connect(lambda _=False, s=slot: s())
                fflow.addWidget(b)
                self.buttons[key] = b
            else:
                item(key, words, tip, slot, fmenu)
        # the rows the folder tree's right click adds (they were buttons over the Weenies table)
        for key, label, tip, slot in (
                ("subfolder", "New subfolder…", "Make a folder inside the folder picked in the list",
                 self.new_subfolder),
                ("markfolder", "Reference folder", "Everything in the folder picked in the list, "
                 "now and later, is reference", lambda: self.mark_folder(True)),
                ("unmarkfolder", "Unmark folder", "The folder picked in the list is no longer reference",
                 lambda: self.mark_folder(False))):
            item(key, label, tip, slot, fmenu)
        # the Folders rows are also the menu bar's Project ▸ Folders, reached through the
        # handoff (`folder_from_menu`)
        self.folders_menu = fmenu
        pl.addWidget(fbar)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        self.tree.currentItemChanged.connect(lambda cur, _p=None: self._folder_picked(cur))
        # a right click on an assigned folder: Unassign…, Move…, then its subfolder and reference rows,
        # then Delete folder…; on a subfolder, the three rows that act on a folder of the tree
        rightclick.attach(self.tree, self._folder_rows)
        self.picked_folder = None          # (assigned folder, subfolder) picked, None for none
        pl.addWidget(self.tree, 1)
        self.folders_page = page
        self.pages.addTab(page, "Folders")

    def _build_ranges_page(self):
        """The Ranges heading: which numbers, the buttons, the map and the table of every range."""
        # Ranges: every range of every project, the map, and the table of the same things
        page = QWidget()
        pl = QVBoxLayout(page)
        rbar = QWidget()
        rflow = Flow(rbar)
        # which numbers the page shows: the same map, table and buttons for each
        self.space_box = QComboBox()                # as wide as its longest entry at any font; its row wraps
        self.space_box.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.space_box.addItems(list(pj.SPACES))
        self.space_box.setToolTip("Which numbers the map and the table show: WCIDs, recipe ids, wielded "
                                  "treasure types or ClothingBase ids. One kind's ranges never meet another's")
        self.space_box.currentTextChanged.connect(self.choose_space)
        rflow.addWidget(QLabel("Numbers:"))
        rflow.addWidget(self.space_box)
        for key, label, tip, slot in (
                ("addrange", "Add a range…", "Give the picked project a range of the numbers shown",
                 self.add_range),
                ("fitall", "Fit all", "Show every project's ranges at once", self.fit_all),
                ("fitproject", "Fit this project", "Fill the map with the picked project's ranges",
                 self.fit_project),
                ("nextfree", "Next free", "The picked project's next free number in the numbers shown, "
                 "and each band's", self.next_free)):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            rflow.addWidget(b)
            self.buttons[key] = b
        pl.addWidget(rbar)
        self.map = RangeMap()
        self.map.hovered.connect(self._map_hovered)
        self.map.clicked.connect(self.map_clicked)
        self.map.menu.connect(self.map_menu)
        self.map.selected.connect(self.map_selected)
        self.map.stretching.connect(self.edge_dragging)        # a bar's end dragged
        self.map.stretched.connect(self.edge_dropped)
        self.map.stretch_cancelled.connect(self.edge_cancelled)
        self.mapscroll = QScrollArea()
        self.mapscroll.setWidgetResizable(True)
        self.mapscroll.setWidget(self.map)
        self.mapscroll.setMinimumHeight(110)
        self.hover = Elided("Point at the map: the number, whose range and band it is in, and the "
                            "weenie there. Wheel to magnify, drag to move, click a range to see it closely.")
        self.overlaps = Elided()
        self.legend = legend()
        self.amodel = RowsModel(["Project", "Name", "What", "Kind", "First", "Last", "Taken", "Of", "Free",
                                 "Next free", "Of another kind"], numeric=(4, 5, 6, 7, 8, 9, 10))
        self.aview = _table(self.amodel)
        self.aview.setMinimumHeight(90)
        for column, width in enumerate((110, 110, 84, 130, 84, 84, 60, 60, 60, 80)):
            self.aview.setColumnWidth(column, width)
        self.asorted = None                # (column, order), None for the grouped order
        self.aview.horizontalHeader().setSortIndicatorShown(False)
        self.aview.horizontalHeader().sectionClicked.connect(self._ranges_header_clicked)
        self.aview.selectionModel().currentRowChanged.connect(self._range_row_picked)
        self.aview.setContextMenuPolicy(Qt.CustomContextMenu)       # his: right click in the table too
        self.aview.customContextMenuRequested.connect(self._table_menu)
        self.range_pick = None             # (project, range index, band index or None), or (None, first, last): free
        self.free_run = None               # the free run last clicked on the map
        self.stock_numbers = sorted(self.projects.stock)
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.mapscroll, 1)
        tl.addWidget(self.hover)
        tl.addWidget(self.overlaps)
        tl.addWidget(self.legend)
        self.rsplit = QSplitter(Qt.Vertical)
        self.rsplit.addWidget(top)
        self.rsplit.addWidget(self.aview)
        self.rsplit.setStretchFactor(0, 1)
        settings.restore_splitter(self.rsplit, K + "rangesplit")
        self.rsplit.splitterMoved.connect(lambda *_: settings.keep_splitter(self.rsplit, K + "rangesplit"))
        pl.addWidget(self.rsplit, 1)
        self.ranges_page = page
        self.pages.addTab(page, "Ranges")

    def _build_status_line(self, col):
        """The status line and the progress bar at the foot."""
        # one status line at the foot, under whichever heading is shown (its place)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        # a path is one long word on Windows and a wrapped label is as wide as its
        # longest word: his run of Nov 16 named this label, 1380 wide (`roomy.loose`)
        loose(self.status)
        self.status.setFixedHeight(40)
        col.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.hide()
        col.addWidget(self.progress)

    # ---- the questions put to the user ------------------------------------
    def ask_text(self, title, label, start=""):
        text, ok = QInputDialog.getText(self, title, label, QLineEdit.Normal, start)
        return text if ok else None

    def ask_choice(self, title, label, items):
        """The index of the item picked from a short list, or None when cancelled."""
        text, ok = QInputDialog.getItem(self, title, label, list(items), 0, False)
        return list(items).index(text) if ok and text in items else None

    def ask_folder(self, title, start=""):
        path = QFileDialog.getExistingDirectory(self, title, start)
        return path or None

    def range_dialog(self, start=None):
        """The dialog for a range of the picked project, showing every range in
        hand and checking what is typed against them (not against the one being
        changed, `_changing`)."""
        name, skip, space = self.current(), self._changing, self._sp()
        survey = self.projects.survey
        # the numbers ACE's own recipes, or wielded treasure tables, use (the old Recipe id and Treasure
        # type range windows said it as the numbers were typed; it is said here now)
        stock = {pj.RECIPE_IDS: (lambda: survey.stock_recipes, "recipes", "ids"),
                 pj.TREASURE_TYPES: (lambda: set(survey.stock_treasure.get("wielded", ()))
                                     | set(survey.stock_treasure.get("death", ())),
                                     "wielded treasure tables and death treasure types", "types"),
                 # the client portal dat's, once read with a dat set
                 pj.CLOTHING_IDS: (lambda: survey.stock_clothing, "ClothingBase tables (the client's dat)",
                                   "ids")}.get(space)

        def hold(a, b):
            """The floor and the top: a range already beyond one may be kept
            as it is or shrunk, never grown further."""
            if not self.hold_floor:
                return ""
            try:
                x, y = pj.parse_number(space, a, "first WCID"), pj.parse_number(space, b, "last WCID")
            except pj.ProjectError:
                return ""
            was = self.projects.registry.get(name).ranges_of(space)
            was = (was[skip].first, was[skip].last) if skip is not None and skip < len(was) else None
            return pj.floor_fault(space, x, y, was)

        def check(a, b):
            said = self.projects.registry.overlap_text(name, a, b, skip, space)
            use = stock_use_text(stock[0](), a, b, stock[1], stock[2], space) if stock else ""
            if space == pj.RECIPE_IDS:                  # ids ACE's code loads by number
                hard = hardcoded_use_text(a, b)
                use = f"{use} {hard}" if use and hard else use or hard
            return f"{said} {use}" if said and use else said or use
        dlg = RangeDialog(self, start, range_lines(self._ssurvey(space)), check,
                          self.ask_colour,
                          range_note(self.stock_top()) if prompts.asked(RANGE_NOTE) and space == pj.WCIDS else "",
                          space, limits=self.range_limits(space), hold=hold)
        if space != pj.WCIDS:                    # another number space
            dlg.setWindowTitle(f"{space} range")
        return dlg

    def range_limits(self, space):
        """The hints of New project ranges for the kind (`projectblocks.limits`): what ACE accepts less
        what Base ACE uses; None when they cannot be worked out."""
        try:
            return projectblocks.limits(space, projectblocks.stock_tops(self.projects).get(space))
        except Exception:
            return None

    def stock_top(self):
        """The highest WCID of ACE's own weenies, from the built-in library (one query,
        under a millisecond), or None when there is no library to read."""
        lib = baseace.library()
        try:
            return lib.highest("weenies") if lib is not None else None
        except Exception:                        # a library that cannot be read says nothing
            return None

    def ask_range(self, start=None):
        dlg = self.range_dialog(start)
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def bands_dialog(self, name, index):
        """The "Split into bands…" dialog for one range of a project."""
        survey = self.projects.survey
        r = survey.project(name).ranges[index]
        return BandsDialog(self, r, name, lambda a, b, kind: survey.holding(name, a, b, kind))

    def ask_bands(self, name, index):
        """The bands he wants for the range (a list, empty for none), or None."""
        dlg = self.bands_dialog(name, index)
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def band_dialog(self, name, index, band):
        """The dialog for one band of a range, checked against the range's others."""
        r = self.projects.registry.get(name).ranges[index]
        b = r.bands[band]

        def check(kind, first, last, note):
            try:
                pj.check_bands(r, [x for i, x in enumerate(r.bands) if i != band] + [pj.Band(
                    pj.parse_wcid(first, "first WCID"), pj.parse_wcid(last, "last WCID"), kind, note)])
            except pj.ProjectError as err:
                return str(err)
            return ""
        return BandDialog(self, (b.kind, b.first, b.last, b.note), check)

    def ask_band(self, name, index, band):
        """(kind, first, last, name) as typed for one band, or None."""
        dlg = self.band_dialog(name, index, band)
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def show_menu(self, actions, where):
        """A menu of (label, what to do) at a point of the screen, a None a line between groups."""
        menu = QMenu(self)
        for row in actions:
            if row is None:                      # a line between groups of rows
                menu.addSeparator()
                continue
            label, slot = row
            menu.addAction(label).triggered.connect(lambda _=False, s=slot: s())
        menu.exec(where)

    _changing = None
    _result = ""        # what a Delete did, kept in front of the lines the reading that follows says
    def confirm(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.Yes

    def move_dialog(self, text, listing):
        """The question before "Move into the content folder…" moves anything: the
        sentence, then the whole list in a box that scrolls (`projectfolders.listing`),
        then Move and Cancel."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Move into the content folder")
        lay = QVBoxLayout(dlg)
        said = QLabel(text)
        said.setWordWrap(True)
        lay.addWidget(said)
        box = QPlainTextEdit(listing)
        box.setReadOnly(True)
        box.setLineWrapMode(QPlainTextEdit.NoWrap)
        box.setMinimumHeight(240)
        lay.addWidget(box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Move")
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        dlg.said, dlg.box, dlg.buttons = said, box, buttons
        return dlg

    def ask_move(self, text, listing):
        return self.move_dialog(text, listing).exec() == QDialog.Accepted

    def ask_more_range(self, planned):
        """Whether to add a further range of a kind that has no free block left for the
        new project (`core/projectblocks.py`); can be turned off, then always yes."""
        return prompts.ask(MORE_RANGE_PROMPT, self, projectblocks.TITLE, projectblocks.no_block_text(planned),
                           buttons=("Add a range\u2026", "No range"))

    def more_range_numbers(self, space, size, has_block):
        """The first and last number of that further range, or None."""
        dlg = projectblocks.MoreRangeDialog(self, space, size, has_block)
        return dlg.value() if dlg.exec() == QDialog.Accepted else None

    def _confirm_new_project(self, text, folders="", server=""):
        """Before a new project's folders are made: nothing is written over (what is
        there is kept), so it can be turned off (`core/prompts.py`). `folders` is
        the list of folders to be made, kept behind the "Show Details\u2026" button with
        `server`, the words about the server's settings; a test reads the list from
        `new_project_folders` and the whole of it from `new_project_details` (both set
        before the question is asked). The ranges the project will get by itself
        (`new_project_ranges`, set by `new_project`: `core/projectblocks.py`) close the
        question, for reading only."""
        self.new_project_folders = folders
        ranges = projectblocks.plan_text(getattr(self, "new_project_ranges", None))
        text = f"{text}\n\n{ranges}" if ranges else text      # for reading: changed afterwards on the tab
        self.new_project_details = (server + "\n\nThe folders that will be made:\n" if server else "") + folders
        swap = prompts.swapped(self, "confirm")
        return prompts.ask(NEW_PROJECT_PROMPT, self, "New project", text,
                           instead=None if swap is None else (lambda: swap("New project", text)),
                           details=(SHOW_FOLDERS, HIDE_FOLDERS, self.new_project_details))

    def save_path(self, suggested):
        path, _ = QFileDialog.getSaveFileName(self, "Export the list", suggested, "CSV files (*.csv)")
        return path or None

    def tell(self, title, text):
        QMessageBox.information(self, title, text)

    def say(self, text):
        if self._result and not text.startswith(self._result):
            self._result = ""                    # something else was said: the result is no longer news
        self.said = text
        self.status.setText(text)
        self.status.setToolTip(text)

    def _refused(self, err, kept=""):
        """A refusal in a box, and on the status line after it: with `kept`, what stands
        unchanged ("Not changed: … is kept as it was.") said first, so the line left
        behind never reads as the change he was refused."""
        self.say(f"{kept} {err}" if kept else str(err))
        self.tell("Not done", str(err))

    # ---- what is picked -----------------------------------------------------
    def current(self):
        item = self.plist.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def _need_project(self):
        name = self.current()
        if name is None:
            self.say("Pick a project first, or make one with New project.")
        return name


def build(services):
    return ProjectsPanel(services)
