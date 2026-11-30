"""The Placement panel's second page, "Relative placement generator": one
generator's rows that spawn around it - each at its own spot relative to it, or
scattered around it - laid out on a plain grid with no landblock or dungeon under
it: a boss ring, a wave line, a field of rabbits, to be dropped anywhere later.

What is built is the map page's own `core.placeedit.Building`, in its generator
mode, with no floor plan and the generator at the middle of the grid
(`core.placealone.alone`): placing, dragging, turning, copying, deleting, the undo,
the ring, line and grid templates and the SQL are the map's code, used, not
copied. The grid is the map's own widget (`view.MapView`) in its "no floor plan"
state. The generator's facing can be turned for the preview, to see the rows turn
with it as the server turns them; no row changes.

**It opens on a generator.** A new one is already there, from the toolkit's base
generator template (`core.encounter.templates.new_generator`, through
`placealone.new_generator_weenie`): a name ("New Generator" until he types) and no
rows. "Open a generator…" opens a weenie file he picks in the system's file
dialog instead, read here directly (one small file), with no weenie folder needed;
"Open as the generator" on the Weenies tab still opens one from the weenie
folders, read on the worker (`Worker.read_generator`). An opened generator's rows
relative to it and scattered around it are laid out to edit; its other rows -
Contain, Shop, Specific in a cell, at the generator - are listed and written back
exactly as they were read.

**Two ways to make its rows**, picked at the top: "Each thing at its own spot
(relative)" - Specific with cell 0, drawn where the server puts each - or
"Scattered around the generator" - Scatter rows, drawn as the square the server
picks a spot in, with the generator's GeneratorRadius set from "Radius" (on the row,
scattered only)
(`core.placealone`'s docstring has ACE's lines). Switching with rows present asks
once and converts them (`to_scatter`, `to_relative`). A generator opened with
both kinds keeps both; the way shown is the majority's.

**Adding weenies.** "Add weenie…" opens a small search (`WeeniePick`, the Weenies
tab's own `NameModel` over the weenie folders' and the shipped names); relative,
the next click on the grid places it (Esc cancels); scattered, the row is added at
once. The Weenies tab with "Click to place" still works as it did.

**Saving into the project.** The project is the current one, chosen in the
Project menu (one for every panel; the page has no project choice of its own and
names it in the generator's drop-down): one with a folder and a WCID range,
`core.encounter.stubs.current_gate`. Save writes a new generator as a new weenie
file in its Weenies/Generators folder (`core/projectfolders.py`, found as he
spelt it or made as the file is written): the WCID the project's next free number, from its Generators
band when it has one (`Projects.next_free(..., kind=GENERATORS)`), shown on the
line under the tools before saving and asked in Save's question; class name
`<WCID>-<NameInCamelCase>`, file `<WCID> <Name>.sql`; never over a file already
there. From then on the page knows its file, and Save rewrites it - only after a
yes, and only when it first comes back byte for byte, as an opened generator's
file is. With no project, Save says so and offers "Save as…" (the rows alone, to
a file chosen) instead.

**With no floor there is no height to take**: each thing has a height offset,
typed, 0 until set.

**Where the work happens.** Reading a weenie's file, the folders' names and the
footprints is the worker's, shared with the map page through the panel (its
signals, its facts and footprints); a file opened with "Open a generator…" is one
small file, read at the click. Everything here is a few dozen rows: laid out on
the window thread when something changes, never in a paint.

Nothing is written but by File ▸ Save generator (after a yes) and "Save generator as…"
(where the user chooses), rows of the window's File menu while this page is shown. Every question goes through the panel's `ask_…` methods or this page's
`ask_open_file` and `ask_weenie`, so a test can replace them.
"""
import math
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListView, QListWidget, QListWidgetItem, QMenu,
                               QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QSplitter,
                               QToolButton, QVBoxLayout, QWidget, QWidgetAction)

from core.fileact import FileRow
from core import baseace, newgen, placealone, placeedit, placement, projectfolders, rightclick, settings
from core.encounter import stubs
from core.roomy import Flow, Pages, narrow
from core.projects import NO_PROJECT, check_wcid

from . import view as V
from .floatview import FloatPanel

K = V.K + "alone."
HOLD_KEY = "placement.alone"         # `Projects.hold`: the number of a new generator not saved
NEW_NAME_TIP = ("The new generator's Name; its class name is <WCID>-<NameInCamelCase> and "
                "its file <WCID> <Name>.sql")
OPENED_NAME_TIP = ("The generator's Name. File \u25b8 Save generator writes a changed name into the weenie's Name "
                   "property; the file is not renamed and its class name is left as it is.")
GENERATOR_COLOUR = QColor(255, 255, 255)
GEN_LETTERS = 16                   # the generator's name on its drop-down, cut short past this
PICK_ROWS = 12                     # rows the Add weenie search shows without scrolling
MODES = (("Each thing at its own spot (relative)", placealone.RELATIVE_MODE),
         ("Scattered around the generator", placealone.SCATTER_MODE))


class WeeniePick(QDialog):
    """Find a weenie by WCID or part of its name, over the names the page has."""

    def __init__(self, parent, names):
        super().__init__(parent)
        self.setWindowTitle("Add a weenie to the generator")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Its WCID or part of its name")
        self.model = V.NameModel()
        self.model.all = list(names)
        self.model.set_filter("")
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setUniformItemSizes(True)
        self.list.setMinimumHeight(V.ROW.height() * PICK_ROWS + 4)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v = QVBoxLayout(self)
        v.addWidget(self.search)
        v.addWidget(self.list, 1)
        v.addWidget(buttons)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self.accept)
        self.list.doubleClicked.connect(lambda *_a: self.accept())
        self._filter("")

    def _filter(self, text):
        self.model.set_filter(text)
        if self.model.rowCount():
            self.list.setCurrentIndex(self.model.index(0, 0))

    def wcid(self):
        i = self.list.currentIndex()
        return i.data(Qt.UserRole) if i.isValid() else None


class GeneratorAlone(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.b = None                     # the placeedit.Building, once a generator is begun
        self.sel = None                   # the row picked: an index into b.items
        self.to_place = None              # the WCID a click places (the Weenies tab)
        self.adding = None                # the WCID "Add weenie…" places at the next click
        self.thing_row = []               # what the map draws, in order -> row index
        self.is_new = True                # in no file yet
        self.source = None                # the generator's weenie file, once it has one
        self.opened = None                # that weenie as read, when its file reads back whole
        self.loaded = 0                   # how many rows that file had when read
        self.opening = None               # the WCID the worker was asked for
        self.dirty = False                # edits not written anywhere
        if getattr(panel.projects, "hold", None) is not None:
            panel.projects.hold(HOLD_KEY, self.held_wcids)
        self.asked = set()                # WCIDs already looked for in the folders
        self._project, self._folder, self.gate_message = None, None, ""   # fill_projects
        self.ghosts = []
        self.things, self.flagged = [], set()
        self._holders = []

        # -- the tools and the grid --
        centre = QWidget()
        cv = QVBoxLayout(centre)
        cv.setContentsMargins(0, 0, 0, 0)
        tools = QWidget()
        flow = Flow(tools)
        self.mode_box = narrow(QComboBox(), 14)
        for label, mode in MODES:
            self.mode_box.addItem(label, mode)
        self.mode_box.setToolTip(
            "How the generator's rows are made. Relative: each thing at a spot of its own, "
            "an offset from the generator (where_Create Specific). Scattered: each thing "
            "anywhere around the generator, within its Radius, the GeneratorRadius (where_Create Scatter).")
        self.name_box = QLineEdit(placealone.NEW_NAME)
        self.name_box.setToolTip(NEW_NAME_TIP)
        self.name_box.setMinimumWidth(60)
        self.project_line = QLabel("")
        self.project_line.setToolTip("The project the generator is saved into, chosen in the Project "
                                     "menu: its Weenies/Generators folder, and the next free WCID of its "
                                     "range (its Generators band, if it has one)")
        self.wcid_box = QLineEdit()
        self.wcid_box.setPlaceholderText("Its WCID")
        self.wcid_box.setToolTip("With no current project (the Project menu) there is no next free number to take: "
                                 "the WCID Show SQL and File \u25b8 Save generator as\u2026 write the rows under")
        self.wcid_box.setMaximumWidth(90)
        # Save generator and Save generator as… are rows of File while this page is shown: the page's
        # two buttons and the generator menu's two items are gone
        self.save_button = FileRow(V.SAVE_GENERATOR, self,
                                   tip="Write the generator: a new weenie file in the project's folder, or, once "
                                   "it has a file, that file again. Asks first.")
        self.save_as_button = FileRow(V.SAVE_GENERATOR_AS, self,
                                      tip="Write the generator's rows alone to a file you choose, to paste into a "
                                      "weenie")
        # New generator, Open a generator… and Show SQL are rows of File while this page is shown,
        # Undo, Redo, Duplicate and Delete rows of Edit; the generator's drop-down keeps its name, project and WCID
        self.open_button = V.Item("Open a generator…")
        self.open_button.setToolTip("Pick a generator's weenie file (.sql) to lay out its rows")
        self.new_button = V.Item("New generator")
        self.new_button.setToolTip("Begin again from the toolkit's base generator, in no file yet")
        self.add_button = QToolButton()
        self.add_button.setText("Add weenie…")
        self.add_button.setToolTip("Find a weenie by WCID or name and add a row of it: placed "
                                   "where you next click on the grid (Esc cancels), or, "
                                   "scattered, at once")
        self.place_button = V.Item("Click to place")
        self.place_button.setCheckable(True)
        self.place_button.setToolTip("While this is down, each click on the grid places the "
                                     "weenie picked in the Weenies tab there, relative to "
                                     "the generator")
        self.radius = self._spin("Radius", 0.0, 500.0, 1.0, " m")
        self.radius.setValue(placealone.DEFAULT_RADIUS)
        self.radius.setToolTip("The generator's GeneratorRadius: a scattered thing lands up "
                               "to this far east or west and north or south of it")
        self.heading = self._spin("Heading", 0.0, 360.0, 5.0, "°", wrap=True)
        self.heading.setToolTip("ACE's heading: 0 faces north, 90 east. Sets the thing "
                                "picked, and what new things face. Shift and the wheel "
                                "over the grid turn the thing picked too.")
        self.height = self._spin("Height offset", -500.0, 500.0, 0.25, " m")
        self.height.setToolTip("How far above (or below) the generator the thing picked "
                               "is made, and new things: there is no floor here to take a "
                               "height from")
        self.dup_button = V.Item(V.keyed("Duplicate", V.DUP_KEYS))
        self.dup_button.setToolTip("A copy on top of the thing picked, picked, to drag away")
        self.delete_button = V.Item(V.keyed("Delete", V.DELETE_KEYS))
        self.delete_button.setToolTip("Take the row picked away")
        self.undo_button = V.Item(V.keyed("Undo", V.UNDO_KEYS))
        self.undo_button.setToolTip("Take back the last edit")
        self.redo_button = V.Item(V.keyed("Redo", V.REDO_KEYS))
        self.redo_button.setToolTip("Do again what Undo took back")
        self.undo_row = V.edit_row(self, "Undo", self.undo_button, self.undo)
        self.redo_row = V.edit_row(self, "Redo", self.redo_button, self.redo)
        self.dup_row = V.edit_row(self, "Duplicate", self.dup_button, self.duplicate_picked)
        self.delete_row = V.edit_row(self, "Delete", self.delete_button, self.delete_picked)
        self.snap_box = self._spin("Snap", 0.0, 50.0, 0.25, " m")
        self.snap_box.setSpecialValueText("off")
        self.snap_box.setToolTip("Places and drags land on a grid of this step; off at 0")
        self.snap_box.setValue(settings.load_value(K + "snap", 0.0, float))
        self.facing = self._spin("Generator faces", 0.0, 360.0, 5.0, "°", wrap=True)
        self.facing.setToolTip("Turn the generator, for the preview only: its rows turn "
                               "about it as the server turns them when the generator is "
                               "placed facing that way. Nothing is written for it.")
        self.turned = QCheckBox("Offsets turn with the generator")
        self.turned.setToolTip(panel.turned.toolTip())
        self.turned.setChecked(panel.turned.isChecked())
        self.fit_button = V.Item(V.keyed("Fit the grid to the window", V.FIT_KEYS))
        self.fit_button.setToolTip("Zoom and centre so the generator and its rows show")
        self.sql_button = V.Item("Show SQL")
        self.sql_button.setToolTip("The generator's weenie, or its rows, as they would be written")
        self._build_menus(flow)
        self.which = QLabel()             # a line of its own, asking no width
        self.which.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.scatter_note = QPlainTextEdit()   # what the server does: fixed height, scrolls
        self.scatter_note.setReadOnly(True)
        self.scatter_note.setFixedHeight(54)
        self.scatter_note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.map = V.MapView()
        self.map.set_grid(True)
        self.map.scale, self.map.centre = 20.0, (0.0, 0.0)
        self.map.snap_step = self.snap_box.value()
        # scattered, the Radius stands beside what the server does with it, not on the row
        self.scatter_line = QWidget()
        sl = QHBoxLayout(self.scatter_line)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.radius.parent(), 0, Qt.AlignTop)
        sl.addWidget(self.scatter_note, 1)
        # the view choices float in a corner of the grid (floatview.FloatPanel)
        self.view_float = FloatPanel(self.map, K + "viewfolded")
        self.fit_tool = V.action_button("Fit", self.fit_button, V.FIT_KEYS)
        self.view_float.add(V.placement_row(self))     # Place, under "Placement"
        for w in (self.fit_tool, self.facing.parent(), self.turned):
            self.view_float.add(w)
        self.which_line = QWidget()
        wl = QHBoxLayout(self.which_line)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.addWidget(self.which, 1)
        cv.addWidget(tools)
        cv.addWidget(self.which_line)
        cv.addWidget(self.scatter_line)
        cv.addWidget(self.map, 1)
        centre.setMinimumWidth(V.CENTRE_LEAST)
        self.centre = centre

        # -- the rows, the row picked, the weenies, the templates --
        self.pages = Pages()
        self.rows_page = QWidget()
        rv = QVBoxLayout(self.rows_page)
        rv.setContentsMargins(0, 0, 0, 0)
        self.rows = QListWidget()
        self.rows.setToolTip("Every row of the generator, in order: the weenie, where it is "
                             "made, how often and how many. Click one to pick it.")
        self.remove_button = QPushButton("Remove")
        self.remove_button.setToolTip("Take the row picked away")
        rv.addWidget(self.rows, 1)
        rv.addWidget(self.remove_button)
        self.row_page = self._build_row_page()
        self.names_page = self._build_names_page()
        self.template_page = self._build_template_page()
        self.pages.addTab(self.rows_page, "Rows")
        self.pages.addTab(self.row_page, "Row picked")
        self.pages.addTab(self.names_page, "Weenies")
        self.pages.addTab(self.template_page, V.TEMPLATES_TAB)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(centre)
        split.addWidget(self.pages)
        split.setStretchFactor(0, 1)
        split.setSizes([640, 300])
        settings.restore_splitter(split, K + "split")
        split.splitterMoved.connect(lambda *_a: settings.keep_splitter(split, K + "split"))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(split)

        self.mode_box.activated.connect(lambda *_a: self._mode_picked())
        self.name_box.textChanged.connect(lambda *_a: self._update_state())
        self.wcid_box.textChanged.connect(lambda *_a: self.refresh())
        self.save_button.triggered.connect(lambda *_a: self.save())
        self.save_as_button.triggered.connect(lambda *_a: self.save_as())
        self.open_button.triggered.connect(lambda *_a: self.open_file())
        self.new_button.triggered.connect(lambda *_a: self.new_generator())
        self.add_button.clicked.connect(self.add_weenie)
        self.place_button.toggled.connect(self._placing_changed)
        self.radius.valueChanged.connect(self._radius_set)
        self.heading.valueChanged.connect(self._heading_set)
        self.height.valueChanged.connect(self._height_set)
        self.dup_button.triggered.connect(lambda *_a: self.duplicate_picked())
        self.delete_button.triggered.connect(lambda *_a: self.delete_picked())
        self.remove_button.clicked.connect(self.delete_picked)
        self.undo_button.triggered.connect(lambda *_a: self.undo())
        self.redo_button.triggered.connect(lambda *_a: self.redo())
        self.snap_box.valueChanged.connect(self._snap_changed)
        self.facing.valueChanged.connect(self._facing_set)
        self.turned.toggled.connect(panel.turned.setChecked)
        self.fit_button.triggered.connect(lambda *_a: self.fit())
        self.sql_button.triggered.connect(lambda *_a: self.show_sql())
        self.rows.currentRowChanged.connect(self._row_clicked)
        # a right click on a row: Remove (its button) and Edit's Duplicate, with its key; clicking
        # picks the row, as a left click does (core/rightclick.py)
        rightclick.attach(self.rows, lambda hit: [] if hit is None else
                          [self.remove_button] + rightclick.from_rows(self.edit_rows, self.dup_row))
        self.pages.currentChanged.connect(lambda *_a: self._update_template())
        self.map.picked.connect(self._picked)
        self.map.moved.connect(self._moved)
        self.map.clicked_at.connect(self._clicked_at)
        self.map.turned.connect(self._turned)
        panel.worker.generator_ready.connect(self._generator_ready)
        # bound methods, so they run here on the window's thread, after the panel's own
        panel.worker.weenies_ready.connect(self._arrived)
        panel.worker.footprints_ready.connect(self._arrived)
        # Delete, Undo, Redo and Ctrl+D are Edit's rows, the window's keys
        for keys, act in ((QKeySequence(Qt.Key_Escape), self.cancel_adding),
                          (QKeySequence(V.FIT_KEYS), self.fit)):
            sc = QShortcut(keys, self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(act)
        if self.panel.projects is not None:
            self.panel.projects.listen(self._project_changed)
        self.fill_projects()
        self.new_generator()

    def _build_menus(self, flow):
        """The row over the grid, one line at 1,100 wide with words as wide as Windows
        draws them, left to right: how rows are made (a drop-down of the two ways), the
        generator (a drop-down named for it: open, new, save, save as, Show SQL, its
        name, its project and folder, and its WCID when no project gives one), "Add
        weenie…", "Edit" (Click to place, the heading and height of what is picked,
        snapping, Duplicate, Delete, Undo, Redo), "View" (Fit, which way the generator
        faces, whether offsets turn with it) and, scattered, the Scatter radius. The
        line under the row says the WCID and folder Save writes; every item keeps its
        tooltip and its key. The way box, never shown, keeps which way is chosen."""
        def held(menu, label, w):
            if label:
                row = QWidget()
                h = QHBoxLayout(row)
                h.setContentsMargins(4, 0, 4, 0)
                h.addWidget(QLabel(label))
                h.addWidget(w, 1)
                w = row
            act = QWidgetAction(menu)
            act.setDefaultWidget(w)
            menu.addAction(act)
            return act

        self.way_menu = QMenu()
        self.way_items = []
        for i, (label, _mode) in enumerate(MODES):
            it = V.Item(label)
            it.setCheckable(True)
            it.setToolTip(self.mode_box.toolTip())
            it.triggered.connect(lambda _on=False, i=i: self._way_item(i))
            self.way_menu.addAction(it)
            self.way_items.append(it)
        self.way_button = V.drop_button("", self.way_menu, self.mode_box.toolTip())
        self.gen_menu = QMenu()
        self.name_act = held(self.gen_menu, "Name", self.name_box)
        self.project_act = held(self.gen_menu, "", self.project_line)
        self.wcid_act = held(self.gen_menu, "WCID", self.wcid_box)
        # a new generator's basics (regen time, delay, how many), asked where it is made
        self.basics = V.basic_boxes()
        self.basic_acts = [held(self.gen_menu, label, self.basics[key])
                           for key, label, _most, _suffix, _tip in newgen.BASICS]
        self.gen_menu_button = V.drop_button("", self.gen_menu, "")
        self.edit_menu = QMenu()
        self.edit_menu.addAction(self.place_button)
        for box in (self.heading, self.height, self.snap_box):
            held(self.edit_menu, "", box.parent())
        self.edit_menu.addSeparator()
        for it in (self.dup_button, self.delete_button):
            self.edit_menu.addAction(it)
        self.edit_menu_button = V.drop_button(
            "Edit", self.edit_menu, "Click to place, the heading and height of the thing "
            "picked, snapping, Duplicate and Delete (Edit, in the menu bar, holds Undo and Redo too)")
        for w in (self.way_button, self.gen_menu_button, self.add_button,
                  self.edit_menu_button):
            flow.addWidget(w)
        self.mode_box.currentIndexChanged.connect(lambda *_a: self._show_menus())
        self.name_box.textChanged.connect(lambda *_a: self._show_menus())
        self._show_menus()

    def _way_item(self, i):
        """A way chosen in its drop-down: as choosing it in the box did (rows of the
        other way are converted after one question, or the choice is put back)."""
        self.mode_box.setCurrentIndex(i)
        self.mode_box.activated.emit(i)
        self._show_menus()

    def _show_menus(self):
        """The two drop-downs' words: the way chosen, ticked, and the generator's name,
        cut short (the whole of it, its project and its file in the tooltip)."""
        i = self.mode_box.currentIndex()
        for k, it in enumerate(self.way_items):
            it.setChecked(k == i)
        self.way_button.setText(("Relative", "Scattered")[max(i, 0)] + " \u25be")
        name = self.name_box.text().strip() or placealone.NEW_NAME
        short = name if len(name) <= GEN_LETTERS else name[:GEN_LETTERS - 1] + "\u2026"
        self.gen_menu_button.setText(short + " \u25be")
        self.gen_menu_button.setToolTip(
            f"The generator: {name}"
            + (f", project {self.project_name()}" if self.project_name() else "")
            + (f", in {self.source}" if self.source else ", in no file yet")
            + ". Its name, project and folder; File opens, begins a new one and saves it.")

    def _spin(self, label, low, high, step, suffix, wrap=False):
        """A labelled number box; its holder is the box's parent()."""
        holder = QWidget()
        self._holders.append(holder)      # kept: Qt alone would not keep it for Python
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel(label))
        box = QDoubleSpinBox(holder)
        box.setRange(low, high)
        box.setDecimals(2)
        box.setSingleStep(step)
        box.setSuffix(suffix)
        box.setWrapping(wrap)
        box.setKeyboardTracking(False)
        h.addWidget(box)
        return box

    # ---- questions, replaced by the tests ----------------------------------------
    def ask_open_file(self):
        folders = stubs.folders_of(self.panel.projects, self.project_name())
        start = folders[0] if folders else settings.load_value(K + "openfrom", "") or ""
        path, _ = QFileDialog.getOpenFileName(self, "Open a generator's weenie file", start,
                                              "SQL (*.sql);;All files (*)")
        return path

    def ask_weenie(self):
        dlg = WeeniePick(self, self.name_model.all)
        return dlg.wcid() if dlg.exec() == QDialog.Accepted else None


    # ---- the pages -------------------------------------------------------------
    def _build_row_page(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setPlaceholderText("Click a thing on the grid, or a row in Rows")
        self.info.setMaximumHeight(130)
        v.addWidget(self.info)
        holder = QWidget()
        form = QFormLayout(holder)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.fields = {}
        for col, label, tip in placealone.FIELDS:
            if col in ("when_Create", "where_Create"):
                box = narrow(QComboBox(), 10)
                box.activated.connect(lambda _i, c=col: self._field_set(c))
            else:
                box = QLineEdit()
                box.editingFinished.connect(lambda c=col: self._field_set(c))
            box.setToolTip(tip)
            self.fields[col] = box
            form.addRow(label, box)
        self.field_note = QLabel()
        self.field_note.setWordWrap(True)
        form.addRow(self.field_note)
        v.addWidget(holder)
        v.addStretch(1)
        return page

    def _build_names_page(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.name_search = QLineEdit()
        self.name_search.setPlaceholderText("Find a weenie: WCID or name")
        self.name_model = V.NameModel()
        self.name_list = QListView()
        self.name_list.setModel(self.name_model)
        self.name_list.setUniformItemSizes(True)
        self.placing_label = QLabel("Nothing picked to place")
        self.placing_label.setWordWrap(True)
        self.open_picked = QPushButton("Open as the generator")
        self.open_picked.setToolTip("Open the weenie picked here, from the weenie folders, "
                                    "as the generator whose rows are laid out")
        v.addWidget(self.name_search)
        v.addWidget(self.name_list, 1)
        v.addWidget(self.placing_label)
        v.addWidget(self.open_picked)
        self.name_search.textChanged.connect(self.name_model.set_filter)
        self.name_list.selectionModel().currentChanged.connect(self._name_picked)
        self.name_list.clicked.connect(self._name_chosen)
        self.name_list.activated.connect(self._name_chosen)
        self.open_picked.clicked.connect(lambda: self.open_generator(self.to_place))
        return page

    def _build_template_page(self):
        page = QWidget()
        form = QFormLayout(page)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.tpl_kind = narrow(QComboBox(), 6)
        self.tpl_kind.addItems(["Ring", "Line", "Grid"])
        self.tpl_count = QSpinBox()
        self.tpl_count.setRange(1, 200)
        self.tpl_count.setValue(6)
        self.tpl_rows = QSpinBox()
        self.tpl_rows.setRange(1, 50)
        self.tpl_rows.setValue(2)
        self.tpl_size = QDoubleSpinBox()
        self.tpl_size.setRange(0.1, 200.0)
        self.tpl_size.setDecimals(2)
        self.tpl_size.setValue(3.0)
        self.tpl_size.setSuffix(" m")
        self.tpl_facing = narrow(QComboBox(), 6)
        self.tpl_facing.addItems(["Outward", "Inward", "As the generator"])
        self.tpl_heading = QDoubleSpinBox()
        self.tpl_heading.setRange(0.0, 360.0)
        self.tpl_heading.setWrapping(True)
        self.tpl_heading.setSuffix("°")
        self.tpl_add = QPushButton("Add these rows")
        self.tpl_add.setToolTip("One row each, relative to the generator, of the weenie "
                                "picked in the Weenies tab, at the height offset set")
        self.tpl_note = QLabel()
        self.tpl_note.setWordWrap(True)
        form.addRow("Shape", self.tpl_kind)
        form.addRow("How many (columns)", self.tpl_count)
        form.addRow("Rows (a grid)", self.tpl_rows)
        form.addRow("Radius or spacing", self.tpl_size)
        form.addRow("A ring faces", self.tpl_facing)
        form.addRow("Line or grid turned to", self.tpl_heading)
        form.addRow(self.tpl_add)
        form.addRow(self.tpl_note)
        for w in (self.tpl_kind, self.tpl_facing):
            w.currentIndexChanged.connect(lambda *_a: self._update_template())
        for w in (self.tpl_count, self.tpl_rows, self.tpl_size, self.tpl_heading):
            w.valueChanged.connect(lambda *_a: self._update_template())
        self.tpl_add.clicked.connect(self.add_template)
        return page

    # ---- the project it is saved into -----------------------------------------------
    def fill_projects(self):
        """The current project (the Project menu's) and the folder a new generator
        goes into, or why there is none; said on the generator's drop-down."""
        name, folder, why = newgen.current(self.panel.projects)
        self._project, self._folder, self.gate_message = name, folder, why
        if self.panel.projects is None:
            self.project_line.setText("")
        elif name:
            self.project_line.setText(f"Project: {name}")
            self.project_line.setToolTip(f"Saved into {folder}, chosen in the Project menu")
        else:
            self.project_line.setText(NO_PROJECT if self.panel.projects.current() is None else why)
            self.project_line.setToolTip(why)
        self.project_line.setWordWrap(True)

    def project_name(self):
        """The project a new generator is saved into, or ""."""
        return self._project or ""

    def save_folder(self):
        """The folder a new generator is written into, or None."""
        return self._folder

    def _project_changed(self, _what):
        self.fill_projects()
        self.refresh()

    def next_wcid(self):
        """(the WCID Save would give a new generator, the project's name), or
        (None, why not)."""
        return newgen.next_wcid(self.panel.projects, self.project_name(), self.save_folder(), by=HOLD_KEY)

    def held_wcids(self):
        """The number of a new generator whose rows are laid out and not saved: no other panel
        offers it (`Projects.hold`)."""
        return {self.b.generator} if self.is_new and self.dirty and getattr(self, "b", None) is not None \
            and self.b.generator else ()

    def _typed_wcid(self):
        try:
            return placealone.check_wcid(self.wcid_box.text())
        except ValueError:
            return None

    # ---- which generator ---------------------------------------------------------
    def mode(self):
        return self.mode_box.currentData()

    def _set_mode(self, mode):
        self.mode_box.setCurrentIndex(self.mode_box.findData(mode))

    def _may_drop(self, doing):
        if not self.dirty:
            return True
        return self.panel.ask_drop(f"The rows laid out here are not saved. {doing[0].upper()}"
                                   f"{doing[1:]} and lose them?", doing)

    def new_generator(self):
        """Begin again from the toolkit's base generator: a name, no rows, no file."""
        if not self._may_drop("begin a new generator"):
            return
        self.is_new, self.source, self.loaded, self.opening = True, None, 0, None
        self.opened, self.adding = None, None
        self.name_box.setReadOnly(False)
        self.name_box.setText(placealone.NEW_NAME)
        self.name_box.setToolTip(NEW_NAME_TIP)
        self._set_mode(placealone.RELATIVE_MODE)
        self.radius.blockSignals(True)
        self.radius.setValue(placealone.DEFAULT_RADIUS)
        self.radius.blockSignals(False)
        self.b = placealone.alone(self.next_wcid()[0] or 0, (), None,
                                  self.turned.isChecked(), self.facing.value())
        self.sel, self.dirty = None, False
        self._changed()

    def open_generator(self, wcid):
        """Ask the worker for a weenie in the weenie folders, to lay out its rows."""
        if wcid is None:
            self.panel.say("Pick a weenie in the Weenies tab first, or open its file with "
                           "Open a generator…")
            return
        if not self.panel.weenie_folders():
            self.panel.say("Set a weenie folder first (Folders \u25b8 Weenie folder, Extra weenie "
                           "folders or Base ACE folder), or open the generator's file with Open a generator…")
            return
        if not self._may_drop("open another generator"):
            return
        self.opening = wcid
        self.panel.say(f"Looking for weenie {wcid} in the weenie folders…")
        self.panel.want_generator.emit(self.panel.weenie_folders(), wcid)

    def _generator_ready(self, got):
        wcid, facts, rows = got
        if wcid != self.opening:
            return                          # asked for before the last one
        self.opening = None
        self.panel.progress_bar.hide()
        if facts is None:
            self.panel.say(f"No weenie {wcid} in the weenie folders or Base ACE")
            return
        self._load(wcid, facts, rows)

    def open_file(self):
        """Open a weenie file he picks as the generator, read here: one small file,
        and no weenie folder needed."""
        if not self._may_drop("open another generator"):
            return
        path = V.native(self.ask_open_file())
        if not path:
            return
        name = os.path.basename(path)
        try:
            got = placement.read_files([path])
        except Exception as err:          # noqa: BLE001 - said, not raised
            self.panel.say(f"Not opened: {name} could not be read ({err})")
            return
        if not got.weenies:
            self.panel.say(f"Not opened: {name} " + (
                f"could not be read ({got.problems[0]})" if got.problems else
                "holds no weenie"))
            return
        if len(got.weenies) > 1:
            self.panel.say(f"Not opened: {name} holds {len(got.weenies)} weenies, and a "
                           f"generator's file holds one")
            return
        settings.save_value(K + "openfrom", os.path.dirname(path))
        wcid, facts = next(iter(got.weenies.items()))
        facts.path = path
        self._load(wcid, facts, [r for r in got.generators if r.value("object_Id") == wcid])

    def _load(self, wcid, facts, rows):
        """A generator read from its file, laid out to edit."""
        self.is_new, self.source, self.loaded = False, facts.path, len(rows)
        self.adding = None
        # the weenie itself, for its MaxGeneratedObjects: said beside the rows as he
        # builds, not only when he writes (one small file, read once on opening)
        self.opened = placeedit.weenie_file_roundtrips(
            facts.path, self.panel._lookups_for_writer())[0]
        self.b = placealone.alone(wcid, rows, facts, self.turned.isChecked(),
                                  self.facing.value())
        self.name_box.setText(facts.name or "")
        self.name_box.setReadOnly(False)
        self.name_box.setToolTip(OPENED_NAME_TIP)
        self.radius.blockSignals(True)
        self.radius.setValue(facts.radius or 0.0)
        self.radius.blockSignals(False)
        self._set_mode(placealone.mode_of(self.b))
        self.sel, self.dirty = None, False
        self._changed()
        hidden = sum(1 for it in self.b.items if self._listed_only(it))
        self.panel.say(f"{wcid} {facts.name}: {len(rows) - hidden} of its {len(rows)} "
                       f"generator row(s) laid out here"
                       + (f"; {hidden} not drawn here are kept as they are (see Rows)"
                          if hidden else "") + f" ({os.path.basename(facts.path)})")
        self.fit()

    def _listed_only(self, it):
        """A row this page lists and keeps but does not lay out: in a cell of its
        own, or in the generator's inventory or shop."""
        return self.b.where_kind(it) in (placeedit.IN_CELL, placeedit.ELSEWHERE)

    def _mode_picked(self):
        """The way new rows are made changed: rows of the other way are converted,
        after one question, or the choice is put back."""
        b, want = self.b, self.mode()
        to_scatter = want == placealone.SCATTER_MODE
        kind = placeedit.RELATIVE if to_scatter else placeedit.SCATTER
        n = sum(1 for it in b.items if b.where_kind(it) == kind)
        if n:
            r = self.radius.value()
            q = (f"Make the {n} row(s) placed at their own spots scattered around the "
                 f"generator instead? Each loses its offset and its facing: the server "
                 f"puts it anywhere up to {r:g} m from the generator."
                 if to_scatter else
                 f"Make the {n} scattered row(s) each placed at a spot of its own "
                 f"instead? They are laid in a ring "
                 f"{r if r > 0 else placealone.DEFAULT_RADIUS:g} m out, facing outward, "
                 f"for you to move.")
            if not self.panel.ask_yes(q):
                self._set_mode(placealone.SCATTER_MODE if not to_scatter
                               else placealone.RELATIVE_MODE)
                self.panel.say("Left as they were")
                return
            if to_scatter:
                placealone.to_scatter(b)
            else:
                placealone.to_relative(b, r)
            self.panel.say(f"{n} row(s) now " + ("scattered around the generator" if to_scatter
                                                 else "each at a spot of its own"))
            self._changed(None, edited=True)
            return
        self._update_state()
        self.refresh()

    def _radius_set(self, _value):
        if self.b is not None and self.mode() == placealone.SCATTER_MODE:
            self.dirty = True
        self.refresh()

    # ---- drawing ----------------------------------------------------------------
    def name_of(self, wcid):
        b = self.b
        if b is not None and wcid == b.generator and b.facts is not None and b.facts.name:
            return b.facts.name
        return self.panel.name_of(wcid)

    def _changed(self, select=None, edited=False):
        """After anything changes: lay it out again, and the lists and controls."""
        if edited:
            self.dirty = True
        if select is not None or edited:
            self.sel = select
        if self.sel is not None and (self.b is None or self.sel >= len(self.b.items)):
            self.sel = None
        self.refresh()

    def refresh(self):
        b = self.b
        if b is None:
            return
        b.rotation_offset = self.turned.isChecked()
        if self.is_new:                                 # the number Save will give it
            b.generator = self.next_wcid()[0] or self._typed_wcid() or 0
        facts = self.panel.facts()
        wanted = {it.value("weenie_Class_Id") for it in b.items} - set(facts) - self.asked
        wanted = {w for w in wanted if isinstance(w, int)}
        if wanted and self.panel.weenie_folders():
            self.asked |= wanted
            self.panel.asked_for |= wanted
            self.panel.want_weenies.emit(self.panel.weenie_folders(), set(self.panel.asked_for))
        things, self.thing_row = [], []
        for k, it in enumerate(b.items):
            got = b.pose(it)
            if got is None or placealone.not_drawn(b, it):
                continue
            things.append(placement.Thing(it.value("weenie_Class_Id"), got[0], got[1], got[2],
                                          it, b.where_kind(it)))
            self.thing_row.append(k)
        close = self.panel.closeness.value()
        flagged = set()
        if close > 0:
            for i, j in placement.too_close(things, close):
                flagged |= {i, j}
        items = []
        for i, t in enumerate(things):
            f = facts.get(t.wcid)
            outline = wire = frame = None
            got = self.panel.footprints.get(f.setup) if f is not None and f.setup else None
            if got and len(got[0]) >= 3:
                s = f.scale if f.scale else 1.0
                outline = []
                for hx, hy in got[0]:
                    p = placement.rotate(t.rotation, (hx * s, hy * s, 0.0))
                    outline.append((t.origin[0] + p[0], t.origin[1] + p[1]))
                wire = got[2] if len(got) > 2 else None
                frame = V.thing_frame(t.rotation, s)
            items.append({"x": t.origin[0], "y": t.origin[1],
                          "facing": placement.facing_of(*t.rotation), "outline": outline,
                          "wire": wire, "frame": frame,
                          "colour": V.colour_for(t.wcid), "flagged": i in flagged,
                          "shown": True, "editable": t.how == placeedit.RELATIVE,
                          "context": False})
        a = b.anchor
        items.append({"x": a.origin[0], "y": a.origin[1],
                      "facing": placement.facing_of(*a.rotation), "outline": None,
                      "colour": GENERATOR_COLOUR, "flagged": False, "shown": True,
                      "editable": False, "context": False})
        r = self.radius.value()
        self.map.squares = [(x, y, r if r > 0 else 0.3,
                             f"{len(rows)} scattered" + ("" if r > 0 else ", on the spot"))
                            for (x, y), rows in placealone.scatter_centres(b).items()]
        self.things, self.flagged = things, flagged
        self.map.set_things(items)
        self.map.selected = self.thing_row.index(self.sel) if self.sel in self.thing_row else -1
        self._fill_rows()
        self._update_state()
        self._update_template()

    def _arrived(self, _got):
        """Facts or footprints came from the worker (the panel has taken them)."""
        self.refresh()

    @staticmethod
    def counts_text(it):
        """How often and how many, in words."""
        prob = it.value("probability")
        chance = "always made" if prob == -1 else f"probability {it.text.get('probability')}"
        mx = it.value("max_Create")
        return (f"{chance}, {it.text.get('init_Create') or 'NULL'} at a time, "
                + ("no limit of its own" if mx == -1 else f"at most {it.text.get('max_Create')}"))

    def row_text(self, k):
        b = self.b
        it = b.items[k]
        wcid = it.value("weenie_Class_Id")
        head = f"{k + 1}. {wcid} {self.name_of(wcid)}".rstrip()
        counts = self.counts_text(it)
        kind = b.where_kind(it)
        if kind == placeedit.SCATTER:
            ox, oy, _oz = it.origin()
            off = ("" if (it.value("obj_Cell_Id", 0) or 0) or (ox, oy) == (0.0, 0.0) else
                   f", from {ox:g} east, {oy:g} north of it")
            return f"{head} - scattered around the generator{off}; {counts}"
        why = placealone.not_drawn(b, it)
        if why:
            return f"{head} - {why}; {counts}"
        if kind == placeedit.AT_GENERATOR:
            return (f"{head} - at the generator "
                    f"({placement.where_text(it.value('where_Create', 0) or 0)}); {counts}")
        x, y, z = it.origin()
        h = placement.heading_of(*it.rotation())
        return (f"{head} - {x:g} east, {y:g} north, height {z:g}, heading {h:.0f}°"
                + (", too close to another" if k in {self.thing_row[i] for i in self.flagged}
                   else "") + f"; {counts}")

    def _fill_rows(self):
        self.rows.blockSignals(True)
        self.rows.clear()
        for k in range(len(self.b.items)):
            item = QListWidgetItem(self.row_text(k))
            item.setToolTip(item.text())
            item.setSizeHint(V.ROW)
            self.rows.addItem(item)
        self.rows.setCurrentRow(-1 if self.sel is None else self.sel)
        self.rows.blockSignals(False)

    def describe(self, k):
        b = self.b
        it = b.items[k]
        wcid = it.value("weenie_Class_Id")
        where = it.value("where_Create", 0) or 0
        lines = [f"{self.name_of(wcid) or '(no name known)'} - WCID {wcid}",
                 f"Row {k + 1} of generator {b.generator or '(no WCID yet)'}, {it.where()}"]
        kind = b.where_kind(it)
        if kind == placeedit.SCATTER:
            lines.append("Scattered around the generator. "
                         + placealone.scatter_text(self.radius.value()))
        elif placealone.not_drawn(b, it):
            why = placealone.not_drawn(b, it)
            lines.append(why[0].upper() + why[1:] + ". It is kept as it is.")
        elif kind == placeedit.AT_GENERATOR:
            lines.append("Made at the generator itself: nothing to move here")
        else:
            x, y, z = it.origin()
            lines.append(f"Offset from the generator: {x:g} east, {y:g} north")
            lines.append(f"Height offset: {z:g} m")
            lines.append(f"Heading: {placement.heading_of(*it.rotation()):.2f}° "
                         f"(0 north, 90 east)")
            lines.append(f"{math.hypot(x, y):.2f} m from the generator")
        lines.append(f"where_Create {where} ({placement.where_text(where)})")
        cols = ("obj_Cell_Id", "origin_X", "origin_Y", "origin_Z",
                "angles_W", "angles_X", "angles_Y", "angles_Z")
        lines.append("As written: " + " ".join(it.text.get(c) or "NULL" for c in cols))
        return "\n".join(lines)

    def _update_state(self):
        b = self.b
        if b is None:
            return
        if self.sel is not None and self.sel >= len(b.items):
            self.sel = None                 # a name or a mode set while the rows change
        it = b.items[self.sel] if self.sel is not None else None
        relative = it is not None and b.where_kind(it) == placeedit.RELATIVE
        scatter = self.mode() == placealone.SCATTER_MODE
        self.radius.parent().setVisible(scatter)
        self.scatter_note.setVisible(scatter or bool(placealone.scatter_centres(b)))
        self.scatter_line.setVisible(scatter or self.scatter_note.isVisibleTo(self.scatter_line))
        self.wcid_act.setVisible(self.is_new and self.next_wcid()[0] is None)
        for act in self.basic_acts:         # an opened generator keeps its own: the Weenie panel's
            act.setVisible(self.is_new)
        self._show_menus()
        self.scatter_note.setPlainText(placealone.scatter_text(self.radius.value()))
        self.place_button.setEnabled(not scatter)
        self.tpl_add.setEnabled(not scatter)
        self.dup_button.setEnabled(relative)
        self.delete_button.setEnabled(it is not None)
        self.remove_button.setEnabled(it is not None)
        self.undo_button.setEnabled(b.can_undo())
        self.redo_button.setEnabled(b.can_redo())
        self.info.setPlainText(self.describe(self.sel) if it is not None else "")
        for box in (self.heading, self.height):
            box.blockSignals(True)
        if relative:
            self.heading.setValue(placement.heading_of(*b.pose(it)[2]) % 360.0)
            self.height.setValue(it.origin()[2])
        for box in (self.heading, self.height):
            box.blockSignals(False)
        for col, box in self.fields.items():
            box.setEnabled(it is not None)
            box.blockSignals(True)
            text = (it.text.get(col) or "NULL") if it is not None else ""
            if isinstance(box, QComboBox):
                box.clear()
                names = placealone.WHEN if col == "when_Create" else placealone.WHERE
                value = it.value(col, 0) or 0 if it is not None else None
                for name, v in names:
                    box.addItem(f"{name} ({v})", v)
                if value is not None:
                    if value not in [v for _n, v in names]:
                        label = placement.where_text(value) if col == "where_Create" else "other"
                        box.addItem(f"{label} ({value})", value)
                    box.setCurrentIndex(box.findData(value))
            else:
                box.setText("" if text == "NULL" else text)
            box.blockSignals(False)
        self.field_note.setText("" if it is not None else "Pick a row to set its fields.")
        self.which.setText(self.which_text())
        self.which.setToolTip(self.which.text())

    def which_text(self):
        b = self.b
        far = placealone.reach(b)
        reach = (f", the farthest {far:.1f} m out (outdoors, a row past the landblock's "
                 f"edge or on a slope too steep to walk is not made)" if far > 0 else "")
        n = len(b.items)
        if self.is_new:
            wcid, why = self.next_wcid()
            if wcid is not None:
                to = (f". File \u25b8 Save generator writes it as WCID {wcid}, the next free number of project "
                      f"{why}, into {self.save_folder()}")
            elif why:
                to = f". Not saved anywhere yet: {why}"
            else:
                to = f". {self.gate_message}" if self.gate_message else ""
            return (f"A new generator, in no file yet, made as most of ACE-World's are: "
                    f"{n} row(s){reach}{to}")
        over = placealone.counts_note(self.opened, b.generator_rows()) if self.opened else ""
        return (f"Generator {b.generator} {self.name_of(b.generator)}, from "
                f"{os.path.basename(self.source or '')}: {n} row(s){reach}"
                + (f". More than its max: {over}" if over else ""))

    def fit(self):
        xs = [it["x"] for it in self.map.items] + [-5.0, 5.0]
        ys = [it["y"] for it in self.map.items] + [-5.0, 5.0]
        for x, y, r, _l in self.map.squares:
            xs += [x - r, x + r]
            ys += [y - r, y + r]
        self.map.fit((min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1))

    def turned_changed(self, on):
        """The map page's "Offsets turn with the generator" changed: it is one
        setting, shown on both pages."""
        self.turned.blockSignals(True)
        self.turned.setChecked(on)
        self.turned.blockSignals(False)
        self.refresh()

    def folders_changed(self):
        self.asked = set()
        self.refresh()

    # ---- picking and editing ---------------------------------------------------------
    def _picked(self, i):
        self.sel = self.thing_row[i] if 0 <= i < len(self.thing_row) else None
        self._fill_rows()
        self._update_state()
        if self.sel is not None:
            self.pages.setCurrentWidget(self.row_page)

    def _row_clicked(self, k):
        self.sel = k if 0 <= k < len(self.b.items) else None
        self.map.selected = self.thing_row.index(self.sel) if self.sel in self.thing_row else -1
        self.map.update()
        self._update_state()

    def _placing_changed(self, on):
        on = on or self.adding is not None
        self.map.placing = on
        self.map.placing_spares = self.adding is None    # a thing there is still dragged
        self.map.setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)

    def _snap_changed(self, value):
        settings.save_value(K + "snap", value)
        self.map.snap_step = value

    def _like(self):
        """What a new row copies its fields from: the row picked, else a new row's."""
        return self.b.items[self.sel] if self.sel is not None else placealone.like_new()

    def _clicked_at(self, x, y):
        b = self.b
        wcid = self.adding if self.adding is not None else self.to_place
        if wcid is None:
            self.panel.say("Add weenie… first, or pick a weenie to place in the Weenies tab")
            return
        if self.adding is not None:
            self.adding = None              # one click places one
            self._placing_changed(self.place_button.isChecked())
        z = self.height.value()
        k = b.add(wcid, b.anchor.cell, (x, y, z),
                  placement.rotation_for_heading(self.heading.value()), True, self._like())
        ox, oy, _oz = b.items[k].origin()
        self.panel.say(f"Placed {self.name_of(wcid)} ({wcid}) {ox:g} east "
                       f"and {oy:g} north of the generator, height {z:g}")
        self._changed(k, edited=True)

    def _moved(self, i, x, y):
        if not 0 <= i < len(self.thing_row):
            self.refresh()
            return
        k = self.thing_row[i]
        cell, origin, _r = self.b.pose(self.b.items[k])
        self.b.move(k, cell, (x, y, origin[2]))
        self._changed(k, edited=True)

    def _turned(self, i, delta):
        if not 0 <= i < len(self.thing_row):
            return
        k = self.thing_row[i]
        got = self.b.pose(self.b.items[k])
        if self.b.turn(k, (placement.heading_of(*got[2]) + delta) % 360.0):
            self._changed(k, edited=True)

    def _relative_picked(self):
        b = self.b
        if self.sel is None or b.where_kind(b.items[self.sel]) != placeedit.RELATIVE:
            return None
        return b.items[self.sel]

    def _heading_set(self, value):
        it = self._relative_picked()
        if it is None:
            return
        got = self.b.pose(it)
        if abs((placement.heading_of(*got[2]) - value + 180.0) % 360.0 - 180.0) < 1e-6:
            return
        self.b.turn(self.sel, value)
        self._changed(self.sel, edited=True)

    def _height_set(self, value):
        if self._relative_picked() is not None and placealone.set_height(self.b, self.sel,
                                                                         value):
            self._changed(self.sel, edited=True)

    def _facing_set(self, value):
        placealone.face(self.b, value)
        self.refresh()

    def _field_set(self, col):
        if self.sel is None:
            return
        box = self.fields[col]
        text = str(box.currentData()) if isinstance(box, QComboBox) else box.text()
        try:
            changed = placealone.set_field(self.b, self.sel, col, text)
        except ValueError as err:
            self.panel.say(f"Not set: {err}")
            self._update_state()
            return
        if changed:
            why = placealone.not_drawn(self.b, self.b.items[self.sel])
            self.panel.say(f"Row {self.sel + 1}: {col} is now "
                           f"{self.b.items[self.sel].text.get(col)}"
                           + (f"; it is now {why}" if why else ""))
            self._changed(self.sel, edited=True)

    def delete_picked(self):
        if self.sel is None:
            return
        self.b.delete(self.sel)
        self.panel.say("Taken away")
        self._changed(None, edited=True)

    def duplicate_picked(self):
        it = self._relative_picked()
        if it is None:
            return
        cell, origin, _r = self.b.pose(it)
        k = self.b.duplicate(self.sel, cell, origin)
        self.panel.say("A copy on top of it, picked: drag it where it goes")
        self._changed(k, edited=True)

    def undo(self):
        if self.b.undo():
            placealone.face(self.b, self.facing.value())
            self._follow_rows()
            self._changed(None, edited=True)

    def redo(self):
        if self.b.redo():
            placealone.face(self.b, self.facing.value())
            self._follow_rows()
            self._changed(None, edited=True)

    def _follow_rows(self):
        """After an undo or redo: when no row is made the way shown and some are
        made the other way, show that way (asking nothing: no row changes)."""
        b = self.b
        kinds = {b.where_kind(it) for it in b.items}
        mine = placeedit.SCATTER if self.mode() == placealone.SCATTER_MODE else placeedit.RELATIVE
        other = placeedit.RELATIVE if mine == placeedit.SCATTER else placeedit.SCATTER
        if mine not in kinds and other in kinds:
            self._set_mode(placealone.mode_of(b))

    # ---- the weenies and the templates -----------------------------------------------
    def add_weenie(self):
        """Find a weenie and add a row of it: placed at the next click on the grid,
        or, scattered, at once."""
        wcid = self.ask_weenie()
        if wcid is None:
            return
        name = self.name_of(wcid) or "it"
        if self.mode() == placealone.SCATTER_MODE:
            k = placealone.add_scatter(self.b, wcid, self._like())
            self.panel.say(f"Added {name} ({wcid}), scattered around the generator")
            self._changed(k, edited=True)
            return
        self.adding = wcid
        self._placing_changed(self.place_button.isChecked())
        self.panel.say(f"Click on the grid where {name} ({wcid}) goes - Esc cancels")

    def cancel_adding(self):
        if self.adding is None:
            if self.place_button.isChecked():          # armed by picking a row: Esc puts it up
                self.place_button.setChecked(False)
                self.panel.say("Stopped placing")
            return
        self.adding = None
        self._placing_changed(self.place_button.isChecked())
        self.panel.say("Not added")

    def _name_picked(self, current, _previous=None):
        wcid = current.data(Qt.UserRole) if current.isValid() else None
        self.to_place = wcid
        self.placing_label.setText("Nothing picked to place" if wcid is None else
                                   f"A click with Click to place down puts "
                                   f"{self.name_of(wcid) or 'it'} ({wcid}) there")

    def _name_chosen(self, index):
        """A row of the Weenies tab clicked or entered: Click to place goes down for it
        (scattered rows are added with Add weenie…, which places at once)."""
        wcid = index.data(Qt.UserRole) if index.isValid() else None
        if wcid is None:
            return
        self._name_picked(index)
        name = self.name_of(wcid) or "it"
        if self.mode() == placealone.SCATTER_MODE:
            self.panel.say(f"{name} ({wcid}) picked: scattered rows are added with Add weenie…")
            return
        self.place_button.setChecked(True)
        self.panel.say(f"Click the grid to place {name} ({wcid}); Esc to stop")

    def template_offsets(self):
        kind = self.tpl_kind.currentText()
        n, size = self.tpl_count.value(), self.tpl_size.value()
        if kind == "Ring":
            facing = {"Outward": "outward", "Inward": "inward"}.get(
                self.tpl_facing.currentText(), "north")
            return placeedit.ring(n, size, facing)
        if kind == "Line":
            return placeedit.line(n, size, self.tpl_heading.value())
        return placeedit.grid(n, self.tpl_rows.value(), size, self.tpl_heading.value())

    def _update_template(self):
        z = self.height.value()
        self.ghosts = [((o[0], o[1], o[2] + z), r) for o, r in
                       placeedit.template_poses(self.b.anchor, self.template_offsets())]
        self.tpl_note.setText(f"{len(self.ghosts)} row(s), each relative to the generator: "
                              f"they move and turn with it. Shown dashed on the grid.")
        on = self.pages.currentWidget() is self.template_page
        self.map.ghosts = [(o[0], o[1]) + placement.facing_of(*r)
                           for o, r in self.ghosts] if on else []
        self.map.update()

    def add_template(self):
        if self.to_place is None:
            self.panel.say("Pick the weenie the rows make first, in the Weenies tab")
            return
        got = self.b.add_relative(self.to_place, self.ghosts, self._like())
        self.panel.say(f"Added {len(got)} row(s) of {self.name_of(self.to_place)} "
                       f"({self.to_place}), relative to the generator")
        self._changed(got[-1] if got else None, edited=True)

    # ---- writing ------------------------------------------------------------------
    def _has_wcid(self):
        if self.b.generator:
            return True
        self.panel.say(NO_PROJECT + ", or type a WCID: the rows are written under "
                       "the generator's WCID, the next free number of its project")
        return False

    def sql_text(self):
        return placeedit.generator_rows_sql(self.b.generator, self.b.generator_rows(),
                                            self.panel._lookups_for_writer())

    def show_sql(self):
        if self._has_wcid():
            self.panel.show_text(f"Generator {self.b.generator}'s rows", self.sql_text())

    def file_rows(self):
        """File's rows while this page is shown (core/filemenu.py): New generator (Ctrl+N);
        Open a generator… (Ctrl+O); Save generator (Ctrl+S), Save generator as…
        (Ctrl+Shift+S) and Show SQL, greyed saying why as their items are."""
        return [(self.new_button, "new"), (self.open_button, "open"),
                (self.save_button, "save"), (self.save_as_button, "save_as"), None, self.sql_button]

    def edit_rows(self):
        """Edit's rows while this page is shown: Undo (Ctrl+Z), Redo (Ctrl+Y),
        Duplicate (Ctrl+D) and Delete (Del) of the row picked."""
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), None,
                (self.dup_row, "duplicate"), (self.delete_row, "delete")]

    def save_as(self):
        if not self._has_wcid():
            return
        path = self.panel.ask_save(f"Save generator {self.b.generator}'s rows",
                                   f"{self.b.generator} generator rows.sql")
        if not path:
            return
        if not self.panel.write_text(path, self.sql_text()):
            return
        settings.save_value(V.K + "sqldir", os.path.dirname(path))
        self.dirty = False
        self.panel.say(f"Wrote {V.native(path)}: the generator's rows alone")

    def _radius_to_write(self):
        """The GeneratorRadius Save writes: the box's, while rows are scattered."""
        return self.radius.value() if self.mode() == placealone.SCATTER_MODE else None

    def save(self):
        """Write the generator: into its own file once it has one, else as a new
        weenie in the project's folder."""
        if self.source:
            self.write_into_weenie()
        else:
            self.save_new_weenie()

    def write_into_weenie(self):
        b = self.b
        if not self.source:
            return
        name = os.path.basename(self.source)
        if baseace.is_library(self.source):
            self.panel.say(f"Not written: {name} is Base ACE's own, read from the built-in "
                           f"library, which is never written. Copy it into a project first "
                           f"and open the copy with Open a generator…")
            return
        w, newline, why = placeedit.weenie_file_roundtrips(self.source,
                                                           self.panel._lookups_for_writer())
        if w is not None:
            have = len(w.rows("weenie_properties_generator"))
            if have != self.loaded or w.class_id != b.generator:
                w, why = None, (f"it now holds {have} generator row(s) for {w.class_id}, "
                                f"where {self.loaded} were read for {b.generator}: it has "
                                f"changed since it was read")
        if w is None:
            self.panel.say(f"{name} is left alone: {why}. Show SQL or File \u25b8 Save generator as\u2026 give the "
                           f"rows alone, to paste.")
            return
        new = b.generator_rows()
        note = placealone.counts_note(w, new)
        name_now, name_was = self.name_box.text().strip(), w.name
        if not name_now:
            self.panel.say("Not written: give the generator a name first")
            return
        rename = name_now != name_was
        radius, was = self._radius_to_write(), placealone.radius_of(w)
        set_radius = radius is not None and (was is None or abs(was - radius) > 1e-9)
        also = (f", and set its GeneratorRadius to {radius:g}"
                + (f" (it is {was:g})" if was is not None else " (it has none)")
                if set_radius else "")
        if rename:
            also += (f", and change its Name from \"{name_was}\" to \"{name_now}\" "
                     f"(the file is not renamed, and its class name stays)")
        if not self.panel.ask_yes(f"Write {len(new)} generator row(s) into {name}, in place "
                                  f"of the {have} it has{also}? Nothing else in the file "
                                  f"changes."
                                  + (f"\n\nNote: {note}." if note else "")):
            self.panel.say("Not written")
            return
        if set_radius:
            w = placealone.with_radius(w, radius)
        if rename:
            w = placealone.with_name(w, name_now)
        text = placeedit.weenie_with_rows(w, new, self.panel._lookups_for_writer())
        if not self.panel.write_text(self.source, text, newline):
            return
        self.loaded, self.dirty = len(new), False
        self.opened = w
        self.panel.say(f"Wrote {len(new)} generator row(s) into {V.native(self.source)}"
                       + (f" and its GeneratorRadius {radius:g}" if set_radius else "")
                       + (f"; its Name is now {name_now} (the file keeps its name)" if rename else "")
                       + (f". Note: {note}" if note else ""))

    def save_new_weenie(self):
        """A new generator weenie with these rows, a new file in the project's folder."""
        name = self.name_box.text().strip()
        if not name:
            self.panel.say("Give the new generator a name first")
            return
        project, folder = self.project_name(), self.save_folder()
        if not project or not folder:
            if self.panel.ask_yes("No project to save the generator into "
                                  + (f"({self.gate_message}) " if self.gate_message else "")
                                  + "- a new generator takes its folder and its WCID from "
                                    "one. Write its rows alone to a file you choose "
                                    "(File \u25b8 Save generator as\u2026) instead?"):
                self.save_as()
            else:
                self.panel.say("Not written")
            return
        if hasattr(self.panel.projects, "reread"):
            self.panel.projects.reread(project)          # the next free number from the files on disk now
        shown = self.b.generator if self.b is not None else None
        wcid, why = self.next_wcid()
        if wcid is None:
            self.panel.say(f"Not written: {why}")
            return
        moved = (f"WCID {shown} was taken since the generator was begun, so {wcid} is used. "
                 if shown and shown != wcid else "")
        try:
            sql, filename, class_name, said = placealone.new_generator_weenie(
                wcid, name, self.b.generator_rows(), self.panel._lookups_for_writer(),
                radius=self._radius_to_write(), **V.basic_values(self.basics))
        except ValueError as err:
            self.panel.say(f"Not written: {err}")
            return
        path = os.path.join(folder, filename)
        if os.path.exists(path):
            self.panel.say(f"Not written: {filename} is already in that folder, and a new "
                           f"weenie never replaces a file")
            return
        projects = self.panel.projects
        problems = check_wcid(projects, wcid, name, path).problems
        if not self.panel.confirm_new_generator(
                moved + f"Write {filename} ({class_name}) into {folder}? WCID {wcid} is the next "
                f"free number of project {project}."
                + ("\n\n" + "\n".join(problems) if problems else ""), plain=not problems and not moved):
            self.panel.say("Not written")
            return
        try:
            projectfolders.make_folder(folder)          # made when first needed
        except OSError as err:
            self.panel.say(f"Not written: {folder} could not be made ({err.strerror or err})")
            return
        if not self.panel.write_text(path, sql):
            return
        facts = placement.Facts(wcid)
        facts.name, facts.path, facts.radius = name, path, self._radius_to_write()
        self.is_new, self.source, self.loaded = False, path, len(self.b.items)
        self.b.generator, self.b.facts = wcid, facts
        self.opened = placeedit.weenie_file_roundtrips(path, self.panel._lookups_for_writer())[0]
        self.name_box.setReadOnly(False)
        self.name_box.setToolTip(OPENED_NAME_TIP)
        self.dirty = False
        self.refresh()
        self.panel.say(f"Wrote {V.native(path)}: a new generator, {class_name}, with "
                       f"{len(self.b.items)} row(s); {said}. File \u25b8 Save generator now rewrites that file.")
