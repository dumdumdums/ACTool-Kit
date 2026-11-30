"""The Treasure tables panel: a wielded-treasure table or a death-treasure row, edited
as ACE rolls it, with the SQL it saves shown as it changes.

The reading, writing, layout and checks are `core/weenie/treasuretables.py` (its
docstring has every ACE fact, with file and lines); this is the screen over them.

**Where the work happens.** Everything is in hand before anything is drawn: the
shipped library (`core/data/treasure wielded.json`) is summarised once when the
panel is built, into strings the list shows as they are (4ms in the container);
the weenie names are the `lookups` service's, loaded with the application. A
treasure file is a few kilobytes (ACE-World's largest wielded table, 4008, is 60 KB),
so it is read on the GUI thread, and anything over 1 MB is refused. A table is laid
out and written again after every edit: under 20ms for 4008.

**Nothing is written** but by File ▸ "Save table" or "Save table as…" (rows of the
window's File menu, `file_rows`), to the file he chose. A new
wielded table's "Save as…" starts in the current project's treasurewield folder (the
Project menu's project, `core/projectfolders.py`), made for the dialog and taken away
again when nothing is saved into it; a table with a file is saved where it is.

**The current project's treasure types** (`services["projects"]`, never the Projects
panel). A new wielded table takes the current project's next free wielded treasure
type when it has treasure type ranges with room (`Projects.next_treasure_id`: past
every type a project's file or the shipped table holds and every other project's
range) or, without ranges, the Project panel's next unused wielded type, and a new
death row its next unused death type (`Projects.next_id`), said on the status line
when it is made. As the Weenies panel offers a WCID, with no project current or a
project whose ranges are full no type is offered, the line says why, and the table is
made at type 0 (Save refuses 0 until one is typed). A save of a wielded
table whose type lies in another project's treasure range asks once a type ("Save
anyway", `_gate_type`); outside its own project's ranges it is only said after the
save. A death row has no ranges (he makes none). "Use on the
open weenie" sets one property on the weenie open in the Weenie panel, unsaved, as
the Appearance editor's templates do (core/handoff.py's look exchange).

**Templates**. Beside ACE-World's tables the left side has a
"Templates" tab: the wielded tables in the templates folder (`core/templatelist.py`).
"Use a copy" opens one as a new table under the current project's next free
treasure type (the template's own type where the project has no treasure ranges,
said), with no file; "Edit this template" opens the template's own file. "Save as
template…" writes a copy of the wielded table open into the templates folder's
treasurewield folder (`core/templateproject.py`), under its own type (a template has
no ranges), the file named with the type and what the table gives. A death row is no template: no project has a folder for one.

The pointer property is a DID: WieldedTreasureType is `weenie_properties_d_i_d` 32
and DeathTreasureType 35 (`ACE.Entity/Enum/Properties/PropertyDataId.cs:50, 53`),
not the int properties of the same numbers (ChannelsActive, AllegianceFollowers).
"""
import os
import re

from PySide6.QtCore import QAbstractListModel, QModelIndex, QSize, QSortFilterProxyModel, QStringListModel, Qt
from PySide6.QtWidgets import (QCompleter, QComboBox, QDialog, QRadioButton, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QLabel, QLineEdit, QListView, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from core import pathsay, projectfolders, prompts, safewrite, settings, sqlcolour, templateproject, theme
from core.enums._generated import ENUMS
from core.fileact import RELOAD, FileRow, may_reload, offer
from core import rightclick
from core.filemenu import hint
from core.roomy import Flow, Pages, Stack, narrow, scrolling
from core.templatelist import TemplateList
from core.weenie import slots as slotlib
from core.weenie import treasuretables as tt

K = "treasure/"
WIELDED_DID, DEATH_DID = 32, 35          # PropertyDataId.cs:50, 53
MAX_BYTES = 1_000_000
SLOT_TIP = ("Add the stock weenies that equip in one slot (their ValidLocations, PropertyInt 9, "
            "includes it) as rows of the selected set")
SLOT_OFF = ("Only a wielded table takes weenies: a death row names no items, ACE makes its loot "
            "from its own tables")
SHARE_RULE = ("Each weenie ticked becomes a row at the end of the selected row's set (a new set "
              "when no row is selected), in the order listed. \"Share what is left\": what the "
              "set's chances leave below 100% is divided evenly between the rows added - nothing, "
              "so 0 each, when the set already adds up to 100%. \"Leave at 0\": each row gets "
              "probability 0, never given until you set it.")

TIPS = {
    "wcid": "The weenie given (weenie_Class_Id). Type a WCID or part of a name. ACE gives "
            "nothing for a WCID it has no weenie for (WorldObject_Equipment.cs:160-161).",
    "palette": "palette_Id: above 0 it becomes the item's PaletteTemplate "
               "(WorldObject_Equipment.cs:163-164); 0 leaves the weenie's own.",
    "shade": "shade: above 0 it becomes the item's Shade (WorldObject_Equipment.cs:166-167); "
             "0 leaves the weenie's own.",
    "stack": "stack_Size: above 0 it sets the stack - on a stackable weenie only "
             "(WorldObject_Properties.cs:3124-3134). 0 or less leaves the weenie's own.",
    "variance": "stack_Size_Variance: above 0, the stack is a whole number from "
                "max(1, round(stack x (1 - variance))) to the stack, both included "
                "(WorldObject_Equipment.cs:173-179).",
    "probability": "probability, 0-1: this row's share of its set's one roll. A set gives at "
                   "most one of its rows: ACE adds the probabilities in order and gives the first "
                   "row whose running total passes the roll (WorldObject_Equipment.cs:76-99).",
    "unknown": "ACE reads none of the unknown_* columns: they are kept as the file had them.",
    "tier": "tier, 1-8: picks from ACE's loot tables by tier (QualityChance.cs:14-24, 187 and "
            "others). Outside 1-8 the loot roll fails when the creature dies.",
    "quality": "loot_Quality_Mod: taken off ACE's quality rolls (ThreadSafeRandom.NextInterval, "
               "QualityChance.cs:184-217), so higher gives better loot more often. 0 for none.",
    "heritage": "unknown_Chances: the heritage profile weapons, armour and clothing are made for "
                "(HeritageChance.cs; WeaponWcids.cs:101, ArmorWcids.cs:460, ClothingWcids.cs:108). "
                "1-24; anything else picks Aluvian, Gharundim or Sho at random.",
    "chance": "{what}: percent, 0-100. ACE rolls a whole number 1-100 and gives these when the "
              "roll is at or under it (LootGenerationFactory.cs:48-49).",
    "min": "{what}: the fewest made when the chance passes; ACE picks from the least to the most, "
           "both included (LootGenerationFactory.cs:51; ThreadSafeRandom.cs:28-31).",
    "max": "{what}: the most made when the chance passes.",
    "profile": "{what}: which of ACE's profiles picks each one's type ({lo}-{hi}); outside that "
               "ACE logs an error and makes nothing (LootGenerationFactory.cs:117-126).",
}


AS_TEMPLATE = "Save as template…"
SAVE, SAVE_AS = "Save table", "Save table as\u2026"        # File's rows
# File's New and Open rows
NEW_WIELDED, NEW_DEATH, OPEN_FILE = "New wielded table", "New death row", "Open file\u2026"
EMPTY_SAID = ("Open a table from the list or a file, or make a new one: File \u25b8 New wielded table "
              "(or New death row) starts one.")
TEMPLATE_PROMPT = "treasure.template"          # core/prompts.py: the save confirmation that can be turned off
ACE_TAB, TEMPLATES_TAB = "Base ACE's wielded tables", "Templates"


def ask(parent, title, text):
    """A yes or no from the user; the default is no."""
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


class LibraryModel(QAbstractListModel):
    """ACE-World's wielded tables, one line each, made when the panel is built:
    `data()` hands back what it holds and computes nothing."""

    def __init__(self, lines, types, height, parent=None):
        super().__init__(parent)
        self.lines, self.types, self.height = lines, types, height

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.lines)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.DisplayRole:
            return self.lines[index.row()]
        if role == Qt.UserRole:
            return self.types[index.row()]
        if role == Qt.SizeHintRole:
            return QSize(200, self.height)
        return None


def _spin(lo, hi, tip=""):
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setToolTip(tip)
    return s


def _dspin(lo, hi, decimals, tip=""):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(decimals)
    s.setSingleStep(0.05)
    s.setToolTip(tip)
    return s


class TreasurePanel(QWidget):
    def __init__(self, services):
        super().__init__()
        self.services = services
        lk = services.get("lookups")
        self._base_names = lk.weenie_names if lk is not None and lk.loaded else {}
        self.names = dict(self._base_names)         # ACE-World's names, then the current project's own weenies
        self.index_names = self.names if self.names else None   # None: no index check
        self.table = None
        self.path = None
        self.newline = "\n"
        self.dirty = False
        self.sel_row = None
        self._gated = None           # the treasure type he said "Save anyway" to
        self._filling = False
        self._by_name = None
        self.slot_picker = None
        self.confirm = lambda title, text: ask(self, title, text)   # a test answers for him
        self._confirm_own = self.confirm      # so a save confirmation knows a test from him
        # closing the window asks about an unsaved table with every panel's work
        # (core/unsaved.py)
        if services.get("unsaved") is not None:
            services["unsaved"].register("Treasure tables", self.unsaved_work, self.save_unsaved,
                                         self.discard_unsaved)
        offer(services, "treasure", self.file_rows, self.unsaved_work)
        self.ask_save_path = self._ask_save_path                  # a test answers for him
        self.ask_open_path = self._ask_open_path

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self._library_side())
        split.addWidget(self._table_side())
        split.setStretchFactor(1, 3)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(split)
        settings.restore_splitter(split, K + "split")
        split.splitterMoved.connect(lambda *_: settings.keep_splitter(split, K + "split"))
        self.split = split
        projects = services.get("projects")
        if projects is not None:
            if hasattr(projects, "listen"):
                projects.listen(self._names_changed)
            if hasattr(projects, "watch_scans"):
                projects.watch_scans(self._names_changed)
        self._load_names()
        self._show()

    # ---- the names -------------------------------------------------------------------------
    def _project_names(self):
        """{wcid: name} of the weenies of the current project's folders (a new weenie of his own
        is in no name index of ACE-World's), or {} with no project or none read yet."""
        projects = self.services.get("projects")
        project = projects.current_project() if projects is not None and hasattr(projects, "current_project") \
            else None
        survey = getattr(projects, "survey", None) if project is not None else None
        if survey is None:
            return {}
        return {i.found.wcid: i.found.name for i in survey.listed(project.name) if i.found.name}

    def _load_names(self):
        """`names`: ACE-World's, then the current project's own weenies. Changed in place, so what holds `names` sees the change."""
        mine = self._project_names()
        names = dict(self._base_names)
        names.update(mine)
        if names == self.names:
            return False
        self.names.clear()
        self.names.update(names)
        if self.index_names is None and self.names:
            self.index_names = self.names
        self._by_name = None
        if hasattr(self, "words"):
            self.words.setStringList([f"{n} ({w})" for w, n in self.names.items()])
        return True

    def _names_changed(self, _what=None):
        if self._load_names() and getattr(self, "table", None) is not None:
            self._show()
            self._fill_row()

    # ---- building -------------------------------------------------------------------
    def _library_side(self):
        side = QWidget()
        v = QVBoxLayout(side)
        v.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by number or by what it gives")
        v.addWidget(self.search)
        lines, types = [], []
        lib = tt.library()
        for t in sorted(lib):
            types.append(t)
            lines.append(f"{t:05d}  {tt.summary(lib[t], self.names)}")
        h = self.fontMetrics().height() + 6
        self.lib_model = LibraryModel(lines, types, h, self)
        self.lib_proxy = QSortFilterProxyModel(self)
        self.lib_proxy.setSourceModel(self.lib_model)
        self.lib_proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.search.textChanged.connect(self.lib_proxy.setFilterFixedString)
        self.lib_view = QListView()
        self.lib_view.setModel(self.lib_proxy)
        self.lib_view.setUniformItemSizes(True)
        self.lib_view.doubleClicked.connect(lambda ix: self.open_library(ix.data(Qt.UserRole)))
        v.addWidget(self.lib_view, 1)
        row = QWidget()
        f = Flow(row)
        b = QPushButton("Open")
        b.setToolTip("Open the table picked above to edit; it is saved only where you choose")
        b.clicked.connect(self._open_picked)
        f.addWidget(b)
        self.open_b = b
        # a right click on a table of Base ACE's: its Open (core/rightclick.py)
        rightclick.attach(self.lib_view, lambda hit: [self.open_b] if hit is not None else [])
        v.addWidget(row)
        side.setMinimumWidth(120)
        self.templates = TemplateList(self.services.get("projects"), projectfolders.TREASUREWIELD,
                                      noun="treasure table")
        self.templates.use.connect(lambda path: self.open_template(path))
        self.templates.edit.connect(lambda path: self.edit_template(path))
        self.sources = Pages()
        self.sources.addTab(side, ACE_TAB)
        self.sources.addTab(self.templates, TEMPLATES_TAB)
        self.sources.setMinimumWidth(120)
        return self.sources

    def _table_side(self):
        side = QWidget()
        v = QVBoxLayout(side)
        v.setContentsMargins(0, 0, 0, 0)
        top = QWidget()
        f = Flow(top)
        self._fresh = None              # (the line saying what a new table is, how to say it for another type)
        self.kind_label = QLabel("No table open")
        f.addWidget(self.kind_label)
        f.addWidget(QLabel("Treasure type"))
        self.type_spin = _spin(0, 2_147_483_647,
                               "treasure_Type: the number a weenie's WieldedTreasureType or "
                               "DeathTreasureType names. Used for a new table, or to renumber "
                               "the open one")
        self.type_spin.setValue(settings.load_value(K + "type", 0, cast=int))
        self.type_spin.valueChanged.connect(self._type_changed)
        f.addWidget(self.type_spin)
        # New wielded table, New death row, Open file… and Reload from disk are rows of File, as the saves are
        self.new_wielded = FileRow(NEW_WIELDED, self, lambda: self.new_table("wielded"),
                                   tip="An empty treasure_wielded table with the treasure type in the box: "
                                   "what a creature spawns holding (its WieldedTreasureType)")
        self.new_death = FileRow(NEW_DEATH, self, lambda: self.new_table("death"), section="new",
                                 tip="A treasure_death row with the treasure type in the box: what a "
                                 "creature drops when it dies (its DeathTreasureType)")
        self.open_file_row = FileRow(OPEN_FILE, self, self._open_file_clicked,
                                     tip="Open a treasure_wielded or treasure_death .sql file")
        self.reload_row = FileRow(RELOAD, self, self.reload)
        # Save, Save as… and Save as template… are rows of File
        self.save_btn = FileRow(SAVE, self, self.save,
                                tip="Write the SQL shown under \"SQL to be saved\" back to the file it was opened from")
        self.save_as_btn = FileRow(SAVE_AS, self, self._save_as_clicked,
                                   tip="Write the SQL to a .sql file you choose, named 'NNNNN Name.sql': the type in "
                                   "five digits and the first weenies it gives, the form /import-sql finds")
        self.as_template = FileRow(AS_TEMPLATE, self, lambda: self.save_as_template())
        self.use_btn = QPushButton("Use on the open weenie")
        self.use_btn.setToolTip("Point the weenie open in the Weenie panel at this table: its "
                                "WieldedTreasureType (DID 32) or DeathTreasureType (DID 35). "
                                "Not saved there until you save it")
        self.use_btn.clicked.connect(self.use_on_weenie)
        f.addWidget(self.use_btn)
        v.addWidget(top)
        self.status = QLabel("")
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        holder = scrolling(self.status)
        holder.setFixedHeight(self.fontMetrics().height() * 2 + 10)
        v.addWidget(holder)

        self.pages = Pages()
        self.stack = Stack()
        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        self.empty_said = QLabel(EMPTY_SAID)
        self.empty_said.setWordWrap(True)
        el.addWidget(self.empty_said)
        el.addStretch(1)
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self._wielded_editor())
        self.stack.addWidget(self._death_editor())
        self.pages.addTab(self.stack, "Table")
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setLineWrapMode(QPlainTextEdit.NoWrap)
        theme.mono(self.preview)
        sqlcolour.attach(self.preview)
        self.pages.addTab(self.preview, "SQL to be saved")
        self.checks = QPlainTextEdit()
        self.checks.setReadOnly(True)
        self.pages.addTab(self.checks, "Checks")
        v.addWidget(self.pages, 1)
        return side

    def _wielded_editor(self):
        w = QWidget()
        self.wielded_page = w
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Gives", "Chance in its set", "Given", "probability",
                                   "Stack", "Palette", "Shade"])
        self.tree.setToolTip("The table as ACE rolls it: each set is one roll that gives at most "
                             "one of its rows; a row's sub-items are rolled only when it is given")
        self.tree.itemSelectionChanged.connect(self._picked)
        self.tree.setMinimumHeight(120)
        v.addWidget(self.tree, 3)
        bar = QWidget()
        f = Flow(bar)
        for text, tip, fn in (
                ("Add item", "A row at the end of the selected row's set (a new set when nothing "
                             "is selected)", self.add_item),
                ("Add by slot…", SLOT_TIP, self.open_slot_picker),
                ("New set", "A new set - one more roll - at the selected row's level", self.add_set),
                ("Add sub-item", "A row given with the selected one, only when it is given "
                                 "(arrows with a bow)", self.add_sub),
                ("Remove", "Take the selected row out, with its sub-items", self.remove_row),
                ("Up", "Move the selected row up in its set", lambda: self.move_row(-1)),
                ("Down", "Move the selected row down in its set", lambda: self.move_row(1)),
                ("Set up", "Move the selected row's whole set up", lambda: self.move_set(-1)),
                ("Set down", "Move the selected row's whole set down", lambda: self.move_set(1)),
                ("Split set evenly", "Give every row of the selected row's set the same "
                                     "probability, sharing the set's total (100% when it is 0 or "
                                     "past 100%)", self.split_evenly)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            f.addWidget(b)
            setattr(self, "btn_" + re.sub(r"\W+", "_", text.lower()).strip("_"), b)
        v.addWidget(bar)
        # a right click on a row: every button under the tree; on empty space the three that
        # need no row picked (core/rightclick.py)
        rightclick.attach(self.tree, self._tree_rows)

        box = QGroupBox("The selected row")
        form = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.wcid_edit = QLineEdit()
        self.wcid_edit.setToolTip(TIPS["wcid"])
        self.wcid_edit.setPlaceholderText("WCID or name")
        self.words = QStringListModel([f"{n} ({w})" for w, n in self.names.items()], self)
        comp = QCompleter(self.words, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.wcid_edit.setCompleter(comp)
        comp.activated.connect(lambda text: self._weenie_entered(text))
        self.wcid_edit.editingFinished.connect(lambda: self._weenie_entered(self.wcid_edit.text()))
        self.wcid_name = QLabel("")
        form.addRow("Weenie", self.wcid_edit)
        form.addRow("", self.wcid_name)
        self.prob = _dspin(-10, 10, 7, TIPS["probability"])
        self.prob.valueChanged.connect(lambda x: self._edit("probability", x))
        form.addRow("Probability (0-1)", self.prob)
        self.stack_spin = _spin(-1_000_000, 1_000_000, TIPS["stack"])
        self.stack_spin.valueChanged.connect(lambda x: self._edit("stack", x))
        form.addRow("Stack size", self.stack_spin)
        self.var = _dspin(-10, 10, 6, TIPS["variance"])
        self.var.valueChanged.connect(lambda x: self._edit("variance", x))
        form.addRow("Stack size variance", self.var)
        self.stack_given = QLabel("")
        form.addRow("Stack given", self.stack_given)
        self.palette = narrow(QComboBox())
        self.palette.setToolTip(TIPS["palette"])
        self.palette.addItem("0 - the weenie's own", 0)
        for name, n in sorted(ENUMS.get("PaletteTemplate", {}).items(), key=lambda kv: kv[1]):
            if n > 0:
                self.palette.addItem(f"{n} - {name}", n)
        self.palette.currentIndexChanged.connect(
            lambda _i: self._edit("palette", self.palette.currentData()))
        form.addRow("Palette", self.palette)
        self.shade = _dspin(-10, 10, 6, TIPS["shade"])
        self.shade.valueChanged.connect(lambda x: self._edit("shade", x))
        form.addRow("Shade", self.shade)
        self.unknowns = QLabel("")
        self.unknowns.setToolTip(TIPS["unknown"])
        self.unknowns.setWordWrap(True)
        form.addRow("unknown_*", self.unknowns)
        self.row_box = box
        v.addWidget(box)
        return scrolling(w)

    def _death_editor(self):
        w = QWidget()
        self.death_page = w
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        intro = QLabel("What a creature drops when it dies: three kinds of loot, each with its own "
                       "chance, count and kind of item. ACE makes the items themselves from its "
                       "own loot tables, by tier.")
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.death_warn = QLabel("")
        self.death_warn.setWordWrap(True)
        v.addWidget(self.death_warn)
        self.death_fields = {}
        top = QGroupBox("The whole row")
        form = QFormLayout(top)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self._dfield(form, "tier", "Tier (1-8)", _spin(-1000, 1000, TIPS["tier"]))
        self._dfield(form, "loot_quality_mod", "Loot quality mod",
                     _dspin(-10, 10, 6, TIPS["quality"]))
        self._dfield(form, "unknown_chances", "Heritage (unknown_Chances)",
                     _spin(-1000, 1000, TIPS["heritage"]))
        self.heritage_text = QLabel("")
        self.heritage_text.setWordWrap(True)
        form.addRow("", self.heritage_text)
        v.addWidget(top)
        self.profile_text = {}
        for key, title, kind in (("item", "Items (not magical)", "item"),
                                 ("magic", "Magic items", "magic"),
                                 ("mundane", "Mundane items", "mundane")):
            box = QGroupBox(title)
            form = QFormLayout(box)
            form.setRowWrapPolicy(QFormLayout.WrapLongRows)
            what = title
            self._dfield(form, f"{key}_chance", "Chance (%)",
                         _spin(-1000, 1000, TIPS["chance"].format(what=what)))
            self._dfield(form, f"{key}_min", "Least", _spin(-1000, 1000, TIPS["min"].format(what=what)))
            self._dfield(form, f"{key}_max", "Most", _spin(-1000, 1000, TIPS["max"].format(what=what)))
            self._dfield(form, f"{key}_profile", "Selection chances",
                         _spin(-1000, 1000, TIPS["profile"].format(
                             what=what, lo=1, hi=tt.PROFILES[kind])))
            lab = QLabel("")
            lab.setWordWrap(True)
            self.profile_text[key] = lab
            form.addRow("", lab)
            v.addWidget(box)
        v.addStretch(1)
        return scrolling(w)

    def _dfield(self, form, attr, label, widget):
        self.death_fields[attr] = widget
        widget.valueChanged.connect(lambda x, a=attr: self._death_edit(a, x))
        form.addRow(label, widget)

    # ---- opening ----------------------------------------------------------------------
    def _discard_ok(self):
        if not self.dirty:
            return True
        return self.confirm("Treasure tables", f"Table {self.table.treasure_type} has changes not "
                            "saved. Put them aside and open another?")

    def _tree_rows(self, hit):
        """The table tree's right click: the buttons under it, in their order."""
        adding = [self.btn_add_item, self.btn_add_by_slot, self.btn_new_set]
        if hit is None:
            return adding
        return adding + [self.btn_add_sub_item, None, self.btn_remove, None, self.btn_up, self.btn_down,
                         self.btn_set_up, self.btn_set_down, None, self.btn_split_set_evenly]

    def _open_picked(self):
        ix = self.lib_view.currentIndex()
        if not ix.isValid():
            self.say("Pick a table in the list first")
            return False
        return self.open_library(ix.data(Qt.UserRole))

    def open_library(self, t):
        if not self._discard_ok():
            return False
        tab = tt.from_library(t, self.names)
        if tab is None:
            self.say(f"No shipped table {t}")
            return False
        self._take(tab, None, "\n")
        self.say(f"Opened ACE-World's table {t} ({len(tab.rows)} rows). Saving writes a new file; "
                 "its unknown_* columns are 0, as every ACE-World row has them")
        return True

    def _ask_open_path(self):
        start = settings.load_value(K + "folder", "") or ""
        path, _ = QFileDialog.getOpenFileName(self, "Open a treasure table", start,
                                              "SQL files (*.sql);;All files (*)")
        return path

    def _open_file_clicked(self):
        path = self.ask_open_path()
        if path:
            self.open_file(path)

    def open_file(self, path):
        if not self._discard_ok():
            return False
        try:
            if os.path.getsize(path) > MAX_BYTES:
                raise tt.TreasureError("over 1 MB: not a treasure table")
            tables, newline = tt.read_file(path)
        except Exception as exc:   # noqa: BLE001 - any file he picks: say why, never fail
            self.say(f"Not opened: {os.path.basename(path)}: {exc}")
            return False
        settings.save_value(K + "folder", os.path.dirname(path))
        self._take(tables[0], path, newline)
        more = (f". It holds {len(tables) - 1} more table(s); only the first is open, and saving "
                "writes only it" if len(tables) > 1 else "")
        self.say(f"Opened {os.path.basename(path)}{more}")
        return True

    # ---- the templates (core/templateproject.py) ------------------------------------
    def open_template(self, path):
        """Open a template as a new table with no file, under the current project's
        next free treasure type where it has one. The template is not touched."""
        if not self._discard_ok():
            return False
        try:
            if os.path.getsize(path) > MAX_BYTES:
                raise tt.TreasureError("over 1 MB: not a treasure table")
            tables, newline = tt.read_file(path)
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            self.say(f"Not opened: {os.path.basename(path)}: {exc}")
            return False
        tab = tables[0]
        t, note = self._project_type() if tab.kind == "wielded" else (None, "")
        self._take(tab, None, newline)
        if t is not None:
            self.type_spin.setValue(t)         # renumbers the table (`_type_changed`)
        else:
            note = "It keeps the template's type: " + (note.split(",")[0] + "." if note else "there is no current project.")
        self.dirty = True
        self._show()
        made = self.table.treasure_type
        self._say_fresh(lambda v: f"A copy of the template {os.path.basename(path)}, as new table "
                                  f"{v}, not saved." + (f" {note}" if v == made else ""), made)
        return True

    def edit_template(self, path):
        """Open a template's own file, to change the template itself."""
        if not self.open_file(path):
            return False
        self.say(f"Editing the template {os.path.basename(path)} itself: {hint(SAVE)} writes the template's own file")
        return True

    def _confirm_template(self, text):
        """The question before a copy is saved as a template: one that can be turned
        off (`core/prompts.py`), since the copy is a new file and never replaces one."""
        swap = prompts.swapped(self, "confirm", self._confirm_own)
        return prompts.ask(TEMPLATE_PROMPT, self, AS_TEMPLATE, text,
                           instead=None if swap is None else (lambda: swap(AS_TEMPLATE, text)))

    def save_as_template(self):
        """Write a copy of the wielded table open into the templates folder's
        treasurewield folder; the table open stays as it is. Says what it did."""
        tab = self.table
        if tab is None or tab.kind != "wielded":
            self.say("Open or start a wielded table first")
            return self.status.text()
        projects = self.services.get("projects")
        new = tab.treasure_type
        if not self._confirm_template(f"Save a copy of this table into your templates folder, "
                                         f"as treasure type {new}?\n\nThe table open is not changed."):
            self.say("Not saved as a template")
            return self.status.text()
        was_edited = tab.edited
        try:
            tab.edited = True
            text = tt.text_of(tab, self.names)
            name = tt.file_name(tab, self.names)
        finally:
            tab.edited = was_edited
        try:
            path, tpl = templateproject.save_file(projects, projectfolders.TREASUREWIELD, name,
                                                  text.replace("\n", self.newline) if self.newline != "\n" else text)
        except templateproject.TemplateError as exc:
            self.say(str(exc))
            return str(exc)
        self.templates.refresh()
        self.say(f"Saved as template table {new} in {tpl}: {os.path.basename(path)}. "
                 "The table open is unchanged")
        return self.status.text()

    def _project_type(self):
        """(type or None, a sentence): the current project's next free wielded
        treasure type, or why there is none. For a template's copy, which keeps its own
        type where this gives none."""
        projects = self.services.get("projects")
        name = projects.current() if projects is not None else None
        project = projects.registry.find(name) if name else None
        if project is None:
            return None, ""
        if not project.treasure_ranges:
            return None, f"{project.name} has no treasure type ranges, so the type in the box is used."
        got = projects.next_treasure_id(project.name)
        if got is None:
            return None, f"{project.name}'s treasure type ranges are full, so the type in the box is used."
        return got, self._range_said(projects, project, got)

    @staticmethod
    def _range_said(projects, project, got):
        held = [r for n, r in projects.treasure_range_of(got) if n == project.name]
        return (f"{got} is the next free type in {project.name}'s treasure range"
                + (f" {held[0].text()}." if held else "."))

    def _offer_type(self, kind):
        """(type or None, a sentence) for a new table or row of `kind` ("wielded" or
        "death"), as the Weenies panel offers a WCID (`_new_wcid_offer`): the current
        project's next free type (wielded: in its treasure type range when it has one, else
        the Project panel's next unused type, `Projects.next_id`, the one source - and that
        is the death types' only source, past ACE's own 275 and every project's file);
        with no project, or no room, no type, and why."""
        projects = self.services.get("projects")
        name = projects.current() if projects is not None else None
        project = projects.registry.find(name) if name else None
        if project is None:
            return None, (f"No type is offered because no project is current: pick one in the "
                          f"Project menu to be offered its next unused {kind} type.")
        if kind == "wielded" and project.treasure_ranges:
            got = projects.next_treasure_id(project.name)
            if got is None:
                return None, f"No type is offered: project {project.name}'s treasure type ranges are full."
            return got, self._range_said(projects, project, got)
        got = projects.next_id(kind) if hasattr(projects, "next_id") else None
        if got is None:
            return None, f"No type is offered: the Project panel has no next unused {kind} type to give."
        if kind == "death":
            return got, (f"Type {got} is the next unused death type, past every one ACE's own death "
                         "tables and a project's files hold (death types have no ranges).")
        return got, (f"Type {got} is the next unused wielded type ({project.name} has no treasure type "
                     "range: Project panel \u25b8 Treasure type ranges \u25b8 Add\u2026 gives it one).")

    def new_table(self, kind):
        if not self._discard_ok():
            return False
        t, note = self._offer_type(kind)
        if t is None:
            # as a new weenie is still made with no number offered: the box shows 0, he types
            # one, and Save refuses 0 (`_type_missing`)
            t = 0
            note += " The Treasure type box shows 0: type one before saving."
        if kind == "wielded":
            tab = tt.WieldedTable(t, edited=True)
        else:
            tab = tt.DeathTable(tt.DeathRow(treasure_type=t, last_modified=tt.now()))
        self._take(tab, None, "\n")
        self.dirty = True
        self._show()
        what = 'wielded table' if kind == 'wielded' else 'death row'
        self._say_fresh(lambda v: f"A new {what} {v}, not saved" + (f". {note}" if note and v == t else ""), t)
        return True

    def _type_missing(self):
        """True, and says why, when the table open has treasure type 0: the type was
        offered none and none has been typed (the Weenies panel's "A WCID has to be a
        positive whole number")."""
        if self.table is not None and self.table.treasure_type <= 0:
            self.say("Not saved: a treasure type has to be a positive whole number: type one in the "
                     "Treasure type box")
            return True
        return False

    def _take(self, tab, path, newline):
        self.table, self.path, self.newline = tab, path, newline
        self._gated = None
        self.dirty = False
        self.sel_row = tab.rows[0] if tab.kind == "wielded" and tab.rows else None
        self._filling = True
        self.type_spin.setValue(tab.treasure_type)
        self._filling = False
        self._show()

    # ---- showing ----------------------------------------------------------------------
    def say(self, text):
        self.status.setText(text)
        self._fresh = None

    def _say_fresh(self, line, value):
        """Say what a new table is; while that stays on the line, a change of the type box
        rewrites it for the type now in the box (its note belongs to the type offered)."""
        self.say(line(value))
        self._fresh = (self.status.text(), line)

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Save table (Ctrl+S), Save table
        as… (Ctrl+Shift+S) and Save as template…; a greyed Save table says why."""
        if not self.save_btn.isEnabled():
            self.save_btn.setToolTip("Open or start a table first" if self.table is None else
                                     f"A new table has no file yet: {hint(SAVE_AS)} chooses one"
                                     if self.path is None else "Nothing to save: nothing has changed since it was saved")
        else:
            self.save_btn.setToolTip("Write the SQL shown under \"SQL to be saved\" back to the file it was opened from")
        self.reload_row.setEnabled(self.table is not None and self.path is not None)
        self.reload_row.setToolTip("Read the open table again from its file" if self.reload_row.isEnabled()
                                   else "Open a table first" if self.table is None
                                   else "This table has no file to read again")
        return [(self.new_wielded, "new"), self.new_death, (self.open_file_row, "open"), (self.reload_row, "reload"),
                (self.save_btn, "save"), (self.save_as_btn, "save_as"), self.as_template]

    def reload(self):
        """File ▸ Reload from disk: the open table read again from its file, asking first
        when it has changes not saved. False when nothing was read."""
        if self.table is None or self.path is None:
            return False
        if self.dirty and not may_reload(self, f"Table {self.table.treasure_type}"):
            return False
        was, self.dirty = self.dirty, False
        if self.open_file(self.path):
            return True
        self.dirty = was                 # not read: the changes are still there, still unsaved
        return False

    def _show(self):
        tab = self.table
        has = tab is not None
        for b in (self.save_as_btn, self.use_btn):
            b.setEnabled(has)
        wielded = has and tab.kind == "wielded"
        self.btn_add_by_slot.setEnabled(wielded)
        self.btn_add_by_slot.setToolTip(SLOT_TIP if wielded else SLOT_OFF)
        if not wielded and self.slot_picker is not None:
            self.slot_picker.hide()
        self.save_btn.setEnabled(has and self.path is not None and self.dirty)
        projects = self.services.get("projects")
        self.as_template.setEnabled(wielded)
        self.as_template.setToolTip(
            "Save a copy of the wielded table open into your templates folder. "
            "The table open is not changed." if wielded else "Open or start a wielded table first")
        if not has:
            self.stack.setCurrentWidget(self.empty)
            self.kind_label.setText("No table open")
            self.preview.setPlainText("")
            self.checks.setPlainText("")
            self.pages.setTabText(2, "Checks")
            return
        where = os.path.basename(self.path) if self.path else "not saved"
        star = " *" if self.dirty else ""
        if tab.kind == "wielded":
            self.kind_label.setText(f"Wielded table ({where}){star}")
            self.stack.setCurrentWidget(self.stack.widget(1))
            self._fill_tree()
            self._fill_row()
        else:
            self.kind_label.setText(f"Death row ({where}){star}")
            self.stack.setCurrentWidget(self.stack.widget(2))
            self._fill_death()
        self.refresh_text()

    def refresh_text(self):
        """The SQL to be saved and the checks, from the table as it is now."""
        tab = self.table
        if tab is None:
            return
        self.preview.setPlainText(tt.text_of(tab, self.names))
        found = tt.check(tab, self.index_names)
        mark = {"error": "Fails: ", "warn": "Check: ", "note": "Note: "}
        self.checks.setPlainText("\n\n".join(mark[f.level] + f.text for f in found)
                                 or "Nothing to report.")
        self.pages.setTabText(2, f"Checks ({len(found)})" if found else "Checks")
        self.findings = found

    def _name(self, wcid):
        return self.names.get(wcid) or ""

    def _row_cells(self, it):
        r = it.row
        name = r.label or self._name(r.wcid)
        rng = r.stack_range()
        stack = "" if rng is None else (f"{rng[0]}" if rng[0] == rng[1] else f"{rng[0]}-{rng[1]}")
        pal = f"{r.palette} {tt.palette_name(r.palette)}".strip() if r.palette else ""
        return [f"{name} ({r.wcid})" if name else (f"WCID {r.wcid}" if r.wcid else tt.NO_WEENIE),
                tt.pct(it.chance),
                tt.pct(it.absolute), tt._plain(tt._f(r.probability)), stack, pal,
                tt._plain(tt._f(r.shade)) if r.shade else ""]

    def _set_text(self, n, s, parent_item=None):
        top = min(1.0, s.total)
        if s.nothing < 0.00005:             # a float total a hair under 1 included
            tail = "always gives one" if len(s.items) > 1 or top >= 1 else "always given"
        else:
            tail = f"{tt.pct(s.nothing)} chance of nothing"
        where = (f"Set {n}" if parent_item is None
                 else f"Sub-items of {self._row_cells(parent_item)[0]}, set {n}")
        return f"{where}: adds up to {tt.pct(top)}, {tail}"

    def _fill_tree(self):
        tab = self.table
        self.layout_ = lay = tt.layout(tab.rows)
        self.items_by_row = {}
        self.tree.blockSignals(True)
        self.tree.clear()
        h = self.fontMetrics().height() + 6

        def add_sets(sets, parent_node, parent_item):
            for n, s in enumerate(sets, 1):
                node = QTreeWidgetItem([self._set_text(n, s, parent_item)])
                node.setSizeHint(0, QSize(-1, h))
                node.setData(0, Qt.UserRole, None)
                (parent_node.addChild if parent_node else self.tree.addTopLevelItem)(node)
                node.setFirstColumnSpanned(True)
                for it in s.items:
                    child = QTreeWidgetItem(self._row_cells(it))
                    child.setSizeHint(0, QSize(-1, h))
                    child.setData(0, Qt.UserRole, id(it.row))
                    node.addChild(child)
                    self.items_by_row[id(it.row)] = (child, it)
                    if it.sub:
                        add_sets(it.sub, child, it)
        add_sets(lay.sets, None, None)
        if lay.tail:
            node = QTreeWidgetItem([f"Never rolled by ACE: {len(lay.tail)} row(s) after a stray "
                                    "\"returns to the level above\" (see Checks)"])
            node.setSizeHint(0, QSize(-1, h))
            self.tree.addTopLevelItem(node)
            node.setFirstColumnSpanned(True)
            for r in lay.tail:
                fake = tt.Item(r)
                child = QTreeWidgetItem(self._row_cells(fake))
                child.setSizeHint(0, QSize(-1, h))
                child.setData(0, Qt.UserRole, id(r))
                node.addChild(child)
                self.items_by_row[id(r)] = (child, fake)
        self.tree.expandAll()
        for c in range(1, self.tree.columnCount()):
            self.tree.resizeColumnToContents(c)
        # The first column as wide as its rows' names (not the set lines, which span
        # the whole row), within reason.
        fm, step = self.tree.fontMetrics(), self.tree.indentation()
        widest = max([fm.horizontalAdvance(node.text(0)) + step * (self._depth(node) + 1)
                      for node, _it in self.items_by_row.values()] + [120])
        self.tree.setColumnWidth(0, min(widest + 12, 380))
        if self.sel_row is not None and id(self.sel_row) in self.items_by_row:
            self.items_by_row[id(self.sel_row)][0].setSelected(True)
            self.tree.setCurrentItem(self.items_by_row[id(self.sel_row)][0])
        self.tree.blockSignals(False)

    @staticmethod
    def _depth(node):
        n = 0
        while node.parent() is not None:
            node, n = node.parent(), n + 1
        return n

    def _picked(self):
        got = self.tree.selectedItems()
        key = got[0].data(0, Qt.UserRole) if got else None
        hit = self.items_by_row.get(key) if key is not None else None
        self.sel_row = hit[1].row if hit else None
        self._fill_row()

    def _fill_row(self):
        r = self.sel_row
        self.row_box.setEnabled(r is not None)
        self._filling = True
        try:
            if r is None:
                self.wcid_edit.setText("")
                self.wcid_name.setText("Select a row in the table above")
                self.stack_given.setText("")
                self.unknowns.setText("")
                return
            self.wcid_edit.setText(str(r.wcid))
            name = r.label or self._name(r.wcid)
            self.wcid_name.setText(name if name else (
                "not in the name index (ACE-World) or in the current project" if r.wcid else tt.NO_WEENIE))
            self.prob.setValue(float(r.probability))
            self.stack_spin.setValue(r.stack)
            self.var.setValue(float(r.variance))
            i = self.palette.findData(r.palette)
            if i < 0:
                self.palette.addItem(f"{r.palette} - not a PaletteTemplate ACE names", r.palette)
                i = self.palette.count() - 1
            self.palette.setCurrentIndex(i)
            self.shade.setValue(float(r.shade))
            self._fill_stack_given()
            odd = [f"{u} {getattr(r, u)}" for u in tt.UNKNOWN if getattr(r, u)]
            self.unknowns.setText(
                "Columns ACE does not use (the unknown_ ones): all 0, as usual" if not odd else
                "Columns ACE does not use, kept as the file had them: " + ", ".join(odd))
        finally:
            self._filling = False

    def _fill_stack_given(self):
        r = self.sel_row
        rng = r.stack_range() if r is not None else None
        if r is None:
            text = ""
        elif rng is None:
            text = "the weenie's own (stack size is not above 0)"
        elif rng[0] == rng[1]:
            text = f"{rng[0]}, on a stackable weenie"
        else:
            text = f"{rng[0]} to {rng[1]}, on a stackable weenie"
        self.stack_given.setText(text)

    def _fill_death(self):
        d = self.table.row
        self._filling = True
        try:
            for attr, w in self.death_fields.items():
                w.setValue(float(getattr(d, attr)) if isinstance(w, QDoubleSpinBox)
                           else int(getattr(d, attr)))
        finally:
            self._filling = False
        self._fill_death_text()

    def _fill_death_text(self):
        d = self.table.row
        self.death_warn.setText(
            f"{d.treasure_type} is one of ACE's own death tables: saving this row replaces it on "
            "the server for every creature that uses it." if d.treasure_type in tt.ace_death_types()
            else "")
        self.heritage_text.setText(tt.HERITAGE.get(d.unknown_chances, "not a profile ACE has: "
                                                   "Aluvian, Gharundim or Sho at random"))
        for key in ("item", "magic", "mundane"):
            n = getattr(d, f"{key}_profile")
            self.profile_text[key].setText(tt.profile_name(key, n)
                                           or f"not a profile ACE has (1-{tt.PROFILES[key]})")

    # ---- editing ----------------------------------------------------------------------
    def _changed(self, refill=True):
        self.dirty = True
        if refill:
            self._show()
        else:
            self.kind_label.setText(self.kind_label.text().rstrip(" *") + " *")
            self.save_btn.setEnabled(self.path is not None)
            self.refresh_text()

    def _edit(self, attr, value):
        if self._filling or self.sel_row is None or self.table is None:
            return
        tt.set_value(self.table, self.sel_row, attr, value)
        self._fill_stack_given()
        self._changed(refill=False)
        self._fill_tree()

    def _death_edit(self, attr, value):
        if self._filling or self.table is None or self.table.kind != "death":
            return
        setattr(self.table.row, attr, tt._f(float(value)) if attr == "loot_quality_mod" else int(value))
        self._fill_death_text()
        self._changed(refill=False)

    def _type_changed(self, value):
        settings.save_value(K + "type", value)
        if self._filling or self.table is None:
            return
        if self._fresh is not None and self.status.text() == self._fresh[0]:
            self.status.setText(self._fresh[1](value))
            self._fresh = (self.status.text(), self._fresh[1])
        if self.table.kind == "wielded":
            self.table.treasure_type = value
            self.table.edited = True
        else:
            self.table.row.treasure_type = value
            self._fill_death_text()
        self._changed(refill=False)

    def _weenie_entered(self, text):
        if self._filling or self.sel_row is None:
            return False
        text = text.strip()
        m = re.fullmatch(r"(?:.*\()?(\d+)\)?", text)
        if m:
            wcid = int(m.group(1))
        else:
            if self._by_name is None:
                self._by_name = {}
                for w, n in self.names.items():
                    self._by_name.setdefault(n.lower(), w)
            wcid = self._by_name.get(text.lower())
            if wcid is None:
                self.say(f"No weenie named \"{text}\" in the name index: type its WCID")
                return False
        r = self.sel_row
        if wcid == r.wcid:
            return False
        tt.set_value(self.table, r, "wcid", wcid)
        r.label = self._name(wcid)
        self._changed()
        return True

    def _structural(self, fn, *args):
        if self.table is None or self.table.kind != "wielded":
            return False
        try:
            fn(self.table, *args)
        except tt.TreasureError as exc:
            self.say(str(exc))
            return False
        self._changed()
        return True

    def add_item(self):
        lay = tt.layout(self.table.rows) if self.table is not None and self.table.kind == "wielded" else None
        left = 1.0
        if lay is not None and self.sel_row is not None:
            hit = tt.find(lay, self.sel_row)
            if hit is not None:
                left = max(0.0, 1.0 - hit[1].total)
        new = tt.new_row(probability=left)
        if self._structural(tt.add_item, self.sel_row, new):
            self.sel_row = new
            self._show()
            self.say("Added with what was left of the set's 100%" if left > 0 else
                     "Added with probability 0: the set already adds up to 100%, so it is a "
                     "set of its own now, never given at 0%. Lower another row's probability "
                     "in the set it was meant for, then raise this one, to bring it into that set.")
            return True
        return False

    def open_slot_picker(self):
        """The "Add by slot" window, made the first time (when the slot table is
        read: a few milliseconds), shown again after."""
        if self.table is None or self.table.kind != "wielded":
            self.say(SLOT_OFF)
            return None
        if self.slot_picker is None:
            self.slot_picker = SlotPicker(self)
        self.slot_picker.show()
        self.slot_picker.raise_()
        return self.slot_picker

    def add_by_slot(self, wcids, share):
        """Weenies added as rows of the selected row's set (a new set when none is
        selected): their probabilities 0, or what the set leaves below 100% shared."""
        if self.table is None or self.table.kind != "wielded":
            return SLOT_OFF
        if not wcids:
            return "Tick the weenies to add first"
        anchor = self.sel_row
        left = 1.0
        if anchor is not None:
            hit = tt.find(tt.layout(self.table.rows), anchor)
            if hit is None:
                return "The selected row is not one ACE reads: pick a row in a set"
            left = max(0.0, 1.0 - hit[1].total)
        each = tt._f(left / len(wcids)) if share else 0.0
        new = []
        try:
            for w in wcids:
                row = tt.new_row(wcid=w, probability=each, label=self._name(w))
                tt.add_item(self.table, anchor, row)
                anchor = anchor or row
                new.append(row)
        except tt.TreasureError as exc:
            self.say(str(exc))
            return str(exc)
        self.sel_row = new[-1]
        self._changed()
        how = (f"sharing {tt.pct(left)}: {tt.pct(each)} each" if share and left > 0 else
               "at 0: the set was already at 100%" if share else "at 0")
        said = f"Added {len(new)} row(s) to the set, {how}"
        self.say(said)
        return said

    def add_set(self):
        new = tt.new_row(probability=1.0)
        if self._structural(tt.add_set, self.sel_row, new):
            self.sel_row = new
            self._show()
            return True
        return False

    def add_sub(self):
        if self.sel_row is None:
            self.say("Select the row the sub-item comes with first")
            return False
        new = tt.new_row(probability=1.0)
        if self._structural(tt.add_sub, self.sel_row, new):
            self.sel_row = new
            self._show()
            return True
        return False

    def remove_row(self):
        if self.sel_row is None:
            self.say("Select a row to remove")
            return False
        gone = self.sel_row
        self.sel_row = None
        if self._structural(tt.remove, gone):
            return True
        self.sel_row = gone
        return False

    def move_row(self, step):
        if self.sel_row is None:
            return False
        if self.table is None or not tt.move(self.table, self.sel_row, step):
            return False
        self._changed()
        return True

    def move_set(self, step):
        if self.sel_row is None:
            return False
        if self.table is None or not tt.move_set(self.table, self.sel_row, step):
            return False
        self._changed()
        return True

    def split_evenly(self):
        if self.sel_row is None or self.table is None:
            self.say("Select a row of the set to split")
            return False
        if not tt.split_evenly(self.table, self.sel_row):
            return False
        self._changed()
        return True

    # ---- saving and using ----------------------------------------------------------------
    def _ask_save_path(self, suggested):
        path, _ = QFileDialog.getSaveFileName(self, "Save the treasure table", suggested,
                                              "SQL files (*.sql)")
        return path

    def _save_as_clicked(self):
        if self.table is None or self._type_missing():
            return
        folder = (os.path.dirname(self.path) if self.path
                  else settings.load_value(K + "folder", "") or "")
        made = []
        if not self.path and self.table.kind == "wielded":
            # a new wielded table: the current project's treasurewield folder
            # (core/projectfolders.py), made for the dialog; a death table has no
            # project folder (he makes none)
            _name, into = projectfolders.for_current(self.services.get("projects"), projectfolders.TREASUREWIELD)
            if into:
                folder, made = into, projectfolders.make_for_dialog(into)
        path = self.ask_save_path(os.path.join(folder, tt.file_name(self.table, self.names)))
        if path:
            self.save_to(path)
        projectfolders.unmake(made)          # only a folder left empty: one saved into stays

    def save(self):
        if self.path is None:
            self._save_as_clicked()
            return
        self.save_to(self.path)

    def _gate_type(self, path):
        """(go ahead, a sentence for after the save). A wielded table whose type
        lies in ANOTHER project's treasure range is asked about once a type
        (`confirm`: save anyway, or go back); one outside its own project's
        ranges is only said. The project is the current one, else the one whose
        folder `path` is in."""
        projects = self.services.get("projects")
        if projects is None or self.table.kind != "wielded":
            return True, ""
        t = self.table.treasure_type
        own = projects.current() or getattr(projects.project_of(path)[0], "name", None)
        others = sorted({n for n, _r in projects.treasure_range_of(t) if n != own})
        if others and self._gated != t:
            if not self.confirm("Check the treasure type",
                                f"Treasure type {t} is inside the treasure type range of "
                                + ", ".join(others) + ".\n\nSave it anyway?"):
                self.say(f"Not saved: treasure type {t} is in {others[0]}'s treasure type range")
                return False, ""
            self._gated = t
        project = projects.registry.find(own) if own else None
        if project is not None and project.treasure_ranges \
                and not any(t in r for r in project.treasure_ranges):
            return True, f". Treasure type {t} is outside {project.name}'s treasure type ranges"
        return True, ""

    # ---- the window closing: asked by the shell with every panel's work -------------------
    def unsaved_work(self):
        """The open table, when it has changes not saved; a new one says that Save
        all cannot name its file."""
        if not (self.dirty and self.table is not None):
            return []
        what = f"table {self.table.treasure_type}"
        if self.path is None:
            return [what + f" (new: {hint(SAVE_AS)} asks for its file name, so Save all skips it)"]
        return [f"{what} ({os.path.basename(self.path)})"]

    def save_unsaved(self):
        """Save all: the table written into its own file; [why not]."""
        if not (self.dirty and self.table is not None):
            return []
        if self.path is None:
            return [f"table {self.table.treasure_type} not saved: it is new, so {hint(SAVE_AS)}, on the "
                    "Treasure tables panel, asks for its file name"]
        if self.save_to(self.path):
            return []
        return [f"table {self.table.treasure_type} not saved: {self.status.text()}"]

    def discard_unsaved(self):
        self.dirty = False

    def save_to(self, path):
        """Write the SQL shown to `path`, in the line endings the file was read with."""
        if self.table is None or self._type_missing():
            return False
        go, note = self._gate_type(path)
        if not go:
            return False
        text = tt.text_of(self.table, self.names)
        try:
            safewrite.write_text(path, text, "utf-8", self.newline)
        except OSError as exc:
            self.say(f"Not saved: {exc}")
            return False
        self.path = path
        self.dirty = False
        told = self.services.get("projects")
        if told is not None and hasattr(told, "wrote"):
            told.wrote(path)             # the one door every save goes through: the Project panel's Treasure page
        settings.save_value(K + "folder", os.path.dirname(path))
        self._show()
        blank = sum(1 for r in self.table.rows if not r.wcid) if self.table.kind == "wielded" else 0
        if blank:
            note += (f". {blank} row{'s have' if blank > 1 else ' has'} no weenie picked (WCID 0): "
                     "the server gives nothing for " + ("them" if blank > 1 else "it"))
        # ACE at aadedb3: DeveloperContentCommands.cs:45-70 (GetContentType has no treasure type), :283-310
        # (`/import-sql weenie N` runs every `<content>/sql/weenies/NNNNN *.sql`), :915-935 (it imports the file,
        # then looks for a weenie N and says it cannot load one: the table is in the database by then),
        # :2657-2658 (/clearcache wield). Death tables are preloaded at start (Program.cs:289); no command clears that cache.
        name = os.path.basename(path)
        t = self.table.treasure_type
        if self.table.kind == "wielded":
            how = (f"To put it on the server: 1) copy {name} into the server content folder's sql\\weenies folder; "
                   f"2) in game type /import-sql weenie {t} (it may then say it could not load weenie {t}: the table "
                   f"is in the database all the same); 3) type /clearcache wield. A weenie gives it by "
                   f"WieldedTreasureType {t}")
        else:
            how = (f"To put it on the server: 1) copy {name} into the server content folder's sql\\weenies folder; "
                   f"2) in game type /import-sql weenie {t} (it may then say it could not load weenie {t}: the row "
                   f"is in the database all the same); 3) restart the server (ACE reads death tables once at start). "
                   f"A weenie gives it by DeathTreasureType {t}")
        self.say(f"Saved {pathsay.said(path)}. {how}{note}")
        return True

    def use_on_weenie(self):
        """Point the weenie open in the Weenie panel at this table, unsaved there."""
        if self.table is None:
            return ""
        handoff = self.services.get("handoff")
        t = self.table.treasure_type
        did = WIELDED_DID if self.table.kind == "wielded" else DEATH_DID
        what = "wielded" if self.table.kind == "wielded" else "death"
        if handoff is None:
            said = "No Weenie panel to put it on"
        else:
            said = handoff.send_look({"name": f"{what} treasure table {t}",
                                      "rows": [("weenie_properties_d_i_d", did, t)]})
        if self.dirty or self.path is None:
            said += ". This table is not saved yet: the server needs it imported too"
        self.say(said)
        return said


class SlotModel(QAbstractListModel):
    """The weenies of one slot, each line made when the slot is picked; `data()`
    hands back what it holds."""

    def __init__(self, height, parent=None):
        super().__init__(parent)
        self.rows, self.ticked, self.height = [], set(), height

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows, self.ticked = rows, set()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        wcid, text = self.rows[index.row()]
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return text
        if role == Qt.CheckStateRole:
            return Qt.Checked if wcid in self.ticked else Qt.Unchecked
        if role == Qt.UserRole:
            return wcid
        if role == Qt.SizeHintRole:
            return QSize(240, self.height)
        return None

    def flags(self, index):
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.CheckStateRole or not index.isValid():
            return False
        wcid = self.rows[index.row()][0]
        on = value in (Qt.Checked, Qt.Checked.value)
        (self.ticked.add if on else self.ticked.discard)(wcid)
        self.dataChanged.emit(index, index, [Qt.CheckStateRole])
        return True

    def ticked_in_order(self):
        return [w for w, _t in self.rows if w in self.ticked]


class SlotPicker(QDialog):
    """Pick a slot, tick the weenies that equip there, add them to the set."""

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.setWindowTitle("Add by slot")
        self.slots = slotlib.shipped()
        v = QVBoxLayout(self)
        top = QWidget()
        f = Flow(top)
        f.addWidget(QLabel("Slot"))
        self.slot = narrow(QComboBox(), 24)
        self.slot.setToolTip("The EquipMask bit a weenie's ValidLocations must include "
                             "(EquipMask.cs:9-42); a piece covering several is listed under each")
        for bit, _name, words in slotlib.slots():
            self.slot.addItem(f"{words} - {self.slots.count(bit)}", bit)
        f.addWidget(self.slot)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by name, WCID or coverage")
        self.filter.setMinimumWidth(120)
        f.addWidget(self.filter)
        v.addWidget(top)
        self.model = SlotModel(panel.fontMetrics().height() + 6, self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.filter.textChanged.connect(self.proxy.setFilterFixedString)
        self.view = QListView()
        self.view.setModel(self.proxy)
        self.view.setUniformItemSizes(True)
        v.addWidget(self.view, 1)
        ways = QWidget()
        f = Flow(ways)
        self.share = QRadioButton("Share what is left of the set's 100% evenly")
        self.zero = QRadioButton("Leave at 0")
        f.addWidget(self.share)
        f.addWidget(self.zero)
        (self.zero if settings.load_value(K + "slotzero", False, cast=bool) else self.share).setChecked(True)
        self.zero.toggled.connect(lambda on: settings.save_value(K + "slotzero", on))
        v.addWidget(ways)
        rule = QLabel(SHARE_RULE)
        rule.setWordWrap(True)
        holder = scrolling(rule)
        holder.setFixedHeight(self.fontMetrics().height() * 4 + 10)
        v.addWidget(holder)
        bar = QWidget()
        f = Flow(bar)
        for text, fn in (("Tick all shown", lambda: self.tick_shown(True)),
                         ("Untick all shown", lambda: self.tick_shown(False)),
                         ("Add ticked to the set", self.add_ticked),
                         ("Close", self.hide)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            f.addWidget(b)
            if text.startswith("Add"):
                self.add_btn = b
        v.addWidget(bar)
        self.said = QLabel(self.slots.problem)
        v.addWidget(self.said)
        self.slot.currentIndexChanged.connect(lambda _i: self.fill())
        self.fill()
        self.resize(560, 520)

    def fill(self):
        """The weenies of the slot picked: name, WCID and everything they cover."""
        bit = self.slot.currentData()
        names = self.panel.names
        rows = []
        for wcid, mask in self.slots.in_slot(bit or 0):
            name = names.get(wcid) or "(not in the name index)"
            rows.append((wcid, f"{name} ({wcid}) - {slotlib.coverage(mask)}"))
        rows.sort(key=lambda r: (r[1].lower(), r[0]))
        self.model.set_rows(rows)

    def pick_slot(self, bit):
        i = self.slot.findData(bit)
        if i >= 0:
            self.slot.setCurrentIndex(i)
        return i >= 0

    def tick_shown(self, on):
        for r in range(self.proxy.rowCount()):
            self.proxy.setData(self.proxy.index(r, 0), Qt.Checked if on else Qt.Unchecked,
                               Qt.CheckStateRole)

    def add_ticked(self):
        wcids = self.model.ticked_in_order()
        said = self.panel.add_by_slot(wcids, share=self.share.isChecked())
        self.said.setText(said)
        if said.startswith("Added"):
            self.model.set_rows(self.model.rows)        # untick what went in
        return said


def build(services):
    return TreasurePanel(services)
