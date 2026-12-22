"""The Treasure table editor, the half a table tab is made of: a wielded-treasure table or a death-treasure
row, edited as ACE rolls it (the tree of sets and rows, the row form, the death row's three boxes, Add by
slot), with the SQL it saves shown as it changes.

`TableTab` (`tabletab.py`) subclasses `TreasurePanel` and does not run its `__init__`: it builds the pieces
and the saving, this holds the editing. Step 14 took out the rest of the old whole panel (its Base ACE and
Templates lists, its own File rows, Open file, New, Reload and its Save), which the Library, the New window
and the tab's own rows replaced.

The reading, writing, layout and checks are `core/weenie/treasuretables.py` (its docstring has every ACE
fact, with file and lines); this is the screen over them. A table is laid out and written again after every
edit: under 20ms for 4008, ACE-World's largest (60 KB, so a treasure file is read on the GUI thread, and
anything over 1 MB is refused).

The pointer property is a DID: WieldedTreasureType is `weenie_properties_d_i_d` 32
and DeathTreasureType 35 (`ACE.Entity/Enum/Properties/PropertyDataId.cs:50, 53`),
not the int properties of the same numbers (ChannelsActive, AllegianceFollowers).
"""
import os
import re

from PySide6.QtCore import QAbstractListModel, QModelIndex, QSize, QSortFilterProxyModel, QStringListModel, Qt
from PySide6.QtWidgets import (QCompleter, QComboBox, QDialog, QRadioButton, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QLabel, QLineEdit, QListView, QMessageBox,
                               QPushButton, QSpinBox, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from core.counting import counted
from core import pathsay, projectfolders, prompts, safewrite, settings, templateproject
from core.enums._generated import ENUMS
from core import rightclick
from core.roomy import Flow, narrow, scrolling, wrapping_row
from core.weenie import slots as slotlib
from core.weenie import treasuretables as tt

K = "treasure/"
SET_ROLE = Qt.UserRole + 1               # a set heading's first row (its id): the set it names
REMOVE_SET = "Remove set"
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
TEMPLATE_PROMPT = "treasure.template"          # core/prompts.py: the save confirmation that can be turned off


def ask(parent, title, text):
    """A yes or no from the user; the default is no."""
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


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


    # ---- building -------------------------------------------------------------------


    # the wielded editor's three pieces: the panel stacks them; a Treasure table tab puts the bar over the
    # tree and the selected row's form in the right pane (`tabletab.py`)
    def _table_tree(self):
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Gives", "Chance in its set", "Given", "probability",
                                   "Stack", "Palette", "Shade"])
        self.tree.setToolTip("The table as ACE rolls it: each set is one roll that gives at most "
                             "one of its rows; a row's sub-items are rolled only when it is given")
        self.tree.itemSelectionChanged.connect(self._picked)
        self.tree.setMinimumHeight(120)
        return self.tree

    def _tree_bar(self):
        bar = QWidget()
        f = Flow(bar)
        for text, tip, fn in (
                ("Add item", "A row at the end of the selected row's set, or of the selected set (a new "
                             "set when nothing is selected)", self.add_item),
                ("Add by slot…", SLOT_TIP, self.open_slot_picker),
                ("New set", "A new set - one more roll - at the selected row's or set's level", self.add_set),
                ("Add sub-item", "A row given with the selected one, only when it is given "
                                 "(arrows with a bow); on a set, with its last row", self.add_sub),
                ("Remove", "Take the selected row out, with its sub-items; on a set, the whole set, after "
                           "asking", self.remove_row),
                ("Up", "Move the selected row up in its set; on a set, the whole set one earlier", lambda: self.move_row(-1)),
                ("Down", "Move the selected row down in its set; on a set, the whole set one later", lambda: self.move_row(1)),
                ("Set up", "Move the selected row's whole set up", lambda: self.move_set(-1)),
                ("Set down", "Move the selected row's whole set down", lambda: self.move_set(1)),
                ("Split set evenly", "Give every row of the selected row's (or selected) set the same "
                                     "probability, sharing the set's total (100% when it is 0 or "
                                     "past 100%)", self.split_evenly)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            f.addWidget(b)
            setattr(self, "btn_" + re.sub(r"\W+", "_", text.lower()).strip("_"), b)
        # a right click on a row: every button under the tree; on empty space the three that
        # need no row picked (core/rightclick.py)
        rightclick.attach(self.tree, self._tree_rows)
        self.tree_bar = bar
        return bar

    def _row_form(self):
        box = QGroupBox("The selected row")
        form = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.wcid_edit = QLineEdit()
        self.wcid_edit.setToolTip(TIPS["wcid"])
        self.wcid_edit.setPlaceholderText("search/enter a weenie")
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
        return box

    def _death_editor(self, beside=False):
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
        boxes = v
        if beside:          # a Treasure table tab: the three side by side, wrapping when narrow (`core.roomy.Flow`)
            row = QWidget()
            boxes = Flow(row)
            v.addWidget(row)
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
            boxes.addWidget(box)
        v.addStretch(1)
        return scrolling(w)

    def _dfield(self, form, attr, label, widget):
        self.death_fields[attr] = widget
        widget.valueChanged.connect(lambda x, a=attr: self._death_edit(a, x))
        form.addRow(label, widget)

    # ---- opening ----------------------------------------------------------------------

    def _tree_rows(self, hit):
        """The table tree's right click: the buttons under it, in their order."""
        adding = [self.btn_add_item, self.btn_add_by_slot, self.btn_new_set]
        if hit is None:
            return adding
        return adding + [self.btn_add_sub_item, None, self.btn_remove, None, self.btn_up, self.btn_down,
                         self.btn_set_up, self.btn_set_down, None, self.btn_split_set_evenly]


    # ---- the templates (core/templateproject.py) ------------------------------------


    def _confirm_template(self, text):
        """The question before a copy is saved as a template: one that can be turned
        off (`core/prompts.py`), since the copy is a new file and never replaces one."""
        swap = prompts.swapped(self, "confirm", self._confirm_own)
        return prompts.ask(TEMPLATE_PROMPT, self, AS_TEMPLATE, text,
                           instead=None if swap is None else (lambda: swap(AS_TEMPLATE, text)))

    def save_as_template(self):
        """Write a copy of the table open into the templates folder's treasurewield
        folder (a death row: treasuredeath); the table open stays as it is. Says what it did."""
        tab = self.table
        if tab is None:
            self.say("Open or start a table first")
            return self.status.text()
        projects = self.services.get("projects")
        new = tab.treasure_type
        death = tab.kind == "death"
        folder_kind = projectfolders.TREASUREDEATH if death else projectfolders.TREASUREWIELD
        if not self._confirm_template(f"Save a copy of this {'death row' if death else 'table'} into your templates folder, "
                                         f"as treasure type {new}?\n\nThe table open is not changed."):
            self.say("Not saved as a template")
            return self.status.text()
        was_edited = getattr(tab, "edited", False)
        try:
            if not death:
                tab.edited = True
            text = tt.text_of(tab, self.names)
            name = tt.file_name(tab, self.names)
        finally:
            if not death:
                tab.edited = was_edited
        try:
            path, tpl = templateproject.save_file(projects, folder_kind, name,
                                                  text.replace("\n", self.newline) if self.newline != "\n" else text)
        except templateproject.TemplateError as exc:
            self.say(str(exc))
            return str(exc)
        self.templates.refresh()
        self.say(f"Saved as template {'death row' if death else 'table'} {new} in {tpl}: {os.path.basename(path)}. "
                 "The table open is unchanged")
        return self.status.text()


    def _type_missing(self):
        """True, and says why, when the table open has treasure type 0: the type was
        offered none and none has been typed (the Weenies panel's "A WCID has to be a
        positive whole number")."""
        if self.table is not None and self.table.treasure_type <= 0:
            self.say("Not saved: a treasure type has to be a positive whole number: type one in the "
                     "Treasure type box")
            return True
        return False


    # ---- showing ----------------------------------------------------------------------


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
        return f"{self._set_where(n, parent_item)}: adds up to {tt.pct(top)}, {tail}"

    def _set_where(self, n, parent_item=None):
        """A set's heading's name: "Set 3", or "Sub-items of Apple (258), set 1"."""
        return (f"Set {n}" if parent_item is None
                else f"Sub-items of {self._row_cells(parent_item)[0]}, set {n}")

    def _fill_tree(self):
        tab = self.table
        self.layout_ = lay = tt.layout(tab.rows)
        self.items_by_row = {}
        self.sets_by_row = {}               # a set's heading, by its first row: (node, its name)
        self.tree.blockSignals(True)
        self.tree.clear()
        h = self.fontMetrics().height() + 6

        def add_sets(sets, parent_node, parent_item):
            for n, s in enumerate(sets, 1):
                node = QTreeWidgetItem([self._set_text(n, s, parent_item)])
                node.setSizeHint(0, QSize(-1, h))
                node.setData(0, Qt.UserRole, None)
                node.setData(0, SET_ROLE, id(s.items[0].row))
                self.sets_by_row[id(s.items[0].row)] = (node, self._set_where(n, parent_item), s.items[0].row)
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
            node = QTreeWidgetItem([f"Never rolled by ACE: {counted(len(lay.tail), 'row')} after a stray "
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
        elif self.sel_row is None and getattr(self, "sel_set", None) is not None:
            got = self.sets_by_row.get(id(self.sel_set))
            if got is None:
                self.sel_set = None
            else:
                got[0].setSelected(True)
                self.tree.setCurrentItem(got[0])
        self.tree.blockSignals(False)
        self._light_buttons()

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
        # a set's heading: the set, by its first row (Add item, New set and Remove act on it)
        head = self.sets_by_row.get(got[0].data(0, SET_ROLE)) if got and hit is None else None
        self.sel_set = head[2] if head else None
        self._fill_row()
        self._light_buttons()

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
            self.wcid_edit.setText(str(r.wcid) if r.wcid else "")   # a row with no weenie yet: the field empty, its placeholder showing
            name = r.label or self._name(r.wcid)
            self.wcid_name.setText(name if name else (
                "not in the name index (ACE-World) or in the current project" if r.wcid else ""))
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


    def _weenie_entered(self, text):
        if self._filling or self.sel_row is None:
            return False
        text = text.strip()
        if not text:                    # cleared: nothing is entered; a row that has a weenie shows it again
            if self.sel_row.wcid:
                self._fill_row()
            return False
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
        anchor = self._anchor()
        if lay is not None and anchor is not None:
            hit = tt.find(lay, anchor)
            if hit is not None:
                left = max(0.0, 1.0 - hit[1].total)
        new = tt.new_row(probability=left)
        if self._structural(tt.add_item, anchor, new):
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
        """Weenies added as rows of the selected row's set, or of the selected set (a new set when
        neither is selected): their probabilities 0, or what the set leaves below 100% shared."""
        if self.table is None or self.table.kind != "wielded":
            return SLOT_OFF
        if not wcids:
            return "Tick the weenies to add first"
        anchor = self._anchor()                   # the selected row, or the selected set's first row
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
        said = f"Added {counted(len(new), 'row')} to the set, {how}"
        self.say(said)
        return said

    def _anchor(self):
        """The row an edit of a set goes by: the selected row, or the first row of the selected set."""
        return self.sel_row if self.sel_row is not None else getattr(self, "sel_set", None)

    def add_set(self):
        new = tt.new_row(probability=1.0)
        if self._structural(tt.add_set, self._anchor(), new):
            self.sel_row = new
            self._show()
            return True
        return False

    def add_sub(self):
        parent = self.sel_row
        if parent is None and getattr(self, "sel_set", None) is not None:
            hit = tt.find(tt.layout(self.table.rows), self.sel_set)
            parent = hit[1].items[-1].row if hit is not None else None   # a set's heading: its last row
        if parent is None:
            self.say("Select the row the sub-item comes with first")
            return False
        new = tt.new_row(probability=1.0)
        if self._structural(tt.add_sub, parent, new):
            self.sel_row = new
            self._show()
            return True
        return False

    def remove_row(self):
        if self.sel_row is None and getattr(self, "sel_set", None) is not None:
            return self.remove_set()
        if self.sel_row is None:
            self.say("Select a row to remove")
            return False
        gone = self.sel_row
        self.sel_row = None
        if self._structural(tt.remove, gone):
            return True
        self.sel_row = gone
        return False

    def remove_set(self):
        """The selected set with its rows and their sub-items, once the user says yes: the
        question says how many rows go with it."""
        first = self.sel_set
        got = self.sets_by_row.get(id(first)) if first is not None else None
        hit = tt.find(tt.layout(self.table.rows), first) if got is not None else None
        if hit is None:
            self.say("Select a set to remove")
            return False
        n = tt.rows_in(hit[1])
        what = f"the {n} items in it" if n > 1 else "the 1 item in it"
        if not self.confirm(REMOVE_SET, f"Remove {got[1]} and {what} (sub-items included)?"):
            return False
        if not self._structural(tt.remove_set, first):
            return False
        self.sel_set = None
        self.say(f"Removed {got[1]} and {what}")
        return True

    def move_row(self, step):
        if self.sel_row is None:
            return self._move_picked_set(step)      # a set's heading: Up and Down are Set up and Set down
        if self.table is None or not tt.move(self.table, self.sel_row, step):
            return False
        self._changed()
        return True

    def move_set(self, step):
        if self.sel_row is None:
            return self._move_picked_set(step)
        if self.table is None or not tt.move_set(self.table, self.sel_row, step):
            return False
        self._changed()
        return True

    def _move_picked_set(self, step):
        """The picked set's heading moved one set earlier (-1) or later (+1) at its level, its rows and
        their sub-items with it."""
        if self.table is None or getattr(self, "sel_set", None) is None:
            return False
        if not tt.move_set(self.table, self.sel_set, step):
            return False
        self._changed()
        return True

    def split_evenly(self):
        anchor = self._anchor()
        if anchor is None or self.table is None:
            self.say("Select a row of the set to split")
            return False
        if not tt.split_evenly(self.table, anchor):
            return False
        self._changed()
        return True

    def _light_buttons(self):
        """On a set's heading, Up, Down, Set up and Set down are greyed where the set cannot move
        (the first set at its level cannot go earlier, the last later); every button is live otherwise."""
        names = ("btn_up", "btn_down", "btn_set_up", "btn_set_down")
        if not all(hasattr(self, n) for n in names):
            return
        can = {-1: True, 1: True}
        first = getattr(self, "sel_set", None) if self.sel_row is None else None
        hit = tt.find(self.layout_, first) if first is not None and getattr(self, "layout_", None) else None
        if hit is not None:
            at = hit[0].index(hit[1])
            can = {-1: at > 0, 1: at < len(hit[0]) - 1}
        for name, step in zip(names, (-1, 1, -1, 1)):
            getattr(self, name).setEnabled(can[step])

    # ---- saving and using ----------------------------------------------------------------


    # ---- the window closing: asked by the shell with every panel's work -------------------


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
            said = "No weenie tab to put it on"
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
        self.filter.setPlaceholderText("Name or WCID")
        self.filter.setToolTip("Filter by name, WCID or coverage")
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
        ticks, ends = [], []
        for text, fn in (("Tick all shown", lambda: self.tick_shown(True)),
                         ("Untick all shown", lambda: self.tick_shown(False)),
                         ("Add ticked to the set", self.add_ticked),
                         ("Close", self.hide)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            (ends if fn in (self.add_ticked, self.hide) else ticks).append(b)
            if text.startswith("Add"):
                self.add_btn = b
        v.addWidget(wrapping_row(*ends, left=ticks))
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


