"""A Treasure table tab: one wielded table or one death row of the project in a tab of the window's
middle (step 8 of the window's rebuild, piece 2, the drawing, "looks good", and Dec 3,
"go", "good to build").

The Treasure tables panel offers it as its middle part "Treasure table" (`meta.py`, `core.panes.MIDDLE`):
a double click on a row of Explorer ▸ Treasure tables (`core/treasurerows.py`, "Wielded tables" and
"Death rows") opens the file as a tab, or shows the tab already open on it (`holds`); + New ▸ Treasure
table… asks in a small window (`core/treasurenew.py`) and opens a new one (`new`). One tab type, two
kinds; there is no treasure tab without a table. The whole panel stays in the panel list, working as
before, until the Library (step 14).

**It is the panel's editor, not a copy of it.** `TableTab` is a `TreasurePanel` (`view.py`) built
without the panel's library side: the tree, its ten buttons and their right click, the selected row's
form, the death row's form, "Add by slot…" (still a small window), every edit and "Use on the open
weenie" are the panel's own methods. What differs is here: where the pieces stand, saving, Undo and
Redo, the dock and the status line.

**The middle**: at its head what is open, the New window's "i" (`core.treasurenew.info_button`: what a wielded
table and a death row are walkthrough, item 36), the Treasure type box and "Use on the open weenie", the line
about the type and its range under the box (a new table's: the sentence saying why that type was
offered, while the box holds it; `core.treasurerows.type_line` otherwise). A wielded table: the ten
buttons as a bar over the tree, the tree with today's seven columns, the row's right click kept. A
death row: "The whole row" over the three boxes (Items, Magic items, Mundane items) side by side.

**The right pane**: a wielded table's heading "Selected row", the form following the row clicked in
the tree, and beside it "Roll preview" (`rollpage.py`: a roll of the table on a Town Crier, in 3D and as a
list, item 40). A death row has nothing there, so the tab says `no_side` and the window hides the right pane
while it is shown (and shows it again with another tab, only if this hid it).

**The bottom dock**: SQL Preview is what Save writes; Problems the Checks (⚠ lines), a treasure type
inside another project's range among them (that question is gone from the tab: his "go"), a double
click on a row's line picking the row. Status lines go to the status bar.

**Saving**: no Save button of its own: the top bar's Save and File's rows - Save
table, Save table as…, Save as template…, Reload from disk. Save on a new table
writes straight into the project's treasurewield or treasuredeath folder as "NNNNN Name.sql"
(`treasuretables.file_name`), with no file chooser, asking only when a different file already has that
name (one question naming it); with no project it asks once where to put it (Save as…). Save as… always
asks, the file filled in. After a save one status line says what was written and where (the panel's
`save_to`, with its steps to the server). Save is never greyed on something editable.

**Use on the open weenie** (step 8, piece 3): `use_on_weenie` asks the shell through the hand-off
(`send_use_on_weenies`) and not the panel's one-weenie `send_look`: one weenie tab open, it is set there;
several, `core/usewindow.py` asks which; none, the line says so. The shell's `Frame.use_on_weenies` does
the work; this tab adds the "not saved yet" line and says what came back. Without a shell to ask it is
the panel's own button.

**Undo and Redo** (`core.history.History`, 200 steps): a state is the table; a burst of typing in one
box is one step. Modified is whether the table differs from its file (a new one always is).

the tab's title ("5921 Pass Apple" as the Explorer reads it, "New wielded table
5921" for one not saved); the right pane's form without the group box's title (the heading says it);
the Explorer's Rename… picking the type box: a table whose type is changed is saved as the new type's
file ("05922 Pass Apple.sql") beside the old one, which is left as it is and said to be; a template's
or Base ACE's copy reads "a copy of …" on the status line; Problems' place words.

**A file from the Library's Other projects or Templates** (pieces 3 and 5): `new["start"] == "file"`, read as
a template is, held read-only under "Read-only: from <whose>", titled "Wielded table 37 (project MyProject)";
a template's banner has Edit this template, opening its own file as a tab (`edit_this_template`).

**Base ACE's, from the Library** (step 13, piece 2): `new` with `read_only` and `library` opens Base
ACE's table read-only: the banner "Read-only: from Base ACE" with Make project copy, the tree browsable
but its buttons, the row's form, the death row's boxes and the type box greyed, every edit refused
(`_step`), Save greyed, Source "Base ACE". Make project copy asks the type, filled with the next free
one (`TR.offer_type`, `ask_type`), and the table takes it: an ordinary new table, not saved.
"""
import copy
import dataclasses
import os
from types import SimpleNamespace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QApplication, QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QInputDialog,
                               QLabel, QMessageBox, QPushButton, QTabWidget, QVBoxLayout, QWidget)

from core.counting import counted
from core.handoff import USE_CANCELLED
from core import fileact, freshview, history, pathsay, projectfolders, saveasks, settings
from core import treasurenew as TN
from core import treasurerows as TR
from core.fileact import FileRow
from core.problems import ERROR, NOTE, WARNING, Problem
from core.projects import norm
from core.roomy import Flow, scrolling
from core.weenie import deathwords
from core.weenie import treasuretables as tt

from .rollpage import TITLE as ROLL_TITLE, RollPage
from .view import DEATH_DID, WIELDED_DID, K, MAX_BYTES, SAVE, SAVE_AS, AS_TEMPLATE, TreasurePanel, _spin, ask

NEW_TITLE = "New {noun} {type}"
KIND_WORDS = {"wielded": "Wielded table", "death": "Death row"}
NOUN = {"wielded": "wielded table", "death": "death row"}
HEADING = "Selected row"
USE = "Use on the open weenie"
NEW_WORDS, EXPORT_WORDS, SAVE_ALL_WORDS = "New ▸", "Export ▸", "Save everything not saved"
NEW_TIP = "New: a weenie, an NPC, a quest, a treasure table, an EmoteScript file or a project (+ New's rows)"
EXPORT_TIP = "Export ▸ has nothing in it yet"
SAVE_TIP = "Write this {noun} to {file}"
SAVE_AS_TIP = "Write this {noun} into a file you choose; this tab then holds that file"
TEMPLATE_TIP = "Save a copy of this {noun} into your templates folder. The one open is not changed."
RELOAD_TIP, RELOAD_NEW = "Read this {noun} again from {file}", "A new {noun} has no file to read again"
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the {noun} is as it was opened or last read from its file"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
DISCARD_TIP = "Put the {noun} back as its file holds it; the file is not touched"
NO_DISCARD = "Nothing to discard: the {noun} is as its file holds it"
NO_DISCARD_NEW = "A new {noun} has no file to go back to: close the tab to drop it"
BURST = 2.0
STEP_WORDS = {"probability": "Probability", "stack": "Stack size", "variance": "Stack size variance",
              "palette": "Palette", "shade": "Shade", "type": "Treasure type", "tier": "Tier",
              "loot_quality_mod": "Loot quality mod", "unknown_chances": "Heritage"}
# saving
WRITES = "{what}, new: Save writes {file} into {folder}"
WRITES_BACK = "{what}: {file}"
WRITES_RENUMBERED = "{what}: {old}; Save writes the new type's {file} beside it"
NO_FOLDER = "Save cannot write it: the project {name} has no folder. Project ▸ Project folders ▸ Assign to current project… gives it one"
NO_PROJECT = "{what}, new: no project, so Save asks where to put it"
NOT_SAVED = "Not saved: {why}"
NOTHING_SAVED = "Nothing to save: {file} holds this {noun} as it is."
OVER_ASK = ("{file} is already in {folder}, and it is not this {noun}'s file.\n\nSave over it? What it holds is "
            "replaced by this {noun}.")
NOT_WRITTEN = "Nothing was written."
UNDERSCORE = "a file name may have spaces, never underscores"
NOT_OPENED = "{file} could not be opened: {why}"
RELOADED = "Read {file} again from disk."
MORE_TABLES = "{file} holds {n}: only the first is open, and saving writes only it."
OLD_LEFT = " {old} is still there, holding type {t}: Explorer ▸ its right click ▸ Delete sends it to the bin."
RENAME_SAID = ("Type the new treasure type: Save writes the table as the new type's file, and the old file stays "
               "until you delete it.")
COPY_SAID = "A copy of {what}, as new {noun} {t}, not saved."
NEW_SAID = "A new {noun} {t}, not saved."
WRONG_KIND = "{file} is a {got}, not a {want}"
PLACE_TABLE = "{Kind} {t}"
RANGE_PROBLEM = ("Treasure type {t} is inside the treasure type range of {others}: Save writes it all the same, "
                 "and the saved line says so.")
OUTSIDE_PROBLEM = "Treasure type {t} is outside {name}'s treasure type ranges."
TYPE_PROBLEM = "A treasure type has to be a positive whole number: type one in the Treasure type box."
LEVELS = {"error": ERROR, "warn": WARNING, "note": NOTE}
# one of Base ACE's opened from the Library (step 13, piece 2): read-only until copied into the project
LIBRARY_BANNER = "Read-only: from Base ACE"
SOURCE_BASE = "Base ACE"
MAKE_COPY = "Make project copy"
MAKE_COPY_TIP = ("Make this {noun} project {name}'s own: it asks the treasure type, filled with the project's next "
                 "free one, and Save writes it into the project's folder")
MAKE_COPY_NO_PROJECT = "Pick a project in the Project menu first: a project copy is saved into its folder"
READ_ONLY_SAVE = "This {noun} is Base ACE's and read-only: Make project copy first"
READ_ONLY_SAID = "Base ACE's {noun} {t}, read-only: Make project copy to edit it."
BASE_TITLE = "{what} {t} (Base ACE)"
BASE_HEAD = "{what} {t}: Base ACE's"
FILE_HEAD = "{what} {t}: {whose}'s"
COPY_TYPE_ASK = "{said}\n\nTreasure type of the project copy:"
COPY_NOT_MADE = "No project copy made."
MADE_COPY = "A project copy of Base ACE's {noun} {old}, as {noun} {t}, not saved: Save writes it into {project}."
# a file from the Library's Other projects or Templates (step 13, pieces 3 and 5): read-only the same way
FILE_BANNER = "Read-only: from {whose}"
FILE_SAVE = "This {noun} is {whose}'s and read-only: Make project copy first"
FILE_SAID = "{whose}'s {noun} {t}, read-only: Make project copy to edit it."
FILE_COPY = "A project copy of {whose}'s {noun} {old}, as {noun} {t}, not saved: Save writes it into {project}."
FILE_TITLE = "{what} {t} ({whose})"
EDIT_TEMPLATE = "Edit this template"
EDIT_TEMPLATE_TIP = "Open the template's own file as a tab, to edit the template itself"


def _key(tab):
    """What makes two states of a table the same."""
    if tab.kind == "wielded":
        return ("w", tab.treasure_type, tuple(dataclasses.astuple(r) for r in tab.rows))
    return ("d", dataclasses.astuple(tab.row))


def _renumber(tab, t):
    if tab.kind == "wielded":
        tab.treasure_type = t
        tab.edited = True
    else:
        tab.row.treasure_type = t
        tab.row.last_modified = tt.now()


def base_death(t):
    """Base ACE's death row of type `t` as a DeathTable: from the Base ACE library's file, else from the
    shipped words (`core/weenie/deathwords.py`, which has no profiles: they are left at 0)."""
    try:
        from core import baselib
        text = baselib.open().text("death treasure", t)
        if text:
            got = tt.read(text.replace("\r\n", "\n"))
            if got and got[0].kind == "death":
                return got[0]
    except Exception:   # noqa: BLE001 - no library: the words below
        pass
    row = deathwords.table().get(t)
    if row is None:
        return None
    v = dict(zip(deathwords.fields(), row))
    return tt.DeathTable(tt.DeathRow(
        treasure_type=t, tier=int(v["tier"]), loot_quality_mod=tt._f(float(v["loot_Quality_Mod"])),
        item_chance=int(v["item_Chance"]), item_min=int(v["item_Min_Amount"]), item_max=int(v["item_Max_Amount"]),
        magic_chance=int(v["magic_Item_Chance"]), magic_min=int(v["magic_Item_Min_Amount"]),
        magic_max=int(v["magic_Item_Max_Amount"]), mundane_chance=int(v["mundane_Item_Chance"]),
        mundane_min=int(v["mundane_Item_Min_Amount"]), mundane_max=int(v["mundane_Item_Max_Amount"]),
        last_modified=tt.now()))


class TableTab(TreasurePanel):
    creature_by = None          # the weenie that opened this tab through the hand-off ({"wcid", "name", "path"}): its Roll preview's creature
    dock_changed = Signal()               # its problems or its SQL may have changed (the bottom dock)

    def __init__(self, services, path, tab_id, opener=None, new=None):
        QWidget.__init__(self)            # the panel's own __init__ builds its library side: not here
        self.services = services = services or {}
        self.tab_id, self.opener = tab_id, opener
        lk = services.get("lookups")
        self._base_names = lk.weenie_names if lk is not None and getattr(lk, "loaded", False) else {}
        self.names = dict(self._base_names)
        self.index_names = self.names if self.names else None
        self.projects = services.get("projects")
        self.table, self.path, self.newline = None, None, "\n"
        self.held = saveasks.Held()    # the file as this tab last read or wrote it
        self.sel_row, self._gated, self._filling, self._by_name, self.slot_picker = None, None, False, None, None
        self.sel_set = None                # a set's heading picked: the set's first row (`view.py`)
        self.confirm = lambda title, text: ask(self, title, text)
        self._confirm_own = self.confirm
        self.ask_yes = lambda text: QMessageBox.question(self, TR.TAB, text) == QMessageBox.Yes
        self.pick_save = lambda suggested: QFileDialog.getSaveFileName(self, SAVE_AS, suggested, "SQL (*.sql)")[0]
        self.confirm_reload = None        # `core.fileact.may_reload`'s stand-in, for a suite
        self.status = QLabel("")           # never shown: the panel's methods read their last line from it
        self.templates = SimpleNamespace(refresh=lambda: None)    # the panel's list: the New window has them
        self.closed, self.refused, self.dropped = False, "", False
        self.read_only = False            # Base ACE's, from the Library, until Make project copy
        self.library_path = (new or {}).get("library") or ""
        self.whose = (new or {}).get("whose") or ""    # a file's from the Library: whose it is ("project MyProject")
        self.from_path = (new or {}).get("from") if (new or {}).get("start") == "file" else ""
        self.template = bool((new or {}).get("template"))
        # the type a project copy takes: (offer, sentence) -> a type or None; a suite replaces it
        self.ask_type = lambda offer, said: (lambda got: got[0] if got[1] else None)(QInputDialog.getInt(
            self, MAKE_COPY, COPY_TYPE_ASK.format(said=said), offer, 1, 2_147_483_647))
        self.opened_type = None            # the type its file holds
        self.saved = None                  # the table as its file holds it; None for a new one
        self.new_said, self.offered = "", None
        self.last_said = ""
        self._doing = None
        self._side = None
        self._was = (None, None)
        project = None
        if path:
            self.path = os.path.normpath(path)
            self.held.take(self.path)
            try:
                if os.path.getsize(self.path) > MAX_BYTES:
                    raise tt.TreasureError("over 1 MB: not a treasure table")
                tables, self.newline = tt.read_file(self.path)
                tab = tables[0]
                self._more = len(tables) - 1
            except Exception as exc:   # noqa: BLE001 - said, the tab not made
                self.refused = NOT_OPENED.format(file=os.path.basename(self.path), why=exc)
                tab, self._more = tt.WieldedTable(0), 0
            self.opened_type = tab.treasure_type
            self.saved = copy.deepcopy(tab)
            if self.projects is not None:
                project = self.projects.project_of(self.path)[0] or self.projects.current_project()
        else:
            tab, said = self._made(dict(new or {}))
            self._more = 0
            if self.projects is not None:
                want = (new or {}).get("project")
                project = self.projects.registry.find(want) if want else self.projects.current_project()
        self.table = tab
        self.project = project.name if project is not None else ""
        self.sel_row = tab.rows[0] if tab.kind == "wielded" and tab.rows else None
        self.history = history.History(copy.deepcopy, lambda a, b: _key(a) == _key(b), burst=BURST)
        self.history.start(self.table, saved=self.path is not None or self.read_only)
        self._build()
        self._build_rows()
        self._load_names()
        self._filling = True
        self.type_spin.setValue(max(0, tab.treasure_type))
        self._filling = False
        self._show()
        if self.refused:
            return
        history.claim_keys(self)
        unsaved = services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved,
                             files=self.held_files)
        fileact.offer(services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        fm = services.get("filemenu")
        if fm is not None:
            fm.set_source(tab_id, (self.whose[:1].upper() + self.whose[1:]) if self.whose else SOURCE_BASE) \
                if self.read_only else fm.set_source_project(tab_id, self.project)
        if self.projects is not None:
            if hasattr(self.projects, "listen"):
                self.projects.listen(self._names_changed)
                if self.read_only:
                    self.projects.listen(self._sync_copy)
            if hasattr(self.projects, "watch_scans"):
                self.projects.watch_scans(self._names_changed)
        self._sync_copy()
        if self.path is None:
            self.tell(said)
        elif self._more:
            self.tell(MORE_TABLES.format(file=os.path.basename(self.path), n=counted(self._more, "more table")))

    def _made(self, new):
        """(the new table, the line saying what it is): empty, a template's copy or Base ACE's, under the
        type the New window gave (none: 0, said)."""
        kind = new.get("kind") or TR.WIELDED
        start, src = new.get("start") or "empty", new.get("from")
        t = new.get("type")
        noun = NOUN[kind]
        tab, what = None, ""
        try:
            if start in ("template", "file", "copy") and src:
                if os.path.getsize(src) > MAX_BYTES:
                    raise tt.TreasureError("over 1 MB: not a treasure table")
                got, self.newline = tt.read_file(src)
                if got[0].kind != kind:
                    raise tt.TreasureError(WRONG_KIND.format(file=os.path.basename(src), got=NOUN[got[0].kind],
                                                             want=noun))
                tab, what = got[0], f"the template {os.path.basename(src)}"
                if start == "file":
                    what = f"{self.whose}'s {noun} {tab.treasure_type}"
                elif start == "copy":
                    what = f"the {noun} {tab.treasure_type} ({os.path.basename(src)})"
            elif start == "base" and src is not None:
                tab = tt.from_library(int(src), self.names) if kind == TR.WIELDED else base_death(int(src))
                what = f"Base ACE's {noun} {src}"
        except Exception as exc:   # noqa: BLE001 - the tab opens empty, saying why
            what = ""
            self.refused = NOT_OPENED.format(file=os.path.basename(str(src)), why=exc)
        if tab is None:
            tab = tt.WieldedTable(0, edited=True) if kind == TR.WIELDED else \
                tt.DeathTable(tt.DeathRow(last_modified=tt.now()))
        if what and new.get("read_only"):
            self.read_only = True
            self.new_said, self.offered = "", None
            if self.whose:
                return tab, FILE_SAID.format(whose=self.whose, noun=noun, t=tab.treasure_type)
            return tab, READ_ONLY_SAID.format(noun=noun, t=tab.treasure_type)
        said = new.get("said") or ""
        if t is None:
            t = 0
            said = (said + TR.NO_TYPE_BOX).strip()
        _renumber(tab, t)
        self.new_said, self.offered = said, t
        line = COPY_SAID.format(what=what, noun=noun, t=t) if what else NEW_SAID.format(noun=noun, t=t)
        return tab, (line + (" " + said if said else ""))

    # ---- the middle ----------------------------------------------------------------------------
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.banner = QFrame()            # Base ACE's, from the Library: read-only until copied
        self.banner.setFrameShape(QFrame.StyledPanel)
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(6, 4, 6, 4)
        self.banner_words = QLabel(FILE_BANNER.format(whose=self.whose) if self.whose else LIBRARY_BANNER)
        bold = self.banner_words.font()
        bold.setBold(True)
        self.banner_words.setFont(bold)
        bl.addWidget(self.banner_words, 1)
        self.banner_edit = QPushButton(EDIT_TEMPLATE)      # a template's: its own file as a tab
        self.banner_edit.setToolTip(EDIT_TEMPLATE_TIP)
        self.banner_edit.clicked.connect(lambda _c=False: self.edit_this_template())
        self.banner_edit.setVisible(self.template)
        bl.addWidget(self.banner_edit)
        self.banner_copy = QPushButton(MAKE_COPY)
        self.banner_copy.clicked.connect(lambda _c=False: self.make_project_copy())
        bl.addWidget(self.banner_copy)
        lay.addWidget(self.banner)
        head = QWidget()
        f = Flow(head)
        self.kind_label = QLabel("")
        self.kind_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        big = self.kind_label.font()
        big.setBold(True)
        self.kind_label.setFont(big)
        f.addWidget(self.kind_label)
        self.info_btn = TN.info_button(self)      # the New window's "i": what a wielded table and a death row are
        f.addWidget(self.info_btn)
        f.addWidget(QLabel("Treasure type"))
        self.type_spin = _spin(0, 2_147_483_647, "treasure_Type: the number a weenie's WieldedTreasureType or "
                               "DeathTreasureType names. Changing it renumbers the table")
        self.type_spin.valueChanged.connect(self._type_changed)
        f.addWidget(self.type_spin)
        self.use_btn = QPushButton(USE)
        self.use_btn.setToolTip("Point the weenie open in a weenie tab at this table: its "
                                "WieldedTreasureType (DID 32) or DeathTreasureType (DID 35). "
                                "Not saved there until you save it")
        self.use_btn.clicked.connect(self.use_on_weenie)
        f.addWidget(self.use_btn)
        # a stock table of the project's, "Edited on purpose" / "A problem again", one at a time, as the
        # Projects tab's Treasure page offered them
        self.meant_btn = QPushButton("")
        self.meant_btn.clicked.connect(lambda _c=False: self.meant_act is not None and self.meant_act.trigger())
        self.meant_btn.hide()
        self.meant_act = None
        f.addWidget(self.meant_btn)
        lay.addWidget(head)
        self.type_said = QLabel("")
        self.type_said.setWordWrap(True)
        self.type_said.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.type_said)
        if self.table.kind == "wielded":
            tree = self._table_tree()
            bar = self.tree_bar = self._tree_bar()
            lay.addWidget(bar)
            lay.addWidget(tree, 1)
            self.row_box = self._row_form()
            self.row_box.setTitle("")
            for label in (self.wcid_name, self.stack_given):   # the right pane is narrow: its words wrap
                label.setWordWrap(True)
            self.wcid_edit.setMinimumWidth(60)
            self.page = tree
        else:
            self.page = self._death_editor(beside=True)
            for box in self.page.findChildren(QGroupBox):       # its boxes as wide as what is in them
                form = box.layout()
                if isinstance(form, QFormLayout):
                    form.setFieldGrowthPolicy(QFormLayout.FieldsStayAtSizeHint)
            lay.addWidget(self.page, 1)
        self._lock()

    def _lock(self):
        """What edits greyed while read-only (the tree stays, to look through), the banner shown."""
        self.banner.setVisible(self.read_only)
        self.type_spin.setEnabled(not self.read_only)
        for w in ((self.tree_bar, self.row_box) if self.table.kind == "wielded" else (self.page,)):
            w.setEnabled(not self.read_only)

    def _fill_row(self):
        """The selected row's form, greyed while read-only whatever row is picked."""
        TreasurePanel._fill_row(self)
        if self.read_only:
            self.row_box.setEnabled(False)

    def _ro_save(self):
        """Why a read-only table saves nothing: Base ACE's, or the file's author's."""
        n = NOUN[self.table.kind]
        return FILE_SAVE.format(noun=n, whose=self.whose) if self.whose else READ_ONLY_SAVE.format(noun=n)

    def edit_this_template(self):
        """Edit this template, on a template from the Library: its own file opened as a tab of its own,
        editable (Save writes the template). The tab opened, or None."""
        if not (self.read_only and self.template and self.from_path) or self.opener is None:
            return None
        return self.opener(os.path.normpath(self.from_path))

    def holds_library(self, path):
        """Whether this is the read-only tab the Library opened for that item ("wielded treasure:5")."""
        return bool(self.read_only and path and path == self.library_path)

    def _sync_copy(self, _what=None):
        """Make project copy lit while there is a current project to copy into, else greyed saying why."""
        if self.closed or not self.read_only:
            return
        p = self.projects.current_project() if self.projects is not None else None
        self.banner_copy.setEnabled(p is not None)
        self.banner_copy.setToolTip(MAKE_COPY_TIP.format(noun=NOUN[self.table.kind], name=p.name) if p is not None
                                    else MAKE_COPY_NO_PROJECT)

    def make_project_copy(self):
        """A read-only table made the current project's own: the treasure type asked, filled with the next
        free one (as the New treasure table window offers it, `core.treasurerows.offer_type`), then
        editable and not saved. True when made."""
        if not self.read_only:
            return False
        p = self.projects.current_project() if self.projects is not None else None
        if p is None:
            self.tell(MAKE_COPY_NO_PROJECT)
            return False
        kind = self.table.kind
        offer, said = TR.offer_type(self.projects, kind)
        if offer is None:
            self.tell(said)
            return False
        t = self.ask_type(offer, said)
        if not t:
            self.tell(COPY_NOT_MADE)
            return False
        old = self.table.treasure_type
        self.read_only = False
        self.project, self.dropped = p.name, False
        _renumber(self.table, t)
        self.new_said, self.offered = said if t == offer else "", t
        self.history.start(self.table, saved=False)
        self._filling = True
        self.type_spin.setValue(t)
        self._filling = False
        self._lock()
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        self._show()
        self.tell(FILE_COPY.format(whose=self.whose, noun=NOUN[kind], old=old, t=t, project=self.project)
                  if self.whose else MADE_COPY.format(noun=NOUN[kind], old=old, t=t, project=self.project))
        self.whose = self.from_path = ""
        self.template = False
        return True

    @property
    def no_side(self):
        """A death row has nothing for the right pane: the window hides it while this tab is shown."""
        return self.table is not None and self.table.kind == "death"

    @property
    def dirty(self):
        if self.read_only:
            return False
        if self.path is None or self.saved is None:      # new, or being saved for the first time
            return not self.dropped
        return _key(self.table) != _key(self.saved)

    @dirty.setter
    def dirty(self, _value):
        pass                              # the panel's methods set it; here it is what Undo stands on

    def _show(self):
        """Everything that follows the table: the tree or the death form, the head, the dock."""
        if self.table.kind == "wielded":
            self._fill_tree()
            self._fill_row()
        else:
            self._fill_death()
        self._show_head()

    def _show_head(self):
        tab = self.table
        kind = KIND_WORDS[tab.kind]
        target, why = self.target()
        if self.read_only:
            self.kind_label.setText(FILE_HEAD.format(what=kind, t=tab.treasure_type, whose=self.whose) if self.whose
                                    else BASE_HEAD.format(what=kind, t=tab.treasure_type))
        elif self.path is None:
            self.kind_label.setText(WRITES.format(what=kind, file=os.path.basename(target),
                                                  folder=pathsay.said(os.path.dirname(target))) if target
                                    else NO_PROJECT.format(what=kind) if not self.project else why)
        elif target != self.path:
            self.kind_label.setText(WRITES_RENUMBERED.format(what=kind, old=os.path.basename(self.path),
                                                             file=os.path.basename(target)))
        else:
            self.kind_label.setText(WRITES_BACK.format(what=kind, file=os.path.basename(self.path)))
        self.kind_label.setToolTip(target or why)
        self._show_meant()
        t = tab.treasure_type
        self.type_said.setText(self.new_said if self.new_said and t == self.offered
                               else TR.type_line(self.projects, self.project, tab.kind, t))
        if getattr(self, "save_row", None) is not None:
            self._light_rows()
        now = (bool(self.unsaved_work()), self.tab_title())
        if now != self._was:
            self._was = now
            fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def _show_meant(self):
        """The one row the project can mark on this table: "Edited on purpose" while its type is a
        stock table's and a problem, "A problem again" once marked, neither otherwise (a table
        not saved yet, a read-only one, a type no stock table has)."""
        act = None if self.read_only or self.path is None else fileact.table_meant_row(
            self.services, self.path, self.say, self._show_head)
        self.meant_act = act
        self.meant_btn.setVisible(act is not None)
        if act is not None:
            self.meant_btn.setText(act.text())
            self.meant_btn.setToolTip(act.toolTip())

    def side(self):
        """The right pane: a wielded table's "Selected row"; a death row's nothing (`no_side`)."""
        if self.table.kind != "wielded":
            return None
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            self.side_pages = QTabWidget()      # its headings: a tool pane is lent one there
            self.side_pages.addTab(scrolling(self.row_box), HEADING)
            self.roll_page = RollPage(self)     # "Roll preview"
            self.side_pages.addTab(self.roll_page, ROLL_TITLE)
            v.addWidget(self.side_pages, 1)
        return self._side

    def set_creature(self, by):
        """A weenie's tab opened (or showed) this table through the hand-off (`core.handoff.send_open_treasure`,
        its References): the Roll preview shows that weenie from now on, the newest opener winning. No
        weenie: the Town Crier again."""
        self.creature_by = dict(by) if by else None
        page = getattr(self, "roll_page", None)
        if page is not None:
            page.creature_changed()

    # ---- the panel's methods, said as steps of Undo --------------------------------------------
    def say(self, text):
        self.status.setText(text)
        self.tell(text)

    def tell(self, text):
        """One line on the window's status bar (and Activity)."""
        self.last_said = text
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed:
            fm.say(self.tab_id, text)
        return text

    def _changed(self, refill=True):
        words, key = self._doing or ("Edit", None)
        self._doing = None
        self.history.record(self.table, words, key=key)
        if refill:
            self._show()
        else:
            self._show_head()

    def _step(self, words, fn, *args, key=None):
        if self.read_only:
            self.tell(self._ro_save())
            return None
        self._doing = (words, key)
        try:
            return fn(self, *args)
        finally:
            self._doing = None

    def _edit(self, attr, value):
        return self._step(STEP_WORDS.get(attr, attr), TreasurePanel._edit, attr, value, key=attr)

    def _death_edit(self, attr, value):
        words = STEP_WORDS.get(attr) or attr.replace("_", " ").capitalize()
        return self._step(words, TreasurePanel._death_edit, attr, value, key=attr)

    def _weenie_entered(self, text):
        return self._step("Weenie", TreasurePanel._weenie_entered, text)

    def add_item(self):
        return self._step("Add item", TreasurePanel.add_item)

    def add_by_slot(self, wcids, share):
        return self._step("Add by slot", TreasurePanel.add_by_slot, wcids, share)

    def add_set(self):
        return self._step("New set", TreasurePanel.add_set)

    def add_sub(self):
        return self._step("Add sub-item", TreasurePanel.add_sub)

    def remove_row(self):
        return self._step("Remove", TreasurePanel.remove_row)

    def move_row(self, step):
        return self._step("Up" if step < 0 else "Down", TreasurePanel.move_row, step)

    def move_set(self, step):
        return self._step("Set up" if step < 0 else "Set down", TreasurePanel.move_set, step)

    def split_evenly(self):
        return self._step("Split set evenly", TreasurePanel.split_evenly)

    def use_on_weenie(self):
        """"Use on the open weenie" (step 8, piece 3): the table's type set, unsaved, on the weenie tabs
        the shell offers (`core.handoff.send_use_on_weenies`): the one open, a window asking which when
        several (`core.usewindow`), a line when none. Without a shell to ask, the panel's own button."""
        if self.table is None:
            return ""
        handoff = self.services.get("handoff")
        if handoff is None or not hasattr(handoff, "send_use_on_weenies"):
            return super().use_on_weenie()
        t, wielded = self.table.treasure_type, self.table.kind == "wielded"
        what = f"{'wielded' if wielded else 'death'} treasure table {t}"
        got = handoff.send_use_on_weenies({"name": what, "kind": self.table.kind, "type": t,
                                           "rows": [("weenie_properties_d_i_d", WIELDED_DID if wielded else DEATH_DID, t)]})
        if got is None:
            return super().use_on_weenie()
        said = got["said"]
        if (self.dirty or self.path is None) and said != USE_CANCELLED:
            said += ". This table is not saved yet: the server needs it imported too"
        self.say(said)
        return said

    def _type_changed(self, value):
        if self._filling or self.table is None or self.closed:
            return
        if self.table.kind == "wielded":
            self.table.treasure_type = value
            self.table.edited = True
        else:
            self.table.row.treasure_type = value
            self._fill_death_text()
        self._doing = (STEP_WORDS["type"], "type")
        self._changed(refill=False)

    def _names_changed(self, _what=None):
        if self.closed:
            return
        if self._load_names():
            self._show()

    def rename_asked(self):
        """The Explorer's Rename…: the type box picked for typing, and what Save will do said."""
        self.type_spin.setFocus()
        self.type_spin.selectAll()
        return self.tell(RENAME_SAID)

    # ---- what the frame asks of a tab of one thing ---------------------------------------------
    def holds(self, path):
        return bool(path and self.path and norm(path) == norm(self.path))

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_title(self):
        if self.read_only and self.whose:
            return FILE_TITLE.format(what=KIND_WORDS[self.table.kind], t=self.table.treasure_type, whose=self.whose)
        if self.read_only:
            return BASE_TITLE.format(what=KIND_WORDS[self.table.kind], t=self.table.treasure_type)
        if self.path:
            stem = os.path.splitext(os.path.basename(self.path))[0]
            t, name = TR.split_name(stem)
            return f"{t} {name}".strip() if t is not None else stem
        return NEW_TITLE.format(noun=NOUN[self.table.kind], type=self.table.treasure_type)

    # ---- the bottom dock -----------------------------------------------------------------------
    def problems(self):
        """The Checks, and the type: inside another project's range a warning, outside its own a note."""
        tab = self.table
        out = []
        kind = KIND_WORDS[tab.kind]
        place = PLACE_TABLE.format(Kind=kind, t=tab.treasure_type)
        if tab.treasure_type <= 0:
            out.append(Problem(ERROR, TYPE_PROBLEM, place))
        others, outside = TR.range_words(self.projects, self.project, tab.kind, tab.treasure_type)
        if others:
            out.append(Problem(WARNING, RANGE_PROBLEM.format(t=tab.treasure_type, others=", ".join(others)), place))
        if outside:
            out.append(Problem(NOTE, OUTSIDE_PROBLEM.format(t=tab.treasure_type, name=self.project), place))
        for f in tt.check(tab, self.index_names):
            row = getattr(f, "row", None)
            where = id(row) if row is not None else None
            at = place
            if row is not None:
                name = row.label or self._name(row.wcid)
                at = f"{name} ({row.wcid})" if name else (f"WCID {row.wcid}" if row.wcid else tt.NO_WEENIE)
            out.append(Problem(LEVELS.get(f.level, NOTE), f.text, at, where))
        return out

    def go_to_problem(self, where):
        """A double click on a row's line in Problems: that row picked in the tree."""
        hit = getattr(self, "items_by_row", {}).get(where) if where is not None else None
        if hit is None:
            return False
        self.tree.setCurrentItem(hit[0])
        self.tree.scrollToItem(hit[0])
        return True

    def sql_preview(self):
        return tt.text_of(self.table, self.names)

    # ---- File and Edit -------------------------------------------------------------------------
    def _build_rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.heading_row = row(TR.TAB, heading=True)
        self.reload_row = row(fileact.RELOAD, self.reload)
        self.save_row = row(SAVE, self.save)
        self.save_as_row = row(SAVE_AS, self.save_as)
        self.template_row = row(AS_TEMPLATE, self.save_as_template)
        self.undo_row = row("Undo", self.undo)
        self.redo_row = row("Redo", self.redo)
        self.discard_row = row(fileact.DISCARD, self.discard)
        self._light_rows()

    def _light_rows(self):
        """Every row's tip as things stand; Save is never greyed."""
        n = NOUN[self.table.kind]
        target, why = self.target()
        self.save_row.setEnabled(not self.read_only)
        self.save_row.setToolTip(self._ro_save() if self.read_only else
                                 SAVE_TIP.format(noun=n, file=pathsay.said(target)) if target else
                                 why or NO_PROJECT.format(what=KIND_WORDS[self.table.kind]))
        self.save_as_row.setEnabled(not self.read_only)
        self.save_as_row.setToolTip(self._ro_save() if self.read_only else SAVE_AS_TIP.format(noun=n))
        self.template_row.setToolTip(TEMPLATE_TIP.format(noun=n))
        self.reload_row.setEnabled(bool(self.path))
        self.reload_row.setToolTip(RELOAD_TIP.format(noun=n, file=os.path.basename(self.path)) if self.path
                                   else RELOAD_NEW.format(noun=n))
        h = self.history
        self.undo_row.setEnabled(h.at > 0)
        self.undo_row.setToolTip(UNDO_TIP.format(words=h.undo_words()) if h.at > 0 else NO_UNDO.format(noun=n))
        can = h.redo_words() is not None
        self.redo_row.setEnabled(can)
        self.redo_row.setToolTip(REDO_TIP.format(words=h.redo_words()) if can else NO_REDO)
        self.discard_row.setEnabled(bool(self.path) and self.dirty)
        self.discard_row.setToolTip(NO_DISCARD_NEW.format(noun=n) if not self.path else
                                    DISCARD_TIP.format(noun=n) if self.dirty else NO_DISCARD.format(noun=n))

    def file_rows(self):
        """File on a Treasure table tab: New ▸, Save everything not saved, Export ▸; then under "Treasure
        table" Reload from disk, Save table (Ctrl+S, the top bar's), Save table as… (Ctrl+Shift+S) and
        Save as template…."""
        self._light_rows()
        return [(self.new_row, "new"), (self.save_all_row, "save_all"), self.export_row, None, self.heading_row,
                (self.reload_row, "reload"), (self.save_row, "save"), (self.save_as_row, "save_as"),
                self.template_row]

    def edit_rows(self):
        self._light_rows()
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), None, self.discard_row]

    # ---- Undo and Redo -------------------------------------------------------------------------
    def _take_state(self, tab):
        """A table from Undo, Redo, Discard or the file: shown, the row picked kept by its place."""
        at = None
        if self.sel_row is not None and self.table.kind == "wielded":
            at = next((i for i, r in enumerate(self.table.rows) if r is self.sel_row), None)
        self.table = tab
        rows = tab.rows if tab.kind == "wielded" else []
        self.sel_row = rows[at] if at is not None and at < len(rows) else (rows[0] if rows else None)
        self.sel_set = None
        self._filling = True
        self.type_spin.setValue(max(0, tab.treasure_type))
        self._filling = False
        self._show()

    def _restore(self, got, words):
        if got is None:
            return False
        self._take_state(got[0])
        self.tell(words.format(words=got[1]))
        return True

    def undo(self):
        if not self._restore(self.history.undo(), UNDONE):
            self.tell(NO_UNDO.format(noun=NOUN[self.table.kind]) + ".")

    def redo(self):
        if not self._restore(self.history.redo(), REDONE):
            self.tell(NO_REDO + ".")

    def discard(self):
        """Edit ▸ Discard changes…: the table as its file holds it (one step of Undo)."""
        if not self.path or not self.dirty:
            return False
        self._take_state(copy.deepcopy(self.saved))
        self.history.record(self.table, fileact.DISCARD.rstrip("…"))
        self._show_head()
        return True

    # ---- saving --------------------------------------------------------------------------------
    def _folder(self):
        if self.path:
            return os.path.dirname(self.path)
        p = self.projects.registry.find(self.project) if self.projects is not None and self.project else None
        return TR.folder_of(p, self.table.kind)

    def target(self):
        """(the file Save writes, "") or (None, why it cannot). A table renumbered goes to the new type's
        file beside its own."""
        tab = self.table
        if self.path:
            if tab.treasure_type == self.opened_type:
                return self.path, ""
            base = os.path.basename(self.path)
            t, rest = TR.split_name(os.path.splitext(base)[0])
            name = f"{tab.treasure_type:05d} {rest}.sql" if t is not None and rest else tt.file_name(tab, self.names)
            return os.path.join(os.path.dirname(self.path), name), ""
        folder = self._folder()
        if folder:
            return os.path.join(folder, tt.file_name(tab, self.names)), ""
        if not self.project:
            return None, ""
        return None, NO_FOLDER.format(name=self.project)

    def _gate_type(self, path):
        """(go ahead, words for the saved line): never a question on the tab; a type inside
        another project's range, or outside the project's own, said after the save."""
        t = self.table.treasure_type
        others, outside = TR.range_words(self.projects, self.project, self.table.kind, t)
        note = ""
        if others:
            note += f". Treasure type {t} is inside the treasure type range of {', '.join(others)}"
        if outside:
            note += f". Treasure type {t} is outside {self.project}'s treasure type ranges"
        return True, note

    def save(self):
        """Save: a new table straight into the project's folder, asking only before writing over a
        different file of that name; with no project, Save as…. True when written."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=self._ro_save()))
            return False
        if self._type_missing():
            return False
        target, why = self.target()
        if target is None:
            if why:
                self.tell(NOT_SAVED.format(why=why))
                return False
            return self.save_as()
        if target == self.path and not self.dirty:
            self.tell(NOTHING_SAVED.format(file=os.path.basename(target), noun=NOUN[self.table.kind]))
            return False
        if target != self.path and os.path.exists(target):
            if not self.ask_yes(OVER_ASK.format(file=os.path.basename(target), noun=NOUN[self.table.kind],
                                                folder=pathsay.said(os.path.dirname(target)))):
                self.tell(NOT_WRITTEN)
                return False
        return self._write(target)

    def save_as(self):
        """Save table as…: always asks, the file filled in. True when written."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=self._ro_save()))
            return False
        if self._type_missing():
            return False
        target, _why = self.target()
        suggested = target or os.path.join(settings.load_value(K + "folder", "") or "",
                                           tt.file_name(self.table, self.names))
        made = []
        if target and not os.path.isdir(os.path.dirname(target)):
            made = projectfolders.make_for_dialog(os.path.dirname(target))
        try:
            path = self.pick_save(suggested)
        finally:
            projectfolders.unmake(made)            # only ever an empty folder; a save makes it again
        if not path:
            self.tell(NOT_WRITTEN)
            return False
        if "_" in os.path.basename(path):
            self.tell(NOT_SAVED.format(why=UNDERSCORE))
            return False
        return self._write(os.path.normpath(path))

    def ask_disk_changed(self, path):
        """The question before Save goes over the table's file changed on disk (a test answers in its place)."""
        return saveasks.ask_changed(self, path, "this table", reload=True)

    def _write(self, path):
        """The panel's `save_to` (the SQL, the line ends the file had, the scans told, the line with the
        steps to the server), then this tab's file, Undo's saved mark and the old file's words."""
        if not saveasks.may_go_over(self.held, path, self.ask_disk_changed, lambda: self.reload(asked=True), self.tell):
            return False
        made = []
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            made = [folder]
            try:
                projectfolders.make_folder(folder)
            except OSError as exc:
                self.tell(NOT_SAVED.format(why=f"{folder} could not be made ({exc.strerror or exc})"))
                return False
        was, old_type = self.path, self.opened_type
        if not self.save_to(path):
            projectfolders.unmake(made)
            return False
        renumbered = (was is not None and norm(was) != norm(path) and os.path.exists(was)
                      and old_type != self.table.treasure_type)
        self.path, self.opened_type = path, self.table.treasure_type
        self.held.take(path)
        self.saved = copy.deepcopy(self.table)
        self.dropped = False
        self.new_said = ""
        self.history.mark_saved()
        self._show_head()
        if renumbered:
            self.tell(self.last_said + OLD_LEFT.format(old=os.path.basename(was), t=old_type))
        return True

    def reload(self, asked=False):
        """File ▸ Reload from disk: the table read again, asking first when it has changes not saved."""
        if not self.path:
            return False
        if self.dirty and not asked and not fileact.may_reload(self, f"Table {self.table.treasure_type}"):
            return False
        self.held.take(self.path)
        try:
            tables, self.newline = tt.read_file(self.path)
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            self.tell(NOT_OPENED.format(file=os.path.basename(self.path), why=exc))
            return False
        self.opened_type = tables[0].treasure_type
        self.saved = copy.deepcopy(tables[0])
        self._take_state(tables[0])
        self.history.start(self.table)
        self._show_head()
        self.tell(RELOADED.format(file=os.path.basename(self.path)))
        return True

    def take_preview(self, path):
        """The Explorer's preview tab given the project's next treasure table clicked: read as a tab opened on it reads it, shown as Reload shows
        it (`_take_state`), its Undo begun again as saved, its project the new file's, the first row picked
        and every scroll at its start (`core.freshview`) as a freshly built tab has them. True when it took
        it; False, with nothing changed, when this is not a project's table shown editable with no change,
        the file does not read, or it holds the other kind of table (a wielded table's tab is laid out for
        wielded rows, a death table's for its form, once, as it is built)."""
        if not isinstance(path, str):
            return False
        path = os.path.normpath(path)
        if (self.read_only or self.whose or self.template or not self.path or self.dirty or self.closed
                or self.refused or norm(path) == norm(self.path)):
            return False
        try:
            if os.path.getsize(path) > MAX_BYTES:
                return False
            tables, newline = tt.read_file(path)
        except Exception:   # noqa: BLE001 - not taken: the shell opens a tab, which says why
            return False
        tab = tables[0]
        if tab.kind != self.table.kind:
            return False
        self.path, self.newline, self._more = path, newline, len(tables) - 1
        self.held.take(path)
        self.opened_type, self.saved, self.dropped = tab.treasure_type, copy.deepcopy(tab), False
        self.new_said, self.offered, self._doing = "", None, None
        if self.projects is not None:
            p = self.projects.project_of(path)[0] or self.projects.current_project()
            self.project = p.name if p is not None else ""
        self.sel_row = None                   # the new table's first row picked, as a fresh tab picks it
        if self._side is not None:
            self.side_pages.setCurrentIndex(0)    # the right pane on its first heading, as made
        self.history.start(tab, saved=True)
        freshview.reset([self, self._side])
        self._take_state(tab)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        if self._more:
            self.tell(MORE_TABLES.format(file=os.path.basename(path), n=counted(self._more, "more table")))
        return True

    # ---- the window closing --------------------------------------------------------------------
    def unsaved_work(self):
        if self.closed or not self.dirty:
            return []
        return [f"the {NOUN[self.table.kind]} {self.table.treasure_type}"
                + (f" ({os.path.basename(self.path)})" if self.path else " (new)")]

    def held_files(self):
        return [self.path] if self.path and self.dirty and not self.closed else []

    def save_unsaved(self):
        if not self.unsaved_work() or self.save():
            return []
        return [f"the {NOUN[self.table.kind]} {self.table.treasure_type}: {self.last_said}"]

    def discard_unsaved(self):
        if self.path:
            self.table = copy.deepcopy(self.saved)
            self.history.start(self.table)
        else:
            self.dropped = True

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go, its small window closed."""
        self.closed = True
        self.history.end()
        history.let_go(self)
        if self.slot_picker is not None:
            self.slot_picker.close()


def build(services, path, tab_id, opener=None, new=None):
    tab = TableTab(services, path, tab_id, opener, new)
    app = QApplication.instance()
    if app is not None and tab.slot_picker is not None:
        app.aboutToQuit.connect(tab.slot_picker.close)
    return tab
