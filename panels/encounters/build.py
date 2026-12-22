"""The Encounters panel's Build page: an encounter built box by box, to the author's own drawing, over a draft that is written only when the user says so.

His whiteboard, step by step:

1. The page starts with **one empty box**. Clicking it opens the Add window
   there (`popups.AddWindow`): a generator from a template, a generator already
   in the project's folders, a creature, or an item. A creature or item that does not exist yet becomes a
   placeholder; its WCID is the next free number of the current project - the
   Project menu's, one for every panel; the page has no project choice of its
   own and names the project on its top row. (With no current project, or one
   without a folder and a WCID range, the box says what is missing and does
   nothing: `stubs.current_gate`; "Pick a project in the Project menu".) A
   draft, once open, belongs to its project: choosing another in the menu says
   so, and the draft goes on in its own until written or discarded. New files
   go into the project's folders by kind (`core/projectfolders.py`, the draft's
   `by_kind`): a weenie into the Weenies folder of its kind as the folder index
   tells it, a placeholder into Weenies/Placeholders, an event file into
   events; existing files are changed where they are.
   **Once a folder has been read the page shows a tree instead**: with no draft and no tree of its
   own, `refresh` draws the tree of the folder's top generator - the first top
   generator of Explorer ▸ Scripted fights (`Encounter.roots[0]`: the generator with
   the lowest WCID that nothing in the folder spawns) - exactly as read. No
   draft is opened for it: the first button pressed on one of its boxes that
   changes something opens the draft in place (`_open_draft`). "New tree" puts
   the empty box back, and it stays until a tree is started or another folder
   is read.
2. **Every box carries its buttons**, always, in the same places: Open weenie
   (once Edit) and Signal at its left, Remove at its right, "+ Add" under it (`canvas.py`).
3. **+ Add** opens the Add window, centred on the panel: plain buttons for the groups
   down its left, the group's rows on its right, each explained on screen, and
   for a creature or an item the weenie list with its libraries, so the row and
   the weenie are found in one window (`ask_add` gives back both). It makes
   another node that comes from the box: a generator (event,
   regular, signal), "A generator from the project folder…" (one already made,
   found by WCID or name among the generators in the project's own folders), a
   creature, an item, a controller (counts deaths, player check), or "A
   controller from the project folder…" (a Creature already made). A weenie already
   in the tree is asked about before it is added a second time. Under a
   creature it asks which way: the creature spawns it while it lives, or - an
   item - drops it on death; a creature can also come when this one dies.
   Children sit in a row under their parent.
4. **Edit** opens the weenie in the Weenie panel (the handoff); a weenie that is
   only in the draft has no file yet, so Edit offers to write the draft first.
   **Remove** deletes the node: the row that makes it goes, and a weenie the
   draft made that nothing brings any more leaves the draft. No file is ever
   deleted.
5. **Signal** lists what can be done with signals, by occasion (when it hears
   one, when it dies, when these die, events), and under those every signal the
   box already has, with a tick: unticking takes that one emote action out of
   the draft and remembers it, ticking puts it back (`core/encounter/links.py`).
   A signal that reaches other boxes is linked **by clicking them**: the page
   asks for the signal, then every click on a box ticks or unticks it, with the
   count and Done / Cancel in a small bar over the canvas.

**A deaths counter's creatures** can be changed: Signal, "Change the creatures it counts…",
ticks those it counts now; Done applies what is ticked as one step (README,
"A deaths counter's creatures"; `templates.count_these`).

**A new event** is made where an event is named: the event generator's form has
"A new event: write its file too" (ticked to begin with; nothing is written for
an event the folders already define), the controller that starts an event by
player count writes the files of its bands' events, and Signal > Events has "A
new event: write its file…". The file is listed in the Files drawer with the
rest and written with the draft, on a yes. It goes into the project's events
folder (`core/projectfolders.py`: one already there, found ignoring case, else
`events` under the project's root, made when the file is written); nothing is asked.

**ACE's own weenie picked** (a creature or an item that is not a file in the
project's folders) is asked about at the box (`_stock_choice`): a menu headed
by the question, whose answers each have a line under them saying what
happens: "Make a copy for this project (<Project> <WCID>)" - the whole weenie
copied into the draft under the project's next free WCID, written with the
draft - or "Use it as it is (Base ACE <WCID>)"; when the draft already made a
copy of it, "Use the copy already made" comes first, so a wave of one creature is not ten copies. The choice made is
remembered and ticked next time. With no file of it in a folder read or the
base ACE folder there is nothing to copy, and only ACE's own is offered
(`core/encounter/copies.py`).

**Saved encounters** (`core/encounter/saved.py`). File ▸ "Save this encounter…"
keeps the tree shown under a name; File ▸ "New from a saved encounter…" (and the empty
box's menu and "+ Add") makes it again under new WCIDs after one small form of
find-and-replace pairs for its names (`popups.NamesForm`), as one step;
File ▸ "Saved encounters…" renames and deletes them (`popups.SavedList`).

**The project** is the Project menu's current one (`Projects.current`), heard
whenever it or the registry changes (`Projects.listen`); the row names it, or says
"Pick a project in the Project menu", or what the project lacks. While a draft is
open the draft's new weenies belong to its own project, whatever the menu says.

**A drop after a roll left open.** Rolled drops that follow one another are one
set, of which ACE makes at most one. When he adds a drop under a creature whose
last set's chances do not reach 1, a menu at the box asks which he means, each
with the chances it gives: start a new roll (a "nothing" row is added first to
end the roll above - said in the status line, commented in the SQL, and drawn
as a small box "ends the roll above" when loot is shown) or join the roll above.

**Loot is hidden unless "Show loot" is ticked**. What a creature drops on death is then not drawn - the boxes are
never made (`canvas.build(loot=False)`) - and the creature's box says how many
("3 drops hidden"). What it spawns while it lives is not loot and is always
drawn. Adding a drop while loot is hidden ticks the box, so what was just added
is seen.

There is no side panel of forms. Choosing happens in the Add window or a menu at
the box; a creature or an item is found in the Add window's weenie list (on its
own, `ask_weenie`, where "New from a saved encounter…" asks what a node holds);
a template asks its few questions in a small form there (`popups.FormPopup`). The one pane beside the canvas is the script of the box
picked, in a splitter that can be
dragged narrow and never shut. Its text is applied as he types (his), once
typing pauses, and a burst of typing is one Undo (`apply_script`); picking
another box applies typing with no error first, and asks only over a script
with an error (`ask_unapplied`: keep fixing it, or discard it).
What a step did is said on the window's status bar (`say`). "Files" opens a drawer under
the canvas with what the draft would write - every file, its SQL, the last
step in words, the placeholders still to make - shut until asked for.

All the logic is in `core/encounter/`: the draft (`draft.py`), the templates
(`templates.py`), the menus and the signals' ticks (`links.py`), the tree of
boxes and its layout (`canvas.py`), the gate and the placeholders' record
(`stubs.py`). Every question goes through the panel's `ask_yes` or this page's
`ask_add`, `ask_menu`, `ask_weenie`, `ask_form`, `ask_saved` and `ask_names`, so a test can replace them.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QPushButton, QSplitter,
                               QVBoxLayout, QWidget)

from core.counting import counted
from core import baseace, projectfolders, prompts
from core import projects as PROJ
from core import templateproject
from core import settings, sqlcolour
from core.fileact import DISCARD, FileRow
from core.encounter import canvas as cv
from core.encounter import copies as cp
from core.encounter import draft as D
from core.encounter import fightfile as FF
from core.encounter import fightgate as FGATE
from core.encounter import fightsignals as FS
from core.encounter import levers as lv
from core.encounter import links as lk
from core.encounter import model as EM
from core.encounter import needs as NE
from core.weenie import backslash
from core.encounter import patterns as PT
from core.encounter import saved as sv
from core.encounter import stubs
from core.encounter import templates as tm
from core.encounter import unseen as U
from core.encounter import wiring
from core.iconpics import IconPictures
from core.roomy import Flow, scrolling
from core.scriptedit import refusal

from . import popups, savewords
from .canvas import LABELS as BOX_LABELS, Canvas
from .placelink import DROPPED, MADE, PlaceLink
from .scriptpane import ScriptPane
from .sqlpane import PaneTabs, SqlPane

K = "panel.encounters.build."
AS_TEMPLATE = "Save this encounter as a template…"
WRITE, SAVE_ENCOUNTER = "Write the files…", "Save this encounter…"      # File's rows
SAVED_PENDING = "saved"      # a start waiting for the folders to be read goes to the saved encounters
# a Scripted fight tab opened from the Library: nothing drafted, written or saved
READ_ONLY = "Read-only: this tree is from the Library, so nothing is changed, written or saved here."
READ_ONLY_OFF = ("write", "save", "template", "new", "fromsaved", "saved", "discard", "undo", "redo")
WRITE_PROMPT, EDIT_PROMPT = "encounters.write", "encounters.edit"    # core/prompts.py


def only_new(changes):
    """Whether a draft's write makes nothing but new files: no weenie already on disk
    is changed, no file of a new one's name is there, and each reads back as written.
    Only then is "Write these files?" a plain save confirmation that can be turned off."""
    return all(c.kind != D.CHANGED and not c.exists and not c.problem for c in changes)
def kind_counts(changes):
    """[(n, one, many)] for `savewords.counts`: the draft's files by kind, as the Save question says them."""
    def n(k):
        return sum(1 for c in changes if c.kind == k)
    return [(n(D.NEW), "new weenie", "new weenies"), (n(D.CHANGED), "changed weenie", "changed weenies"),
            (n(D.EVENT), "event file", "event files"), (n(D.QUEST), "quest file", "quest files"),
            (n(D.FIGHT), "fight file", "fight files")]


BACKSLASH_HELD = "Nothing was written:"
RECORD_NOT_KEPT = "Which template made each weenie, and the signals switched off, could not be remembered: {why}."


def write_head(changes, copies):
    """The Save question's words: "Write these 33 files: 28 new weenies, 2 changed weenies, 1 fight
    file, and 24 EmoteScript copies?" (the files themselves behind "Show Details...")."""
    return (f"Write {savewords.these(len(changes))}: "
            + savewords.counts(kind_counts(changes), copies) + "?")
EMPTY = "Click here to start a fight:\na generator, a creature or an item."
CANCEL, CANCEL_KEY = "Cancel", "cancel"     # the copy-or-use menu's last row
HOW_MANY = "How many…"      # a box's right-click entry for the window a double click opens
# a box's right-click entry for a creature with rows it never makes by itself (`wiring.creature_waits`)
BY_ITSELF = "Make what it spawns by itself"
# the one line under Chance in the "How many" window
CHANCE_LINE = "Chance: how often it is made when there is room."
COUNTS = [tm.Param("init", "At a time", "number", 1,
                   "init_Create: how many it makes at once, each time the generator picks this row "
                   "(-1: one)"),
          tm.Param("max", "At most", "number", 1,
                   "max_Create: how many from this row may be alive together; the generator's own most alive "
                   "(MaxGeneratedObjects) limits it too (-1: no limit of its own)"),
          tm.Param("chance", "Chance", "chance", -1.0,
                   "Always: -1 in the file (probability -1), made every time the generator picks. A number "
                   "instead is a rung of the rising ladder ACE rolls against, and of the rows rolled only one "
                   "is made a pick", note=CHANCE_LINE)]
# the "How many" window's line under its boxes
COUNTS_LINE = "At a time: how many it makes at once. At most: how many may be alive together."
COUNTS_TIP = ("A row is made init_Create at a time, cut to the generator's free places, and is not picked again "
              "while it has max_Create alive (WorldObject_Generators.cs:281-306, GeneratorProfile.cs:130). "
              "Always (-1) rows are made every pick; a rolled row only when the roll comes "
              "(WorldObject_Generators.cs:157-170).")


def _same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


HOLD_KEY = "encounters.build"
SAY_STEPS = ("hear_say", "death_say")        # the steps whose line a weenie hidden with Visibility keeps from players


class Builder(QWidget):
    def __init__(self, panel, rows_model, table):
        super().__init__()
        self.panel = panel
        self.draft = None
        # a Scripted fight tab lends its draft's WCIDs under its own key (`fighttab.py`)
        self.hold_key = getattr(panel, "hold_key", None) or HOLD_KEY
        if getattr(panel.projects, "hold", None) is not None:
            panel.projects.hold(self.hold_key, self.held_wcids)    # a draft's new WCIDs, for every panel
        self.gate = stubs.Gate()
        self.root = None             # the weenie the canvas's tree starts from
        self.blank = False           # "New tree" was pressed: the empty box stays, no tree is shown unasked
        self.opened = set()          # keys of boxes whose "+ N more" was clicked
        self.tree = None             # the tree drawn (core.encounter.canvas.Tree)
        self.fold = None             # fold(tree): what the canvas draws for it, a Scripted fight tab's (`fightboard.py`)
        self.reveal = None           # reveal(): draw every box of the tree; True when that changed what is drawn
        self.stubs_now = []          # the project's placeholders still on disk as written
        self._pending = None         # a start waiting for the project's folders to be read
        self.picking = None          # what the boxes are being ticked for, while they are
        self.tick_title = ""
        self.tick_extra = ""        # a short sentence the tick bar adds after the count
        self.tick_rule = ""         # what may be ticked: the bar's tooltip and the status line
        self.shown = []              # the Changes listed in the drawer
        self.pictures = IconPictures(self)
        self.stock_files = cp.StockFiles()  # which base ACE file holds each WCID, walked once per setting
        self.search_window = None    # the Add window while it is open: base ACE's weenies may arrive in it
        self.ask_menu = lambda items, pos: popups.run_menu(self, items, pos)
        self.ask_add = lambda kind, pos: popups.run_add(self, self.panel.enc, kind, pos, **self._lists())
        self.ask_weenie = lambda kind, title, pos: popups.run_picker(self, self.panel.enc, kind, title, pos,
                                                                     **self._lists())
        # the same list without the draft's own new weenies first: `fightorder.ask_way_creature`
        self.ask_weenie_plain = lambda kind, title, pos: popups.run_picker(
            self, self.panel.enc, kind, title, pos, **dict(self._lists(), new=()))
        self.ask_form = lambda title, blurb, params, defaults, pos, **more: popups.run_form(
            self, title, blurb, params, defaults, self._names(), pos, **more)
        self.ask_unapplied = self._ask_unapplied
        self.ask_saved = lambda pos, picking=True: popups.run_saved(
            self, self.panel.ask_text, self.panel.ask_yes, pos, picking, self.template_folder())
        self.ask_names = lambda prepared, pos: popups.run_names(self, prepared, pos, self._pick_for_node,
                                                                self._name_stub, self._template_for_node)
        col = QVBoxLayout(self)
        # the last words said (`say`), the window's status bar's on a tab: the page shows no line of its own (step 14
        # took out the whole panel's status line and project label, which the tabs hid)
        self._status = ""
        self._build_bar(col)

        self._build_tickbar(col)

        self._build_panes(col)

        self._build_drawer(rows_model, table)
        if self.panel.projects is not None:
            self.panel.projects.listen(self._project_changed)
        self.refresh_gate()
        self._draw()
        self._enable()

    def _build_bar(self, col):
        """The row over the tree: File's and Edit's rows, Files, what must stand in the world, Fit and Show loot."""
        bar = QWidget()
        flow = Flow(bar)
        self.buttons = {}
        # Undo is a row of Edit while this page is shown
        self.buttons["undo"] = FileRow("Undo", self, self.undo, tip="Take back the last change to the draft")
        self.buttons["redo"] = FileRow("Redo", self, self.redo, tip="Make the last change undone again")
        for key, label, tip, slot in (
                ("files", "Files", "Show or hide what the draft would write: every file, its SQL, the "
                 "placeholders still to make, and every word the status line says", self._toggle_drawer),):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            flow.addWidget(b)
            self.buttons[key] = b
        self.buttons["files"].setCheckable(True)
        # Write the files…, Save this encounter… and Save this encounter as a template… are rows
        # of File while this page is shown; core/fileact.py
        for key, label, tip, slot in (
                ("write", WRITE, "List every file the draft makes or changes, and write them when you say so",
                 self.write),
                ("save", SAVE_ENCOUNTER, "Keep the tree shown under a name, to make another like it with "
                 "File \u25b8 New from a saved encounter\u2026", self.save_encounter),
                ("template", AS_TEMPLATE, "Keep the tree shown in your templates folder, where \"New from a "
                 "saved encounter…\" lists it for every project", lambda: self.save_encounter(template=True))):
            self.buttons[key] = FileRow(label, self, slot, tip=tip)
        # what must stand in the world, to the Landblock editor's To place: its own module
        self.place = PlaceLink(self)
        flow.addWidget(self.place.button)
        # New tree, New from a saved encounter… and Saved encounters… are rows of File, and
        # Discard changes… (once "Discard draft") one of Edit, while this page is shown; More held them and Fit, so
        # Fit is a button of its own now
        for key, label, tip, slot, section in (
                ("new", "New tree", "Put the empty box back to start another tree; the draft is kept",
                 self.new_tree, "new"),
                ("fromsaved", "New from a saved encounter\u2026", "Start a tree from an encounter saved before, "
                 "under new WCIDs, after one small form for its names", lambda: self.start(saved=True), "new"),
                ("saved", "Saved encounters\u2026", "Rename or delete the encounters saved", self.manage_saved,
                 "open"),
                ("discard", DISCARD, "Forget the draft; nothing has been written", self.discard, None)):
            self.buttons[key] = FileRow(label, self, slot, tip=tip, section=section)
        b = QPushButton("Fit")
        b.setToolTip("Show the whole tree")
        b.clicked.connect(lambda _=False: self.canvas.fit())
        flow.addWidget(b)
        self.buttons["fit"] = b
        self.loot = QCheckBox("Show loot")
        self.loot.setToolTip("Draw what creatures drop on death as boxes too. Off, a creature's box says "
                             "how many drops are hidden; what it spawns while it lives is always drawn")
        self.loot.setChecked(bool(settings.load_value(K + "loot", False, cast=bool)))
        self.loot.toggled.connect(self._loot_toggled)
        flow.addWidget(self.loot)
        col.addWidget(bar)
        col.addWidget(self.place.line)              # after "Write the files…": how many must be placed

    def _build_tickbar(self, col):
        """The bar shown while boxes are ticked: what for, how many, Done and Cancel."""
        # ticking boxes: what for, how many, Done and Cancel
        self.tickbar = QWidget()
        flow = Flow(self.tickbar)
        self.tick_note = QLabel("")
        flow.addWidget(self.tick_note)
        self.done_button = QPushButton("Done")
        self.done_button.clicked.connect(lambda _=False: self.done_pick())
        flow.addWidget(self.done_button)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(lambda _=False: self.cancel_pick())
        flow.addWidget(self.cancel_button)
        self.tickbar.setStyleSheet("QWidget { background: #e5f4e8; } QPushButton { background: none; }")
        self.tickbar.hide()
        col.addWidget(self.tickbar)

    def _build_panes(self, col):
        """The canvas on the left and the script pane on the right, always there."""
        # the canvas (and its drawer) on the left, the script pane on the right, always there:
        # it can be dragged narrow, never shut
        self.across = QSplitter(Qt.Horizontal)
        self.across.setChildrenCollapsible(False)
        col.addWidget(self.across, 1)
        self.split = QSplitter(Qt.Vertical)
        self.across.addWidget(self.split)
        self.script = ScriptPane(self)
        self.sqlpane = SqlPane(self)
        self.pane_tabs = PaneTabs()           # the emote script and the SQL: two views of the box's weenie
        self.pane_tabs.addTab(self.script, "Emote script")
        self.pane_tabs.addTab(self.sqlpane, "SQL")
        self.across.addWidget(self.pane_tabs)
        self.across.setStretchFactor(0, 3)
        self.across.setStretchFactor(1, 1)
        self.across.setSizes([700, 320])
        settings.restore_splitter(self.across, K + "across")
        self.across.splitterMoved.connect(lambda *_a: settings.keep_splitter(self.across, K + "across"))
        self._following = False      # the script pane is being kept where it is: no question asked
        self.canvas = Canvas(self.pictures)
        self.canvas.picked.connect(lambda key: self._box_picked())
        self.canvas.pressed.connect(self._pressed)
        self.canvas.ticks_changed.connect(self._tick_words)
        self.split.addWidget(self.canvas)

    def _build_drawer(self, rows_model, table):
        """The drawer under the canvas: what the draft would write, shut until "Files"."""
        # the drawer: what the draft would write, shut until "Files"
        drawer = QWidget()
        dl = QVBoxLayout(drawer)
        dl.setContentsMargins(0, 4, 0, 0)
        self.words = QPlainTextEdit()
        self.words.setReadOnly(True)
        self.words.setPlaceholderText("What the last step did, in words")
        self.words.setMinimumHeight(50)
        dl.addWidget(self.words)
        self.files_title = QLabel("Files the draft would write")
        dl.addWidget(self.files_title)
        self.files = rows_model(["What", "File", "Note"])
        self.files_view = table(self.files)
        self.files_view.setMinimumHeight(70)
        self.files_view.selectionModel().currentChanged.connect(lambda cur, _p: self._file_picked(cur))
        dl.addWidget(self.files_view)
        self.sql = QPlainTextEdit()
        self.sql.setReadOnly(True)
        self.sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.sql.setMinimumHeight(70)
        sqlcolour.attach(self.sql)
        dl.addWidget(self.sql)
        self.stubs_title = QLabel("Placeholders still to make")
        dl.addWidget(self.stubs_title)
        self.stubs_list = QListWidget()
        self.stubs_list.setMinimumHeight(40)
        self.stubs_list.setMaximumHeight(110)
        self.stubs_list.setToolTip("Stub weenies written for weenies not made yet. One leaves this list "
                                   "when its file is saved over")
        self.stubs_list.itemDoubleClicked.connect(lambda it: self._stub_picked(it))
        dl.addWidget(self.stubs_list)
        self.drawer = scrolling(drawer)
        self.split.addWidget(self.drawer)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        self.drawer.hide()

    # ---- the gate: the current project, with a folder and a range ------------
    def project_name(self):
        """The project this page builds in: the open draft's, else the Project
        menu's current one; "" for none."""
        if self.draft is not None:
            return self.draft.own_project or ""
        projects = self.panel.projects
        return (projects.current() or "") if projects is not None else ""

    def refresh_gate(self):
        """Whether a tree can be built in the current project, or what is missing
        (`stubs.current_gate`). An open draft keeps building in its own project,
        whatever the Project menu says since."""
        g = self.gate = stubs.current_gate(self.panel.projects)
        if self.draft is not None:
            g = self.gate = stubs.Gate([self.draft.own_project], "", {})
        if not g.ok and self.draft is None:
            self._status = g.message
        elif not self._status:
            self._status = "Click the empty box to start."
        if self.tree is None and (self.canvas.live != g.ok or self.canvas.empty is None
                                  or (not g.ok and self.canvas.hint != g.message)):
            self._draw()                    # the empty box says what is missing, or is live again
        return g

    def _project_changed(self, what):
        """The Project menu chose another project, or the registry changed."""
        self.refresh_gate()
        if what != "current" or not self.draft_open():
            return
        now = self.panel.projects.current()
        if now == self.draft.own_project and str(self._status).startswith("The draft belongs to"):
            self.say(f"\"{now}\" is the current project again: the draft builds in it.")   # the old line is no longer so
        if now != self.draft.own_project:
            self.say(f"The draft belongs to \"{self.draft.own_project}\": write or discard it to build in "
                     + (f"\"{now}\"." if now else "another project."))

    def project_folders(self):
        """The folders of the project built in: where "from the project folder" looks."""
        return stubs.folders_of(self.panel.projects, self.project_name())

    def _loot_toggled(self, on):
        """"Show loot": remember it, and draw the tree again with or without the drops."""
        settings.save_value(K + "loot", bool(on))
        self._draw(self.node())
        self._enable()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_gate()                 # a project made in the Project panel since

    # ---- the draft -----------------------------------------------------------
    def say(self, text):
        """Say it: on a Scripted fight tab on the window's status bar (`tell_line`), and in the Files drawer's
        words; kept as the last words said (`_status`)."""
        self.panel.said = text
        tell = getattr(self.panel, "tell_line", None)
        if tell is not None:
            tell(text)
        self._status = text
        if " ".join(self.words.toPlainText().split()) != " ".join(str(text).split()):
            self.words.setPlainText(text)

    def draft_open(self):
        """Whether the draft holds a change: "Write the files…" and
        Discard follow this, not the draft's being made. A draft with no change is still made at the first
        button pressed, as before, and keeps the page in its project; it is only not shown or offered
        for writing (a change of project or a read lets an empty draft go, as before)."""
        return self.draft is not None and not self.draft.empty

    def read_only(self):
        """Whether the page is a Scripted fight tab opened from the Library (`fighttab.py`, `read_only`)."""
        return bool(getattr(self.panel, "read_only", False))

    def refuse(self):
        """What a read-only page says to anything that would change, write or save."""
        return self.say(READ_ONLY)

    def _enable(self):
        on = self.draft_open() and self.picking is None
        for k in ("discard", "write"):
            self.buttons[k].setEnabled(on)
        self.buttons["undo"].setEnabled(on and self.draft.can_undo)
        self.buttons["redo"].setEnabled(self.draft is not None and self.picking is None and self.draft.can_redo)
        self.buttons["new"].setEnabled(self.tree is not None and self.picking is None)
        self.place.update()
        if self.read_only():                 # every edit, Write and Save greyed, each tip saying why
            for k in READ_ONLY_OFF:
                self.buttons[k].setEnabled(False)
                self.buttons[k].setToolTip(READ_ONLY)
        told = getattr(self.panel, "builder_changed", None)     # a Scripted fight tab: its dock and title
        if told is not None:
            told()

    def _open_draft(self):
        """A button was pressed on a tree shown as read, with no draft: open the
        draft in place, the tree and the box picked as they are. False, said
        why, when there is no project to build in, or the tree is of a folder
        that is not the project's; when the project's folders are not all read
        yet they are read first and the tree comes back with its draft open."""
        if self.draft is not None:
            return True
        if self.read_only():
            self.refuse()
            return False
        p = self.panel
        g = self.refresh_gate()
        if not g.ok:
            self.say(g.message)
            return False
        if p.reading:
            self.say("Still reading; wait for it to finish.")
            return False
        name, folders = self.project_name(), self.project_folders()
        part = p.enc.part(self.root) if p.enc is not None else None
        if part is None or not lk.within(part.path, folders):
            self.say(f"{p.label(self.root)} is not in a folder of the project \"{name}\", so nothing is "
                     f"built on it here: pick its project above, or \"New tree\" to start one in \"{name}\".")
            return False
        if any(not any(_same(f, have) for have in p.folders) for f in folders):
            self.start(self.root)
            self.say(f"Reading the folders of the project \"{name}\" first: changes are made over all of "
                     f"them. Press the button again when the tree is back.")
            return False
        self._new_draft()
        self.draft.start = self.root
        return True

    def held_wcids(self):
        """The new WCIDs of the draft, not written: no other panel offers them (`Projects.hold`)."""
        return self.draft.held() if self.draft is not None else ()

    def _new_draft(self):
        p = self.panel
        name = self.project_name()
        project = p.projects.registry.get(name)
        self.draft = D.Draft(p.base, projectfolders.root_of(project), p.lookups, p.projects, None,
                             name, start=None, by_kind=project)
        self.draft.off = lk.load_off(self.project_name())
        # a Scripted fight tab's records: this machine's with the project's fight files laid over them (`fightfile.kept`)
        kept = getattr(self.panel, "kept_records", None)
        self.draft.made_by = kept() if kept is not None else lk.load_made(self.project_name())
        self.draft.also = getattr(self.panel, "fight_file_change", None)     # its fight file, one more file of a write
        self.draft.hold_key = self.hold_key
        self._enable()

    def start(self, wcid=None, saved=False):
        """Start a tree: open the empty box's menu, or begin at the weenie given, or
        (`saved`, the row's "New from a saved encounter…") go straight to the saved
        encounters' list.
        Nothing happens until a project with a folder and a range is picked."""
        if self.read_only():
            return self.refuse()
        p = self.panel
        g = self.refresh_gate()
        if not g.ok:
            return self.say(g.message)
        if p.reading:
            return self.say("Still reading; wait for it to finish.")
        folders = stubs.folders_of(p.projects, self.project_name())
        if p.base is None or any(not any(_same(f, have) for have in p.folders) for f in folders):
            self._pending = wcid if wcid is not None else (SAVED_PENDING if saved else True)
            if p.read(folders) is False:
                self._pending = None
            return None
        p.show_build()
        if self.draft is None:
            self._new_draft()
        if wcid is not None:
            return self.set_root(wcid)
        if self.tree is not None:
            self.new_tree()
        if saved:
            return self.run_step(lk.SAVED, None)
        got = self.ask_add(None, self.canvas.anchor())
        if got is None:
            return self.say("Nothing was started.")
        return self.run_step(got[0], None, got[1])

    def new_tree(self):
        """Put the empty box back; the draft, and what the last tree made, are kept."""
        if self.picking is not None:
            return
        if self.draft is not None:
            self.draft.start = None
        self.root, self.blank = None, True
        self._draw()
        self._enable()
        self.say("Click the empty box to start another tree. The draft is kept.")

    def set_root(self, wcid):
        """Draw the tree from this weenie; what it spawns is drawn under it."""
        self.draft.start = wcid
        self.blank = False
        self.opened = set()
        self.refresh(select=(wcid, None, None))
        self.canvas.fit()
        d = self.draft
        self.say(f"The tree starts from {self.panel.label(wcid)}. Nothing is written until \"Write the "
                 f"files…\". New files go into {d.folder}.")

    def refresh(self, select=None, words=None):
        """Show the folder with the draft applied, the files it would write, and
        keep the box picked."""
        p = self.panel
        self.refresh_gate()
        if p.base is None:
            return
        if self.draft is not None:
            self.draft.reread_written()     # a weenie saved on its own and changed since (the Weenie panel)
        here = select or self.node()
        project = self.project_name()
        self.stubs_now = stubs.current(project) if project else []
        p.show_encounter(self.draft.applied() if self.draft is not None else p.base)
        if self.draft is not None:
            self.root = self.draft.start
        elif self.root is not None and p.enc.part(self.root) is None:
            self.root = None                # another folder was read: the tree's start is not in it
        shown = self._show_top()
        self._draw(here)
        if shown:
            self.canvas.fit_soon = True
            self.canvas.fit()
        self._list_changes()
        self._list_stubs()
        if words is not None:
            self.words.setPlainText("\n".join(words))
        self._enable()
        if self._pending is not None and not p.reading:
            wcid, self._pending = self._pending, None       # the project's folders are read: go on
            self.start(None if wcid is True or wcid == SAVED_PENDING else wcid, saved=wcid == SAVED_PENDING)
        if self.place.waiting and not p.reading:
            self.place.go()                 # written for "Place in the Landblock editor…": the files are read again
        win = getattr(self, "whens_window", None)
        if win is not None and win.isVisible():
            win.refresh()                   # "What it does, and when…" follows Undo, Redo and every step

    def _show_top(self):
        """With a folder read, no draft and no tree, start the tree at the
        folder's top generator (module docstring, 1). True when it did."""
        enc = self.panel.enc
        if self.draft is not None or self.root is not None or self.blank or enc is None or not enc.roots:
            return False
        self.root, self.opened = enc.roots[0].wcid, set()
        self._status = (f"This is {self.panel.label(self.root)}, the first generator in the folder, as it "
                        f"is on disk. \"New tree\" puts the empty box back to start another."
                        + ("" if self.gate.ok else " " + self.gate.message))
        return True

    def placeholder_wcids(self, enc):
        """The WCIDs that are placeholders now: the draft's own, and the stubs
        on disk whose file is still as written and is the one read."""
        out = set(self.draft.stubs) if self.draft is not None else set()
        for s in self.stubs_now:
            part = enc.part(s.wcid)
            if part is not None and part.path and _same(part.path, s.path):
                out.add(s.wcid)
        return out

    def placeholder_findings(self, enc):
        """The Problems page's notes: one for each placeholder still to make."""
        d = self.draft
        drafted = [(w, d.name_of(w), kind, d.path_of(w)) for w, kind in sorted(d.stubs.items())] if d else []
        mine = {w for w, *_ in drafted}
        return stubs.findings([s for s in self.stubs_now if s.wcid not in mine], drafted)

    def counter_findings(self):
        """The Problems page's notes: one for each deaths counter of the draft
        that counts nothing yet (`links.idle_findings`), and one for each block
        flagged as still needing something (`needs.findings`), and a warning for each weenie hidden
        with Visibility that has a line no player sees (`unseen.findings`)."""
        return (NE.findings(self.draft) + lk.idle_findings(self.draft) + U.findings(self.draft)
                if self.draft is not None else [])

    def _draw(self, select=None):
        """Build the tree of boxes under the root and draw it, or the empty box."""
        p = self.panel
        enc, d = p.enc, self.draft
        if enc is None or self.root is None:
            self.tree = None
            if self.gate.ok:
                self.canvas.show_tree(None, EMPTY, True)
            else:
                self.canvas.show_tree(None, self.gate.message, False)
            self._box_picked()
            return
        new = set(d.new) if d is not None else set()
        changed = (set(d.weenies) - new) if d is not None else set()
        self.tree = cv.layout(cv.build(
            enc, self.root, opened=self.opened, new=new, changed=changed,
            placeholders=self.placeholder_wcids(enc), generators=set(d.full) if d is not None else (),
            stock=p.stock, loot=self.loot.isChecked(), copies=d.copies if d is not None else None,
            idle=lk.idle_counters(d) if d is not None else (),
            flags={w: (f.wcid, f.words) for w, f in NE.by_wcid(d).items()}))  # the canvas fits the cell, lays it out again
        self._place_words()
        self.canvas.show_tree(self.fold(self.tree) if self.fold is not None else self.tree)
        key = self.canvas.find(*select) if select else None
        if key is None:
            key = self.canvas.picked_key if self.canvas.picked_key is not None else self.canvas.tree.root.key
        self.canvas.pick(key)
        self.canvas.show_box(key)

    def node(self):
        """(wcid, parent wcid or None, its row in the parent or None, how it
        hangs) of the box picked on the canvas, or None."""
        box = self.canvas.box()
        if box is None or box.wcid is None:
            return None
        if box.link != cv.ROOT and box.parent is not None:
            return (box.wcid, box.parent.wcid, box.row, box.link)
        return (box.wcid, None, None, cv.SPAWN)

    def pick(self, wcid, parent=None, row=None, link=cv.SPAWN):
        """Pick the box showing this weenie (as that parent's row, else the first)."""
        key = self.canvas.find(wcid, parent, row, link)
        if key is None and self.reveal is not None and self.reveal():     # folded away: every box drawn
            key = self.canvas.find(wcid, parent, row, link)
        if key is None:
            return False
        self.canvas.pick(key)
        self.canvas.show_box(key)
        return True

    def _box_picked(self):
        """The box picked changed (or the tree was drawn again): draw its
        signals' lines to the boxes that hear them, and show its script."""
        box = self.canvas.box()
        if box is not None and self.panel.enc is not None:
            self.canvas.show_links(lk.sent_to(self.panel.enc, box.wcid))
        self._follow(box)

    # ---- the script pane -----------------------------------------------------------
    def _ask_unapplied(self, label, what="script"):
        """The script (or SQL) of `label` has an error, so it is not applied, and another
        box was picked: "keep" (keep fixing it) or "discard"."""
        m = QMessageBox(QMessageBox.Question, f"Leave the {what}",
                        f"The {what} of {label} has a mistake, so it is not on the weenie.", parent=self)
        keep = m.addButton("Keep fixing it", QMessageBox.RejectRole)
        d = m.addButton("Discard the typing", QMessageBox.DestructiveRole)
        m.setDefaultButton(keep)
        m.exec()
        return "discard" if m.clickedButton() is d else "keep"

    def _follow(self, box):
        """Show the box's script: typing with no error on the weenie shown is
        applied first; over a script with an error he is asked whether to keep
        fixing it (module docstring of `scriptpane`)."""
        pane = self.script
        if self._following:
            return
        wcid = box.wcid if box is not None else None
        if pane.dirty and pane.wcid is not None and wcid != pane.wcid:
            if pane.stale or pane.edit.compile(pane.wcid).errors or not pane.flush():
                answer = self.ask_unapplied(pane.label)
            else:
                answer = "applied"
            if answer not in ("applied", "discard"):
                self._following = True
                try:
                    back = pane.key if self.tree is not None and pane.key in self.tree.by_key \
                        else self.canvas.find(pane.wcid)
                    if back is not None:
                        self.canvas.pick(back)
                finally:
                    self._following = False
                pane.say(f"Still showing {pane.label}: its typing has a mistake and is not applied. Mend it, "
                         f"or \"From the weenie\" to drop it, before picking another box.")
                return
            box = self.canvas.box()     # applying may have drawn the tree again
        sql = self.sqlpane
        if sql.dirty and sql.wcid is not None and wcid != sql.wcid:
            if sql.stale or sql.flush() is not None:
                answer = self.ask_unapplied(sql.label, "SQL")
            else:
                answer = "applied"
            if answer not in ("applied", "discard"):
                self._following = True
                try:
                    back = sql.key if self.tree is not None and sql.key in self.tree.by_key \
                        else self.canvas.find(sql.wcid)
                    if back is not None:
                        self.canvas.pick(back, tell=True)
                finally:
                    self._following = False
                sql.say(f"Still showing {sql.label}: its SQL does not read, so it is not applied. Mend it, "
                        f"or \"From the weenie\" to drop it, before picking another box.")
                return
            box = self.canvas.box()
        pane.follow(box)
        sql.follow(box)

    def drawn_facts(self, wcid):
        """What the boxes show that a script can change: whether the draft holds
        the weenie (its dot), its name, and what it does with signals and events."""
        d = self.draft
        try:
            p = EM.part_of(d.peek(wcid), "")
        except (ValueError, OSError):
            return None
        uses = lambda us: tuple((u.name, u.category, u.quest) for u in us)       # noqa: E731
        return (wcid in d.weenies, p.name, uses(p.sends), uses(p.hears), uses(p.starts), uses(p.stops),
                uses(p.asks), tuple(p.generates_on), tuple(p.stamps), tuple(p.death_sets))

    def apply_script(self):
        """The pane's text, as typed: compiled and, with no error, put on its
        weenie in the draft, opening the draft on a tree shown as read. Every
        apply of one burst of typing is one Undo (`Draft.apply(group=…)`). The
        tree is drawn again only when what its boxes show changed, and the focus
        and the caret stay in the editor. True when it was applied."""
        pane = self.script
        wcid = pane.wcid
        if wcid is None:
            return False
        script = pane.edit.recheck(wcid)
        why = refusal(script)
        if why:
            pane.say(why)
            return False
        if not pane.dirty:
            return False
        if not self._open_draft():
            pane.say("Not applied: " + self.panel.said)
            return False
        d = self.draft
        before = self.drawn_facts(wcid)
        try:
            said = d.apply(D.set_emotes, wcid, script.sets, group=("script", wcid, pane.burst))
        except (ValueError, OSError) as err:
            self.say(str(err))
            pane.say("Not applied: " + str(err))
            return False
        focus = QApplication.focusWidget()
        self._following = True
        try:
            if self.drawn_facts(wcid) != before:
                self.refresh(select=self.node(), words=said)
            else:
                self._list_changes()
                self.words.setPlainText("\n".join(said))
                self._enable()
        finally:
            self._following = False
        if focus is not None and focus is not QApplication.focusWidget():
            focus.setFocus()
        self.say(" ".join(said))
        pane.applied(f"On {pane.label} in the draft as typed: {counted(len(script.sets), 'set')}. Not written yet; "
                     f"Undo takes back this burst of typing.")
        self.sqlpane.mark_stale()           # the SQL tab shows the weenie as it was
        return True

    def apply_sql(self, pane, weenie):
        """The SQL pane's text, read as a weenie, put on its weenie in the draft as one step
        (`D.set_weenie`), opening the draft on a tree shown as read; every apply of one burst of
        typing is one Undo. The tree is drawn again only when the weenie's part in it changed.
        Returns a sentence when it was not applied, else None."""
        wcid = pane.wcid
        if not self._open_draft():
            return "Not applied: " + self.panel.said
        d = self.draft
        try:
            before = EM.part_of(d.peek(wcid), "")
            said = d.apply(D.set_weenie, wcid, weenie, group=("sql", wcid, pane.burst))
        except (ValueError, OSError) as err:
            self.say(str(err))
            return str(err)
        focus = QApplication.focusWidget()
        self._following = True
        try:
            if EM.part_of(d.peek(wcid), "") != before:
                self.refresh(select=self.node(), words=said)
            else:
                self._list_changes()
                self.words.setPlainText("\n".join(said))
                self._enable()
        finally:
            self._following = False
        if focus is not None and focus is not QApplication.focusWidget():
            focus.setFocus()
        self.say(" ".join(said))
        pane.applied()
        if self.script.wcid is not None:
            self.script.request()           # the emote script shows the weenie as it is now
        return None

    # ---- the drawer ------------------------------------------------------------
    def _toggle_drawer(self):
        self.drawer.setVisible(self.buttons["files"].isChecked())

    def _list_changes(self):
        changes = self.draft.changes() if self.draft is not None else []
        self.shown = list(changes)
        self.files_title.setText(f"Files the draft would write ({len(self.shown)})")
        self.buttons["files"].setText(f"Files ({len(self.shown)})" if self.shown else "Files")
        rows = []
        for c in self.shown:
            note = c.problem and f"does not read back unchanged: {c.problem}"
            if c.exists:
                note = "a file of that name is already there"
            rows.append((c.kind, os.path.basename(c.path), note))
        copies = savewords.copies_of(self.shown)
        if copies:                      # the .es copies beside weenies with emotes, written with them
            rows.append(("EmoteScript", savewords.copy_row_words(copies), "written beside the weenies with emotes"))
        self.files.set_rows(rows, list(range(len(rows))))
        self.sql.setPlainText(self.shown[0].sql if self.shown else "")
        if self.shown:
            self.files_view.setCurrentIndex(self.files.index(0, 0))

    def _file_picked(self, idx):
        if idx.isValid() and idx.row() < len(self.shown):
            self.sql.setPlainText(self.shown[self.files.keys[idx.row()]].sql)

    def _list_stubs(self):
        """"Placeholders still to make": the draft's, then those on disk."""
        self.stubs_list.clear()
        d = self.draft
        mine = set()
        for wcid, kind in sorted(d.stubs.items()) if d is not None else ():
            mine.add(wcid)
            it = QListWidgetItem(f"{wcid} {d.name_of(wcid)}  ({kind}; in the draft, not written yet)")
            it.setData(Qt.UserRole, wcid)
            self.stubs_list.addItem(it)
        for s in self.stubs_now:
            if s.wcid in mine:
                continue
            it = QListWidgetItem(f"{s.wcid} {s.name}  ({s.kind}; {os.path.basename(s.path)})")
            it.setData(Qt.UserRole, s.wcid)
            it.setToolTip(s.path)
            self.stubs_list.addItem(it)
        self.stubs_title.setText(f"Placeholders still to make ({self.stubs_list.count()})")

    def _stub_picked(self, item):
        wcid = item.data(Qt.UserRole)
        if not self.pick(wcid):
            self.say(f"{self.panel.label(wcid)} is not in the tree shown: start a tree at it to see it.")

    # ---- changing the draft ------------------------------------------------------
    def _edit(self, fn, *args, select=None, **kw):
        self.script.flush()                 # typing waiting for its pause is applied before another step
        self.sqlpane.flush()
        if self.draft is None:
            self.say("Click the empty box to start first.")
            return None
        try:
            said = self.draft.apply(fn, *args, **kw)
        except (ValueError, OSError) as err:
            self.say(str(err))
            return None
        self.refresh(select=select, words=said)
        self.say(" ".join(said) if said else "Done.")
        return said

    def undo(self):
        self.script.flush()
        self.sqlpane.flush()
        if self.draft is None or not self.draft.undo():
            return self.say("Nothing to undo.")
        self.refresh()
        self.say("The last change to the draft is undone.")

    def redo(self):
        """Make the last change undone again (Edit ▸ Redo on a Scripted fight tab)."""
        self.script.flush()
        self.sqlpane.flush()
        if self.draft is None or not self.draft.redo():
            return self.say("Nothing to redo.")
        self.refresh()
        self.say("The last change undone is made again.")

    def discard(self):
        if self.draft is None:
            return
        if not self.draft.empty and not self.panel.ask_yes(
                "Forget the draft? Nothing of it has been written."):
            return
        self.draft = None
        if self.root is not None and self.panel.base is not None and self.root not in self.panel.base.parts:
            self.root = None                # the tree started from a weenie only the draft had
        self.refresh()
        self.panel.catch_up()               # the project changed under the draft: its folders are read now
        self.words.setPlainText("")
        self.say("The draft is discarded; the folder is shown as it is on disk.")

    def file_rows(self):
        """File's rows while this page is shown (core/filemenu.py): New tree and New
        from a saved encounter…; Saved encounters… (Ctrl+O); Write the files…
        (Ctrl+S), Save this encounter… (Ctrl+Shift+S), Save this encounter as a template…,
        then the script pane's Save .es… for the box picked."""
        b = self.buttons
        if not b["write"].isEnabled():
            b["write"].setToolTip("Nothing to write: no draft is open. Pick a weenie or start a tree first")
        else:
            b["write"].setToolTip("List every file the draft makes or changes, and write them when you say so")
        return [(b["new"], "new"), b["fromsaved"], (b["saved"], "open"),
                (b["write"], "save"), (b["save"], "save_as"), b["template"], None, self.script.save_button]

    def edit_rows(self):
        """Edit's rows while this page is shown: Undo (Ctrl+Z) and Discard changes…, the
        draft forgotten."""
        b = self.buttons
        b["undo"].setToolTip("Take back the last change to the draft" if b["undo"].isEnabled()
                             else "Nothing to take back")
        b["discard"].setToolTip("Forget the draft; nothing has been written" if b["discard"].isEnabled()
                                else "No draft to forget")
        return [(b["undo"], "undo"), None, b["discard"]]

    def write(self, confirmed=False):
        """Write the draft after asking. `confirmed`: the question was asked already (Place's, which names
        the files), so it is not asked again."""
        if self.read_only():
            return self.refuse()
        d = self.draft
        if d is None:
            return self.say("There is no draft to write.")
        changes = d.changes()
        if not changes:
            return self.say("The draft changes nothing yet.")
        held = NE.blocked(d)
        if held:                # nothing is written while a block still needs something
            words = [NE.WRITE_HELD] + held + [NE.WRITE_HOW]
            self.words.setPlainText("\n".join(words))
            self.say(" ".join(words))
            return False
        held = [f"{d.label(c.wcid)}: {said}." for c in changes if c.wcid is not None
                for said in backslash.of_weenie(d.weenies.get(c.wcid))]
        if held:                # a text no file can hold (core/weenie/backslash.py): nothing is written
            words = [BACKSLASH_HELD] + held
            self.words.setPlainText("\n".join(words))
            self.say(" ".join(words))
            return False
        lines = [f"{c.kind}: {c.path}" + (f" (does not read back unchanged: {c.problem})" if c.problem else "")
                 + (" (already there)" if c.exists else "") for c in changes]
        signals = getattr(self.panel, "signal_line", lambda: "")()     # a tab's broken signals: said, never held
        # another Scripted fight tab's draft has changed some of the same files: said, and always asked
        overlap = getattr(self.panel, "overlap_words", lambda _c: [])(changes)
        if overlap:
            if not self.panel.ask_yes("\n".join(overlap) + "\n\n" + (signals + "\n\n" if signals else "")
                                      + "Write these files anyway?\n\n" + "\n".join(lines)):
                self.say("Nothing was written.")
                return False
            confirmed = True
        used = self.used_since(changes)
        clash = self.clashing(changes) if used else []
        asked = False
        copies = savewords.copies_of(changes)
        head = (signals + "\n\n" if signals else "") + ("\n".join(used) + "\n\n" if used else "") + \
            write_head(changes, copies)
        extra = savewords.copy_row_words(copies) if copies else None
        question = head + "\n\n" + "\n".join(lines + ([extra] if extra else []))
        if clash:               # the number is taken since: write as it is, or give the draft new numbers
            got = self.panel.ask_clash(question)
            if got == "renumber":
                moved = d.renumber(clash)
                self.say("Renumbered the draft: " + ", ".join(f"{a} to {b}" for a, b in moved.items())
                         + ". Nothing is written yet.")
                self.refresh()
                return self.write()
            if got != "write":
                self.say("Nothing was written.")
                return False
            asked = True
        # a draft that only makes new files is a save confirmation he can turn off
        # (core/prompts.py); one that changes a file already there is always asked, and a
        # number a file has taken since was asked about above (`asked`), prompt on or off
        if not confirmed and not asked and not savewords.ask(
                self.panel, head, lines, WRITE_PROMPT if only_new(changes) else None, extra=extra):
            self.say("Nothing was written.")
            return False
        project = d.own_project
        were = {os.path.normcase(os.path.abspath(s.path)): s for s in stubs.current(project)}
        written, skipped = d.write(self.panel.ask_yes)
        self.panel.tell_saved(written, "build")      # every panel learns of them (`Projects.wrote`)
        # the stubs written, and the stubs the draft itself changed (still stubs: he has not
        # saved over them), are remembered as they now stand
        keep = []
        for path in written:
            key = os.path.normcase(os.path.abspath(path))
            wcid = next((w for w in d.stubs if _same(d.path_of(w), path)), None)
            if wcid is not None:
                keep.append((path, wcid, d.name_of(wcid), d.stubs[wcid]))
            elif key in were:
                s = were[key]
                keep.append((path, s.wcid, d.name_of(s.wcid) or s.name, s.kind))
        if keep:
            stubs.record(project, keep)
        written_keys = {os.path.normcase(os.path.abspath(p)) for p in written}
        off = dict(d.off)
        out = [w for w in d.weenies if skipped and os.path.normcase(os.path.abspath(d.path_of(w))) not in written_keys]
        if out:                             # a weenie not written keeps what was kept for it before
            was = lk.load_off(project)
            for w in out:
                off.pop(w, None)
                if w in was:
                    off[w] = was[w]
        kept_why = ""
        try:
            lk.save_off(project, off)       # the signals switched off, for the next draft
            lk.save_made(project, {w: r for w, r in d.made_by.items()     # which template made what
                                   if w not in d.new or os.path.normcase(os.path.abspath(d.path_of(w))) in written_keys})
        except OSError as err:              # the files are written: what could not be remembered is said
            kept_why = " " + RECORD_NOT_KEPT.format(why=err.strerror or err)
        rest = [(p, why) for p, why in skipped if not str(p).lower().endswith(".es")]
        if rest:
            # his "yes", Dec 2, for the AoE page's same fault: a part written is not the whole
            # written. The draft stays, holding what is still to be written, and is still unsaved
            d.settle(written)
            text = (f"Not every file was written: {len(written)} of {len(written) + len(rest)}. The draft is kept with the "
                    f"rest: Save writes them. Not written: "
                    + "; ".join(f"{os.path.basename(p)} ({why})" for p, why in skipped) + "." + kept_why)
            self.refresh(select=self.node(), words=[text])
            self.say(text)
            return False
        text = savewords.saved_words((d.name_of(self.root) if self.root is not None else "") or "the draft", len(written), d.folder)   # what and where (the rules of saving)
        if skipped:
            text += " Not written: " + "; ".join(f"{os.path.basename(p)} ({why})" for p, why in skipped)
        text += kept_why
        self.draft = None
        self._enable()
        self.panel.after_write(text)
        self.say(text)
        self.place.after_write(text)
        return True

    def used_since(self, changes):
        """Each new weenie's WCID that a file of the project now has, read from the files on
        disk at the moment of writing (`Projects.reread`), worded as the Weenie panel's
        "Check the WCID" words a number already used: [sentences], none when all are free.
        The question is always asked and offers "Renumber the draft" (`clashing`, `Draft.renumber`)
        besides writing as it is."""
        P = self.panel.projects
        d = self.draft
        if P is None or d is None or not d.own_project or not hasattr(P, "reread"):
            return []
        self.panel.reread(d.own_project)
        out = []
        for c in changes:
            if c.kind != D.NEW or c.wcid is None:
                continue
            others = [i.found.path for i in P.who_has(c.wcid) if PROJ.norm(i.found.path) != PROJ.norm(c.path)]
            if others:
                shown = ", ".join(f'"{os.path.basename(x)}"' for x in others[:3])
                out.append(f"WCID {c.wcid} ({c.name}) is already used by {shown}: the server keeps only one of "
                           f"two files with the same number. Write it only if that file is meant to be "
                           f"replaced, or renumber the draft.")
        return out

    def clashing(self, changes):
        """The new WCIDs among `changes` that a file of the project has (`used_since` read it
        again just before): the ones "Renumber the draft" moves."""
        P = self.panel.projects
        return [c.wcid for c in changes if c.kind == D.NEW and c.wcid is not None
                and any(PROJ.norm(i.found.path) != PROJ.norm(c.path) for i in P.who_has(c.wcid))]

    # ---- a box's buttons ---------------------------------------------------------
    def _pressed(self, name, key):
        """A button on the canvas was pressed for the box with this key."""
        if name == "start":
            return self.start()
        if name == "more":
            self.opened.add(key)
            return self._draw()
        if self.read_only():
            return self.refuse()
        if key is not None and key != self.canvas.picked_key:
            self.canvas.pick(key)
        {"edit": self.edit, "signal": self.signal, "remove": self.remove, "add": self.add,
         "counts": self.counts, "context": self.box_menu, "flag": self.fill_flag}[name]()

    def fill_flag(self):
        """The flag under a box: a small form at the box with only what its block still needs, then,
        for a deaths counter counting nothing, its creatures ticked on the canvas (`needs.py`)."""
        box, d = self.canvas.box(), self.draft
        f = NE.by_wcid(d).get(box.wcid) if box is not None and d is not None else None
        if f is None:
            return self.say("Nothing is missing here any more.")
        label = self.panel.label(f.wcid)
        prms = NE.params(d, f.wcid)
        if prms:
            blurb = (NE.FORM_WORDS + (" " + tm.COUNTER_HOW if f.template == "count_deaths" else ""))
            got = self.ask_form(f"{label}: still to fill in", blurb, prms, {},
                                self.canvas.anchor(box.key, "flag"),
                                explain=lambda values: NE.check(d, f.wcid, values), refuse=True, ok="OK",
                                **({"tip": tm.COUNTER_DETAIL} if f.template == "count_deaths" else {}))
            if got is None:
                return self.say("Nothing was changed.")
            said = self._edit(NE.fill, f.wcid, got, select=self.node())
            if said is None:
                return None
        if f.template == "count_deaths" and tm.counts_nothing(self.draft, f.wcid):
            box = self.canvas.box()
            if box is not None:
                return self.run_step("counter choose", box)
        return None

    def box_menu(self):
        """A right click on a box: "How many…" (the window a double click opens, for a box a
        spawn row makes), "Open weenie" (the box's own button) and, for a creature with rows it
        never makes by itself, "Make what it spawns by itself" (`templates.creature_regen`); then
        the box's other buttons, Remove, + Add and Signal."""
        box = self.canvas.box()
        if box is None:
            return None
        spawned = box.link == cv.SPAWN and box.parent is not None
        items = [lk.Item(HOW_MANY, "counts", enabled=spawned,
                         tip="How many its spawn row makes at a time, at most, and how often"
                         if spawned else "Only a box made by a spawn row has counts to set"),
                 lk.Item(BOX_LABELS["edit"], "edit", tip="Open its file in a weenie tab")]
        part = self.panel.enc.part(box.wcid) if self.panel.enc is not None else None
        if part is not None and wiring.creature_waits(part):
            items.append(lk.Item(BY_ITSELF, "by itself",
                                 tip=f"Give it RegenerationInterval {tm.CREATURE_REGEN:g}: a creature makes its rows "
                                     f"only at a regeneration, and with none it makes nothing until told"))
        from . import whenwindow as WW      # "What it does, and when…" (`whenwindow.py`), loaded when asked
        why, note = WW.refusal(self, box)
        items.append(lk.Item(WW.MENU, "whens", enabled=not why, note=why or note, tip=WW.MENU_TIP))
        # then the box's other three buttons, in their words (R72-R74): the page asks them as it does a press
        items += [lk.Item("-")] + [lk.Item(BOX_LABELS[n], n) for n in ("remove", "add", "signal")]
        key = self.ask_menu(items, self.canvas.anchor(box.key))
        if key in ("remove", "add", "signal"):
            return self._pressed(key, box.key)
        if key == "counts":
            return self.counts()
        if key == "by itself":
            box = self._box()               # the draft opened in place, as for any other change
            return None if box is None else self._edit(tm.creature_regen, box.wcid, select=self.node())
        if key == "edit":
            return self.edit()
        if key == "whens":
            return self.whens()
        return None

    def whens(self):
        """"What it does, and when…" for the box picked (`whenwindow.py`): the window for a creature of the project's
        own; a Base ACE one first asked the builder's copy question, the copy put in the row that makes it
        (`copies.copy_in_place`, one step of the draft). The window, or None, said why."""
        from . import whenwindow as WW
        if self.read_only():
            return self.refuse()
        box = self.canvas.box()
        why, _note = WW.refusal(self, box)
        if why:
            return self.say(why)
        wcid = box.wcid
        if not WW.own(self, wcid):
            if not self._open_draft():
                return None
            got = self._stock_choice(wcid, self.canvas.anchor(box.key))
            if got is None:
                return self.say("Nothing was changed.")
            how, _stock, path = got
            if how == cp.OWN:
                return self.say(f"Base ACE's {wcid} is used as it is, so what it does cannot be changed here: "
                                f"nothing was changed.")
            up, row = box.parent.wcid, box.row
            if self._edit(cp.copy_in_place, up, row, how, wcid, path, select=self.node()) is None:
                return None
            wcid = self.draft.peek(up).rows(D.GENERATOR)[row]["weenie_Class_Id"]
            self.pick(wcid, up, row)
        return WW.open_window(self, wcid)

    def _box(self):
        """The box picked, when the draft can change its weenie; else None, said why."""
        box = self.canvas.box()
        if box is None:
            self.say("Pick a box first.")
            return None
        if not self._open_draft():
            return None
        if self.panel.enc.part(box.wcid) is None:
            self.say(f"{self.panel.label(box.wcid)} is not in this folder (it is a Base ACE weenie), so it "
                     f"cannot be changed here.")
            return None
        return box

    def edit(self):
        """Open the picked weenie's file in the Weenie panel, through the handoff."""
        node = self.node()
        if node is None:
            return self.say("Pick a box first.")
        wcid, p, d = node[0], self.panel, self.draft
        label = p.label(wcid)
        if self.counts_deaths(wcid):
            key = self.ask_menu([lk.Item(tm.DEATHS_MENU, "deaths",
                                         tip="How many deaths of each creature it waits for before it sends"),
                                 lk.Item("Open in a weenie tab", "open",
                                         tip="Open its file in a weenie tab")],
                                self.canvas.anchor(self.canvas.picked_key, "edit"))
            if key is None:
                return None
            if key == "deaths":
                return self.change_deaths()
        # a Scripted fight tab opens it as a weenie tab (the frame lends `weenie_opener`)
        opener = getattr(p, "weenie_opener", None)
        if p.handoff is None and opener is None:
            return self.say("A weenie tab cannot be opened from here.")
        note = ""
        if d is not None and wcid in d.new and wcid in NE.by_wcid(d):
            return self.say(f"{label} is not saved yet and still needs something: "
                            f"{NE.by_wcid(d)[wcid].words[len(NE.FLAG_WORDS):]}. Click the flag under its box "
                            f"to fill it in first; nothing was saved.")
        if d is not None and wcid in d.new:
            # his: save only this weenie, not the draft - concise, for someone who has never seen ACE's SQL
            question = "This weenie is not saved yet. Save it to the project and open it?"
            swap = prompts.swapped(p, "ask_yes")
            if not prompts.ask(EDIT_PROMPT, p, f"Edit {d.name_of(wcid) or wcid}", question,
                               instead=None if swap is None else (lambda: swap(question)),
                               buttons=("Save and open", "Cancel")):
                return self.say(f"{label} is not saved yet, so it was not opened.")
            path, kind, why = d.write_one(wcid)
            if why:
                return self.say(why)
            p.tell_saved([path], "build")
            project = d.own_project
            if kind:
                stubs.record(project, [(path, wcid, d.name_of(wcid), kind)])
            note = " The rest of the draft is not written yet."
            try:
                lk.save_made(project, {w: r for w, r in d.made_by.items() if w not in d.new})
            except OSError as err:
                note += " " + RECORD_NOT_KEPT.format(why=err.strerror or err)
            self.refresh(select=self.node(), words=[f"{label}: saved to {path}."])
        else:
            part = p.enc.part(wcid) if p.enc is not None else None
            if part is None or not part.path or baseace.is_library(part.path):
                # ACE's own: the Weenie panel opens it read-only from the built-in library
                if opener is not None:
                    tid = opener("", wcid)
                    said = f"opened {label} as a tab" if tid else f"{label} could not be opened as a tab"
                    self.say(said[0].upper() + said[1:] + ".")
                    return said
                said = p.handoff.send_open_weenie(wcid)
                self.say(f"The weenie's tab says: {said}.")
                return said
            path = part.path
            if d is not None and wcid in d.weenies:
                note = " The draft's changes to it are not written yet: the file is as it is on disk."
        if opener is not None:
            tid = opener(path, None)
            said = (f"opened {os.path.basename(path)} as a tab" if tid else
                    f"{os.path.basename(path)} could not be opened as a tab")
            self.say(said[0].upper() + said[1:] + "." + note)
            return said
        said = p.handoff.send_open_file(path)
        self.say(f"The weenie's tab says: {said or 'opened ' + os.path.basename(path)}.{note}")
        return said

    def counts_deaths(self, wcid):
        """Whether the weenie is a deaths counter that counts some creature: its
        Edit offers "Deaths to wait for…"."""
        c = EM.counter_counts(self.panel.enc, wcid) if self.panel.enc is not None else None
        return bool(c and any(kids for _h, kids, _n in c[1]))

    def ask_deaths(self, wcid):
        """The "Deaths to wait for" form of the deaths counter `wcid`, a box a
        creature, each starting at the number it waits for now; the OK button
        is off while a number is refused; under them "After sending": "Count
        again" or "Once, then remove the generator". {form key:
        number} of those changed, with `templates.AFTER_KEY` when the choice
        changed - or is "Once…" with a generator that does not yet remove
        itself (`templates.once_missing`), so OK writes it again - ({} when
        nothing is), or None when he cancels."""
        d = self.draft
        now = {tm._deaths_key(k): n for k, n in tm.deaths_now(d, wcid)}
        after = tm.once_now(d, wcid)
        got = self.ask_form(f"{tm.DEATHS_LABEL}: {self.panel.label(wcid)}",
                            "How many deaths of each creature it counts before it sends its signal.",
                            tm.deaths_params(d, wcid), {}, self.canvas.anchor(self.canvas.picked_key),
                            explain=lambda values: tm.deaths_explain(d, wcid, values), refuse=True, ok="OK",
                            tip=tm.COUNTER_DETAIL)
        if got is None:
            return None
        out = {k: int(v) for k, v in got.items() if k in now and int(v) != now[k]}
        pick = got.get(tm.AFTER_KEY)
        if pick is not None and (pick != after or (pick == tm.ONCE and tm.once_missing(d, wcid))):
            out[tm.AFTER_KEY] = pick
        return out

    def change_deaths(self):
        """Edit ▸ "Deaths to wait for…": the numbers changed, as one step."""
        box = self._box()
        if box is None:
            return None
        got = self.ask_deaths(box.wcid)
        if not got:
            return self.say("Nothing was changed." if got is None else "Nothing was changed: the same numbers.")
        return self._edit(tm.set_deaths, box.wcid, got, select=self.node())

    def counter_step(self, step, at, values):
        """"Counts deaths" or "Change the creatures it counts…" once the boxes are
        ticked: the step, then the "Deaths to wait for" form for what it counts,
        its numbers joined to the same Undo; Cancel undoes the step."""
        d, group = self.draft, ("deaths", object())
        before = set(d.new) if d is not None else set()
        said = self.apply_step(step, at, values, group=group)
        if said is None:
            return None
        d = self.draft
        wcid = at if step.template == "count_these" else next(
            (w for w in sorted(set(d.new) - before)
             if (d.made_by.get(w) or {}).get("template") == "count_deaths"), None)
        if wcid is None or not tm.deaths_now(d, wcid):
            return said
        got = self.ask_deaths(wcid)
        if got is None:
            d.undo()
            self.refresh()
            return self.say("Nothing was added." if step.template == "count_deaths" else "Nothing was changed.")
        if not got:
            return said
        more = self._edit(tm.set_deaths, wcid, got, group=group, select=self.node())
        return said + more if more is not None else said

    def remove(self):
        """Delete the node: the row that makes it, or the tree's start. No file is deleted."""
        box, node = self.canvas.box(), self.node()
        if node is None:
            return self.say("Pick a box first.")
        if not self._open_draft():
            return None
        wcid, parent, row, link = node
        up = box.parent
        select = None
        if up is not None:
            select = ((up.wcid, up.parent.wcid, up.row, up.link) if up.parent is not None
                      else (up.wcid, None, None, cv.SPAWN))
        return self._edit(D.remove_node, parent, link, row, wcid, select=select)

    def add(self):
        """"+ Add": ask what comes from the box, at the box, in the Add window
        (`popups.AddWindow`): the step, and the weenie when the step needs one."""
        box = self._box()
        if box is None:
            return None
        got = self.ask_add(box.kind, self.canvas.anchor(box.key, "add"))
        if got is None:
            return self.say("Nothing was added.")
        return self.run_step(got[0], box, got[1])

    def _lists(self):
        """What the Add window's weenie lists are made from: the project's folders,
        the draft's new weenies, base ACE's weenies (None until the reader has
        them, asked for now), and where to put the window while it is open."""
        p = self.panel
        p.need_weenies()
        return {"folders": self.project_folders(), "new": set(self.draft.new) if self.draft is not None else (),
                "base": p.weenies, "keep": self._keep_window}

    def _keep_window(self, window):
        self.search_window = window

    def weenies_arrived(self, rows):
        if self.search_window is not None:
            self.search_window.set_base(rows)

    def signal(self):
        """"Signal": the signals to give the box, and the ones it has, ticked."""
        box = self._box()
        if box is None:
            return None
        key = self.ask_menu(lk.signal_menu(self.draft, self.panel.enc, box.wcid, box.kind),
                            self.canvas.anchor(box.key, "signal"))
        if key is None:
            return None
        if isinstance(key, tuple) and key[0] == "switch":
            on = next((e.on for e in lk.entries(self.draft, box.wcid) if e.key == key[1]), None)
            return self._edit(lk.switch, key[1], not on, select=self.node())
        if isinstance(key, tuple) and key[0] == "who":
            return self.pick_deleters(key[1], box)
        return self.run_step(key, box)

    def counts(self):
        """Double-click: how many the box's spawn row makes."""
        box = self._box()
        if box is None:
            return None
        if box.link != cv.SPAWN or box.parent is None:
            return self.say("Only a box made by a spawn row has counts to set: for a drop, Edit the creature.")
        s = self.panel.enc.part(box.parent.wcid).spawns[box.row]
        got = self.ask_form(f"How many of {self.panel.label(box.wcid)}", "", COUNTS,
                            {"init": s.init, "max": s.max, "chance": s.probability}, self.canvas.anchor(box.key),
                            explain=lambda _values: (COUNTS_LINE, COUNTS_TIP), ok="OK")   # it edits a row
        if got is None:
            return None
        chance = round(float(got["chance"]), 3)
        return self._edit(D.set_counts, box.parent.wcid, box.row, int(got["init"]), int(got["max"]),
                          -1 if chance <= -1 else chance, select=self.node())

    # ---- one step: search, a few questions, boxes ticked, then the template --------
    def _names(self):
        """What a form's fields offer (`popups.PickLine`): every signal and event of the project,
        the draft laid over the folders, and this fight's own first with who sends or starts each
        (`fightsignals.picks`); the project's patterns."""
        enc = self.panel.enc                # the folders' reading, the draft laid over it while one is open
        if enc is None:
            return {}
        own_s, _r = FS.picks(enc, self.root, "signal")
        own_e, _r = FS.picks(enc, self.root, "event")
        return {"signal": lv.every_signal(enc), "event": lv.every_event(enc), "pattern": self.patterns(),
                "signal own": [(n, w, FS.occasion_tip(enc, FS.signal_of(enc, n))) for n, w in own_s],
                "event own": own_e}

    def patterns(self):
        """[(name, one line)] of the project's patterns (`patterns.found`), the draft laid over the
        folders: what "Starts or stops an AoE" picks from, never a signal typed."""
        enc = self.draft.applied() if self.draft is not None else self.panel.enc
        return [(f.name, f.words()) for f in PT.found(enc)] if enc is not None else []

    def run_step(self, key, box, picked=None):
        """Do what a menu item stands for (`links.STEPS`) at this box, or as the
        first node of a tree when there is none. `picked`: the weenie the Add
        window already found for it, if it needs one."""
        if key == lk.SAVED:
            return self.new_from_saved(box)
        step = lk.STEPS[key]
        at = box.wcid if box is not None else None
        if at is None and not step.root:
            return self.say(f"{step.title}: pick a box first.")
        pos = self.canvas.anchor(box.key if box is not None else None, "add" if box is not None else "body")
        values = self.step_values(step, box, at, pos, picked)
        if values is None:
            return None
        if step.host:
            values["host"] = cv.above(box)
        if step.pick:
            return self.begin_pick(step, at, values, box)
        return self.apply_step(step, at, values)

    def step_values(self, step, box, at, pos, picked=None):
        """The answers a step needs, asked at `pos` as "+ Add" asks them: the
        weenie searched for (and for one of ACE's own, copy or own), the
        template's small form, which way a drop joins a roll, where a new event
        file goes. None, said on the status line, when he stops."""
        t = tm.BY_KEY[step.template]
        values = dict(step.fixed)
        if step.search:
            got = picked if picked is not None else self.ask_weenie(step.search, step.title, pos)
            if got is None:
                self.say("Nothing was added.")
                return None
            what, value, count = got
            if what == "wcid" and box is not None and not self._may_repeat(value, box, step.search in lk.MADE):
                return None
            if what == "wcid" and step.search not in lk.MADE and cp.is_stock(
                    self.draft, self.panel.enc, value, self.panel.stock, self.project_folders()):
                choice = self._stock_choice(value, pos)
                if choice is None:
                    self.say("Nothing was added.")
                    return None
                values["stock_pick"] = choice
            values.update(wcid=value if what == "wcid" else None, name=value if what == "placeholder" else "",
                          kind=step.search, count=count)
        if step.ask:
            defaults = {}
            if "signal" in step.ask and step.template.startswith("death_"):
                defaults["signal"] = tm.death_signal(self.draft, at)
            if step.template == "aoe":              # what the box sends: a counter's, a creature's death
                defaults["signal"] = tm.aoe_default_signal(self.draft, at)
            more = {"explain": t.explain} if t.explain else {}
            if step.template == "count_deaths":
                more["tip"] = tm.COUNTER_DETAIL      # the whole of what a deaths counter is, on hover
            if step.template == "aoe":
                more["tip"] = tm.AOE_DETAIL
            asked, blurb = [p for p in t.params if p.key in step.ask], t.blurb
            warn = U.warning(self.draft, at) if step.template in SAY_STEPS and at is not None else ""
            if warn:                    # a line no player would see: said, and the mend offered as a tick
                asked, blurb = asked + [tm.SHOW], f"{blurb}\n\n{warn}"
            got = self.ask_form(step.title, blurb, asked, defaults, pos, **more)
            if got is None:
                self.say("Nothing was added.")
                return None
            values.update(got)
        if step.fixed.get("how") == tm.DROP and values.get("wcid") is not None:
            ways = D.drop_choices(self.draft, at, values["wcid"])
            if ways:                                    # an open rolled set above: his choice, at the box
                way = self.ask_menu([lk.Item(words, key) for key, words in ways], pos)
                if way is None:
                    self.say("Nothing was added.")
                    return None
                values["close"] = way == D.NEW_ROLL
        return values

    def _may_repeat(self, wcid, box, ask):
        """A weenie picked to go under a box: refused when it is that box or one
        above it; a generator or controller already made (`ask`) is asked about
        when it is already somewhere in the tree shown. A creature or an item in
        two places is ordinary and is not asked about."""
        p, up = self.panel, box
        while up is not None:
            if up.wcid == wcid:
                self.say(f"{p.label(wcid)} is {'this box itself' if up is box else 'above this box'} in the "
                         f"tree: it cannot spawn itself. Nothing was added.")
                return False
            up = up.parent
        there = self.tree.first.get(wcid) if ask else None
        if there is None:
            return True
        where = f"under {p.label(there.parent.wcid)}" if there.parent is not None else "as its first node"
        if p.ask_yes(f"{p.label(wcid)} is already in this tree, {where}. ACE allows a weenie to be spawned "
                     f"in two places; each place makes its own. Add it under {p.label(box.wcid)} as well?"):
            return True
        self.say(f"{p.label(wcid)} is already in this tree, {where}. Nothing was added.")
        return False

    def _stock_choice(self, wcid, pos):
        """ACE's own weenie was picked: the project's own copy of it, the copy
        the draft already made, or ACE's own as it is - asked at the box
        (`core/encounter/copies.py`). (how, stock WCID, source path), or None."""
        d, p = self.draft, self.panel
        last = settings.load_value(K + "stock choice", cp.COPY) or cp.COPY
        # the question is the first row, in the normal text colour and no choice, and each answer says in plain words what happens, in one line under it
        items, note = [lk.Item(f"{p.label(wcid)} is a Base ACE weenie, not in this project. What should "
                               f"the encounter use?", heading=True), lk.Item("-")], ""
        made = cp.copy_made(d, wcid)
        if made is not None:
            items.append(lk.Item(f"Use the copy already made ({made})", cp.MADE,
                                 note="This project already has a copy of it from earlier in this draft: use that one",
                                 tip="Use the project's copy of this weenie that the draft already has"))
        folders = p.baseace.sources(baseace.WEENIES) if p.baseace is not None else []
        path = cp.source(p.enc, wcid, folders, self.stock_files)
        if path is None:
            note = cp.missing_said(wcid, folders)
        else:
            try:
                nxt = d.take_wcid(cp.read_source(path)[1])
            except (ValueError, OSError) as err:
                nxt, note = None, str(err)
            if nxt is not None:
                items.append(lk.Item(f"Make a copy for this project ({d.own_project} {nxt})", cp.COPY,
                                     note=f"A new weenie numbered {nxt} is made for you to change; the Base ACE weenie is left alone",
                                     checked=True if last == cp.COPY and made is None else None,
                                     tip="A copy of the whole weenie under the project's next free WCID, "
                                         "written with the draft; what it names stays Base ACE's"))
        items.append(lk.Item(f"Use it as it is (Base ACE {wcid})", cp.OWN,
                             note="The encounter uses the Base ACE weenie by its number; it is not copied and cannot be changed here",
                             checked=True if last == cp.OWN and made is None else None,
                             tip="Spawn the Base ACE weenie by its number, unchanged"))
        # a way out other than clicking away
        items += [lk.Item("-"), lk.Item(CANCEL, CANCEL_KEY, tip="Add nothing")]
        if note:
            self.say(note)
        key = self.ask_menu(items, pos)
        if key is None or key == CANCEL_KEY:
            return None
        if key in (cp.COPY, cp.OWN):
            settings.save_value(K + "stock choice", key)
        return key, int(wcid), path

    def apply_step(self, step, at, values, group=None):
        before = set(self.draft.new)
        values = dict(values)
        stock = values.pop("stock_pick", None)
        select = self.node() if at is not None else None
        # what it cannot work without, left empty, is flagged beside its box, not refused
        if stock is not None:
            said = self._edit(cp.add_copied, step.template, at, values, *stock, select=select, lenient=True,
                              group=group)
        elif group is not None:
            said = self._edit(tm.call, step.template, at, values, select=select, group=group, lenient=True)
        else:
            said = self._edit(tm.call, step.template, at, values, select=select, lenient=True)
        if said is not None and at is None:
            made = sorted(set(self.draft.new) - before)
            self.set_root(self.draft.start if self.draft.start is not None else made[0])
            self.say(" ".join(said))            # what the step did, not only where the tree starts
            self.words.setPlainText("\n".join(said))
        if said is not None and step.fixed.get("how") == tm.DROP and not self.loot.isChecked():
            self.loot.setChecked(True)          # the drop just added would not be drawn otherwise
            self.say(" ".join(said) + " \"Show loot\" is ticked so the drop is drawn.")
        return said

    # ---- saved encounters (core/encounter/saved.py) ---------------------------------
    def template_folder(self):
        """The templates folder's folder of saved encounters."""
        return templateproject.folder(self.panel.projects, templateproject.ENCOUNTER_FOLDER)

    def save_encounter(self, template=False):
        """"Save this encounter…": the tree shown, under a name he gives. With
        `template` it is kept in the templates folder instead of his own
        data folder, and listed for every project."""
        if self.read_only():
            return self.refuse()
        p = self.panel
        into = None
        if template:
            into = self.template_folder()
        if self.root is None or p.enc is None or p.enc.part(self.root) is None:
            return self.say("There is no tree to save: start one, or read a folder, first.")
        name = p.ask_text("Save the tree shown as an encounter to make again. Its name:", p.enc.part(self.root).name)
        if not name:
            return self.say("Nothing was saved.")
        try:
            project = self.project_name()
            kept = sv.collect(self.draft, p.enc, self.root, self.project_folders(), name, project,
                              made=None if self.draft is not None else lk.load_made(project),
                              stubs=self.placeholder_wcids(p.enc))
            replace = False
            if os.path.exists(sv.path_for(name, into)):
                if not p.ask_yes(f"There is already a saved encounter named \"{name}\". Replace it?"):
                    return self.say("Nothing was saved.")
                replace = True
            path = sv.write(kept, replace, into)
        except (ValueError, OSError) as err:
            return self.say(f"Not saved: {err}")
        refs = f"; {len(kept.refs)} of Base ACE's (or another folder's) by number" if kept.refs else ""
        made = sum(1 for w in kept.weenies if w.get("made_by"))
        return self.say(f"Saved \"{kept.name}\"{' as a template' if template else ''}: "
                        f"{len(kept.weenies)} of the project's weenies, {made} of them "
                        f"made by a template, and {counted(len(kept.events), 'event')}{refs}, in {path}.")

    def manage_saved(self):
        """"Saved encounters…": rename and delete them."""
        self.ask_saved(self.canvas.anchor(), False)

    def new_from_saved(self, box):
        """"New from a saved encounter…": pick one, say how its names change,
        and make it in the draft under new WCIDs - one step, one Undo."""
        at = box.wcid if box is not None else None
        pos = self.canvas.anchor(box.key if box is not None else None, "add" if box is not None else "body")
        path = self.ask_saved(pos)
        if not path:
            return self.say("Nothing was added.")
        try:
            kept = sv.load(path)
            prepared = sv.prepare(kept, self.draft, self.panel.enc, self.project_folders(), self.panel.stock)
        except ValueError as err:
            return self.say(str(err))
        plan = self.ask_names(prepared, pos)
        if plan is None:
            return self.say("Nothing was added.")
        if not plan.ok:
            return self.say("Not made: " + "; ".join(plan.collisions) + ".")
        said = self._edit(sv.insert, plan, at, select=self.node() if at is not None else None)
        if said is not None and at is None:
            self.set_root(self.draft.start)
            self.words.setPlainText("\n".join(said))
            self.say(" ".join(said))
        return said

    def new_from_fight_file(self, kept, name, levers=False):
        """"From a fight file…": the fight in the file made again as `name` in the draft, under new WCIDs from the
        project's ranges, the tree's start its new holder - one step, one Undo, nothing written (`fightfile.make`,
        `insert`). The sentences said, or None when nothing was made."""
        if self.draft is None:
            self._new_draft()
        if self.tree is not None:
            self.new_tree()
        try:
            plan = FF.make(kept, name, self.draft, self.panel.enc, self.project_folders(), levers, self.panel.stock)
        except ValueError as err:
            self.say(str(err))
            return None
        if not plan.ok:
            self.say("Not made: " + "; ".join(plan.collisions) + ".")
            return None
        said = self._edit(FF.insert, plan)
        if said is not None:
            self.set_root(self.draft.start)
            self.words.setPlainText("\n".join(said))
            self.say(" ".join(said))
        return said

    def _pick_for_node(self, asked):
        """"Another weenie…" in the form: the search window, and for one of ACE's
        own the copy-or-own question, as "+ Add" asks. A `saved.Choice`, or None."""
        kind = {PROJ.ITEMS: "item", PROJ.GENERATORS: "generator", PROJ.CONTROLS: "controller"}.get(
            asked.kind, "creature")
        pos = self.canvas.anchor()
        got = self.ask_weenie(kind, f"What {asked.old} {asked.name} holds", pos)
        if got is None:
            return None
        what, value, _count = got
        if what == "placeholder":
            return sv.Choice(sv.STUB, name=value)
        if kind not in lk.MADE and cp.is_stock(self.draft, self.panel.enc, value, self.panel.stock,
                                               self.project_folders()):
            choice = self._stock_choice(value, pos)
            if choice is None:
                return None
            how, wcid, path = choice
            if how == cp.COPY:
                return sv.Choice(sv.COPY, wcid=wcid, path=path)
            if how == cp.MADE:
                return sv.Choice(sv.PICKED, wcid=cp.copy_made(self.draft, wcid))
            return sv.Choice(sv.OWN, wcid=wcid)
        return sv.Choice(sv.PICKED, wcid=int(value))

    def _template_for_node(self, asked, key):
        """"A template: …" in the form: the step of "+ Add" (`links.node_steps`)
        asked with the same search and small form "+ Add" uses, for a node with
        nothing above it. A `saved.Choice`, or None when he stops."""
        values = self.step_values(lk.STEPS[key], None, None, self.canvas.anchor())
        if values is None:
            return None
        return sv.Choice(sv.TEMPLATE, template=key, values=values)

    def _name_stub(self, asked):
        """"A placeholder…" in the form: its name, or None."""
        name = self.panel.ask_text(f"The name of the placeholder that stands for {asked.old} {asked.name}:",
                                   asked.name)
        return str(name).strip() or None if name else None

    # ---- ticking boxes ---------------------------------------------------------------
    def _tickable(self, only):
        enc, out = self.panel.enc, set()
        for b in self.tree.boxes:
            part = enc.part(b.wcid) if b.wcid is not None else None
            if part is None:
                continue
            if only == "generators" and not part.is_generator:
                continue
            if only == "creatures" and part.type != tm.CREATURE:
                continue
            out.add(b.wcid)
        return out

    def begin_pick(self, step, at, values, box):
        """Ask for the boxes a step reaches: every click ticks or unticks one."""
        allowed = self._tickable(step.only)
        if step.only != "creatures" or step.template == "count_these":
            allowed.discard(at)                 # a sender never hears its own signal; a node is not its own target;
            #                                     a deaths counter does not count itself
        preset, extra, rule = [], "", ""
        if step.preset == "under":
            preset = cv.under(box)
        elif step.preset == "creatures":
            preset = [c.wcid for c in box.children]
        elif step.preset == "counted":
            have = tm.counted(self.draft, at)
            preset = [w for w in have if w in allowed]
            values = dict(values, keep=[w for w in have if w not in allowed])
            if values["keep"]:
                extra = f"Counted but with no box here, so kept: {len(values['keep'])}."
        if step.template == "count_these":
            rule = ("Tick to add, untick to stop counting; none ticked leaves it counting nothing. Only "
                    "the project's own creatures can be counted: one of Base ACE's must be copied first.")
        elif step.template == "count_deaths":
            rule = (f"Tick the creatures whose deaths it counts; those under {self.panel.label(at)} are ticked "
                    f"already. Each one ticked will send a signal as it dies, which the counter hears. None "
                    f"ticked: it is added counting nothing, with a flag under its box to tick them later.")
        if not allowed:
            return self.say(f"{step.title}: there is no box here that can be ticked.")
        self.picking = ("step", step, at, values)
        self._start_ticks(step.title, preset, allowed, extra, rule)

    def pick_deleters(self, signal, box):
        """Tick the boxes that delete themselves on a signal the box sends."""
        allowed = self._tickable("")
        allowed.discard(box.wcid)
        had = [w for w in lk.deleters(self.draft, self.panel.enc, signal) if w in allowed]
        self.picking = ("who", signal, had)
        self._start_ticks(f"Boxes that delete themselves on \"{signal}\"", had, allowed)

    def _start_ticks(self, title, preset, allowed, extra="", rule=""):
        self.tick_title, self.tick_extra, self.tick_rule = title, extra, rule
        if self.reveal is not None:
            self.reveal()                   # every box that may be ticked drawn
        self.canvas.begin_ticks(preset, allowed)
        self.tickbar.show()
        self._enable()
        self._tick_words()

    def _tick_words(self):
        n = len(self.canvas.ticks)
        self.tick_note.setText(f"{self.tick_title}: click the boxes. {n} ticked. {self.tick_extra}".strip())
        self.tick_note.setToolTip(" ".join(t for t in (self.tick_note.text(), self.tick_rule) if t))
        self.say(" ".join(t for t in (f"{self.tick_title}: click each box to tick it, click again to untick; "
                                      f"{n} ticked.", self.tick_rule, "Then Done, or Cancel.") if t))

    def done_pick(self):
        if self.picking is None:
            return None
        what, ticked = self.picking, self.canvas.end_ticks()
        self.picking = None
        self.tickbar.hide()
        self._enable()
        if what[0] == "who":
            return self._edit(lk.set_deleters, what[1], ticked, what[2], select=self.node())
        _kind, step, at, values = what
        if step.template in ("count_deaths", "count_these"):
            return self.counter_step(step, at, dict(values, **{step.pick: ticked}))
        return self.apply_step(step, at, dict(values, **{step.pick: ticked}))

    def cancel_pick(self):
        if self.picking is None:
            return
        self.picking = None
        self.canvas.end_ticks()
        self.tickbar.hide()
        self._enable()
        self.say("Nothing was added.")

    # ---- what must stand in the world (`placelink.py`) ------------------------------------
    def project_now(self):
        name = self.project_name()
        projects = self.panel.projects
        return projects.registry.find(name) if projects is not None and name else None

    def group_now(self):
        """(the toplace.Group of the tree shown, or None; why it cannot be placed yet, or "")."""
        if self.read_only():
            return None, READ_ONLY
        p = self.panel
        if p.enc is None or self.root is None or p.enc.part(self.root) is None:
            return None, "No encounter is shown"
        from core import toplace
        name = p.enc.part(self.root).name or str(self.root)
        made = p.made_records() if hasattr(p, "made_records") else (self.draft.made_by if self.draft else {})
        group = toplace.from_encounter(p.enc, self.root, name, names=p.stock, source="Complex Encounter",
                                       also=FGATE.placed(made, self.root))   # a fight's way in, outside the tree
        return group, ""

    SAVE_WORDS = "Write the files and place"

    def landblock_now(self):
        """The landblock the fight shown stands in (a Scripted fight tab's Where), or None."""
        where = getattr(self.panel, "landblock_now", None)
        return where() if where is not None else None

    def unsaved_now(self):
        """What is not written, as a sentence, or "": a draft with files to write. The tree
        shown holds the draft's weenies, which the Landblock editor cannot place until they
        are files, and a changed one is not as its file has it."""
        d = self.draft
        changes = d.changes() if d is not None and not d.empty else []
        if not changes:
            return ""
        return (f"This encounter is not written yet: {counted(len(changes), 'file')} of the draft "
                f"{'is' if len(changes) == 1 else 'are'} not on disk, and only "
                f"what is written can be placed. Write the files, then place it?\n\n"
                + "\n".join(f"{c.kind}: {c.path}" for c in changes))

    def save_for_place(self):
        return bool(self.write(confirmed=True))      # one question for one press: Place's named the files

    def reading_now(self):
        return bool(self.panel.reading)

    def open_to_place(self):
        """The encounter shown, for a landblock tab's Load (the Scripted fight tab's, `fighttab.py`), or why none."""
        group, why = self.group_now()
        if group is None or why:
            return why or "No fight is shown on the Scripted fight tab"
        if self.unsaved_now():
            return "This encounter is not written yet: File \u25b8 Write the files… first, so that what is listed is what is on disk"
        return group.blob()

    def place_known(self):
        """What stands was read again: the button's count, the line, the boxes' third line."""
        self.place.update()
        if self.tree is not None:
            self._draw(self.node())
        spot = getattr(self.panel, "place_read", None)     # a Scripted fight tab's "Try it in game" (its spot)
        if spot is not None:
            spot()

    def _place_words(self):
        """Each box's third line: placed on 0xXXXX, not placed yet, or made by what is above it."""
        if self.tree is None:
            return
        group, states, _why = self.place.state()
        words = self.place.words_of(group, states) if self.place.read_once else {}
        for b in self.tree.boxes:
            if b.wcid is None or b.kind in (cv.MORE, cv.END):
                continue
            b.place = words.get(b.wcid) or ("" if b.link == cv.ROOT else DROPPED if b.link == cv.DROP else MADE)

    def stop(self):
        """Wait for a picture being decoded, and close the dat; end the script
        pane's worker."""
        self.pictures.stop()
        self.script.stop()
        self.sqlpane.stop()
        self.place.finish()
