"""The generator tab: what this weenie spawns, and whether it actually will.

The second half is the point. A generator that never fires looks identical to one
that works, which is how a magic mob sat there dropping nothing because of one
missing int property. `core/weenie/genrules` holds the rules, each traced to a line
of ACE; this tab shows what they say and keeps saying it as rows are edited.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox,
                               QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QSplitter, QStyledItemDelegate, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core.counting import counted
from core import rightclick, settings
from core.theme import DIM

from .common import commit_open
from .weeniepicker import pick_into
from core.flagpicker import FlagEdit, put as put_flags
from core.flags import is_flag_enum, read as read_flags
from core.propmeta import enum_choices
from core.search import attach_search, resolve_combo
from core.weenie.genrules import (ERROR, NOTE, PLACEHOLDER_WCID, WARNING,
                                  check)

TABLE = "weenie_properties_generator"

# (column, heading, kind). "enum" names the enum backing it; everything else is
# typed in. The order is the order ACE writes them, so the table reads like the file.
COLUMNS = [
    ("object_Id", "Owner", "readonly"),
    ("probability", "Probability", "float"),
    ("weenie_Class_Id", "Spawns (WCID)", "int"),
    ("_spawns", "Name", "derived"),
    ("delay", "Delay", "float"),
    ("init_Create", "Init", "int"),
    ("max_Create", "Max", "int"),
    ("when_Create", "When", "RegenerationType"),
    ("where_Create", "Where", "RegenLocationType"),
    ("stack_Size", "Stack", "int"),
    ("palette_Id", "Palette", "int"),
    ("shade", "Shade", "float"),
    ("obj_Cell_Id", "Cell", "hex"),
    ("origin_X", "X", "float"),
    ("origin_Y", "Y", "float"),
    ("origin_Z", "Z", "float"),
    ("angles_W", "W", "float"),
    ("angles_X", "aX", "float"),
    ("angles_Y", "aY", "float"),
    ("angles_Z", "aZ", "float"),
]

ENUM_KINDS = {"RegenerationType", "RegenLocationType"}

NEW_ROW = {"probability": -1, "weenie_Class_Id": 0, "delay": 0, "init_Create": 1,
           "max_Create": 1, "when_Create": 1, "where_Create": 4, "stack_Size": -1,
           "palette_Id": 0, "shade": 0, "obj_Cell_Id": 0, "origin_X": 0,
           "origin_Y": 0, "origin_Z": 0, "angles_W": 1, "angles_X": 0,
           "angles_Y": 0, "angles_Z": 0}

LEVEL_COLOUR = {ERROR: "#d9534f", WARNING: "#d8973c", NOTE: "#6c8ebf"}
LEVEL_WORD = {ERROR: "will not work", WARNING: "check this", NOTE: "worth knowing"}


class _Delegate(QStyledItemDelegate):
    """A searchable combo for the two enum columns, a plain field for the rest."""

    def __init__(self, tab):
        super().__init__(tab)
        self.tab = tab

    def _kind(self, col):
        return COLUMNS[col][2]

    def createEditor(self, parent, option, index):
        kind = self._kind(index.column())
        if kind not in ENUM_KINDS:
            return super().createEditor(parent, option, index)
        if is_flag_enum(kind):
            # where_Create combines: Specific | Treasure is a real and common value.
            return FlagEdit(kind, parent)
        box = QComboBox(parent)
        for value, label in enum_choices(kind):
            box.addItem(label, value)
        attach_search(box, "Type to search, or enter a combined value")
        return box

    def setEditorData(self, editor, index):
        if isinstance(editor, FlagEdit):
            editor.set_value(index.data(Qt.UserRole))
            return None
        if not isinstance(editor, QComboBox):
            return super().setEditorData(editor, index)
        raw = index.data(Qt.UserRole)
        hit = editor.findData(raw)
        if hit >= 0:
            editor.setCurrentIndex(hit)
        else:
            editor.setEditText("" if raw is None else str(raw))

    def setModelData(self, editor, model, index):
        if isinstance(editor, FlagEdit):
            note = put_flags(editor, model, index)
            if note:
                self.tab.panel.status.setText(f"Not changed: {note}")
            return None
        if not isinstance(editor, QComboBox):
            return super().setModelData(editor, model, index)
        value, _note = resolve_combo(editor, _as_int)
        model.setData(index, "" if value is None else str(value), Qt.EditRole)


def _as_int(text):
    try:
        t = str(text).strip()
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except (TypeError, ValueError):
        return None


def _as_num(text, previous):
    t = (str(text) or "").strip()
    if t == "" or t.lower() == "null":
        return None
    if t.lower().startswith("0x"):
        try:
            return int(t, 16)
        except ValueError:
            return previous
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        return previous


class GeneratorTab(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self._loading = False

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in COLUMNS])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setItemDelegate(_Delegate(self))
        self.table.itemChanged.connect(self._edited)
        settings.restore_header(self.table.horizontalHeader(),
                                "panel.weenie.cols." + TABLE)
        self.table.horizontalHeader().sectionResized.connect(
            lambda *_a: settings.keep_header(self.table.horizontalHeader(),
                                             "panel.weenie.cols." + TABLE))

        add = QPushButton("Add profile")
        add.clicked.connect(lambda _c=False: self.add_row())
        rm = QPushButton("Remove selected")
        rm.clicked.connect(lambda _c=False: self.remove_selected())
        self._triggers = self.table.editTriggers()
        self._editing = (add, rm)
        self.pick = QPushButton("Weenie library…")
        self.pick.setToolTip("Find what this profile should spawn, by name")
        self.pick.clicked.connect(
            lambda _c=False: (self.commit_open(),
                              pick_into(self, "weenie_Class_Id", "What does it spawn?")))
        self.remove_b = rm
        # a right click on a profile: Remove selected, and the Weenie library on what it
        # spawns (its WCID or its name), as their buttons (core/rightclick.py)
        rightclick.attach(self.table, self._right_rows)
        self.summary = QLabel("")
        bar = QHBoxLayout()
        bar.addWidget(add)
        bar.addWidget(rm)
        bar.addWidget(self.pick)
        bar.addWidget(self.summary, 1)

        self.findings = QListWidget()
        self.findings.setWordWrap(True)
        self.findings.setAlternatingRowColors(True)
        self.findings.itemClicked.connect(self._goto)

        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addLayout(bar)
        tl.addWidget(self.table)

        split = QSplitter(Qt.Vertical)
        split.addWidget(top)
        split.addWidget(self.findings)
        split.setStretchFactor(0, 3)
        split.setSizes([460, 180])
        settings.restore_splitter(split, "panel.weenie.gensplit")
        split.splitterMoved.connect(
            lambda *_a: settings.keep_splitter(split, "panel.weenie.gensplit"))
        self.split = split

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.addWidget(split)

    def set_editable(self, on):
        """Off for a weenie only looked at (ACE's own, from the library): the rows
        cannot be edited, added or removed; scrolling, picking a row and its
        findings still work."""
        self.table.setEditTriggers(self._triggers if on else QAbstractItemView.NoEditTriggers)
        for b in (*self._editing, self.pick):
            b.setEnabled(bool(on))

    # ---- model ---------------------------------------------------------------
    def rows(self):
        w = self.panel.weenie
        return w.rows(TABLE) if w else []

    def _spawn_name(self, row):
        """What a profile spawns, in words - or the treasure note instead."""
        wcid = row.get("weenie_Class_Id")
        if wcid is None:
            return ""
        if wcid == PLACEHOLDER_WCID:
            return "placeholder"
        if (row.get("where_Create") or 0) & 0x40:
            # A treasure profile rolls the table rather than spawning this weenie,
            # which is worth saying - but the id still points at something, and
            # hiding its name behind the note helps nobody.
            named = self.panel.name_library().lookup(wcid)
            return f"treasure {wcid}" + (f" - {named}" if named else "")
        # The folder in front of you first: for custom content its names are the
        # real ones, and the corpus has never heard of them. Then folders added to
        # the library, then ACE's own data. The library decides that order, and
        # there is deliberately no second path here that could answer differently.
        return self.panel.name_library().describe(wcid)

    # ---- filling -------------------------------------------------------------
    def refresh(self):
        rows = self.rows()
        self._loading = True
        try:
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for c, (col, _head, kind) in enumerate(COLUMNS):
                    if kind == "derived":
                        text = self._spawn_name(r)
                    else:
                        v = r.get(col)
                        text = "" if v is None else (
                            f"0x{v:08X}" if kind == "hex" and isinstance(v, int)
                            else str(v))
                    if kind in ENUM_KINDS:
                        text = _enum_label(kind, r.get(col)) or text
                    item = QTableWidgetItem(text)
                    item.setData(Qt.UserRole, r.get(col))
                    if kind in ("readonly", "derived"):
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                        item.setForeground(QColor(DIM))
                    self.table.setItem(i, c, item)
        finally:
            self._loading = False
        self.recheck()

    def recheck(self):
        """Re-run the rules and show what they say."""
        self.findings.clear()
        w = self.panel.weenie
        found = check(w) if w else []
        for f in found:
            where = "" if f.row is None else f"profile {f.row + 1}: "
            item = QListWidgetItem(f"{LEVEL_WORD.get(f.level, f.level)} - "
                                   f"{where}{f.text}")
            item.setForeground(QColor(LEVEL_COLOUR.get(f.level, "#888888")))
            item.setData(Qt.UserRole, f.row)
            if f.source:
                item.setToolTip(f"ACE: {f.source}")
            self.findings.addItem(item)
        n = len(self.rows())
        errs = sum(1 for f in found if f.level == ERROR)
        warns = sum(1 for f in found if f.level == WARNING)
        bits = [f"{counted(n, 'profile')}"]
        if errs:
            bits.append(f"{errs} that will not work")
        if warns:
            bits.append(f"{warns} to check")
        if not found and n:
            bits.append("nothing to flag")
        self.summary.setText(" - ".join(bits))
        return found

    def _goto(self, item):
        row = item.data(Qt.UserRole)
        if isinstance(row, int) and 0 <= row < self.table.rowCount():
            self.table.selectRow(row)

    # ---- editing -------------------------------------------------------------
    def _edited(self, item):
        if self._loading or self.panel.weenie is None:
            return
        rows = self.rows()
        if item.row() >= len(rows):
            return
        col, _head, kind = COLUMNS[item.column()]
        if kind in ("readonly", "derived"):
            return
        r = rows[item.row()]
        text = item.text()
        if is_flag_enum(kind):
            # "4  Specific", "specific" or "Specific, Treasure" all read; a word that is
            # no name keeps the value it had and says so, never NULL (`flags.read`).
            # Both ENUM_KINDS are flags enums, so every enum cell is read here.
            got, problem = read_flags(kind, text)
            if problem:
                self.refresh()
                self.panel.status.setText(f"Not changed: {problem}")
                return
            r[col] = got
            self.panel._touch()
            self.refresh()
            return
        r[col] = _as_num(text, r.get(col))
        self.panel._touch()
        self.refresh()

    def commit_open(self):
        """A cell editor still open is committed and closed. Clicking a button leaves the
        editor open and its text unapplied, and every action below fills the table again,
        which threw the typed value away. Called first by each of them, never from `refresh` (the commit ends
        in a refresh)."""
        commit_open(self.table)

    def add_row(self):
        w = self.panel.weenie
        if w is None:
            return False
        self.commit_open()
        rows = w.tables.setdefault(TABLE, [])
        rows.append(dict(NEW_ROW, object_Id=w.class_id))
        self.panel._touch()
        self.refresh()
        self.table.selectRow(len(rows) - 1)
        return True

    def _right_rows(self, hit):
        """A profile right-clicked: Remove selected; on what it spawns (the WCID or its
        name), the Weenie library too. Nothing on empty space."""
        if hit is None:
            return []
        rows = [self.remove_b]
        if COLUMNS[hit.column()][0] in ("weenie_Class_Id", "_spawns"):
            rows += [None, self.pick]
        return rows

    def remove_selected(self):
        w = self.panel.weenie
        if w is None:
            return False
        self.commit_open()
        picked = sorted({i.row() for i in self.table.selectedItems()}, reverse=True)
        if not picked:
            return False
        rows = self.rows()
        for i in picked:
            if i < len(rows):
                rows.pop(i)
        if not rows:
            w.tables.pop(TABLE, None)
        self.panel._touch()
        self.refresh()
        return True


def _enum_label(enum_name, value):
    if value is None:
        return ""
    for v, label in enum_choices(enum_name):
        if v == value:
            return label
    return str(value)
