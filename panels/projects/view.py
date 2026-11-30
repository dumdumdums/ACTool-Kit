"""The Project panel: which folders and which WCID ranges belong to
which project, and what is wrong with them.

All the logic is in `core/projects.py` (the registry, the scan, every question);
this is the window on it. The registry is the "projects" service, so another panel
can ask it the same questions without importing this one.

**Where the work happens.** Reading a project's folders is on a worker thread
(`_Scanner`, one folder at a time, posted to a named slot with
`QMetaObject.invokeMethod`: a plain call would run on the thread drawing the
window). It uses the Weenie panel's folder index and its on-disk cache, so a folder
read before costs a stat per file. The window gets one finished folder at a time
and a progress count while a folder is read. The tables are filled from a `Survey`
already in hand; a model's `data()` only returns what it holds, with a fixed size
hint for every row, and its filter reads a text prepared when the rows were set.

The folder tree beside the weenie table is built from the paths in the scans
(`Survey.tree`), never by walking the disk here; the Events, Quests, Recipes and
Treasure pages show what the scan's thread classified (`core/projectsql.py`) - the
picked project's, every project's, or base ACE's own, which the same worker reads
(`_Scanner.read_base`, `core/projectbase.py`) when the panel opens and when the base
ACE folder changes, and the `projects` service keeps (`Projects.set_base`). Recipe id
ranges are set on the Recipes page ("Recipe id ranges"), and wielded treasure type
ranges and their named bands on the Treasure page ("Treasure type ranges"), not in
the Ranges menu: they are not WCIDs, each is a number space of its own, and they are
not drawn on the map (core/projects.py says why).

**Nothing is fixed for him.** Problems are listed, with where they are. The only
things this panel changes are the project list (kept in the toolkit's own data
folder), a folder he asked it to make (New folder, New subfolder), a `.csv` he
chose the name of (Export), and the files he selects and sends to the system's bin
with "Delete…", after a question that lists them. A file the bin refuses is named
and left where it is; nothing is ever deleted outright. "Open in the Weenie panel"
goes through the handoff; an event, quest, recipe or treasure file has no exchange
to open it elsewhere, so those pages offer "Show in folder".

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
by `add_wcids_to_ranges`, the one question the Weenies page's "Add to ranges" asks.
A project with a Controllers band and no Levers band (a band of "Controllers and
levers" from before levers had a kind loads as Controllers) is offered "Split off a
Levers band…" on that band: he says where the Levers part starts, nothing renumbers.

Every question the user is asked - a name, a folder, a range, a band, a yes or no, a
file to write - goes through one method of the panel (`ask_text`, `ask_folder`,
`ask_range`, `ask_bands`, `ask_band`, `ask_recipe_range`, `ask_treasure_range`,
`ask_treasure_bands`, `ask_choice`, `confirm`, `save_path`, `tell`,
`show_menu`), and so do the two things that reach outside it (`bin`, which moves one
file to the system's bin, and `show_folder`), so a test can replace them.

**Where the code is** (the Landblock editor's split, #446, and the Weenie panel's,
#458, the pattern). This file holds `ProjectsPanel` - `__init__` (every widget built,
every `ask_*` hook and `bin` and `show_folder` a test replaces), the questions put to
the user, `say`, `current` and `_need_project`, and `_confirm_new_project` - and
`build`. The panel's other methods are in mixins beside it, each one job, moved whole
and unchanged: `scanning.py` (`Scanning`, with the worker `_Scanner`: folders and base
ACE read on the worker thread, the progress and sum-up said, the worker stopped at
close), `githubmenu.py` (`GitHubMenu`: the GitHub drop-down - signing in and out, a
project's repo, History and restoring, Base ACE updates), `managing.py` (`Managing`:
projects made, adopted, renamed and deleted, their folders, the current project and its
template, a project picked), `ranges.py` (`Ranges`: WCID ranges, "All ranges…", the
Ranges page's map and table and their right clicks, bands, the next free WCID),
`otherranges.py` (`OtherRanges`: treasure type ranges and their bands, recipe id
ranges), `showing.py` (`Showing`: `refresh`, the folder tree and the weenie table, the
Problems, Events, Quests, Recipes and Treasure pages) and `files.py` (`Files`: Delete…,
reference marks, a new subfolder, WCIDs claimed into ranges, stock tables marked as
meant, Show in folder, Open in the Weenie panel, the `.csv` export). The dialogs behind
the number questions are `questions.py`; the Events, Quests, Recipes and Treasure
pages' list and the tables' right click `pages.py`; the words, constants, table model
and small helpers they share `common.py`; the map `rangeview.py`. Every name they define
is imported here too, so `panels.projects.view` still answers for each.
"""
import atexit
import os
import weakref

from PySide6.QtCore import (QAbstractTableModel, QFile, QMetaObject, QModelIndex, QObject, QPoint, QSize,
                            QSortFilterProxyModel, Qt, QThread, QTimer, QUrl, Signal, Slot)
from PySide6.QtGui import QAction, QBrush, QColor, QDesktopServices, QKeySequence, QPalette, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout, QHeaderView, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QSizePolicy, QSplitter, QTableView, QTableWidget, QTableWidgetItem,
                               QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from core import baseace, baselib, baseupdate, emotefiles
from core import github, githubhistory, githubsignin, githubsync, githubuse, githubwindows
from core.fileact import RELOAD, FileRow, offer
from core import rightclick
from core import projectbase as pb
from core import projectfolders
from core import prompts
from core import projects as pj
from core import projectsql as psql
from core.pathsay import said as native
from core import rangemap as rm
from core import settings
from core import windowfit
from core.roomy import Flow, Pages, WrapRows, loose, narrow

from .rangeview import BandDialog, BandsDialog, Elided, RangeMap, legend

# The panel's other modules (this docstring says which holds what). Every name they
# define, and every name imported above, is still answered for by `panels.projects.view`.
from .common import (K, ALL_RANGES, EXCLUDE, KEEP, DELETE_PROJECT, NAME_COLUMN, FILE_COLUMN, FILE_WIDTH,
                     SHOW_FOLDERS, HIDE_FOLDERS, NEW_PROJECT_PROMPT, RANGE_NOTE, DONT_SHOW, NO_PROJECT_YET,
                     NO_CURRENT, ROW, GITHUB, GITHUB_SIGN_IN, GITHUB_SIGN_OUT, GITHUB_BY_BROWSER,
                     GITHUB_BY_TOKEN, GITHUB_UPLOAD, GITHUB_NEW, GITHUB_ATTACH, GITHUB_LATEST, GITHUB_INTO,
                     GITHUB_HISTORY, GITHUB_FILE_HISTORY, GITHUB_BASE_ACE, GITHUB_SHIPPED, CLAIM_APART,
                     EXPORT, Item, RowsModel, TextFilter, _giving, _table, PROJECT, EVERY, BASE, SCOPES,
                     selected_rows, selected_paths, OPEN_WEENIE, MARK, UNMARK, DELETE, SHOW)
from .pages import ListPage, RowMenu
from .questions import (range_lines, range_note, RangeDialog, recipe_range_lines, treasure_range_lines,
                        RecipeRangeDialog, stock_use_text, AdoptDialog, TreasureBandsDialog)
from .scanning import _Scanner, Scanning
from .githubmenu import GitHubMenu
from .managing import Managing
from .ranges import Ranges
from .otherranges import OtherRanges
from .showing import Showing
from .files import Files


class ProjectsPanel(Scanning, GitHubMenu, Managing, Ranges, OtherRanges, Showing, Files, QWidget):
    def __init__(self, services):
        super().__init__()
        self.projects = services["projects"]
        self.handoff = services["handoff"]
        self.handoff.accept_new_project(self.new_project)    # the Project menu's "New project…"
        self.said = ""                    # the last thing said in the status line
        self.shown = None                 # the project open on the right
        self._pending, self._busy = [], False
        self._thread = None
        self._since = None                 # `Projects.told` of the folder the worker is reading
        self._own = False                  # True while this panel keeps its own read (`_scan_done`)
        self._summed = None                # the sum-up last said, which a save told elsewhere updates
        self._told_timer = QTimer(self)    # a save told elsewhere: one refresh for a burst of them
        self._told_timer.setSingleShot(True)
        self._told_timer.setInterval(0)
        self._told_timer.timeout.connect(self._refresh_told)
        self.baseace = services.get("baseace")
        self.places = services.get("places")    # the server content folder, for New project and Adopt
        self._base_asked = None            # what the worker is reading for base ACE, or None
        if self.baseace is not None:
            self.baseace.listen(self._base_changed)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        self.split = QSplitter(Qt.Horizontal)
        outer.addWidget(self.split)

        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel("Projects"))
        self.plist = QListWidget()
        self.plist.setUniformItemSizes(True)
        self.plist.currentItemChanged.connect(lambda *_: self._picked_by_hand())
        self.plist.itemDoubleClicked.connect(self.make_current_by_hand)
        lay.addWidget(self.plist)
        rightclick.attach(self.plist, self._project_rows)
        self.delete_project_btn = QPushButton(DELETE_PROJECT)
        self.delete_project_btn.setToolTip("Take the picked project out of the list; its folders and files stay "
                                           "as they are unless you also send them to the bin")
        self.delete_project_btn.clicked.connect(lambda _c=False: self.remove_project())
        lay.addWidget(self.delete_project_btn)
        self.split.addWidget(left)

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
        bar = QWidget()
        flow = Flow(bar)
        self.buttons = {}          # key -> what a click does: an Item of a menu, or a plain button
        self.menu_buttons = {}     # "project", "folders", "ranges" -> the drop-down button
        for group, title, items in (
                ("project", "Project", (
                    ("new", "New project…", "Make a project: with a server content folder set, its "
                     "folder is made inside it, laid out as ACE lays out a content folder (shown "
                     "before anything is made); without one, it asks for the server content folder first", self.new_project),
                    ("rename", "Rename…", "Change the picked project's name", self.rename_project),
                    ("remove", "Delete project…", "Take the project out of the list; its folders and files "
                     "stay as they are unless you also send them to the bin", self.remove_project),
                    ("adopt", "Adopt the content folder…", "Make a project of each folder in the server "
                     "content folder that holds a sql or json folder; nothing on disk changes",
                     self.adopt_content),
                    ("current", "Make this the current project", "Every panel saves new things into the "
                     "project picked here, as choosing it in the Project menu does", self.make_current))),
                ("folders", "Folders", (
                    ("assign", "Assign…", "Add an existing folder to the picked project", self.assign_folder),
                    ("newfolder", "New folder…", "Make a folder on disk and assign it to the picked project",
                     self.new_folder),
                    ("unassign", "Unassign", "Take the picked folder out of the project; the folder stays on disk",
                     self.unassign_folder),
                    ("move", "Move this folder to another project…", "Give the picked folder to another "
                     "project; the folder and its files stay where they are", self.move_folder),
                    ("delfolder", "Delete folder… (to the bin)", "Take the picked folder out of the project "
                     "and send it, with everything in it, to the system's bin, after a question",
                     self.delete_folder))),
                ("ranges", "Ranges", (
                    ("addrange", "Add…", "Give the picked project a range of WCIDs", self.add_range),
                    ("setrange", "Change…", "Change the picked range", self.change_range),
                    ("delrange", "Remove", "Take the picked range away from the project",
                     self.remove_range),
                    ("rlevers", "Split off a Levers band…", "Cut the Building blocks band picked on the Ranges "
                     "page in two, the upper part a Levers band, for a project with no Levers band yet (a "
                     "band of \"Controllers and levers\" loads as Building blocks). Nothing is renumbered",
                     self.split_levers)))):
            menu = QMenu(title, self)
            menu.setToolTipsVisible(True)
            for key, label, tip, slot in items:
                item = Item(label, menu)
                item.setToolTip(tip)
                item.triggered.connect(lambda _=False, s=slot: s())
                menu.addAction(item)
                self.buttons[key] = item
            b = QPushButton(title)
            b.setMenu(menu)
            b.setToolTip({"project": "New, rename, delete and adopt projects, and make one the current project",
                          "folders": "Assign, make, unassign, move and delete the picked project's folders",
                          "ranges": "Add, change and remove the picked project's WCID ranges"}[group])
            flow.addWidget(b)
            self.menu_buttons[group] = b
        b = QPushButton("Open in the Weenie panel")
        b.setToolTip("Show only this project's folders in the Weenie panel")
        b.clicked.connect(lambda _=False: self.open_in_weenie_panel())
        flow.addWidget(b)
        self.buttons["open"] = b
        # Rescan is File ▸ Reload from disk (F5), the one name for every re-read
        self.buttons["rescan"] = FileRow(RELOAD, self, lambda: self.rescan(),
                                         tip="Read every assigned folder again", section="open")
        # the export is a row of File,
        # Ctrl+S since it is the one thing here File offers
        self.buttons["export"] = FileRow(EXPORT, self, self.export_list,
                                         tip="Write the picked project's weenies to a .csv file")
        offer(services, "projects", self.file_rows)
        # GitHub, last in the row,
        # and there only while Project ▸ Use GitHub for projects is ticked ("I only want
        # the github repo options to show up if they have the github option enabled");
        # no highlight of its own (his). Its menu: who is signed in, greyed, then the one
        # thing that works now (core/githubuse.py, core/githubsignin.py).
        self.github = services.get("github")
        self.github_menu = None
        if self.github is not None:
            self.github_menu = QMenu(GITHUB, self)
            self.github_menu.setToolTipsVisible(True)
            # filled again as it opens: the project picked may have changed, and the greyed
            # row counts what changed in its folder now
            self.github_menu.aboutToShow.connect(lambda: self.fill_github())
            b = QPushButton(GITHUB)
            b.setMenu(self.github_menu)
            b.setToolTip("Sign in to GitHub, and keep the project picked in a repo of yours")
            flow.addWidget(b)
            self.menu_buttons["github"] = b
            self.fill_github()
            self.github.listen(self._github_changed)
        col.addWidget(bar)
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
        # the picked project's ranges and how full each is: in sight on every page
        self.rangeline = Elided()
        self.all_ranges_btn = QPushButton(ALL_RANGES)
        self.all_ranges_btn.setToolTip("Every range of this project, with each band's taken and size")
        self.all_ranges_btn.clicked.connect(lambda _c=False: self.show_all_ranges())
        rl = QHBoxLayout()
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.rangeline, 1)
        rl.addWidget(self.all_ranges_btn)
        col.addLayout(rl)
        # the two things that reach outside the panel, replaced by a test
        self.bin = lambda path: QFile.moveToTrash(path)
        self.show_folder = lambda folder: QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

        self.pages = Pages()
        # weenies
        page = QWidget()
        pl = QVBoxLayout(page)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by WCID or name")
        self.filter.setClearButtonEnabled(True)
        self.count = QLabel("")
        pl.addWidget(self.filter)
        pl.addWidget(self.count)
        wbar = QWidget()
        wflow = Flow(wbar)
        self.hide_refs = QCheckBox("Hide reference files")
        self.hide_refs.setToolTip("Leave the files marked as reference out of the table")
        self.hide_refs.setChecked(bool(settings.load_value(K + "hiderefs", False)))
        self.hide_refs.toggled.connect(self._hide_refs_toggled)
        wflow.addWidget(self.hide_refs)
        for key, label, tip, slot in (
                ("claim", "Add to ranges",
                 "Give the project every selected WCID that is not inside its ranges yet",
                 self.claim_selected),
                ("markref", "Mark as reference", "The selected files are kept to look at: they raise "
                 "no problem and take no WCID", lambda: self.mark_reference(self.weenie_paths(), True)),
                ("unmarkref", "Unmark", "The selected files count as the project's content again",
                 lambda: self.mark_reference(self.weenie_paths(), False)),
                ("delete", "Delete…", "Move the selected files to the system's bin, after a question",
                 lambda: self.delete_files(self.weenie_paths())),
                ("subfolder", "New subfolder…", "Make a folder inside the folder picked in the tree",
                 self.new_subfolder),
                ("markfolder", "Reference folder", "Everything in the folder picked in the tree, "
                 "now and later, is reference", lambda: self.mark_folder(True)),
                ("unmarkfolder", "Unmark folder", "The folder picked in the tree is no longer reference",
                 lambda: self.mark_folder(False))):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            wflow.addWidget(b)
            self.buttons[key] = b
        pl.addWidget(wbar)
        self.wmodel = RowsModel(["WCID", "Name", "Type", "Status", "Band", "File"], numeric=(0,))
        self.wproxy = TextFilter()
        self.wproxy.setSourceModel(self.wmodel)
        self.wview = _table(self.wmodel, self.wproxy, many=True)
        self.wmenu = RowMenu(self.wview, self.wproxy, self.wmodel, self.mark_reference, self.delete_files,
                             lambda: ((OPEN_WEENIE, self.open_row_in_weenie_panel),
                                      (SHOW, lambda: self.show_in_folder(self.weenie_paths())),
                                      ("Add to ranges", self.claim_selected), None)
                             + (((GITHUB_FILE_HISTORY, self.github_history_of_selected), None)
                                if self.github_history_offered() else ()),
                             more=lambda: rightclick.from_rows(self.file_rows, self.buttons["rescan"]))
        self.wview.doubleClicked.connect(lambda _i: self.open_row_in_weenie_panel())
        # his: the name gets the room and the file little of it; a name still
        # too long goes on to a second line (`core.roomy.WrapRows`)
        wh = self.wview.horizontalHeader()
        wh.setStretchLastSection(False)
        wh.setSectionResizeMode(NAME_COLUMN, QHeaderView.Stretch)
        self.wview.setColumnWidth(FILE_COLUMN, FILE_WIDTH)
        self.wview.setWordWrap(True)
        self.wview.setTextElideMode(Qt.ElideRight)
        self.wwrap = WrapRows(self.wview, NAME_COLUMN, self._names_shown, ROW.height())
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        self.tree.currentItemChanged.connect(lambda *_: self._fill_weenies())
        # a right click on a folder of the tree: the three buttons over the table that act
        # on the folder picked in it (core/rightclick.py)
        rightclick.attach(self.tree, lambda hit: [self.buttons["subfolder"], None, self.buttons["markfolder"],
                                                  self.buttons["unmarkfolder"]] if hit is not None else [])
        self.picked_folder = None          # (assigned folder, subfolder) shown, None for all
        self.sorted_by = (0, Qt.AscendingOrder)
        self.wview.horizontalHeader().setSortIndicatorShown(True)
        self.wview.horizontalHeader().setSortIndicator(0, Qt.AscendingOrder)
        self.wview.horizontalHeader().sectionClicked.connect(self._header_clicked)
        self.filter.textChanged.connect(self._filtered)
        self.wsplit = QSplitter(Qt.Horizontal)
        self.wsplit.addWidget(self.tree)
        self.wsplit.addWidget(self.wview)
        self.wsplit.setStretchFactor(1, 1)
        self.wsplit.setSizes([200, 600])
        settings.restore_splitter(self.wsplit, K + "treesplit")
        self.wsplit.splitterMoved.connect(lambda *_: settings.keep_splitter(self.wsplit, K + "treesplit"))
        pl.addWidget(self.wsplit, 1)
        self.pages.addTab(page, "Weenies")
        # folders and ranges
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.addWidget(_giving(QLabel("Folders")))
        self.folders = QListWidget()
        self.folders.setUniformItemSizes(True)
        pl.addWidget(self.folders)
        pl.addWidget(_giving(QLabel("WCID ranges")))
        self.rmodel = RowsModel(["First", "Last", "Name", "Taken", "Of", "Next free", "Taken by other projects"],
                                numeric=(0, 1, 3, 4, 5, 6))
        self.rview = _table(self.rmodel)
        pl.addWidget(self.rview)
        # a right click on a folder or a range: the Folders and Ranges drop-downs' rows for the
        # one picked, and the Ranges page's Split into bands…, which acts on the range picked
        # here while this page is shown (`_picked_range`) (core/rightclick.py)
        rightclick.attach(self.folders, lambda hit: [self.buttons["unassign"], self.buttons["move"], None,
                                                     self.buttons["delfolder"]] if hit is not None else [])
        rightclick.attach(self.rview, lambda hit: [self.buttons["setrange"], self.buttons["delrange"], None,
                                                   rightclick.Row(self.buttons["rsplit"], shown=True)]
                          if hit is not None else [])
        self.pages.addTab(page, "Folders and ranges")
        # problems
        page = QWidget()
        pl = QVBoxLayout(page)
        self.pmodel = RowsModel(["Problem", "Project", "What", "Where"])
        self.pview = _table(self.pmodel)
        pl.addWidget(self.pview)
        self.pages.addTab(page, "Problems")
        self.other_note = _giving(QLabel(""))
        self.other_note.setWordWrap(True)
        self.other_note.setFixedHeight(34)
        pl.insertWidget(0, self.other_note)
        # events, quests, recipes and treasure tables, over every project
        acts = (("show", "Show in folder", "Open the folder the selected file is in", self.show_in_folder),
                ("markref", "Mark as reference", "The selected files raise no problem and take no name "
                 "or id", lambda paths: self.mark_reference(paths, True)),
                ("unmarkref", "Unmark", "The selected files count as content again",
                 lambda paths: self.mark_reference(paths, False)),
                ("delete", "Delete…", "Move the selected files to the system's bin, after a question",
                 self.delete_files))
        shown = self._others_scope
        self.events = ListPage(["Event", "Start in seconds (start_Time)", "Starts (UTC)", "End in seconds (end_Time)", "Ends (UTC)", "State",
                                "Status", "Project", "File"], (1, 3), "event", acts, shown)
        self.quests = ListPage(["Quest", "Wait in seconds (min_Delta)", "Wait between solves", "Solve limit (max_Solves)",
                                "Solves allowed", "Message", "Account-wide", "Status", "Project", "File"],
                               (1, 3), "quest", acts, shown)
        self.recipes = ListPage(["Recipe id", "Makes", "Success WCID (item rewarded)", "Cook book rows", "Status",
                                 "Project", "File"], (0, 2, 3), "recipe", acts, shown)
        self.treasure = ListPage(["Treasure type", "Table", "Rows", "Status", "Project", "File"],
                                 (0, 2), "treasure table", acts + (
                                     ("meant", "Edited on purpose",
                                      "Edited on purpose - not a problem: the selected files' stock treasure "
                                      "tables were changed on purpose and leave the Problems list (kept per project)",
                                      lambda paths: self.mark_meant(paths, True)),
                                     ("unmeant", "A problem again",
                                      "The selected files' stock treasure tables are listed as problems again",
                                      lambda paths: self.mark_meant(paths, False))), shown)
        # the picked project's recipe id ranges: a number space of their own, kept on this page
        rmenu = QMenu("Recipe id ranges", self)
        rmenu.setToolTipsVisible(True)
        for key, label, tip, slot in (
                ("addrecipe", "Add…", "Give the picked project a range of recipe ids (not WCIDs)",
                 self.add_recipe_range),
                ("setrecipe", "Change…", "Change one of the picked project's recipe id ranges",
                 self.change_recipe_range),
                ("delrecipe", "Remove", "Take one of the picked project's recipe id ranges away",
                 self.remove_recipe_range),
                ("nextrecipe", "Next id", "The picked project's next free recipe id", self.next_recipe_id)):
            item = Item(label, rmenu)
            item.setToolTip(tip)
            item.triggered.connect(lambda _=False, s=slot: s())
            rmenu.addAction(item)
            self.buttons[key] = item
        b = QPushButton("Recipe id ranges")
        b.setMenu(rmenu)
        b.setToolTip("Add, change and remove the picked project's recipe id ranges, and its next free id")
        self.recipes.flow.addWidget(b)
        self.recipe_button = b
        # the picked project's wielded treasure type ranges and their named bands
        tmenu = QMenu("Treasure type ranges", self)
        tmenu.setToolTipsVisible(True)
        for key, label, tip, slot in (
                ("addtreasure", "Add…", "Give the picked project a range of wielded treasure types "
                 "(the numbers a weenie's WieldedTreasureType names; not WCIDs)", self.add_treasure_range),
                ("settreasure", "Change…", "Change one of the picked project's treasure type ranges; "
                 "its bands stay where they are", self.change_treasure_range),
                ("bandtreasure", "Bands…", "Divide one of the picked project's treasure type ranges "
                 "into bands named for what their tables are for", self.treasure_bands),
                ("deltreasure", "Remove", "Take one of the picked project's treasure type ranges away",
                 self.remove_treasure_range),
                ("nexttreasure", "Next id", "The picked project's next free wielded treasure type, "
                 "and each band's", self.next_treasure_id)):
            item = Item(label, tmenu)
            item.setToolTip(tip)
            item.triggered.connect(lambda _=False, s=slot: s())
            tmenu.addAction(item)
            self.buttons[key] = item
        b = QPushButton("Treasure type ranges")
        b.setMenu(tmenu)
        b.setToolTip("Add, change, band and remove the picked project's wielded treasure type ranges, "
                     "and its next free type")
        self.treasure.flow.addWidget(b)
        self.treasure_button = b
        for widget, title in ((self.events, "Events"), (self.quests, "Quests"),
                              (self.recipes, "Recipes"), (self.treasure, "Treasure")):
            self.pages.addTab(widget, title)
        # every range of every project: the map, and the table of the same things
        page = QWidget()
        pl = QVBoxLayout(page)
        rbar = QWidget()
        rflow = Flow(rbar)
        # which numbers the page shows: the same map, table and buttons for each
        self.space_box = narrow(QComboBox())
        self.space_box.addItems(list(pj.SPACES))
        self.space_box.setToolTip("Which numbers the map and the table show: WCIDs, recipe ids, wielded "
                                  "treasure types or ClothingBase ids. One kind's ranges never meet another's")
        self.space_box.currentTextChanged.connect(self.choose_space)
        rflow.addWidget(_giving(QLabel("Numbers:")))
        rflow.addWidget(self.space_box)
        for key, label, tip, slot in (
                ("fitall", "Fit all", "Show every project's ranges at once", self.fit_all),
                ("fitproject", "Fit this project", "Fill the map with the picked project's ranges",
                 self.fit_project),
                ("rchange", "Change…", "Change the range or the band picked on the map or in the table",
                 self.change_picked),
                ("rremove", "Remove", "Take the picked range, or the picked band, away",
                 self.remove_picked),
                ("rsplit", "Split into bands…", "Divide the picked range into bands by kind: creatures "
                 "here, items there", self.split_into_bands),
                ("raddhere", "Add a range here…", "Give the picked project a range over the free run "
                 "last clicked on the map", self.add_range_here),
                ("nextfree", "Next free", "The picked project's next free WCID, and each band's",
                 self.next_free)):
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
        col.addWidget(self.pages, 1)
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
        dlg = RangeDialog(self, start, range_lines(self._ssurvey(space)),
                          lambda a, b: self.projects.registry.overlap_text(name, a, b, skip, space),
                          self.ask_colour,
                          range_note(self.stock_top()) if prompts.asked(RANGE_NOTE) and space == pj.WCIDS else "")
        if space != pj.WCIDS:                    # another number space
            dlg.setWindowTitle(f"{space} range")
        return dlg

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
        """A menu of (label, what to do) at a point of the screen."""
        menu = QMenu(self)
        for label, slot in actions:
            menu.addAction(label).triggered.connect(lambda _=False, s=slot: s())
        menu.exec(where)

    _changing = None
    _result = ""        # what a Delete did, kept in front of the lines the reading that follows says
    _history = None     # (project, root, token, link, trees) while the History window is open
    def confirm(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.Yes

    def _confirm_new_project(self, text, folders="", server=""):
        """Before a new project's folders are made: nothing is written over (what is
        there is kept), so it can be turned off (`core/prompts.py`). `folders` is
        the list of folders to be made, kept behind the "Show Details\u2026" button with
        `server`, the words about the server's settings; a test reads the list from
        `new_project_folders` and the whole of it from `new_project_details` (both set
        before the question is asked)."""
        self.new_project_folders = folders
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

    def _refused(self, err):
        self.say(str(err))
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
