"""A Recipe tab: one recipe of the project in a tab of the window's middle (step 9 of the window's rebuild,
piece 1, drawn, "yes", and his drawing of Dec 4, "looks good").

The Recipes panel offers it as its middle part "Recipe" (`meta.py`, `core.panes.MIDDLE`): a double click on
a row of Explorer ▸ Recipes (`core/recipe/reciperows.py`) opens the file as a tab, or shows the tab already open on
it (`holds`); + New ▸ Recipe… asks in the New recipe window (`core/recipe/recipenew.py`) and opens a new one
(`new`). Step 14 took out the whole panel and its row in the panel list.

**It is the form of `RecipePanel`** (`view.py`, the form's half only), which `RecipeTab` subclasses without
running its `__init__`: the Recipe page's form, the Requirements and Modifications tables,
the Cook Book editor, every edit, the checks and the SQL written are its methods. What differs
is here: where the pieces stand, saving, Undo and Redo, the dock, the right pane and the status line.

**The middle** ("Recipe builder"): at its head the recipe's name (what a success makes, as ACE-World names
the file) with "Recipe ID · Skill · Difficulty" under it; the flow in a framed row, Crafting item → Used on
→ Success makes, each with its 56 px icon (from the dat, as the weenie tab's; a square with no dat) and its
name (`core.recipe.recipenew.ItemFlow`); a bar of four tabs, Recipe, Requirements, Modifications and SQL; then the
form only. A recipe opened read-only (Base ACE's, `new["read_only"]`; reached from the Library,
step 13) shows a banner saying it is read-only until it is copied into the project, with "Make project
copy". A file from the Library's Other projects or Templates (pieces 3 and 5, `new["start"] == "file"`) is
the same under "Read-only: from <whose>"; a template's keeps its id when copied, and another project's asks
its id, the current project's next free one offered (`next_id`, as the New recipe window offers it; his
"your pick", Dec 5, (d)); a template's banner has Edit this template, opening its own file as a tab
(`edit_this_template`).

**The right pane**: what a success makes, its icon; the recipe's fields in short; Open crafting item and
Open target item (each that weenie as a weenie tab, through the frame's `weenie_opener`, the one a weenie
tab's References uses; greyed with a tip while the item is not chosen or is in neither the project nor
Base ACE), and Make project copy on a read-only recipe.

**The bottom dock**: SQL Preview is what Save writes; Problems the Checks (`core/recipe/rules.py`), and a
recipe id inside another project's range (a warning) or outside its own (a note), never a question on the
tab. Status lines go to the status bar.

**Saving** (the four rules): no Save button of its own: the top bar's Save and File's rows (Save recipe,
Save recipe as…, Save as template…, Reload from disk). Save never asks unless it would go over a file that
is not this recipe's, then one question naming it; with nothing changed it writes nothing and says so. A
new recipe goes straight into the project's recipes folder as ACE-World names it ("00323 Arrow.sql",
`core.recipe.files.default_file_name`); with no project it asks once where (Save recipe as…). Save
recipe as… always asks, the file filled in, and asks once more before going over another file. After a
save one status line says what was written and where. Save is never greyed on something editable.

**Rename…** (the Explorer's): the Recipe ID box picked; a recipe whose id is changed is saved as the new
id's file beside the old one, which is left as it is, the saved line saying so.

**Undo and Redo** (`core.history.History`, 200 steps): a state is the recipe; a burst of typing in one box
is one step. Modified is whether the recipe differs from its file (a new one always is).

the Cook Book editor (more than one crafting item, many targets) as the last section of
the Recipe page, since his four tabs have no page for it; the tab's title ("323 Arrow" as the Explorer reads
it, "New recipe 9001" for one not saved, "323 Arrow (Base ACE)" read-only); the step words of Undo; the
right pane's short fields; Make project copy keeping the recipe's own id (it becomes the project's
replacement of Base ACE's recipe, as a Base ACE weenie sent to Outline keeps its WCID).
"""
import copy
import dataclasses
import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QInputDialog, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget)

from core import fileact, freshview, history, pathsay, projectfolders, saveasks, sqlcolour
from core.recipe import recipestock
from core.recipe import recipenew as RN
from core.recipe import reciperows as RR
from core.fileact import FileRow
from core.iconpics import IconPictures
from core.problems import ERROR, NOTE, WARNING, Problem
from core.projects import norm, recipe_id_warning
from core.recipe import library, rules
from core.recipe.files import default_file_name, description
from core.recipe.model import new_recipe
from core.recipe import cook
from core.recipe.sqlread import RecipeError, SqlParseError, parse_file
from core.recipe.recipewidgets import NameIndex
from core.roomy import Pages, scrolling
from core.weenie import backslash

from .cookbook import CookTab
from .view import AS_TEMPLATE, COOK_TAB, MODS_TAB, REFRESH_MS, SAVE, SAVE_AS, RecipePanel, ask

TAB_WORDS = ("Recipe", "Requirements", MODS_TAB, "SQL")
HEADING = "Recipe"
NEW_TITLE = "New recipe {id}"
BASE_TITLE = "{title} (Base ACE)"
SUB = "Recipe ID {id} · {skill} · Difficulty {difficulty}"
NEW_WORDS, EXPORT_WORDS, SAVE_ALL_WORDS = "New ▸", "Export ▸", "Save everything not saved"
NEW_TIP = "New: a weenie, an NPC, a recipe, a quest, a treasure table, an EmoteScript file or a project (+ New's rows)"
EXPORT_TIP = "Export ▸ has nothing in it yet"
SAVE_TIP = "Write this recipe to {file}"
SAVE_AS_TIP = "Write this recipe into a file you choose; this tab then holds that file"
TEMPLATE_TIP = "Save a copy of this recipe into your templates folder. The one open is not changed."
RELOAD_TIP, RELOAD_NEW = "Read this recipe again from {file}", "A new recipe has no file to read again"
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the recipe is as it was opened or last read from its file"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
DISCARD_TIP = "Put the recipe back as its file holds it; the file is not touched"
NO_DISCARD = "Nothing to discard: the recipe is as its file holds it"
NO_DISCARD_NEW = "A new recipe has no file to go back to: close the tab to drop it"
BURST = 2.0
# saving
NO_FOLDER = "Save cannot write it: the project {name} has no folder. Project ▸ Project folders ▸ Assign to current project… gives it one"
NO_PROJECT_SAVE = "A new recipe and no project: Save asks where to put it"
NOT_SAVED = "Not saved: {why}"
NOTHING_SAVED = "Nothing to save: {file} holds this recipe as it is."
OVER_ASK = ("{file} is already in {folder}, and it is not this recipe's file.\n\nSave over it? What it holds is "
            "replaced by this recipe.")
NOT_WRITTEN = "Nothing was written."
UNDERSCORE = "a file name may have spaces, never underscores"
SAVED = "Saved {file} in {folder}."
OLD_LEFT = " {old} is still there, holding recipe {id}: Explorer ▸ its right click ▸ Delete sends it to the bin."
IN_BASE = "{folder} is the Base ACE folder, which is ACE's own and only read: save in a project folder"
READ_ONLY_SAVE = "this recipe is read-only: Make project copy first"
NOT_OPENED = "{file} could not be opened: {why}"
RELOADED = "Read {file} again from disk."
RENAME_SAID = ("Type the new recipe id: Save writes the recipe as the new id's file, and the old file stays until "
               "you delete it.")
COPY_SAID = "A copy of {what}, as new recipe {id}, not saved."
NEW_SAID = "A new recipe {id}, not saved."
READ_ONLY_SAID = "Base ACE's recipe {id}, read-only until it is copied into {project}."
BANNER = "Base ACE's recipe {id} is read-only until it is copied into {project}."
MADE_COPY = "A project copy of Base ACE's recipe {id}, not saved: Save writes it into {project}'s recipes folder."
A_PROJECT = "a project (pick one with the Project picker on the top bar)"
# a file from the Library's Other projects or Templates (step 13, pieces 3 and 5): read-only the same way
FILE_SAID = "{whose}'s recipe {id}, read-only until it is copied into {project}."
FILE_BANNER = "Read-only: from {whose}: recipe {id}, until it is copied into {project}."
FILE_COPY = "A project copy of {whose}'s recipe {id}, not saved: Save writes it into {project}'s recipes folder."
COPY_ID_ASK = "{said}\n\nRecipe id of the project copy:"
COPY_NOT_MADE = "No project copy made."
EDIT_TEMPLATE = "Edit this template"
EDIT_TEMPLATE_TIP = "Open the template's own file as a tab, to edit the template itself"
MAKE_COPY = "Make project copy"
SOURCE_BASE = "Base ACE"           # the top bar's Source on a read-only recipe (the Library's, step 13)
MAKE_COPY_TIP = ("Make this recipe the project's own, under the same id: editable, and Save writes it into the "
                 "project's recipes folder, where it replaces Base ACE's on the server")
OPEN_SOURCE, OPEN_TARGET = "Open crafting item", "Open target item"
OPEN_TIP = "Open {words} as a weenie tab"
NOT_CHOSEN = "No {what} is chosen yet: \"Cook Book\" on the Recipe page picks it"
NOT_FOUND = "{wcid} is in neither the project's weenies nor Base ACE's"
NO_OPENER = "No weenie tabs in this window to open it in."
RANGE_PROBLEM = "Recipe id {id} is inside the recipe id range of {others}: Save writes it all the same."
OUTSIDE_PROBLEM = "Recipe id {id} is outside {name}'s recipe id ranges."
LEVELS = {rules.ERROR: ERROR, rules.WARNING: WARNING, rules.NOTE: NOTE}
SHORT = ("Recipe ID", "Skill", "Difficulty", "Success makes", "Fail makes", "Works on", "Requirements",
         "Modification groups", "File")


def _key(rf):
    """What makes two states of a recipe the same (its file's place aside)."""
    return dataclasses.astuple(dataclasses.replace(rf, path=None))


class _Status:
    """The panel's methods say their last line to `status`: here it is the window's status bar."""

    def __init__(self, tab):
        self.tab, self.last = tab, ""

    def setText(self, text):
        self.last = text
        self.tab.tell(text)

    def text(self):
        return self.last


class _Library:
    """The panel's Library page, as far as its methods ask it: the stock recipes in hand."""

    def __init__(self, stock):
        self.stock = stock

    @property
    def lib(self):
        return self.stock.lib

    def stop(self):
        pass


class RecipeTab(RecipePanel):
    dock_changed = Signal()               # its problems or its SQL may have changed (the bottom dock)
    weenie_opener = None                  # (path, base): a weenie tab; lent by the frame

    def __init__(self, services, path, tab_id, opener=None, new=None):
        QWidget.__init__(self)            # the panel's own __init__ builds its Library side: not here
        self.services = services = services or {}
        self.tab_id, self.opener = tab_id, opener
        self.lk = services.get("lookups")
        self.names = self.lk.weenie_names if self.lk is not None and getattr(self.lk, "loaded", True) else {}
        self.name_index = NameIndex(self.names)
        self.projects = services.get("projects")
        self.rf, self.path, self._let_go, self.from_stock = None, None, False, False
        self.held = saveasks.Held()    # the file as this tab last read or wrote it
        self.stock_id = None              # the id of the Base ACE recipe this one is a copy of (`_made`)
        self.folder, self._scan, self._scanned, self._scanned_folder = "", None, None, None
        self._skipped, self._index, self._facts, self._facts_thread = [], None, {}, None
        self._retired = []                # facts threads of a recipe shown before (`take_preview`), until closed
        self._loading, self.fields, self.id_note, self._gated, self._note = False, {}, "", None, ""
        self.status = _Status(self)
        self.stock = recipestock.shared(services.get("baseace"))
        self.library = _Library(self.stock)
        self.templates = type("T", (), {"refresh": staticmethod(lambda: None)})()
        self.confirm = lambda title, text: ask(self, title, text)
        # the id a copy of another project's recipe takes: (offer, sentence) -> an id or None; a suite replaces it
        self.ask_id = lambda offer, said: (lambda got: got[0] if got[1] else None)(QInputDialog.getInt(
            self, MAKE_COPY, COPY_ID_ASK.format(said=said), offer, 1, 2_147_483_647))
        self._confirm_own = self.confirm
        self.alert = lambda title, text: None    # said on the status bar instead (`status`)
        self.ask_yes = lambda text: QMessageBox.question(self, HEADING, text) == QMessageBox.Yes
        self.pick_save = lambda suggested: QFileDialog.getSaveFileName(self, SAVE_AS, suggested, "Recipe SQL (*.sql)")[0]
        self.confirm_reload = None        # `core.fileact.may_reload`'s stand-in, for a suite
        self.closed, self.refused, self.dropped, self.read_only = False, "", False, False
        new_ = dict(new or {})
        self.library_path = new_.get("library") or ""
        self.whose = new_.get("whose") or ""          # a file's from the Library: whose it is ("project MyProject")
        self.from_path = new_.get("from") if new_.get("start") == "file" else ""
        self.template = bool(new_.get("template"))
        self.opened_id, self.saved, self.new_said, self.offered = None, None, "", None
        self.last_said, self._doing, self._side, self._was = "", None, None, (None, None)
        project = None
        said = ""
        if path:
            self.path = os.path.normpath(path)
            self.held.take(self.path)
            try:
                rf = parse_file(self.path)
            except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError) as exc:
                self.refused = NOT_OPENED.format(file=os.path.basename(self.path), why=exc)
                rf = new_recipe(0)
            self.saved = copy.deepcopy(rf)
            if self.projects is not None:
                project = self.projects.project_of(self.path)[0] or self.projects.current_project()
        else:
            if self.projects is not None:
                want = (new or {}).get("project")
                project = self.projects.registry.find(want) if want else self.projects.current_project()
            self.project = project.name if project is not None else ""
            rf, said = self._made(dict(new or {}))
        self.rf = rf
        self.opened_id = rf.recipe_id
        self.project = project.name if project is not None else ""
        self.history = history.History(copy.deepcopy, lambda a, b: _key(a) == _key(b), burst=BURST)
        self.history.start(self.rf, saved=self.path is not None)
        self.pictures = IconPictures(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._refresh)
        self._build()
        self._build_rows()
        self._load_all()
        self._refresh()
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
        self.stock.arrived.connect(self.library_arrived)
        self.stock.ask()
        folder = os.path.dirname(self.path) if self.path else self._folder()
        if folder and os.path.isdir(folder):
            self.scan(folder)               # the checks across files: ids and pairs used twice
        if said:
            self.tell(said)

    def _made(self, new):
        """(the new recipe, the line saying what it is): empty, a template's or Base ACE's copy under the id
        the New window gave, its three items as chosen there; or Base ACE's own, read-only."""
        start, src, rid = new.get("start") or "empty", new.get("from"), new.get("id")
        rf, what = None, ""
        try:
            if start in ("template", "file", "copy") and src:
                rf = parse_file(src)
                if rf.recipe is None:
                    raise RecipeError("it only deletes a recipe")
                rf.path = None
                what = (f"the template {os.path.basename(src)}" if start == "template"
                        else f"recipe {rf.recipe_id} ({os.path.basename(src)})" if start == "copy"
                        else f"{self.whose}'s recipe")
            elif start == "base" and src is not None:
                entry = self._stock_entry(int(src))
                if entry is None:
                    raise RecipeError(f"Base ACE has no recipe {src}")
                rf = library.open_whole(entry)
                self.stock_id = int(src)
                what = f"Base ACE's recipe {src}"
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError) as exc:
            self.refused = NOT_OPENED.format(file=os.path.basename(str(src)), why=exc)
            rf = None
        if rf is not None and new.get("read_only"):
            self.read_only = True
            if self.whose:
                return rf, FILE_SAID.format(whose=self.whose, id=rf.recipe_id, project=self._project_words())
            return rf, READ_ONLY_SAID.format(id=rf.recipe_id, project=self._project_words())
        if rf is None:
            rf = new_recipe(rid or 0)
        if rid is not None:
            rf.recipe.id = rid
        self._take_items(rf, new.get("source"), new.get("target"), new.get("made"))
        said = new.get("said") or ""
        self.new_said, self.offered = said, rf.recipe_id
        line = (COPY_SAID.format(what=what, id=rf.recipe_id) if what
                else NEW_SAID.format(id=rf.recipe_id))
        return rf, line + (" " + said if said else "")

    @staticmethod
    def _take_items(rf, source, target, made):
        """The three items of the New window on the recipe: what a success makes, and the cook book's first
        pair (a copy's first crafting item and its first target changed to those chosen)."""
        if made and made != rf.recipe.success_wcid:
            rf.recipe.success_wcid = made
            rf.recipe.success_amount = rf.recipe.success_amount or 1
        first = cook.sources(rf)
        if first and source and source != first[0]:
            cook.change_source(rf, first[0], source)
        first = cook.sources(rf)
        if first:
            ts = cook.targets_of(rf, first[0])
            if target and ts and target != ts[0] and target not in ts:
                row = next(c for c in rf.cook if c.source == first[0] and c.target == ts[0])
                row.target = target
            elif target and not ts:
                cook.add_targets(rf, [first[0]], [target])
        elif source and target:
            cook.add_targets(rf, [source], [target])

    def _stock_entry(self, rid):
        """Base ACE's recipe `rid`, or None. The stock is read now when nothing has read it yet: the tab asked
        for it only once it was made, so a Base ACE recipe opened first was refused, every time, as "Base ACE
        has no recipe"."""
        lib = self.stock.lib if self.stock.lib is not None else self.stock.read_now()
        return next((e for e in lib.entries if e.id == rid), None) if lib is not None else None

    def _project_words(self):
        return f"project {self.project}" if self.project else A_PROJECT

    # ---- the middle ----------------------------------------------------------------------------
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.banner = QFrame()
        self.banner.setFrameShape(QFrame.StyledPanel)
        bl = QHBoxLayout(self.banner)
        self.banner_words = QLabel("")
        self.banner_words.setWordWrap(True)
        self.banner_copy = QPushButton(MAKE_COPY)
        self.banner_copy.setToolTip(MAKE_COPY_TIP)
        self.banner_copy.clicked.connect(lambda _c=False: self.make_project_copy())
        self.banner_edit = QPushButton(EDIT_TEMPLATE)      # a template's: its own file as a tab
        self.banner_edit.setToolTip(EDIT_TEMPLATE_TIP)
        self.banner_edit.clicked.connect(lambda _c=False: self.edit_this_template())
        self.banner_edit.setVisible(self.template)
        bl.addWidget(self.banner_words, 1)
        bl.addWidget(self.banner_edit)
        bl.addWidget(self.banner_copy)
        lay.addWidget(self.banner)
        self.name_label = QLabel("")
        self.name_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        big = self.name_label.font()
        big.setBold(True)
        big.setPointSizeF(big.pointSizeF() * 1.25)
        self.name_label.setFont(big)
        lay.addWidget(self.name_label)
        self.sub_label = QLabel("")
        self.sub_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.sub_label)
        self.flow = RN.ItemFlow(self.pictures)
        lay.addWidget(self.flow)
        self.tabs = Pages()
        self.cook_tab = CookTab(self)
        self._build_recipe_tab()
        self.recipe_page = self.tabs.widget(0)
        box = QGroupBox(COOK_TAB)            # the Cook Book editor: a section of the Recipe page
        QVBoxLayout(box).addWidget(self.cook_tab)
        self.cook_box = box
        self.recipe_box.layout().addWidget(box)           # after the form
        self.pair_label.hide()
        self.pair_button.parentWidget().hide()
        self._build_requirements_tab()
        self._build_groups_tab()
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.preview.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        sqlcolour.attach(self.preview)
        self.tabs.addTab(self.preview, TAB_WORDS[3])
        lay.addWidget(self.tabs, 1)

    def tab_words(self):
        return [self.tabs.tabText(i) for i in range(self.tabs.count())]

    def _show_head(self):
        rf = self.rf
        r = rf.recipe
        name = description(rf, self.names) if r is not None else None
        self.name_label.setText(name or f"Recipe {rf.recipe_id}")
        if r is not None:
            self.sub_label.setText(SUB.format(id=r.id, skill=library.skill_name(r.skill),
                                              difficulty=library.TINKER if r.salvage_type else r.difficulty))
        else:
            self.sub_label.setText(f"Recipe ID {rf.recipe_id} · deletes the recipe")
        target, why = self.target()
        self.name_label.setToolTip(pathsay.said(target) if target else why)
        self.banner.setVisible(self.read_only)
        self.banner_words.setText(FILE_BANNER.format(whose=self.whose, id=rf.recipe_id, project=self._project_words())
                                  if self.whose else BANNER.format(id=rf.recipe_id, project=self._project_words()))
        src, tgt = self.items()
        made = r.success_wcid if r is not None else 0
        for slot, w in ((RN.SOURCE, src), (RN.TARGET, tgt), (RN.MADE, made)):
            words = RN.item_words(w, self.names, self.projects, slot)
            if slot == RN.TARGET and w:
                more = len(rf.cook) - 1
                words += f" (+{more} more)" if more > 0 else ""
            self.flow.tiles[slot].set_item(w, words, RN.icon_did(w, self.projects) if w else None)
        self._show_side()
        if getattr(self, "save_row", None) is not None:
            self._light_rows()
        now = (bool(self.unsaved_work()), self.tab_title())
        if now != self._was:
            self._was = now
            fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def items(self):
        """(the first crafting item, the first item it is used on), 0 where none."""
        srcs = cook.sources(self.rf) if self.rf is not None else []
        if not srcs:
            return 0, 0
        ts = cook.targets_of(self.rf, srcs[0])
        return srcs[0], (ts[0] if ts else 0)

    # ---- the right pane --------------------------------------------------------------------------
    def side(self):
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            self.side_pages = QTabWidget()          # its headings: a tool pane is lent one there
            page = QWidget()
            pv = QVBoxLayout(page)
            self.side_icon = RN.ItemTile(RN.MADE, self.pictures)
            pv.addWidget(self.side_icon, 0, Qt.AlignHCenter)
            form = QFormLayout()
            form.setRowWrapPolicy(QFormLayout.WrapLongRows)
            self.side_fields = {}
            for words in SHORT:
                lab = QLabel("")
                lab.setWordWrap(True)
                lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
                self.side_fields[words] = lab
                form.addRow(words, lab)
            pv.addLayout(form)
            self.open_source = QPushButton(OPEN_SOURCE)
            self.open_source.clicked.connect(lambda _c=False: self.open_item(RN.SOURCE))
            self.open_target = QPushButton(OPEN_TARGET)
            self.open_target.clicked.connect(lambda _c=False: self.open_item(RN.TARGET))
            self.side_copy = QPushButton(MAKE_COPY)
            self.side_copy.setToolTip(MAKE_COPY_TIP)
            self.side_copy.clicked.connect(lambda _c=False: self.make_project_copy())
            for b in (self.open_source, self.open_target, self.side_copy):
                pv.addWidget(b)
            pv.addStretch(1)
            self.side_pages.addTab(scrolling(page), HEADING)
            v.addWidget(self.side_pages, 1)
            self._show_side()
        return self._side

    def _show_side(self):
        if self._side is None:
            return
        rf, r = self.rf, self.rf.recipe
        made = r.success_wcid if r is not None else 0
        self.side_icon.set_item(made, RN.item_words(made, self.names, self.projects, RN.MADE),
                                RN.icon_did(made, self.projects) if made else None)
        f = self.side_fields
        f["Recipe ID"].setText(str(rf.recipe_id))
        if r is not None:
            f["Skill"].setText(library.skill_name(r.skill))
            f["Difficulty"].setText(library.TINKER if r.salvage_type else str(r.difficulty))
            f["Success makes"].setText(RN.item_words(r.success_wcid, self.names, self.projects, RN.MADE)
                                       + (f" x{r.success_amount}" if r.success_wcid and r.success_amount != 1 else ""))
            f["Fail makes"].setText(RN.item_words(r.fail_wcid, self.names, self.projects, RN.MADE))
            f["Requirements"].setText(str(len(r.requirements)))
            f["Modification groups"].setText(str(len(r.groups)))
        n = len(rf.cook)
        f["Works on"].setText(f"{n:,} pair{'s' if n != 1 else ''}, {len(cook.sources(rf))} crafting item"
                              f"{'s' if len(cook.sources(rf)) != 1 else ''}")
        f["File"].setText(os.path.basename(self.path) if self.path else "not saved yet")
        src, tgt = self.items()
        for button, w, what in ((self.open_source, src, "crafting item"), (self.open_target, tgt, "target item")):
            path, base, why = self._where(w, what)
            button.setEnabled(not why)
            button.setToolTip(why or OPEN_TIP.format(words=RN.item_words(w, self.names, self.projects)))
        self.side_copy.setVisible(self.read_only)

    def _where(self, wcid, what):
        """(the weenie's file, its Base ACE WCID, why it cannot be opened)."""
        if not wcid:
            return None, None, NOT_CHOSEN.format(what=what)
        path = RN.weenie_path(wcid, self.projects)
        if path:
            return path, None, ""
        if RN.in_base(wcid):
            return None, wcid, ""
        return None, None, NOT_FOUND.format(wcid=wcid)

    def open_item(self, slot):
        """Open crafting item / Open target item: that weenie as a weenie tab (the frame's). Its tab id, or
        None with the line saying why."""
        src, tgt = self.items()
        wcid = src if slot == RN.SOURCE else tgt
        path, base, why = self._where(wcid, "crafting item" if slot == RN.SOURCE else "target item")
        if why:
            self.tell(why + ".")
            return None
        if self.weenie_opener is None:
            self.tell(NO_OPENER)
            return None
        return self.weenie_opener(path or "", base)

    # ---- the panel's methods, said as steps of Undo ----------------------------------------------
    def tell(self, text):
        """One line on the window's status bar (and Activity)."""
        self.last_said = text
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed:
            fm.say(self.tab_id, text)
        return text

    @property
    def dirty(self):
        if self.read_only:
            return False
        if self.path is None or self.saved is None:      # new, or being saved for the first time
            return not self.dropped
        return _key(self.rf) != _key(self.saved)

    @dirty.setter
    def dirty(self, _value):
        pass                              # the panel's methods set it; here it is what Undo stands on

    def _set(self, attr, value):
        self._doing = (attr.replace("_", " ").capitalize(), attr)
        return RecipePanel._set(self, attr, value)

    def _set_id(self, value):
        self._doing = ("Recipe ID", "id")
        return RecipePanel._set_id(self, value)

    def changed(self):
        """Something was edited: one step of Undo (a burst of typing in one box one step), the head and
        the dock at once, the preview and the checks a moment after the last key."""
        if self._loading or self.rf is None or self.closed:
            return
        words, key = self._doing or ("Edit", None)
        self._doing = None
        self.history.record(self.rf, words, key=key)
        self._timer.start(REFRESH_MS)
        self._show_head()

    def _load_all(self):
        RecipePanel._load_all(self)
        for i in range(self.tabs.count() - 1):           # read-only: the form shown, nothing to type in
            self.tabs.widget(i).setEnabled(not self.read_only)

    def _update_buttons(self):
        if getattr(self, "save_row", None) is not None:
            self._light_rows()

    def _scanned_in(self, found, skipped, folder):
        if folder != self._scanned_folder:
            return
        self._scanned, self._skipped = found, skipped
        self._index = None
        self._refresh()

    def _facts_known(self):
        """The panel's, with a finished read waited for before another takes its place (its answer, not
        yet delivered, is dropped: the new read asks the same weenies)."""
        t = self._facts_thread
        if t is not None and not t.isRunning():
            t.wait()
        return RecipePanel._facts_known(self)

    def _refresh(self):
        """The preview, the checks and the head: what follows the recipe."""
        rf = self.rf
        if rf is None or self.closed:
            return
        self._timer.stop()
        self.preview.setPlainText(self.sql())
        self.found = rules.check(rf, self.lk, self._set_index(), self.library.lib, self._facts_known())
        self._show_head()

    def make_project_copy(self):
        """A read-only recipe made the project's own: editable, not saved; under the same id, but another
        project's asks its id first, the current project's next free one offered."""
        if not self.read_only:
            return False
        if self._other_project():
            offer = self.next_id()
            rid = self.ask_id(int(offer) if offer.isdigit() else 1, self.id_note or "")
            if not rid:
                self.tell(COPY_NOT_MADE)
                return False
            self.rf.recipe.id = self.opened_id = rid
        self.read_only = False
        self.dropped = False
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        self.history.start(self.rf, saved=False)
        self._load_all()
        self._refresh()
        self.tell(FILE_COPY.format(whose=self.whose, id=self.rf.recipe_id, project=self.project or "the project")
                  if self.whose else MADE_COPY.format(id=self.rf.recipe_id, project=self.project or "the project"))
        self.whose = self.from_path = ""
        self.template = False
        return True

    def _other_project(self):
        """Whether the recipe shown read-only is a project's file (the Library lists only other projects')."""
        projects = self.services.get("projects")
        if not self.from_path or projects is None or not hasattr(projects, "project_of"):
            return False
        return projects.project_of(self.from_path)[0] is not None

    def edit_this_template(self):
        """Edit this template, on a template from the Library: its own file opened as a tab of its own,
        editable (Save writes the template). The tab opened, or None."""
        if not (self.read_only and self.template and self.from_path) or self.opener is None:
            return None
        return self.opener(os.path.normpath(self.from_path))

    # ---- the Library's preview tab given the next recipe ----------
    def take_preview(self, rid):
        """Base ACE's recipe `rid` shown in this tab as a tab freshly opened on it shows it, read-only, so the
        Library's preview tab is not built again for each recipe clicked (`shell/framepreview.py`): read as
        `_made` reads it, put on the form as Undo puts a recipe back (`_take_state`), its Undo begun again,
        the tab left as a fresh one (`_as_fresh`). True when it took it; False, with nothing changed, when
        this is not Base ACE's recipe shown read-only and untouched, or `rid` cannot be read. A path in place
        of the id is the Explorer's preview tab given the project's next recipe file (`_take_file`)."""
        if isinstance(rid, str):
            return self._take_file(rid)
        if not (self.read_only and not self.whose and self.path is None and self.stock_id is not None
                and not self.closed and not self.refused and not self.template):
            return False
        entry = self._stock_entry(int(rid))
        if entry is None:
            return False
        try:
            rf = library.open_whole(entry)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError):
            return False
        self._let_facts_go()
        self.stock_id, self.opened_id, self._doing = int(rid), rf.recipe_id, None
        self.history.start(rf, saved=False)
        self._show_taken(rf)
        self.tell(READ_ONLY_SAID.format(id=rf.recipe_id, project=self._project_words()))
        return True

    def _take_file(self, path):
        """The Explorer's preview tab given the project's next recipe file clicked: read as a tab opened on it reads it, put on the form as
        Reload puts it (`_take_state`), its Undo begun again as saved, the facts read for the recipe before
        let go as `take_preview` lets them go, its project and folder's checks those of the new file, the tab
        left as a fresh one (`_as_fresh`). True when it took it; False, with nothing changed, when this is not
        a project's recipe shown editable with no change, or the file does not read."""
        path = os.path.normpath(path)
        if (self.read_only or self.whose or self.template or not self.path or self.dirty or self.closed
                or self.refused or norm(path) == norm(self.path)):
            return False
        try:
            rf = parse_file(path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError):
            return False
        self._let_facts_go()
        self.path, self.stock_id, self._doing = path, None, None
        self.held.take(path)
        self.opened_id, self.saved = rf.recipe_id, copy.deepcopy(rf)
        self.new_said, self.offered, self._note, self.id_note = "", None, "", ""
        if self.projects is not None:
            p = self.projects.project_of(path)[0] or self.projects.current_project()
            self.project = p.name if p is not None else ""
        self.history.start(rf, saved=True)
        self._show_taken(rf)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        folder = os.path.dirname(path)
        if os.path.isdir(folder) and (self._scanned_folder is None or norm(self._scanned_folder) != norm(folder)):
            self.scan(folder)                 # the checks across files: ids and pairs used twice
        return True

    def _let_facts_go(self):
        """The facts read for the recipe shown before let go, once the tab is given the next (`take_preview`,
        `_take_file`): told to stop, its answer never landing, waited for as the tab closes."""
        self._timer.stop()
        t, self._facts_thread = self._facts_thread, None
        if t is not None:                     # the recipe before's weenies: its answer must not land (`_facts_in`)
            t.requestInterruption()
            self._retired.append(t)           # waited for as the tab closes

    def _show_taken(self, rf):
        """The recipe the tab was given shown as a freshly built tab shows it (`take_preview`, `_take_file`)."""
        self.cook_tab.source, self.cook_tab.extra = None, []     # its first crafting item picked, as made
        self._take_state(rf)
        self._as_fresh()

    def _as_fresh(self):
        """What the recipe shown before left in the widgets put back as a freshly built tab has it: the
        Recipe page shown, the right pane on its first heading, every pick and scroll at its start
        (`core.freshview`) but the Cook Book's crafting item, which a fresh tab picks first."""
        self.tabs.setCurrentIndex(0)
        if self._side is not None:
            self.side_pages.setCurrentIndex(0)
        freshview.reset([self, self._side], keep=(self.cook_tab.sources,))   # its pick is the recipe's first item

    def holds_library(self, path):
        """Whether this is the read-only tab the Library opened for that file item ("file:recipes|<path>")."""
        return bool(self.read_only and self.whose and path and path == self.library_path)

    def rename_asked(self):
        """The Explorer's Rename…: the Recipe ID box picked for typing, and what Save will do said."""
        self.tabs.setCurrentIndex(0)
        self.id_edit.setFocus()
        self.id_edit.selectAll()
        return self.tell(RENAME_SAID)

    # ---- what the frame asks of a tab of one thing -------------------------------------------
    def holds(self, path):
        return bool(path and self.path and norm(path) == norm(self.path))

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_title(self):
        if self.path:
            stem = os.path.splitext(os.path.basename(self.path))[0]
            n, name = RR.split_name(stem)
            return f"{n} {name}".strip() if n is not None else stem
        if self.read_only:
            name = description(self.rf, self.names)
            title = f"{self.rf.recipe_id} {name}".strip() if name else str(self.rf.recipe_id)
            return f"{title} ({self.whose})" if self.whose else BASE_TITLE.format(title=title)
        return NEW_TITLE.format(id=self.rf.recipe_id)

    # ---- the bottom dock -------------------------------------------------------------------------
    def problems(self):
        """The Checks, and the id: inside another project's range a warning, outside its own a note."""
        out = []
        rid = self.rf.recipe_id
        place = f"Recipe {rid}"
        others, outside = self.range_words() if not self.read_only else ([], False)
        if others:
            out.append(Problem(WARNING, RANGE_PROBLEM.format(id=rid, others=", ".join(others)), place))
        if outside:
            out.append(Problem(NOTE, OUTSIDE_PROBLEM.format(id=rid, name=self.project), place))
        hard = self.hardcoded_words()
        if hard:
            out.append(Problem(WARNING, hard, place))
        for said in backslash.troubles(self.rf):
            out.append(Problem(ERROR, f"Save is held: {said}", place))
        for p in getattr(self, "found", ()):
            out.append(Problem(LEVELS.get(p.severity, NOTE), p.text, p.where or place))
        return out

    def sql_preview(self):
        return self.sql()

    def hardcoded_words(self):
        """One line when the recipe's id is one ACE's own code loads by number, or "":
        a warning, never a stop. Not said for a stock recipe kept under its own id, nor for an id the file
        already had when it was opened or last saved (it is not a new choice), nor for a read-only recipe."""
        if self.read_only or self.rf is None or self.rf.recipe_id is None:
            return ""
        own = (self.stock_id, self.saved.recipe_id if self.saved is not None else None)
        return recipe_id_warning(self.rf.recipe_id, own)

    def range_words(self):
        """(the projects other than this one whose recipe id range holds the id, whether the id is outside
        this project's own ranges while it has some)."""
        rid = self.rf.recipe_id
        if self.projects is None or rid is None:
            return [], False
        others = sorted({n for n, _r in self.projects.recipe_range_of(rid) if n != self.project})
        project = self.projects.registry.find(self.project) if self.project else None
        outside = bool(project is not None and project.recipe_ranges
                       and not any(rid in r for r in project.recipe_ranges))
        return others, outside

    # ---- File and Edit -------------------------------------------------------------------------
    def _build_rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.heading_row = row(HEADING, heading=True)
        self.reload_row = row(fileact.RELOAD, self.reload)
        self.save_row = row(SAVE, self.save)
        self.save_as_row = row(SAVE_AS, self.save_as)
        self.template_row = row(AS_TEMPLATE, self.save_as_template)
        self.undo_row = row("Undo", self.undo)
        self.redo_row = row("Redo", self.redo)
        self.discard_row = row(fileact.DISCARD, self.discard)
        self._light_rows()

    def _light_rows(self):
        """Every row's tip as things stand; Save is never greyed on something editable."""
        target, why = self.target()
        self.save_row.setEnabled(not self.read_only)
        self.save_row.setToolTip(READ_ONLY_SAVE.capitalize() if self.read_only else
                                 SAVE_TIP.format(file=pathsay.said(target)) if target else why or NO_PROJECT_SAVE)
        self.save_as_row.setEnabled(not self.read_only)
        self.save_as_row.setToolTip(SAVE_AS_TIP)
        self.template_row.setToolTip(TEMPLATE_TIP)
        self.reload_row.setEnabled(bool(self.path))
        self.reload_row.setToolTip(RELOAD_TIP.format(file=os.path.basename(self.path)) if self.path else RELOAD_NEW)
        h = self.history
        self.undo_row.setEnabled(h.at > 0)
        self.undo_row.setToolTip(UNDO_TIP.format(words=h.undo_words()) if h.at > 0 else NO_UNDO)
        can = h.redo_words() is not None
        self.redo_row.setEnabled(can)
        self.redo_row.setToolTip(REDO_TIP.format(words=h.redo_words()) if can else NO_REDO)
        self.discard_row.setEnabled(bool(self.path) and self.dirty)
        self.discard_row.setToolTip(NO_DISCARD_NEW if not self.path else DISCARD_TIP if self.dirty else NO_DISCARD)

    def file_rows(self):
        """File on a Recipe tab: New ▸, Save everything not saved, Export ▸; then under "Recipe" Reload from
        disk, Save recipe (Ctrl+S, the top bar's), Save recipe as… (Ctrl+Shift+S) and Save as template…."""
        self._light_rows()
        return [(self.new_row, "new"), (self.save_all_row, "save_all"), self.export_row, None, self.heading_row,
                (self.reload_row, "reload"), (self.save_row, "save"), (self.save_as_row, "save_as"),
                self.template_row]

    def edit_rows(self):
        self._light_rows()
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), None, self.discard_row]

    # ---- Undo and Redo -------------------------------------------------------------------------
    def _take_state(self, rf):
        self.rf = rf
        self._load_all()
        self._refresh()

    def _restore(self, got, words):
        if got is None:
            return False
        self._take_state(got[0])
        self.tell(words.format(words=got[1]))
        return True

    def undo(self):
        if not self._restore(self.history.undo(), UNDONE):
            self.tell(NO_UNDO + ".")

    def redo(self):
        if not self._restore(self.history.redo(), REDONE):
            self.tell(NO_REDO + ".")

    def discard(self):
        """Edit ▸ Discard changes…: the recipe as its file holds it (one step of Undo)."""
        if not self.path or not self.dirty:
            return False
        self._take_state(copy.deepcopy(self.saved))
        self.history.record(self.rf, fileact.DISCARD.rstrip("…"))
        self._show_head()
        return True

    # ---- saving --------------------------------------------------------------------------------
    def _folder(self):
        if self.path:
            return os.path.dirname(self.path)
        p = self.projects.registry.find(self.project) if self.projects is not None and self.project else None
        return RR.folder_of(p)

    def target(self):
        """(the file Save writes, "") or (None, why it cannot). A recipe whose id changed goes to the new id's
        file beside its own."""
        rf = self.rf
        if self.path:
            if rf.recipe_id == self.opened_id:
                return self.path, ""
            n, rest = RR.split_name(os.path.splitext(os.path.basename(self.path))[0])
            name = (f"{rf.recipe_id:05d} {rest}.sql" if n is not None and rest
                    else default_file_name(rf, self.names))
            return os.path.join(os.path.dirname(self.path), name), ""
        folder = self._folder()
        if folder:
            return os.path.join(folder, default_file_name(rf, self.names)), ""
        if not self.project:
            return None, ""
        return None, NO_FOLDER.format(name=self.project)

    def save(self):
        """Save: a new recipe straight into the project's recipes folder, asking only before writing over a
        different file of that name; with nothing changed nothing is written; with no project, Save recipe
        as…. True when written."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=READ_ONLY_SAVE))
            return False
        self.flush()
        target, why = self.target()
        if target is None:
            if why:
                self.tell(NOT_SAVED.format(why=why))
                return False
            return self.save_as()
        if target == self.path and not self.dirty:
            self.tell(NOTHING_SAVED.format(file=os.path.basename(target)))
            return False
        if target != self.path and os.path.exists(target):
            if not self.ask_yes(OVER_ASK.format(file=os.path.basename(target),
                                                folder=pathsay.said(os.path.dirname(target)))):
                self.tell(NOT_WRITTEN)
                return False
        return self._write(target)

    def save_as(self):
        """Save recipe as…: always asks, the file filled in; one question more before going over a file that
        is not this recipe's. True when written."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=READ_ONLY_SAVE))
            return False
        self.flush()
        target, _why = self.target()
        suggested = target or default_file_name(self.rf, self.names)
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
        if not path.lower().endswith(".sql"):
            path += ".sql"
        if "_" in os.path.basename(path):
            self.tell(NOT_SAVED.format(why=UNDERSCORE))
            return False
        path = os.path.normpath(path)
        if os.path.exists(path) and not self.holds(path):
            if not self.ask_yes(OVER_ASK.format(file=os.path.basename(path),
                                                folder=pathsay.said(os.path.dirname(path)))):
                self.tell(NOT_WRITTEN)
                return False
        return self._write(path)

    def _gate_id(self, path):
        """Never a question on the tab: a recipe id inside another project's range, or outside the project's
        own, is said in Problems and on the saved line (`_note`)."""
        self._note = ""
        others, outside = self.range_words()
        rid = self.rf.recipe_id
        if others:
            self._note += f" Recipe id {rid} is inside the recipe id range of {', '.join(others)}."
        if outside:
            self._note += f" Recipe id {rid} is outside {self.project}'s recipe id ranges."
        hard = self.hardcoded_words()
        if hard:
            self._note += " " + hard
        return True

    def ask_disk_changed(self, path):
        """The question before Save goes over the recipe's file changed on disk (a test answers in its place)."""
        return saveasks.ask_changed(self, path, "this recipe", reload=True)

    def _write(self, path):
        """The recipe written to `path` (refused in the Base ACE folder), the folder made when it is the
        project's and not there yet; then this tab's file, Undo's saved mark, the scans told and one line."""
        inside = self._in_base(path)
        if inside:
            self.tell(NOT_SAVED.format(why=IN_BASE.format(folder=inside)))
            return False
        held = backslash.troubles(self.rf)
        if held:
            self.tell(NOT_SAVED.format(why=". ".join(held)))
            return False
        if not saveasks.may_go_over(self.held, path, self.ask_disk_changed, lambda: self.reload(asked=True), self.tell):
            return False
        self._gate_id(path)
        folder = os.path.dirname(path)
        made = []
        if folder and not os.path.isdir(folder):
            made = [folder]
            try:
                projectfolders.make_folder(folder)
            except OSError as exc:
                self.tell(NOT_SAVED.format(why=f"{folder} could not be made ({exc.strerror or exc})"))
                return False
        text = self.sql()
        stopped = self._stop_scan()
        from core import safewrite
        try:
            safewrite.write_text(path, text)
        except OSError as exc:
            projectfolders.unmake(made)
            self.tell(NOT_SAVED.format(why=exc.strerror or exc))
            if stopped:
                self.scan(stopped)
            return False
        was, old_id = self.path, self.opened_id
        renamed = was is not None and norm(was) != norm(path) and os.path.exists(was) and old_id != self.rf.recipe_id
        self.path, self.rf.path, self.opened_id = path, path, self.rf.recipe_id
        self.held.take(path)
        self.saved = copy.deepcopy(self.rf)
        self.dropped, self.from_stock, self.new_said = False, False, ""
        self.history.mark_saved()
        if stopped and self._scanned_folder == stopped:
            self.scan(stopped)
        if self._scanned_folder is None or norm(self._scanned_folder) != norm(folder):
            self.scan(folder)
        self._rescan_saved(path)
        if self.projects is not None and hasattr(self.projects, "wrote"):
            self.projects.wrote(path)
        self._refresh()
        line = SAVED.format(file=os.path.basename(path), folder=pathsay.said(folder)) + self._note
        if renamed:
            line += OLD_LEFT.format(old=os.path.basename(was), id=old_id)
        self.tell(line)
        return True

    def reload(self, asked=False):
        """File ▸ Reload from disk: the recipe read again, asking first when it has changes not saved."""
        if not self.path:
            return False
        if self.dirty and not asked and not fileact.may_reload(self, f"Recipe {self.rf.recipe_id}"):
            return False
        self.held.take(self.path)
        try:
            rf = parse_file(self.path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError) as exc:
            self.tell(NOT_OPENED.format(file=os.path.basename(self.path), why=exc))
            return False
        self.opened_id = rf.recipe_id
        self.saved = copy.deepcopy(rf)
        self._take_state(rf)
        self.history.start(self.rf)
        self._show_head()
        self.tell(RELOADED.format(file=os.path.basename(self.path)))
        return True

    # ---- the window closing --------------------------------------------------------------------
    def unsaved_work(self):
        if self.closed or not self.dirty:
            return []
        return [f"the recipe {self.rf.recipe_id}"
                + (f" ({os.path.basename(self.path)})" if self.path else " (new)")]

    def has_unsaved(self):
        return bool(self.unsaved_work())

    def held_files(self):
        return [self.path] if self.path and self.dirty and not self.closed else []

    def save_unsaved(self):
        if not self.unsaved_work() or self.save():
            return []
        return [f"the recipe {self.rf.recipe_id}: {self.last_said}"]

    def discard_unsaved(self):
        if self.path:
            self.rf = copy.deepcopy(self.saved)
            self.history.start(self.rf)
        else:
            self.dropped = True

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go, its threads stopped."""
        self.closed = True
        self._timer.stop()
        self.history.end()
        history.let_go(self)
        for t in (self._scan, self._facts_thread, *self._retired):
            if t is not None:
                t.requestInterruption()
                t.wait()
        self._scan = self._facts_thread = None
        try:
            self.stock.arrived.disconnect(self.library_arrived)
        except (RuntimeError, TypeError):
            pass
        self.pictures.stop()

    def closeEvent(self, event):
        QWidget.closeEvent(self, event)


def build(services, path, tab_id, opener=None, new=None):
    return RecipeTab(services, path, tab_id, opener, new)
