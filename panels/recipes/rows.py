"""The tables of requirement rows and mod rows.

A requirement is shown in the table of the object it is tested on (target, source,
player: `RequirementType`), so a row's "who" is where it sits and not a column to
get wrong. A mod row has its object in a column, since one group changes several.

Every row is its model object: editing a cell writes that field and nothing else,
and the table is rebuilt only when the rows themselves change (added, removed, or a
row's value type changed, which changes what its other cells may hold). The sentence
at the end of a row says in words what ACE does with it (core/recipe/meaning.py).

Nothing here is computed while drawing: a cell's editors are made when the table is
filled, and the property lists are worked out once per run.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QGroupBox, QLabel,
                               QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget)

from core import propmeta, rightclick
from core.enums._generated import ENUMS
from core.recipe import meaning
from core.recipe.model import KINDS, OWNERS, ModRow, Requirement
from core.roomy import Flow, narrow

from core.recipe.recipewidgets import NumEdit, PickCombo

KIND_LABELS = {"int": "Whole number (int)", "d_i_d": "Data id (d_i_d)",
               "i_i_d": "Object id (i_i_d)", "float": "Decimal (float)",
               "string": "Text (string)", "bool": "Yes / no (bool)"}
NO_PROPERTY = "0  (pick a property)"

_props = {}
_spells = []


def property_choices(kind):
    """[(id, 'id  Name')] of every property the kind's enum has, worked out once."""
    if kind not in _props:
        _props[kind] = [(v, f"{v}  {n}") for v, n in propmeta.available_properties(OWNERS[kind])]
    return _props[kind]


def spell_choices():
    if not _spells:
        seen = set()
        for name, v in (ENUMS.get("SpellId") or {}).items():
            if v not in seen and v != 0:
                seen.add(v)
                _spells.append((v, f"{v}  {name}"))
        _spells.sort()
    return _spells


def labelled(choices):
    return [(v, f"{v}  {n}") for v, n in choices]


def default_value(kind):
    return {"float": 0.0, "string": "", "bool": False}.get(kind, 0)


def value_editor(kind, current, on_change):
    """The editor for one row's value, by value type."""
    if kind == "string":
        w = QLineEdit("" if current is None else str(current))
        w.textEdited.connect(on_change)
        return w
    if kind == "bool":
        w = narrow(QComboBox(), 6)
        w.addItem("False", False)
        w.addItem("True", True)
        w.setCurrentIndex(1 if current else 0)
        w.currentIndexChanged.connect(lambda i: on_change(bool(i)))
        return w
    w = NumEdit({"float": "float", "int": "int"}.get(kind, "uint"))
    w.show_value(current if current is not None else 0)
    w.changed.connect(on_change)
    return w


class _Table(QGroupBox):
    """The common frame: a title, a note, the table, and its add and remove buttons."""
    HEADERS = ()
    ADD = "+ Add a row"

    def __init__(self, panel, title, note):
        super().__init__(title)
        self.panel = panel
        self.rows = []
        lay = QVBoxLayout(self)
        if note:
            n = QLabel(note)
            n.setWordWrap(True)
            lay.addWidget(n)
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setMinimumHeight(70)
        lay.addWidget(self.table)
        bar = QWidget()
        flow = Flow(bar)
        self.add_button = QPushButton(self.ADD)
        self.remove_button = QPushButton("Remove the selected row")
        flow.addWidget(self.add_button)
        flow.addWidget(self.remove_button)
        lay.addWidget(bar)
        self.add_button.clicked.connect(self.add_row)
        self.remove_button.clicked.connect(self.remove_selected)
        # a right click on a row: its Remove the selected row (core/rightclick.py)
        rightclick.attach(self.table, lambda hit: [self.remove_button] if hit is not None else [])

    def cell(self, r, c, widget):
        self.table.setCellWidget(r, c, widget)

    def fit(self):
        t = self.table
        t.resizeRowsToContents()
        h = t.horizontalHeader().height() + 4 + sum(t.rowHeight(i) for i in range(t.rowCount()))
        t.setFixedHeight(max(90, min(h, 420)))
        self.fit_columns()

    def fit_columns(self):
        """Every column but the last takes its header's words or its widest control, whichever is
        wider (a column of 100 pixels cut "Compare (blocks when it)" and "Whole number"); the
        last takes the rest, and the dividers still drag."""
        t = self.table
        head = t.horizontalHeader()
        header_font = head.fontMetrics()
        for c in range(t.columnCount() - 1):
            want = header_font.horizontalAdvance(t.horizontalHeaderItem(c).text()) + 24
            for r in range(t.rowCount()):
                w = t.cellWidget(r, c)
                if w is not None:
                    want = max(want, w.sizeHint().width() + 8)
            t.setColumnWidth(c, want)

    def selected(self):
        r = self.table.currentRow()
        return r if 0 <= r < len(self.rows) else None


class RequirementTable(_Table):
    """The requirements tested on one object. `index` is its RequirementType; None is
    the table of rows naming an object ACE never tests (shown only when there are some)."""
    ADD = "+ Add Requirement"
    HEADERS = ("Type", "Stat ID", "Compare (blocks when it)", "Value", "Fail Message",
               "What it means")

    def __init__(self, panel, index, title):
        note = ("" if index is not None else
                "ACE tests only the target (0), source (1) and player (2): these rows "
                "name another object and are never checked.")
        super().__init__(panel, title, note)
        self.index = index

    def load(self, recipe):
        self.recipe = recipe
        self.rows = [q for q in recipe.requirements if self._mine(q)]
        t = self.table
        t.setRowCount(0)
        t.setRowCount(len(self.rows))
        for r, q in enumerate(self.rows):
            self._fill_row(r, q)
        self.fit()
        self.setVisible(self.index is not None or bool(self.rows))

    def _mine(self, q):
        return q.index == self.index if self.index is not None else q.index not in (0, 1, 2)

    def _fill_row(self, r, q):
        kind = PickCombo([(k, KIND_LABELS[k]) for k in KINDS], letters=14)
        kind.set_value(q.kind)
        kind.picked.connect(lambda v, q=q: self._set_kind(q, v))
        self.cell(r, 0, kind)

        prop = PickCombo(property_choices(q.kind), letters=22, blank=NO_PROPERTY)
        prop.set_value(q.stat)
        prop.picked.connect(lambda v, q=q, r=r: self._set(q, "stat", v, r))
        self.cell(r, 1, prop)

        comp = PickCombo(labelled(meaning.compare_choices(q.kind)), letters=16)
        comp.set_value(q.enum)
        comp.picked.connect(lambda v, q=q, r=r: self._set(q, "enum", v, r))
        self.cell(r, 2, comp)

        val = value_editor(q.kind, q.value, lambda v, q=q, r=r: self._set(q, "value", v, r))
        if q.enum in meaning.COMPARE_NO_VALUE:
            val.setToolTip("Not read: this comparison only asks whether the property is there.")
        self.cell(r, 3, val)

        msg = QLineEdit("" if q.message is None else q.message)
        msg.setToolTip("Sent to the player when this row blocks the craft "
                       "(RecipeManager.cs:977-978).")
        msg.textEdited.connect(lambda text, q=q: self._set(q, "message", text or None))
        self.cell(r, 4, msg)

        mean = QLabel(self._meaning(q))
        mean.setWordWrap(True)
        mean.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.cell(r, 5, mean)

    def _meaning(self, q):
        if q.stat == 0:
            return "(pick a property)"
        name = meaning.name_of(OWNERS[q.kind], q.stat) or f"property {q.stat}"
        return meaning.describe_requirement(q, name)

    def _set(self, q, field, value, r=None):
        setattr(q, field, value)
        if r is not None and r < self.table.rowCount():
            w = self.table.cellWidget(r, 5)
            if w is not None:
                w.setText(self._meaning(q))
        self.panel.changed()

    def _set_kind(self, q, kind):
        if kind == q.kind:
            return
        q.kind, q.stat, q.value = kind, 0, default_value(kind)
        if kind == "string" and q.enum not in meaning.COMPARE_TEXT:
            q.enum = 6
        self.load(self.recipe)
        self.panel.changed()

    def add_row(self):
        q = Requirement("int", self.index if self.index is not None else 0, 0, 0, 6, None)
        self.recipe.requirements.append(q)
        self.load(self.recipe)
        self.table.setCurrentCell(len(self.rows) - 1, 0)
        self.panel.changed()

    def remove_selected(self):
        r = self.selected()
        if r is None:
            return
        self.recipe.requirements.remove(self.rows[r])
        self.load(self.recipe)
        self.panel.changed()


class ModTable(_Table):
    """The rows of one mod group."""
    ADD = "+ Add Modification"
    HEADERS = ("Mod Type", "Applies to", "Operation", "Stat ID", "Value", "Source",
               "What it does")

    def __init__(self, panel, group):
        super().__init__(panel, "Changes", "")
        self.group = group
        self.load()

    def load(self):
        self.rows = self.group.rows
        t = self.table
        t.setRowCount(0)
        t.setRowCount(len(self.rows))
        for r, m in enumerate(self.rows):
            self._fill_row(r, m)
        self.fit()

    def _fill_row(self, r, m):
        kind = PickCombo([(k, KIND_LABELS[k]) for k in KINDS], letters=14)
        kind.set_value(m.kind)
        kind.picked.connect(lambda v, m=m: self._set_kind(m, v))
        self.cell(r, 0, kind)

        obj = PickCombo(labelled(meaning.mod_objects()), letters=16)
        obj.set_value(m.index)
        obj.picked.connect(lambda v, m=m, r=r: self._set(m, "index", v, r))
        self.cell(r, 1, obj)

        op = PickCombo(labelled(meaning.operation_choices(m.kind)), letters=16)
        op.set_value(m.enum)
        op.picked.connect(lambda v, m=m: self._set_op(m, v))
        op.setToolTip(meaning.OPERATION_HELP.get(m.enum, ""))
        self.cell(r, 2, op)

        spell = m.kind == "int" and m.enum == 7
        prop = PickCombo(spell_choices() if spell else property_choices(m.kind), letters=22,
                         blank="0  (pick a spell)" if spell else NO_PROPERTY)
        prop.set_value(m.stat)
        prop.picked.connect(lambda v, m=m, r=r: self._set(m, "stat", v, r))
        if spell:
            prop.setToolTip("The spell's id: ACE adds this spell to the object's spellbook.")
        self.cell(r, 3, prop)

        if spell:
            val = QLabel("not read")
            val.setToolTip("An AddSpell row takes the spell from the property column; "
                           "ACE does not read the value (RecipeManager.cs:1303-1309).")
        else:
            val = value_editor(m.kind, m.value, lambda v, m=m, r=r: self._set(m, "value", v, r))
        self.cell(r, 4, val)

        src = PickCombo(labelled(meaning.source_choices()), letters=8)
        src.set_value(m.source)
        src.picked.connect(lambda v, m=m, r=r: self._set(m, "source", v, r))
        src.setToolTip("Where a copy reads from. Only the copy operations read it.")
        self.cell(r, 5, src)

        mean = QLabel(self._meaning(m))
        mean.setWordWrap(True)
        mean.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.cell(r, 6, mean)

    def _meaning(self, m):
        owner = "SpellId" if (m.kind == "int" and m.enum == 7) else OWNERS[m.kind]
        name = meaning.name_of(owner, m.stat) or (
            "(no property picked)" if m.stat == 0 else f"property {m.stat}")
        return meaning.describe_mod(m, name)

    def _set(self, m, field, value, r=None):
        setattr(m, field, value)
        if r is not None and r < self.table.rowCount():
            w = self.table.cellWidget(r, 6)
            if w is not None:
                w.setText(self._meaning(m))
        self.panel.changed()

    def _set_kind(self, m, kind):
        if kind == m.kind:
            return
        m.kind, m.stat, m.value = kind, 0, default_value(kind)
        if m.enum not in meaning.HANDLED_OPERATIONS[kind]:
            m.enum = 1
        self.load()
        self.panel.changed()

    def _set_op(self, m, op):
        was_spell = m.kind == "int" and m.enum == 7
        m.enum = op
        if m.kind == "int" and op == 7:
            m.stat, m.value = 0, -1          # ACE-World's AddSpell rows carry -1 here
        elif was_spell:
            m.stat = 0
        self.load()
        self.panel.changed()

    def add_row(self):
        m = ModRow("int", 0 if self.group.executes_on_success else 4, 0, 0, 1, 0)
        self.group.rows.append(m)
        self.load()
        self.table.setCurrentCell(len(self.rows) - 1, 0)
        self.panel.changed()

    def remove_selected(self):
        r = self.selected()
        if r is None:
            return
        del self.group.rows[r]
        self.load()
        self.panel.changed()
