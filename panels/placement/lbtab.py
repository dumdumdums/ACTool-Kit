"""A landblock tab: one of the project's landblock files in a tab of the window's middle (step 5
of the window's rebuild, piece 1; his "go", Dec 2, his "B" of Nov 30 and the canvas board
"Landblock-open").

The Landblock editor offers it as its middle part (`meta.py`, `core.panes.MIDDLE`): a double click
on a file in Explorer ▸ Landblocks (`core/landblock/landblockfolder.py`), or File ▸ Open a file… on a
landblock tab, opens one, named for its landblock; one already open is shown (the shell finds it
by `holds`). The shell imports this module the first time a landblock tab is opened.

**Today's editor, not a new one.** A landblock tab is a `PlacementPanel` made with a `tab_id`
(`view.py`): the same map, floating View, Edit tools and Legend, the same placing, the same
server's check, Save, questions and SQL writer. The tab keeps no "last landblock", takes what is
to place through the shell (`core.handoff.accept_to_place_tab`), and offers its File and Edit rows
and registers its unsaved work under its own tab id, so its × asks the frame's single-tab question
about it alone. Step 14 took out the whole Landblock editor and its row in the Panels list: a
landblock with no file in the project opens from Library ▸ Base ACE ▸ Landblocks or Dereth Surface
as a tab with no file.

**Over the map**: no mode drop-down. A Lock button ("Lock: off", "Lock: on"; on is
today's "Just looking (locked)") and words saying what is edited - "Editing: things placed on the
landblock", "Editing: generator N's spawns" - with "Back to the landblock" beside them while a
generator is open. "How a weenie is placed" decides what the next click makes, as on the panel.
A generator is opened by a click on one of its spawns (a thing its rows make), by a double click
on the generator itself, or by the Inspector's "Edit its spawns" (a single
click on a generator only picks it, so it can still be moved and deleted as a landblock instance).

**The right pane** (`tabside.py`): Weenies ("How a weenie is placed" over Base ACE, Project and
Templates), To place, Traps and Inspector, underlined words; "Not on the map"'s rows are notes of the
dock's Problems (`off_map_problems`). The Inspector is
labelled rows for the thing clicked, different for a thing placed on the landblock, a generator,
and a thing a generator makes, every value one today's code already reads (`describe`'s), and
buttons for what today's code already does: Open this weenie (the hand-off: a weenie tab, step 14),
Edit its spawns, Go to its generator, Put it where the server will, Raise it. A click on a thing
shows the Inspector unless the tick at the pane's foot (shown under Inspector alone) is off (remembered).

**The tidier boxes**: "How a weenie is placed" with "How this works" and one
next-click line; the map's Placement box with the framed line saying where the next thing goes (amber
while a generator is open, the generator ringed), Move, Place and Rotate in one row, Duplicate and
Delete always there and "This generator" folded; the View box with Fit by its title, the ticks two by
two, "Reach rings" and "Checks" folded. Built once here, followed by `_show_how`, `_follow_box` and
`_follow_view`.

**The bottom dock**: Problems are today's Checks list, a row each, a double click picking the
thing; SQL Preview is what Save would write (`sql_text`, Save's own writer, before Save's question
about Base ACE's rows the file would leave out).

**Traps** (step 5, piece 2; his "go", Dec 2, and the canvas board): the editor's Traps tab as it is
(`traps.py`: the three steps, "Traps on this landblock" with Remove it, "The trap" with its tuning,
Turned on by and Turned off by) is a heading of the right pane, between To place and
Inspector; a click on a trap's pin shows it, never the Inspector. Its checks are rows of the
dock's Problems with the landblock's own (`problems`: "can never fire" an error, "not as drawn" a
warning, the trap named where; a double click picks the trap), not a box of its own. While a trap
stands on the map its plan is the dock's "Files to write" heading (`files_offered`, cheap, for the
heading; `files_to_write`, the plan "Before writing" shows, only while it is looked at), offered
and withdrawn with the traps, never opening the dock. "Write the traps…" is the heading's foot and
a row of File under "Landblock"; it asks every question first - the plan, each trap weenie file
already there, then the landblock's Save and its questions - and then writes everything or nothing
(`TrapsPage.write`). The top bar's Save stays the landblock's own.

**Map and SQL** (step 14; his "7 A", Dec 5): a switch over the middle (`core.viewswitch`, the Emotes
tab's own). SQL is the landblock's whole file as Save would write it (`sql_text`), typed into; the
tab is Modified by typing at once, and the text is taken when Map is pressed or on a save
(`_sql_blocks`) by the old SQL tab's code (`placement.read_sql`, `Building.take_all`), one step of
Undo. The parse is on the window's thread, once a switch (2,000 instances read and taken in about
40ms, the notes' "Current state"), never while typing. Text that does not read keeps SQL shown, the
cursor at the fault (`fault_line`), and changes nothing. Read-only while nothing can be edited;
refused while a generator's spawns are open.

**Undo and Redo**: the editor's own history (`core.placeedit.Building`), behind Edit ▸ Undo and
Redo, their tips naming the step; Ctrl+Z and Ctrl+Y anywhere in the tab are its own
(`core.history.claim_keys`). As today, a Save starts the history again (the building is made again
from the file written); closing the tab ends it.

**Saving** is the editor's Save landblock (Ctrl+S, the top bar's Save) and Save landblock as…;
Modified is its unsaved work; after a save the window's status bar names the file
(`filemenu.say`), and "Source:" says where the file is.
"""
import os
import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFontDatabase, QTextCursor
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from core import fileact, history, placeedit, placement, settings, sqlcolour, viewswitch
from core.landblock import landblockfiles
from core.traps import NEVER as TRAP_NEVER
from core.fileact import FileRow
from core.problems import ERROR, NOTE, WARNING, Problem
from core.projects import norm

from .common import NO_WEENIE as NO_WEENIE_WORDS
from .common import (COPY_LOC, EDITING_FIRST, ElideLabel, GENERATOR, INSTANCES, K, LOOKING, MAKE_COPY, MAKE_COPY_NO_PROJECT,
                     MAKE_COPY_TIP, PLACE, PUT_LABEL, RAISE_LABEL, ROTATE, WAY_SCATTER, edit_words)
from . import tabbox
from .tabside import INSPECTOR
from .traps import WRITE as WRITE_TRAPS
from .view import CLOSE_WAIT_MS, PlacementPanel

LOCK_OFF, LOCK_ON = "Lock: off", "Lock: on"
PLACE_ROW_WIDEST = 100000            # pixels: no cap of its own; the row's width cuts it, and only that
LOCK_TIP = ("Lock: look without changing anything. Off, the map edits what the words beside it say; on, "
            "things can be picked and looked at, not moved")
NO_FILE_NAME = "landblock"           # a tab with no file yet, until it has a landblock to name it
BACK = "Back to the landblock"
BACK_TIP = "Stop editing this generator's spawns: the next click places on the landblock again"
FOLLOW = "Show the Inspector when I click a thing"
FOLLOW_TIP = "Ticked, a click on a thing on the map shows the Inspector heading; unticked, the pane stays where it is"
FOLLOW_KEY = K + "tab.inspectorfollows"
NEW_WORDS, OPEN_WORDS, EXPORT_WORDS, HEADING = "New ▸", "Open a file…", "Export ▸", "Landblock"
NEW_TIP = "New: a weenie, an EmoteScript file or a project (+ New's rows)"
OPEN_TIP = "Open another landblock file as a tab of its own"
EXPORT_TIP = "Export ▸ has nothing in it yet: File ▸ Save landblock as… writes a copy"
NO_UNDO = "Nothing to undo: the landblock is as it was opened or last saved"
NO_REDO = "Nothing to redo"
UNDO_TIP, REDO_TIP, STEP = "Undo: {words}", "Redo: {words}", "the last change"
TRAPS_TIP = ("Write the traps stood on this landblock: shows the plan, asks every question first (the weenie "
             "files, the landblock's Save), then writes everything or nothing")
NO_TRAPS_TIP = "No trap stands on this landblock: stand one under the Traps heading first"
TRAP_PLACE = "Trap: {name}"
# the middle's two views (step 14; his "7 A", Dec 5): the words "Map" and "SQL" are his, the rest mine
MAP_VIEW, SQL_VIEW = "Map", "SQL"
VIEW_TIPS = {MAP_VIEW: "The landblock drawn: place, move and turn things on it",
             SQL_VIEW: "The landblock's whole file as Save would write it now, typed into directly: "
                       "it is taken when you go back to the map, or Save"}
SQL_TITLE = "Landblock 0x{lb:04X}'s file, as Save would write it now"
SQL_REWRITE, SQL_REWRITE_TIP = "Rewrite", ("Throw away what is typed here and write the SQL again from "
                                           "what is on the map")
SQL_STEP, SQL_TAKEN = "changed in the SQL view", "Taken from the SQL view - on the map, not saved"
SQL_NOT_TAKEN = "Not taken - {why}"                  # the old SQL tab's words (`pages.py`)
SQL_STAYS = "Still on SQL: its text was not taken ({why}). Fix it, or press Rewrite to drop what was typed"
SQL_NO_SAVE = ("Not saved: the SQL view's text was not taken ({why}). Fix it there, or press Rewrite "
               "to drop what was typed")
SQL_READ_ONLY = "Read-only: {why}"
SQL_HINT = "Type here: it is taken when you go back to the map, or Save. Nothing is written to a file until Save."
SQL_NO_GEN = ("A generator's spawns are open: press \"" + "Back to the landblock" + "\" first - the SQL view is "
              "the landblock's whole file")
SQL_DROPPED = "The SQL view's typing was dropped (it did not read: {why})"
OPENED_GEN = "Editing generator {name}'s spawns: \"" + BACK + "\" over the map goes back"
NO_GEN_HERE = "Its generator is not on this landblock"
OFF_MAP = "Not on the map: {why} ({where})"     # a note of the dock's Problems, one a row not drawn
# the Inspector
NOTHING = "Click a thing on the map: what it is shows here."
KIND_PLACED, KIND_LINKED = "A thing placed on the landblock", "A thing placed on the landblock, linked to a generator"
KIND_GENERATOR, KIND_MADE = "A generator placed on the landblock", "A thing a generator makes"
COPY_LOC_TIP = "Copy the line /teleloc reads for this spot, rotation included, to the clipboard"
OPEN_WEENIE, EDIT_SPAWNS, GO_GEN = "Open this weenie", "Edit its spawns", "Go to its generator"
EDIT_SPAWNS_TIP = "Edit the rows this generator makes: the map then places its spawns"
GO_GEN_TIP = "Pick the generator that makes this thing, and centre the map on it"
ROWS = (("kind", "What"), ("name", "Name"), ("wcid", "WCID"), ("guid", "GUID"), ("generator", "Its generator"),
        ("linked", "Linked to"), ("spawns", "Its spawns"), ("how", "How it is made"), ("cell", "Cell"),
        ("position", "Position"), ("heading", "Heading"), ("server", "The server"), ("file", "From"))


def level_of(text):
    """A Checks line's level for the dock: a thing the server will not make
    an error, "Not checked" and "closer than" notes, any other line a warning."""
    low = str(text).lower()
    if "not checked" in low or "closer than" in low:
        return NOTE
    if "will not make" in low or "will not spawn" in low or "not made" in low or "no room here" in low:
        return ERROR
    return WARNING


class LandblockTab(PlacementPanel):
    dock_changed = Signal()               # its problems or its SQL may have changed (the bottom dock)

    def __init__(self, services, path, tab_id, opener=None, new=None):
        super().__init__(services or {}, tab_id=tab_id)
        self.services = services or {}
        self._side = None
        self._was_modified = False
        self.opener = opener              # (path): the shell opens that file's tab, or shows it
        self.new_landblock = int(new["landblock"]) if new and new.get("landblock") is not None else None
        self.path = os.path.normpath(path) if path else ""     # "" until the first Save writes its file
        self.closed = False
        self.refused = ""
        # the weenie to place has the row under the lock to itself: whole while the row has room
        self.to_place_label.set_widest(PLACE_ROW_WIDEST)
        self._build_lock_row()
        self._build_inspector()
        self._build_rows()
        self._build_views()
        self.pages.set_how(self.template_box)
        tabbox.tidy_how(self)
        self._show_how()
        tabbox.tidy_placement(self)
        tabbox.tidy_view(self)
        self._build_copy_button()
        self.map.ring_colour = tabbox.ring_colour()
        self.map.selection_changed.connect(self._follow_box)
        self.traps_page.checks_elsewhere()       # its checks are the dock's Problems
        self.traps_page.changed.connect(self.dock_changed.emit)
        self.map.picked.connect(self._picked_in_tab)
        self.map.double_picked.connect(self._double_in_tab)
        if self.new_landblock is not None:
            self.open_landblock(self.new_landblock)       # no file: the landblock as the project has not placed it
        else:
            self.open_landblock_file(self.path)
        if self.landblock is None:
            self.refused = self.said or f"{os.path.basename(self.path) or NO_FILE_NAME} opens no landblock"
            return
        history.claim_keys(self)
        unsaved = self.services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        fileact.offer(self.services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        self._say_source()
        self._tab_follow()

    # ---- what the frame asks of a tab of one thing ---------------------------------------
    def holds_landblock(self, lb):
        """Whether this tab is on that landblock (the shell shows it rather than make a second for a
        landblock with no file: K40)."""
        return self.landblock is not None and self.landblock == lb

    def holds(self, path):
        mine = [self.path] + ([self.landblock_files[self.landblock]]
                              if self.landblock in getattr(self, "landblock_files", {}) else [])
        return bool(path) and any(norm(m) == norm(path) for m in mine)

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_title(self):
        lb = self.landblock
        if lb is None:
            return os.path.basename(self.path) or NO_FILE_NAME
        return self.dungeon_names.label(lb).replace("0x", "", 1)

    def side(self):
        """The right pane: the four headings, and the tick at its foot shown under Inspector alone."""
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            v.addWidget(self.pages, 1)
            v.addWidget(self.follow_box)
            self.pages.outer.currentChanged.connect(lambda *_a: self._show_follow())
            self._show_follow()
        return self._side

    def _show_follow(self):
        self.follow_box.setVisible(self.pages.heading_shown() == INSPECTOR)

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go, its worker stopped."""
        self.closed = True
        history.let_go(self)
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.shutdown)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.shutdown(CLOSE_WAIT_MS)        # a moment's wait at most: a job still running ends on its own

    # ---- the bottom dock -----------------------------------------------------------------
    def problems(self):
        """Today's Checks list, a row each: "<WCID> <name>" where, the rest the problem."""
        out = []
        for i in range(self.checks.count()):
            text = self.checks.item(i).text()
            place, _s, what = text.partition(": ")
            if not what:
                place, what = "", text
            out.append(Problem(level_of(what), what, place, i, self.checks.item(i).toolTip()))
        out += self.trap_problems()
        out += self.off_map_problems()
        order = {ERROR: 0, WARNING: 1, NOTE: 2}
        return sorted(out, key=lambda p: order[p.level])

    def trap_problems(self):
        """The Traps heading's checks, a row each: one that can never fire an
        error, one that fires but not as drawn a warning; where, the trap's name; a double click
        picks it (`("trap", i)`). Only traps standing: the settings' own checks before one stands
        are not the landblock's problems (every landblock tab would have them)."""
        out = []
        pins = self.traps_page.pins
        for sign, name, text, i in self.traps_page.found:
            if i is None or not 0 <= i < len(pins):
                continue
            level = ERROR if sign == TRAP_NEVER else WARNING
            own = pins[i].spec.name or "(no name)"
            place = TRAP_PLACE.format(name=name or own)
            if text.startswith(own + ": "):
                text = text[len(own) + 2:]             # a room line names its trap: Where says it
            out.append(Problem(level, text, place, ("trap", i)))
        return out

    def off_map_problems(self):
        """What the file keeps but the map cannot draw, each with why: a note each. Where, the weenie; nothing to go to on a double click."""
        out = []
        for row, why in getattr(self, "unplaced", ()):
            wcid = row.value("weenie_Class_Id")
            out.append(Problem(NOTE, OFF_MAP.format(why=why, where=row.where()),
                               f"{wcid} {self.name_of(wcid) or ''}".strip()))
        return out

    def _fill_not_drawn(self):
        super()._fill_not_drawn()
        self.dock_changed.emit()

    def files_offered(self):
        """Whether the dock offers "Files to write": while a trap stands on the map."""
        return bool(self.traps_page.pins)

    def files_to_write(self):
        """(the plan "Before writing" shows, why not): what Write the traps… would write."""
        return self.traps_page.plan_now()

    def sql_preview(self):
        """What Save writes now (before its question about Base ACE's rows left out)."""
        return self.sql_text()

    def go_to_problem(self, where):
        if isinstance(where, tuple) and len(where) == 2 and where[0] == "trap":
            if not 0 <= where[1] < len(self.traps_page.pins):
                return False
            self.traps_page.pick(where[1])
            return True
        if not isinstance(where, int) or not 0 <= where < self.checks.count():
            return False
        item = self.checks.item(where)
        if item.data(Qt.UserRole) is None:
            return False
        self._check_clicked(item)
        return True

    def _fill_checks(self):
        super()._fill_checks()
        self.dock_changed.emit()

    # ---- over the map: the lock and what is edited -------------------------------------
    def _build_lock_row(self):
        self.lock_row = QWidget()
        h = QHBoxLayout(self.lock_row)
        h.setContentsMargins(0, 0, 0, 0)
        self.lock_button = QToolButton()
        self.lock_button.setCheckable(True)
        self.lock_button.setText(LOCK_OFF)
        self.lock_button.setToolTip(LOCK_TIP)
        self.lock_button.toggled.connect(self._lock_toggled)
        self.editing_label = QLabel("")
        f = self.editing_label.font()
        f.setBold(True)
        self.editing_label.setFont(f)
        self.back_button = QToolButton()
        self.back_button.setText(BACK)
        self.back_button.setToolTip(BACK_TIP)
        self.back_button.clicked.connect(lambda *_a: self.back_to_instances())
        h.addWidget(self.lock_button)
        h.addWidget(self.editing_label, 1)
        h.addWidget(self.back_button)
        lay = self.centre.layout()
        lay.insertWidget(lay.indexOf(self.tools_row), self.lock_row)

    def _lock_toggled(self, on):
        self.mode_box.setCurrentIndex(0 if on else EDITING_FIRST)
        self._tab_follow()

    def _show_mode(self):
        super()._show_mode()
        self._tab_follow()

    def _show_adding(self):
        super()._show_adding()
        if hasattr(self, "lock_row"):
            self.instances_button.hide()       # "Back to the landblock" is over the map

    def _tab_follow(self):
        """The lock row, the Undo and Redo tips and Modified, after anything changed."""
        if not hasattr(self, "lock_row"):
            return
        mode = self.mode()
        b = self.building
        gen = b.generator if b is not None and b.mode == GENERATOR else None
        self.lock_button.blockSignals(True)
        self.lock_button.setChecked(mode is LOOKING)
        self.lock_button.blockSignals(False)
        self.lock_button.setText(LOCK_ON if mode is LOOKING else LOCK_OFF)
        words = edit_words(mode, gen)
        self.editing_label.setText(words)
        name = self.name_of(gen) if gen is not None else ""
        self.editing_label.setToolTip(words + (f" ({name})" if name else ""))
        self.back_button.setVisible(mode == GENERATOR)
        u = b.undo_words() if b is not None else None
        r = b.redo_words() if b is not None else None
        self.undo_button.setToolTip(UNDO_TIP.format(words=u or STEP) if u is not None else NO_UNDO)
        self.redo_button.setToolTip(REDO_TIP.format(words=r or STEP) if r is not None else NO_REDO)
        if hasattr(self, "inspect_values") and self.inspected != self.map.selected:
            self._inspect(self.map.selected)    # laid out again (a generator opened or left): what is picked now
        self._follow_box()
        if getattr(self, "tab_id", None) is not None and not getattr(self, "closed", True):
            now = bool(self.unsaved_work())
            if now != self._was_modified:
                self._was_modified = now
                fileact.changed(self.services, self.tab_id)

    def _update_edit_state(self):
        super()._update_edit_state()
        self._tab_follow()

    # ---- the tidier boxes (tabbox.py) ------------------------------------------------------
    def _show_how(self):
        super()._show_how()
        if hasattr(self, "how_link"):
            opened = self.how_link.isChecked()
            self.how_said.setVisible(opened)
            self.steps_said.setVisible(opened)
            self.next_said.setText(tabbox.next_line(self.next_click()))
            iv = self.how_rows                  # the generator's tabs take the room when shown, else the foot
            shown = self.gen_tabs.isVisibleTo(self.template_box)
            iv.setStretch(iv.count() - 1, 0 if shown else 1)

    def _restyle_tools(self):
        self.tools_line.setStyleSheet(tabbox.filled_sheet())

    def generator_open(self):
        """The WCID of the generator open for editing, or None."""
        b = self.building
        return b.generator if b is not None and b.mode == GENERATOR and self.mode() == GENERATOR else None

    def _follow_box(self):
        """The Placement box after anything changed: where the next thing goes, what is selected,
        what shows, the generator ringed."""
        if not hasattr(self, "where_box"):
            return
        gen = self.generator_open()
        b = self.building
        if gen is not None:
            self.where_box.show_generator(gen, self.name_of(gen), len(b.items))
        else:
            self.where_box.show_landblock()
        ring = self.anchor_at if gen is not None and getattr(self, "anchor_at", None) is not None else -1
        if ring != self.map.ringed:
            self.map.ringed = ring
            self.map.update()
        picked = self.map.selected >= 0
        ws = self._selected_wcids()
        if ws:
            self.sel_said.setText(tabbox.SELECTED.format(what=f"{ws[0]} {self.name_of(ws[0]) or ''}".strip()))
        elif picked:
            self.sel_said.setText(tabbox.SELECTED.format(what="1 thing"))
        elif self.mode() is LOOKING:
            self.sel_said.setText(tabbox.NOTHING_LOOK)
        elif self.tool == PLACE:
            self.sel_said.setText(tabbox.NOTHING.format(next=self.next_click()))
        elif self.tool == ROTATE:
            self.sel_said.setText(tabbox.NOTHING_ROTATE)
        else:
            self.sel_said.setText(tabbox.NOTHING_MOVE)
        self.head_box.setVisible(picked and self.mode() is not LOOKING)
        for mine, theirs in ((self.dup_always, self.dup_button), (self.delete_always, self.delete_button)):
            mine.setEnabled(theirs.isEnabled() and picked)
            mine.setToolTip(theirs.toolTip() if picked else tabbox.NEED_PICK)
        self.this_gen.setVisible(gen is not None)
        self.edit_float.place()

    def _circle_boxes(self):
        super()._circle_boxes()
        self._follow_view()

    def _follow_view(self):
        """The View box's folded rows say their state."""
        if not hasattr(self, "reach_fold"):
            return
        said, opens = tabbox.reach_state((self.reach_box, self.plate_box, self.hear_box))
        self.reach_fold.set_openable(opens, tabbox.NONE_HERE_TIP)
        self.reach_fold.set_state(said)
        self.checks_fold.set_state(tabbox.flag_state(self.closeness.value()))
        self.view_float.place()

    # ---- opening a generator from the map ------------------------------------------------
    def generators_here(self):
        """The WCIDs with generator rows read: what a generator placed on the landblock is."""
        return {r.value("object_Id") for r in self.reading.generators + self.folder_rows.generators}

    @staticmethod
    def maker_of(t):
        """The WCID of the generator whose row makes thing `t`, or None."""
        row = t.row
        if row is not None and row.table == placement.GENERATOR:
            return row.value("object_Id")
        return None

    def _picked_in_tab(self, i):
        """A click on a thing: the Inspector shows it (and is shown, unless turned off); a
        click on a spawn of a generator not open opens that generator."""
        if not 0 <= i < len(self.things):
            self._inspect(-1)
            return
        if self.follow_box.isChecked():
            self.pages.show_heading(INSPECTOR)
        t = self.things[i]
        gen = self.maker_of(t)
        b = self.building
        if (gen is None or self.mode() is LOOKING or self.looking_base or self.tool == PLACE
                or self.way == WAY_SCATTER or (b is not None and b.mode == GENERATOR and b.generator == gen)):
            return
        QTimer.singleShot(0, lambda: self.open_generator(gen, t.anchor))

    def _double_in_tab(self, i):
        """A double click on a generator placed on the landblock opens it."""
        if not 0 <= i < len(self.things) or self.mode() is LOOKING or self.looking_base:
            return
        t = self.things[i]
        if t.how == placement.FROM_INSTANCE and t.wcid in self.generators_here():
            QTimer.singleShot(0, lambda: self.open_generator(t.wcid, t))

    def open_generator(self, wcid, stands=None):
        """Edit generator `wcid`'s spawns, standing where thing `stands` (its landblock instance)
        stands when given. Whether it was opened (a question about unsaved work may refuse)."""
        self.gen_wcid = wcid
        self._generator_picked()
        b = self.building
        if b is None or b.mode != GENERATOR or b.generator != wcid:
            return False
        if stands is not None and stands.how == placement.FROM_INSTANCE and stands.row is not None:
            guid = stands.row.value("guid")
            if guid is not None and (b.anchor is None or b.anchor.guid != guid):
                b.anchor = placeedit.Anchor(stands.cell, stands.origin, stands.rotation,
                                            what=f"its landblock instance 0x{guid:08X}", guid=guid)
                self._edited()
        self.say(OPENED_GEN.format(name=f"{wcid} {self.name_of(wcid)}".strip()))
        self._tab_follow()
        return True

    # ---- the middle's two views: "Map" and "SQL" (step 14) ------------------------------------
    def _build_views(self):
        """The switch "Map" | "SQL" over the middle (`core.viewswitch`, the Emotes tab's own), and the
        SQL view: the landblock's whole file, typed into, in the SQL colours every SQL box has."""
        outer = self.layout()
        at = outer.indexOf(self.landblock_page)
        outer.removeWidget(self.landblock_page)
        self.views = QStackedWidget()
        self.views.addWidget(self.landblock_page)
        page = self.sql_view = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 2, 0, 0)
        bar = QHBoxLayout()
        self.sql_title = ElideLabel("")
        self.sql_redo = QToolButton()
        self.sql_redo.setText(SQL_REWRITE)
        self.sql_redo.setToolTip(SQL_REWRITE_TIP)
        self.sql_redo.clicked.connect(lambda *_a: self.sql_fill(force=True))
        bar.addWidget(self.sql_title, 1)
        bar.addWidget(self.sql_redo)
        v.addLayout(bar)
        self.sql_box = QPlainTextEdit()
        self.sql_box.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.sql_box.setLineWrapMode(QPlainTextEdit.NoWrap)
        sqlcolour.attach(self.sql_box)
        v.addWidget(self.sql_box, 1)
        self.sql_line = ElideLabel("")
        v.addWidget(self.sql_line)
        self.views.addWidget(page)
        self.view_head, self.view_group, self.view_buttons = viewswitch.make(
            (MAP_VIEW, SQL_VIEW), VIEW_TIPS, self.show_view)
        outer.insertWidget(at, self.view_head)
        outer.insertWidget(at + 1, self.views, 1)
        self.sql_typed = False            # typed into since it was written, and not taken yet
        self.sql_why = None               # why the text last tried was not taken
        self._sql_setting = False
        self._sql_of = None               # the building the text was written from
        self.sql_box.textChanged.connect(self._sql_typed)

    def view(self):
        """The view shown: "Map" or "SQL"."""
        return SQL_VIEW if getattr(self, "views", None) is not None and \
            self.views.currentWidget() is self.sql_view else MAP_VIEW

    def show_view(self, name):
        """Show "Map" or "SQL". Leaving SQL takes what was typed first; text that does not read keeps
        the SQL view, the cursor at the fault. Whether `name` is shown."""
        if name == SQL_VIEW and self.view() != SQL_VIEW:
            b = self.building
            if self.new_gen is not None or (b is not None and b.mode != INSTANCES):
                self.say(SQL_NO_GEN)
            else:
                self.sql_fill(force=True)
                self.views.setCurrentWidget(self.sql_view)
        elif name == MAP_VIEW and self.view() != MAP_VIEW:
            if not self.sql_typed or self.sql_take():
                self.views.setCurrentWidget(self.landblock_page)
            else:
                self.say(SQL_STAYS.format(why=self.sql_why))
        self.view_buttons[self.view()].setChecked(True)
        return self.view() == name

    def _sql_lock(self):
        """Why the SQL view cannot be typed into now, or ""."""
        b = self.building
        if b is None:
            return self.why_locked() or "nothing is built"
        if b.mode != INSTANCES or self.new_gen is not None:
            return SQL_NO_GEN
        return ""

    def _sql_shown_text(self):
        """What the SQL view shows: Save's own text (the dock's SQL Preview); locked, the same file
        made from what is read, so it can still be read."""
        text = self.sql_text()
        if text or self.building is not None or self.landblock is None or self.looking_base:
            return text
        try:
            names = getattr(self.lookups, "weenie_names", {}) or {}
            return placeedit.Building.for_instances(self.reading, self.landblock, self.plan).instances_sql(names)
        except Exception:               # noqa: BLE001 - only something to read while locked
            return ""

    def sql_fill(self, force=False):
        """Write the SQL view's text from what is built - never over typing not taken, unless forced
        (Rewrite, or the view shown anew)."""
        if self.sql_typed and not force and self._sql_of is self.building:
            return False
        lock = self._sql_lock()
        lb = self.landblock
        self.sql_title.setText(SQL_TITLE.format(lb=lb) if lb is not None else "")
        self.sql_box.setReadOnly(bool(lock))
        self.sql_redo.setEnabled(not lock)
        text = self._sql_shown_text()
        if self.sql_box.toPlainText() != text:
            self._sql_setting = True
            try:
                self.sql_box.setPlainText(text)
            finally:
                self._sql_setting = False
        was = self.sql_typed
        self.sql_typed, self.sql_why, self._sql_of = False, None, self.building
        self.sql_line.setText(SQL_READ_ONLY.format(why=lock) if lock else SQL_HINT)
        self.sql_line.setToolTip(self.sql_line.text())
        if was:
            self._tab_follow()             # Modified as it now is
        return True

    def sql_follow(self, force=False):
        """The editor's hook after every edit: the SQL view follows what is built while it is shown
        and not typed into; a generator opened from the right pane shows the map."""
        if getattr(self, "views", None) is None or self.view() != SQL_VIEW:
            return False
        if self._sql_lock() == SQL_NO_GEN:
            self.sql_typed = False
            self.views.setCurrentWidget(self.landblock_page)
            self.view_buttons[MAP_VIEW].setChecked(True)
            return False
        return self.sql_fill(force=force or self._sql_of is not self.building)

    def _sql_typed(self):
        if self._sql_setting or self.sql_box.isReadOnly():
            return
        if not self.sql_typed:
            self.sql_typed = True
            self._tab_follow()             # Modified, as by an edit on the map

    def sql_take(self):
        """Read the SQL view's text with the old SQL tab's reader (`placement.read_sql`) and take it
        whole (`Building.take_all`): one step of Undo, the map, lists and Inspector following.
        Text that does not read changes nothing: the line says why, the cursor goes to the fault.
        Whether it was taken."""
        b = self.building
        if not self.sql_typed:
            return True
        if b is None or self._sql_lock():
            self.sql_fill(force=True)
            return True
        got = placement.read_sql(self.sql_box.toPlainText())
        if got.problems:
            why = got.problems[0]
            line = fault_line(got, why)
        else:
            changed, why = b.take_all(got)
            if why is None:
                self.sql_typed, self.sql_why = False, None
                if changed:
                    self.sel_item = None
                    self._edited()
                    self._did(SQL_STEP, SQL_TAKEN)
                self.sql_fill(force=True)
                self._tab_follow()
                return True
            line = fault_line(got, why)
        self.sql_why = why
        self.sql_line.setText(SQL_NOT_TAKEN.format(why=why))
        self.sql_line.setToolTip(str(why))
        cur = self.sql_box.textCursor()
        block = self.sql_box.document().findBlockByNumber(max(0, line - 1)) if line else None
        if block is not None and block.isValid():
            cur.setPosition(block.position())
        else:
            cur.movePosition(QTextCursor.Start)
        self.sql_box.setTextCursor(cur)
        self.sql_box.centerCursor()
        self.sql_box.setFocus()
        return False

    def _sql_blocks(self):
        """Save, Save as… and Write the traps…: typing in the SQL view is taken first; text that does
        not read stops the save, and says why."""
        if getattr(self, "views", None) is None or not self.sql_typed:
            return False
        if self.sql_take():
            return False
        self.say(SQL_NO_SAVE.format(why=self.sql_why))
        return True

    def start_building(self, mode, generator=None):
        """Begun anew (a generator opened, the lock): typing in the SQL view is taken first; what does
        not read is dropped, and said."""
        if getattr(self, "views", None) is not None and self.sql_typed and not self.sql_take():
            why = self.sql_why
            self.sql_typed = False
            super().start_building(mode, generator)
            self.say(SQL_DROPPED.format(why=why))
            return
        super().start_building(mode, generator)

    # ---- the Inspector -------------------------------------------------------------------
    def _build_inspector(self):
        page = self.inspector = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.inspect_none = QLabel(NOTHING)
        self.inspect_none.setWordWrap(True)
        v.addWidget(self.inspect_none)
        self.inspect_form = QFormLayout()
        self.inspect_form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.inspect_values = {}
        for key, words in ROWS:
            val = QLabel("")
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.inspect_form.addRow(words, val)
            self.inspect_values[key] = val
        v.addLayout(self.inspect_form)
        self.open_button = QPushButton(OPEN_WEENIE)
        self.open_button.clicked.connect(lambda *_a: self._inspect_open())
        self.spawns_button = QPushButton(EDIT_SPAWNS)
        self.spawns_button.setToolTip(EDIT_SPAWNS_TIP)
        self.spawns_button.clicked.connect(lambda *_a: self._inspect_spawns())
        self.gen_button = QPushButton(GO_GEN)
        self.gen_button.setToolTip(GO_GEN_TIP)
        self.gen_button.clicked.connect(lambda *_a: self.go_to_generator())
        self.put_here = QPushButton(PUT_LABEL)
        self.put_here.clicked.connect(lambda *_a: self.put_where_server_will())
        self.raise_here = QPushButton(RAISE_LABEL)
        self.raise_here.clicked.connect(lambda *_a: self.raise_picked())
        self.copy_here = QPushButton(COPY_LOC)
        self.copy_here.setToolTip(COPY_LOC_TIP)
        self.copy_here.clicked.connect(lambda *_a: self._inspect_copy())
        for b in (self.open_button, self.spawns_button, self.gen_button, self.put_here, self.raise_here,
                  self.copy_here):
            v.addWidget(b)
        v.addStretch(1)
        self.follow_box = QCheckBox(FOLLOW)          # at the Inspector heading's foot alone
        self.follow_box.setToolTip(FOLLOW_TIP)
        self.follow_box.setChecked(settings.load_value(FOLLOW_KEY, True, bool))
        self.follow_box.toggled.connect(lambda on: settings.save_value(FOLLOW_KEY, bool(on)))
        self.pages.addTab(page, INSPECTOR)
        self.inspected = -1
        self._inspect(-1)

    def show_thing(self, i):
        super().show_thing(i)
        if hasattr(self, "inspect_values"):
            self._inspect(i)

    def _show_server_fix(self):
        super()._show_server_fix()
        if hasattr(self, "put_here"):
            for mine, theirs in ((self.put_here, self.put_button), (self.raise_here, self.raise_button)):
                mine.setEnabled(theirs.isEnabled())
                mine.setToolTip(theirs.toolTip())

    def _row(self, key, text, tip=""):
        val = self.inspect_values[key]
        val.setText(text)
        val.setToolTip(tip or text)
        self.inspect_form.setRowVisible(val, bool(text))

    def inspector_rows(self):
        """[(label, value)] the Inspector shows now, in order (for the suites)."""
        return [(words, self.inspect_values[key].text()) for key, words in ROWS
                if self.inspect_values[key].text()]

    def _inspect(self, i):
        """Fill the Inspector for thing i (-1: nothing)."""
        self.inspected = i
        t = self.things[i] if 0 <= i < len(self.things) else None
        self.inspect_none.setVisible(t is None)
        for b in (self.open_button, self.spawns_button, self.gen_button, self.put_here, self.raise_here):
            b.setVisible(t is not None)
        self.copy_here.setVisible(t is not None and not t.treasure)
        if t is None:
            for key, _w in ROWS:
                self._row(key, "")
            return
        row = t.row
        maker = self.maker_of(t)
        k = self.thing_item[i] if i < len(self.thing_item) else None
        b = self.building
        parent = b.parent_of(k) if (b is not None and k is not None and b.mode != GENERATOR) else None
        is_gen = t.how == placement.FROM_INSTANCE and t.wcid in self.generators_here()
        kind = (KIND_MADE if maker is not None else KIND_GENERATOR if is_gen
                else KIND_LINKED if parent is not None else KIND_PLACED)
        name = self.name_of(t.wcid) or ""
        self._row("kind", kind)
        self._row("name", f"Death treasure table (a Treasure row, not a weenie)" if t.treasure else name)
        self._row("wcid", str(t.wcid))
        guid = row.value("guid") if row is not None and row.table == placement.INSTANCE else None
        self._row("guid", f"0x{guid:08X}" if isinstance(guid, int) else "")
        self._row("generator", f"{maker} {self.name_of(maker)}".strip() if maker is not None else "")
        self._row("linked", f"Generator 0x{parent:08X}" if isinstance(parent, int) else "")
        spawns = ""
        if is_gen:
            rows = [r for r in (self.reading.generator_rows(t.wcid) or self.folder_rows.generator_rows(t.wcid) or [])]
            links = [ln for ln in self.reading.links if guid is not None and ln.value("parent_GUID") == guid]
            spawns = f"{len(rows)} row{'' if len(rows) == 1 else 's'}" + (
                f", {len(links)} linked thing{'' if len(links) == 1 else 's'}" if links else "")
        self._row("spawns", spawns)
        how = ""
        if maker is not None:
            where = row.value("where_Create", 0) or 0
            how = f"{placement.where_text(where)} (where_Create {where})"
        self._row("how", how)
        self._row("cell", f"0x{t.cell:08X}")
        x, y, z = t.origin
        self._row("position", f"{x:.6f} {y:.6f} {z:.6f}")
        self._row("heading", f"{t.heading:.2f}° (0 north, 90 east)")
        if k is not None and b is not None:
            said = " ".join(str(w) for w in self._check_lines(k))
        else:
            said = str(t.refused or "")
        self._row("server", said)
        self._row("file", row.where() if row is not None else t.how)
        self.open_button.setEnabled(not t.treasure and self.handoff is not None)
        self.open_button.setToolTip("Open this weenie as a weenie tab (one of the project's, else Base ACE's "
                                    "read-only)" if self.handoff is not None else "No window to open it in")
        self.spawns_button.setVisible(is_gen)
        self.gen_button.setVisible(maker is not None or parent is not None)
        self._show_server_fix()

    def _inspect_open(self):
        t = self.things[self.inspected] if 0 <= self.inspected < len(self.things) else None
        if t is not None:
            self.open_in_weenie_panel(t.wcid)

    def _inspect_copy(self):
        t = self.things[self.inspected] if 0 <= self.inspected < len(self.things) else None
        if t is not None and not t.treasure:
            self.copy_loc(t.cell, t.origin, t.rotation)

    def _inspect_spawns(self):
        t = self.things[self.inspected] if 0 <= self.inspected < len(self.things) else None
        if t is not None:
            self.open_generator(t.wcid, t)

    def _generator_index(self, t):
        """The index of the thing that is `t`'s generator on the map, or -1."""
        if t.anchor is not None and t.anchor in self.things:
            return self.things.index(t.anchor)
        maker = self.maker_of(t)
        if maker is not None:
            return next((j for j, s in enumerate(self.things)
                         if s.wcid == maker and s.how == placement.FROM_INSTANCE), -1)
        k = self.thing_item[self.things.index(t)] if self.things.index(t) < len(self.thing_item) else None
        b = self.building
        parent = b.parent_of(k) if (b is not None and k is not None and b.mode != GENERATOR) else None
        if parent is not None:
            return next((j for j, s in enumerate(self.things) if s.row is not None
                         and s.how == placement.FROM_INSTANCE and s.row.value("guid") == parent), -1)
        return -1

    def go_to_generator(self):
        """The Inspector's "Go to its generator": the generator picked and the map centred on it."""
        t = self.things[self.inspected] if 0 <= self.inspected < len(self.things) else None
        j = self._generator_index(t) if t is not None else -1
        if j < 0:
            self.say(NO_GEN_HERE)
            return False
        g = self.things[j]
        self.map.fitted = None
        self.map.centre = (g.origin[0], g.origin[1])
        self.map._regrid()
        self.map.selected = j
        self.map.picked.emit(j)
        self.map.update()
        return True

    # ---- File and Edit ---------------------------------------------------------------------
    def _build_copy_button(self):
        """Make project copy, in the View box's header beside Fit: shown on a landblock that is not the project's own file (one
        opened from the Library, or a loose file), greyed with its tip while there is no current project, hidden
        on the project's own file. It is File \u25b8 Save landblock's writer (`make_project_copy`)."""
        self.copy_button = QToolButton()
        self.copy_button.setText(MAKE_COPY)
        self.copy_button.clicked.connect(lambda *_a: self.make_project_copy())
        self.view_float.beside_head(self.copy_button)
        self._show_copy_state()

    def copy_offered(self):
        """Whether Make project copy is offered: a landblock open that is not the project's own file."""
        lb = self.landblock
        if lb is None:
            return False
        if self.source_project():
            return False
        return not (self.version is not None and not self._own_count(lb))

    def _show_version_line(self):
        super()._show_version_line()
        self._show_copy_state()

    def _show_copy_state(self):
        b = getattr(self, "copy_button", None)
        if b is None:
            return
        project = self.projects.current_project() if self.projects is not None else None
        b.setVisible(self.copy_offered())
        b.setEnabled(project is not None)
        b.setToolTip(MAKE_COPY_NO_PROJECT if project is None else MAKE_COPY_TIP.format(
            name=project.name, file=landblockfiles.file_name(self.landblock or 0)))
        self.view_float.place()

    def _build_rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, self._new_window, NEW_TIP, submenu="new")
        self.open_row = row(OPEN_WORDS, self.open_file, OPEN_TIP)
        self.save_all_row = row("Save everything not saved", enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.heading_row = row(HEADING, heading=True)
        self.traps_row = row(WRITE_TRAPS, lambda: self.traps_page.write(), TRAPS_TIP)

    def _new_window(self):
        h = self.handoff
        if h is not None and hasattr(h, "send_new_weenie_window"):
            said = h.send_new_weenie_window()
            if said:
                self.say(said)

    def file_rows(self):
        """File on a landblock tab, laid out as a weenie tab's: New ▸, Open a file…, Reload from
        disk, Save landblock, Save landblock as…, Save everything not saved, Export ▸; then under
        "Landblock", Load SQL…, Write the traps… (greyed while no trap stands) and, while a
        generator is open, its Save generator rows."""
        self._reload_said()
        stood = bool(self.traps_page.pins)
        self.traps_row.setEnabled(stood)
        self.traps_row.setToolTip(TRAPS_TIP if stood else NO_TRAPS_TIP)
        return [(self.new_row, "new"), (self.open_row, "open"), (self.reload_row, "reload"),
                (self.project_save_button, "save"), (self.save_button, "save_as"), (self.save_all_row, "save_all"),
                self.export_row, None, self.heading_row, self.load_button, self.traps_row, self.gen_save,
                self.gen_save_as]

    def edit_rows(self):
        self._tab_follow()
        return super().edit_rows()

    def open_file(self):
        """File ▸ Open a file…: another landblock file, as a tab of its own."""
        path = self.ask_landblock_file()
        if path and self.opener is not None:
            return self.opener(path)
        return None

    def _dropped(self, paths):
        """A file dropped on the map opens as a tab of its own."""
        if self.opener is not None and paths:
            self.opener(paths[0])

    # ---- saving ------------------------------------------------------------------------------
    def save(self, quiet=False, copy=False):
        done = super().save(quiet, copy)
        self._tab_follow()
        return done

    def save_write(self, asked):
        """The landblock's file written (Save's, or Write the traps…'s after every question):
        the tab's path is the file's, and the window's line says so."""
        done = super().save_write(asked)
        if done:
            lb = self.landblock
            if lb in self.landblock_files:
                self.path = os.path.normpath(self.landblock_files[lb])
            self.tell_saved(self.said)
            self._say_source()
        return done

    def tell_saved(self, text):
        super().tell_saved(text)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, text)

    def unsaved_work(self):
        if getattr(self, "closed", False):
            return []
        out = super().unsaved_work()
        if getattr(self, "sql_typed", False) and not out and self.landblock is not None:
            out = [f"landblock 0x{self.landblock:04X}"]      # typed in the SQL view, not taken yet
        return out

    def save_unsaved(self):
        """Save all: typing in the SQL view is taken first; what does not read is left, said."""
        if getattr(self, "sql_typed", False) and not self.sql_take():
            return [f"landblock 0x{self.landblock:04X} not saved: its SQL view's text was not taken "
                    f"({self.sql_why})"]
        return super().save_unsaved()

    def discard_unsaved(self):
        super().discard_unsaved()
        if getattr(self, "sql_typed", False):
            self.sql_fill(force=True)

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None:
            name = self.source_project()
            if not self.path:
                fm.set_source_current(self.tab_id)       # no file yet: the picked project's line, as a new generator's
            elif name:
                fm.set_source_project(self.tab_id, name)
            else:
                fm.set_source(self.tab_id, "")           # a loose file says nothing: never its path

    def source_project(self):
        """The current project's name when the file is in its landblocks folder, else ""."""
        p = self.projects.current_project() if self.projects is not None else None
        if p is not None and self.path:
            from core.landblock import landblockfiles
            try:
                folder = landblockfiles.folder_of(p)
            except Exception:
                folder = None
            if folder and norm(os.path.dirname(self.path)).startswith(norm(folder)):
                return p.name
        return ""


def fault_line(got, why):
    """The line of the SQL view's text a refusal is about, or 0: the reader's own "line N", else the
    row `Building.take_all` refused (its words name the cell or GUID; `placement.Row.line`)."""
    m = re.search(r"\bline (\d+)", str(why))
    if m:
        return int(m.group(1))
    rows = got.instances
    m = re.search(r"GUID 0x([0-9A-F]+) is given to two", str(why))
    if m:
        twice = [r for r in rows if r.value("guid") == int(m.group(1), 16)]
        return twice[1].line if len(twice) > 1 else 0
    m = re.search(r"cell (0x[0-9A-F]+|\S+) is not on landblock", str(why))
    if m:
        for r in rows:
            cell = r.value("obj_Cell_Id", 0)
            shown = f"0x{cell:08X}" if isinstance(cell, int) else repr(cell)
            if shown == m.group(1):
                return r.line
    if "needs a guid" in str(why):
        for r in rows:
            if not isinstance(r.value("guid"), int) or not isinstance(r.value("weenie_Class_Id"), int):
                return r.line
    if got.generators and "generator rows" in str(why):
        return got.generators[0].line
    return 0


def build(services, path, tab_id, opener=None, new=None):
    tab = LandblockTab(services, path, tab_id, opener, new)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.shutdown)
    return tab
