"""The remaining child tables, as editable grids.

Attributes, skills, body parts, the spell book, what a weenie creates, books and
positions are all the same shape of thing: rows of columns, some of which are enums.
So there is one grid here driven by a table spec, rather than seven hand-written
tabs that would drift apart - which is how the program this replaces ended up.

The specs are the only per-table knowledge, and each column says how it is read and
written. Anything not in a spec stays in the Other tables list rather than being
silently editable as raw numbers.
"""
from dataclasses import dataclass, field

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFontMetrics
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QPushButton, QSplitter, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import rightclick, roomy, settings
from core.counting import counted
from core.theme import DIM
from core.flagpicker import FlagEdit, put as put_flags
from core.flags import is_flag_enum, read as read_flags
from core.propmeta import enum_choices
from core.search import attach_search, resolve_combo
from core.weenie import bodyinfo, createmeta, spellmeta
from core.weenie.csfmt import enum_get_name
from core import theme
from .common import commit_open
from .info import body_info, create_info, position_info, spell_info
from .locpaste import paste_into
from .pagetext import PageText, one_line
from .spellpicker import open_library
from .weeniepicker import pick_into

# kinds a column can be
INT, FLOAT, TEXT, HEX, BOOL, OWNER, DERIVED, PERCENT, EFFECTIVE, DROP = (
    "int", "float", "text", "hex", "bool", "owner", "derived", "percent",
    "effective", "drop")

PLAIN = (INT, FLOAT, TEXT, HEX, BOOL, OWNER, DERIVED, PERCENT, EFFECTIVE, DROP)


@dataclass
class Col:
    col: str
    heading: str
    kind: str = INT          # a kind above, or the name of an enum
    src: str = ""            # PERCENT only: the column it really reads and writes
    locked: bool = False     # shown, never edited here: the upper table of the pair edits it
    tip: str = ""            # the heading's tooltip
    bare: bool = False       # an enum shows its word alone, without its number
    typed: bool = False      # the column the user types into: lightly highlighted (both themes)
    window: bool = False     # a long text: shown on one line, edited in a window (`pagetext.py`)


@dataclass
class TableSpec:
    table: str
    title: str
    columns: list
    new_row: dict = field(default_factory=dict)
    note: str = ""
    picker: tuple = None     # (button label, callable(grid)) for a library dialog
    info: object = None      # callable(grid) behind the Info button
    lower: bool = False      # the second table over the same rows: no Add or Remove of its own
    numbered: str = ""       # a column holding each row's number in order (the Book's page_Id): a
                             # row added takes the next, rows after one removed are numbered again


# The typed column's highlight: a see-through amber over the cell, so it lifts off Light's white
# and Night's dark alike and the text stays readable.
TYPED_BRUSH = QBrush(QColor(255, 200, 60, 48))

_WIDTH_ENUM = 170
HEAD_ROOM = 16                     # the padding and line of a heading, both sides (`core/theme.py`: 4 and 1), and some air
_WIDTH = {OWNER: 85, DERIVED: 150, TEXT: 260, PERCENT: 80, EFFECTIVE: 90,
          DROP: 90, BOOL: 70, HEX: 100}


def _enum(kind):
    return kind not in PLAIN


def _as_int(text):
    try:
        t = str(text).strip()
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except (TypeError, ValueError):
        return None


def _as_value(text, previous, kind):
    t = (str(text) if text is not None else "").strip()
    if kind == TEXT:
        return text
    if t == "" or t.lower() == "null":
        return None
    if kind == BOOL:
        return t.lower() in ("true", "1", "yes")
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


class _Delegate(QStyledItemDelegate):
    """A searchable combo for enum columns, a tick list for bitfields."""

    def __init__(self, grid):
        super().__init__(grid)
        self.grid = grid

    def _kind(self, column):
        cols = self.grid.spec.columns
        return cols[column].kind if column < len(cols) else INT

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        cols = self.grid.spec.columns
        if index.column() < len(cols) and cols[index.column()].window:
            option.text = one_line(option.text)

    def createEditor(self, parent, option, index):
        kind = self._kind(index.column())
        if not _enum(kind):
            return super().createEditor(parent, option, index)
        if is_flag_enum(kind):
            return FlagEdit(kind, parent)
        box = QComboBox(parent)
        cols = self.grid.spec.columns
        bare = index.column() < len(cols) and cols[index.column()].bare
        for value, label in enum_choices(kind):
            if bare and enum_get_name(kind, value) is not None:
                label = enum_get_name(kind, value)
            box.addItem(label, value)
        attach_search(box, f"Type to search {kind}")
        return box

    def setEditorData(self, editor, index):
        raw = index.data(Qt.UserRole)
        if isinstance(editor, FlagEdit):
            editor.set_value(raw)
            return None
        if not isinstance(editor, QComboBox):
            return super().setEditorData(editor, index)
        hit = editor.findData(raw)
        if hit >= 0:
            editor.setCurrentIndex(hit)
        else:
            editor.setEditText("" if raw is None else str(raw))
        return None

    def setModelData(self, editor, model, index):
        if isinstance(editor, FlagEdit):
            note = put_flags(editor, model, index)
            if note:
                self.grid.say(f"Not changed: {note}")
            return None
        if not isinstance(editor, QComboBox):
            return super().setModelData(editor, model, index)
        value, _note = resolve_combo(editor, _as_int)
        model.setData(index, "" if value is None else str(value), Qt.EditRole)
        return None


class _Table(QTableWidget):
    """A table whose long-text column is edited in a window, never in the cell."""

    def __init__(self, grid, rows, cols):
        super().__init__(rows, cols)
        self.grid = grid

    def edit(self, index, trigger=QAbstractItemView.AllEditTriggers, event=None):
        cols = self.grid.spec.columns
        if index.isValid() and index.column() < len(cols) and cols[index.column()].window:
            item = self.item(index.row(), index.column())
            if (trigger != QAbstractItemView.NoEditTriggers and item is not None
                    and item.flags() & Qt.ItemIsEditable):
                self.grid.edit_long(item)
            return False
        return super().edit(index, trigger, event)


class Grid(QWidget):
    """One child table: a heading, the rows, and add/remove."""

    def __init__(self, panel, spec):
        super().__init__()
        self.panel = panel
        self.spec = spec
        self._loading = False

        self.table = _Table(self, 0, len(spec.columns))
        self.table.setHorizontalHeaderLabels([c.heading for c in spec.columns])
        for i, c in enumerate(spec.columns):
            if c.tip:
                self.table.horizontalHeaderItem(i).setToolTip(c.tip)
        self.siblings = []            # the other grids over the same table (`RowTab`)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setItemDelegate(_Delegate(self))
        self.table.itemChanged.connect(self._edited)
        # A width per kind before the saved one is restored, so a column that holds
        # "1261  FlameBolt7" is not born showing "1261  ...". Anything the user has
        # dragged wins, because restore_header comes after.
        for i, c in enumerate(spec.columns):
            self.table.setColumnWidth(i, _WIDTH.get(c.kind, _WIDTH_ENUM
                                                    if _enum(c.kind) else 90))
        born = [self.table.columnWidth(i) for i in range(len(spec.columns))]
        key = "panel.weenie.cols." + spec.table + (".lower" if spec.lower else "")
        settings.restore_header(self.table.horizontalHeader(), key)
        self._fit_headings(born)
        self.table.horizontalHeader().sectionResized.connect(
            lambda *_a: settings.keep_header(self.table.horizontalHeader(), key))

        self.heading = QLabel(f"<b>{spec.title}</b>")
        self.count = QLabel("")
        self.hint = theme.secondary(QLabel(""))
        self.warn = QLabel("")          # the Creates tab: a creature that wears and has no pack
        self.warn.setWordWrap(True)
        self.warn.hide()
        add = QPushButton("Add")
        add.clicked.connect(lambda _c=False: self.add_row())
        rm = QPushButton("Remove selected")
        rm.clicked.connect(lambda _c=False: self.remove_selected())
        self._triggers = self.table.editTriggers()
        self._editing = [add, rm]
        self.remove_b = rm
        bar = QHBoxLayout()
        bar.addWidget(self.heading)
        bar.addWidget(self.count)
        bar.addWidget(self.hint)
        bar.addStretch(1)
        if spec.info:
            self.info = QPushButton("Info")
            self.info.setToolTip("What these numbers mean, for this weenie")
            self.info.clicked.connect(lambda _c=False, f=spec.info: f(self))
            bar.addWidget(self.info)
        if spec.picker:
            label, opener = spec.picker
            self.pick = QPushButton(label)
            self.pick.clicked.connect(lambda _c=False, f=opener: (self.commit_open(), f(self)))
            self._editing.append(self.pick)
            bar.addWidget(self.pick)
        bar.addWidget(add)
        bar.addWidget(rm)
        if spec.lower:                # its rows are the upper table's: added and removed there
            add.hide()
            rm.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.addLayout(bar)
        if spec.note:                 # a line of its own: beside the buttons it made the whole weenie tab
            note = roomy.loose(QLabel(spec.note))        # wider than its room with the Inspector open
            note.setWordWrap(True)
            lay.addWidget(note)
        lay.addWidget(self.warn)
        lay.addWidget(self.table, 1)
        # a right click on a row: Remove selected (hidden where the rows are the upper
        # table's), and Info, which needs no row (core/rightclick.py)
        rightclick.attach(self.table, lambda hit: ([self.remove_b] if hit is not None else [])
                          + ([None, self.info] if hasattr(self, "info") else []))

    def _fit_headings(self, born):
        """Every heading readable whole: a column narrower than its own words, measured in the font they
        are drawn in (bold, as a header draws them over what is picked), is made as wide as they need. One
        he dragged keeps the width he gave it: only a width the column was born with (`born`) is changed."""
        f = self.table.horizontalHeader().font()
        f.setBold(True)
        words = QFontMetrics(f)
        for i, c in enumerate(self.spec.columns):
            need = words.horizontalAdvance(c.heading) + HEAD_ROOM
            if self.table.columnWidth(i) == born[i] < need:
                self.table.setColumnWidth(i, need)

    def set_editable(self, on):
        """Off for a weenie only looked at: no cell edits, no Add, Remove or picker;
        Info and scrolling still work."""
        self.table.setEditTriggers(self._triggers if on else QAbstractItemView.NoEditTriggers)
        for b in self._editing:
            b.setEnabled(bool(on))

    # ---- model ---------------------------------------------------------------
    def rows(self):
        w = self.panel.weenie
        return w.rows(self.spec.table) if w else []

    def _derived(self, col, row):
        """The read-only column beside an id: what it actually is."""
        if col == "_weenie":
            return self._name_for(row.get("weenie_Class_Id"))
        if col == "_spell":
            lk = getattr(self.panel, "lookups", None)
            names = getattr(lk, "spell_names", None) or {}
            return names.get(row.get("spell")) or ""
        return ""

    def _name_for(self, wcid):
        """The open folder, then folders the user added, then ACE's own data.

        All three live in the name library, which does the ordering. There is no
        fallback here on purpose: a second path that answers the same question is
        dead code the moment the library works, and dead code is where a wrong
        answer hides.
        """
        return self.panel.name_library().describe(wcid)

    def _drop_text(self, rows, i):
        """What a create-list row's number really means, as a percentage."""
        got, _left = createmeta.chances(rows)
        return createmeta.show(got.get(i))

    def _effective_text(self, rows, i, src):
        """What row `i` really comes to, with every row above it rolling first."""
        got = spellmeta.effective([r.get(src) for r in rows])
        return spellmeta.show_fraction(got[i]) if i < len(got) else ""

    # ---- filling -------------------------------------------------------------
    def refresh(self, _sibling=False):
        rows = self.rows()
        self._loading = True
        try:
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for c, spec in enumerate(self.spec.columns):
                    raw = r.get(spec.src if spec.kind in (PERCENT, EFFECTIVE,
                                                          DROP)
                                else spec.col)
                    if spec.kind == DROP:
                        text = self._drop_text(rows, i)
                    elif spec.kind == PERCENT:
                        text = spellmeta.show_percent(raw)
                    elif spec.kind == EFFECTIVE:
                        text = self._effective_text(rows, i, spec.src)
                    elif spec.kind == DERIVED:
                        text = self._derived(spec.col, r)
                    elif spec.kind == HEX and isinstance(raw, int):
                        text = f"0x{raw:08X}"
                    elif _enum(spec.kind) and spec.bare and enum_get_name(spec.kind, raw) is not None:
                        text = enum_get_name(spec.kind, raw)
                    elif _enum(spec.kind):
                        text = (f"{raw}  {enum_get_name(spec.kind, raw)}"
                                if enum_get_name(spec.kind, raw) is not None
                                else ("" if raw is None else str(raw)))
                    else:
                        text = "" if raw is None else str(raw)
                    item = QTableWidgetItem(text)
                    item.setData(Qt.UserRole, raw)
                    if spec.window:
                        item.setToolTip(text)     # the whole text; the cell shows its start
                    if spec.typed:
                        item.setBackground(TYPED_BRUSH)
                    if spec.kind in (OWNER, DERIVED) or spec.locked:
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                        item.setForeground(QColor(DIM))
                    self.table.setItem(i, c, item)
        finally:
            self._loading = False
        self.count.setText(f"{counted(len(rows), 'row')}")
        self.say("")
        self._warn()
        if not _sibling:              # the same rows are shown in a second table
            for g in self.siblings:
                g.refresh(_sibling=True)

    def _warn(self):
        """The Creates table only: createmeta.NO_PACK while the weenie has Wield rows and no
        ItemsCapacity. Shown again after every edit of this table; an ItemsCapacity added on
        the Properties tab clears it when this tab is next filled."""
        text = createmeta.no_pack(self.panel.weenie) if self.spec.table == "weenie_properties_create_list" else ""
        self.warn.setText(text)
        self.warn.setVisible(bool(text))

    def say(self, note):
        """One line about the last edit - why a figure could not be reached."""
        self.hint.setText(note or "")
        return note

    # ---- editing -------------------------------------------------------------
    def edit_long(self, item):
        """Open the window for a long-text cell; its OK sets the cell, one edit."""
        w = self.panel.weenie
        book = (w.tables.get("weenie_properties_book") or [{}])[0] if w is not None else {}
        page = self.table.item(item.row(), self._page_col())
        self.dialog = PageText(
            self, page.text() if page is not None else item.row(), item.text(),
            book.get("max_Num_Chars_Per_Page"), on_ok=item.setText)
        self.dialog.open()

    def _page_col(self):
        return next((i for i, c in enumerate(self.spec.columns) if c.col == "page_Id"), 0)

    def _edited(self, item):
        if self._loading or self.panel.weenie is None:
            return
        rows = self.rows()
        if item.row() >= len(rows):
            return
        spec = self.spec.columns[item.column()]
        if spec.kind in (OWNER, DERIVED) or spec.locked:
            return
        text = item.text()
        if spec.kind == DROP:
            got = _as_value(text, None, FLOAT)
            if got is None or not createmeta.is_treasure(rows[item.row()]):
                # no Treasure bit: the number is a shade, so there is no chance to set
                self.refresh()
                self.say("" if got is None else
                         "this row is always created - only a treasure row with "
                         "a chance above 0 is rolled for")
                return
            # a treasure row takes it whatever its shade was: the shade is the chance,
            # and setting it is what makes the row rolled (createmeta's docstring)
            shade = round(min(100.0, max(0.0, float(got))) / 100.0, 10)
            rows[item.row()][spec.src] = shade
            self.panel._touch()
            self.refresh()
            if shade == 0:
                self.say("Chance 0 on a treasure row means it is not rolled at all: "
                         "this row is now always created, not never")
            return
        if spec.kind in (PERCENT, EFFECTIVE):
            # A percentage is not what the file holds, so it is converted rather
            # than stored. Anything that is not a number leaves the row alone: a
            # fat-fingered blank should not quietly mean "never cast".
            got = _as_value(text, None, FLOAT)
            if got is None:
                self.refresh()
                return
            pct = min(100.0, max(0.0, float(got)))
            if spec.kind == PERCENT:
                value, note = spellmeta.to_value(pct), ""
            else:
                value, note = spellmeta.for_effective(
                    [r.get(spec.src) for r in rows], item.row(), pct)
            if value is not None:
                rows[item.row()][spec.src] = value
                self.panel._touch()
            self.refresh()
            self.say(note)
            return
        if is_flag_enum(spec.kind):
            # "2  Wield", "wield" or "Contain, Treasure" all read; a word that is no
            # name keeps the value it had and says so, never NULL (`flags.read`)
            got, problem = read_flags(spec.kind, text)
            if problem:
                self.refresh()
                self.say(f"Not changed: {problem}")
                return
            rows[item.row()][spec.col] = got
            self.panel._touch()
            self.refresh()
            return
        if _enum(spec.kind):
            head = text.strip().split()
            text = head[0] if head else ""
        rows[item.row()][spec.col] = _as_value(text, rows[item.row()].get(spec.col),
                                               spec.kind)
        self.panel._touch()
        self.refresh()

    def commit_open(self):
        """The editor open in this table, or in one over the same rows, is committed first
        (`common.commit_open`): the buttons below fill every one of them again."""
        commit_open(self.table, *(g.table for g in self.siblings))

    def add_row(self):
        w = self.panel.weenie
        if w is None:
            return False
        self.commit_open()
        rows = w.tables.setdefault(self.spec.table, [])
        row = dict(self.spec.new_row, object_Id=w.class_id)
        key = self.spec.numbered
        if key:
            last = rows[-1].get(key) if rows else None
            row[key] = last + 1 if isinstance(last, int) and not isinstance(last, bool) else len(rows)
        rows.append(row)
        self.panel._touch()
        self.refresh()
        self.table.selectRow(len(rows) - 1)
        return True

    def remove_selected(self):
        w = self.panel.weenie
        if w is None:
            return False
        self.commit_open()
        picked = sorted({i.row() for i in self.table.selectedItems()}, reverse=True)
        if not picked:
            return False
        rows = self.rows()
        gone = [rows[i].get(self.spec.numbered) for i in reversed(picked) if i < len(rows)]
        for i in picked:
            if i < len(rows):
                rows.pop(i)
        if self.spec.numbered and gone:
            self._renumber(rows, picked[-1], gone[0])
        if not rows:
            w.tables.pop(self.spec.table, None)
        self.panel._touch()
        self.refresh()
        return True


    def _renumber(self, rows, first, first_number):
        """The rows from index `first` on, numbered one after the row before them (the first
        row of the table keeps the number the removed first row had): the pages after a removed
        page close the gap."""
        key = self.spec.numbered
        n = rows[first - 1].get(key, -1) + 1 if first > 0 and isinstance(rows[first - 1].get(key), int) \
            else (first_number if isinstance(first_number, int) else first)
        for r in rows[first:]:
            r[key] = n
            n += 1


class RowTab(QWidget):
    """One tab holding one or more grids, stacked."""

    def __init__(self, panel, specs):
        super().__init__()
        self.panel = panel
        self.grids = [Grid(panel, s) for s in specs]
        for g in self.grids:
            g.siblings = [o for o in self.grids if o is not g and o.spec.table == g.spec.table]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        self.split = QSplitter(Qt.Vertical)
        self.split.setChildrenCollapsible(False)
        for g in self.grids:
            self.split.addWidget(g)
        lay.addWidget(self.split, 1)
        key = "panel.weenie.rowsplit." + specs[0].table
        settings.restore_splitter(self.split, key)
        self.split.splitterMoved.connect(lambda *_a: settings.keep_splitter(self.split, key))

    def refresh(self):
        for g in self.grids:
            g.refresh()

    def set_editable(self, on):
        for g in self.grids:
            g.set_editable(on)

    def grid(self, table):
        return next((g for g in self.grids if g.spec.table == table), None)


# ---- the specs -------------------------------------------------------------
ATTRIBUTES_TAB = "Attributes/Skills"
OWN_CHANCE, REAL_CHANCE = "Chance if reached %", "Actual chance %"
HIT_CHANCES = "Hit chances: how likely this part is hit, by where the attack comes from"

OWNER_COL = Col("object_Id", "Owner", OWNER)

ATTRIBUTE = TableSpec(
    "weenie_properties_attribute", "Attributes",
    [OWNER_COL, Col("type", "Attribute", "PropertyAttribute"),
     Col("init_Level", "Init level"), Col("level_From_C_P", "Levels from CP"),
     Col("c_P_Spent", "CP spent")],
    {"type": 1, "init_Level": 0, "level_From_C_P": 0, "c_P_Spent": 0})

ATTRIBUTE_2ND = TableSpec(
    "weenie_properties_attribute_2nd", "Vitals",
    [OWNER_COL, Col("type", "Vital", "PropertyAttribute2nd"),
     Col("init_Level", "Init level"), Col("level_From_C_P", "Levels from CP"),
     Col("c_P_Spent", "CP spent"), Col("current_Level", "Current")],
    {"type": 1, "init_Level": 0, "level_From_C_P": 0, "c_P_Spent": 0,
     "current_Level": 0})

SKILL = TableSpec(
    "weenie_properties_skill", "Skills",
    [OWNER_COL, Col("type", "Skill", "Skill"),
     Col("level_From_P_P", "From PP"),
     Col("s_a_c", "Training", "SkillAdvancementClass"),
     Col("p_p", "PP"), Col("init_Level", "Init level"),
     Col("resistance_At_Last_Check", "Resistance"),
     Col("last_Used_Time", "Last used", FLOAT)],
    {"type": 1, "level_From_P_P": 0, "s_a_c": 1, "p_p": 0, "init_Level": 0,
     "resistance_At_Last_Check": 0, "last_Used_Time": 0})

_ARMOUR = ["base_Armor", "armor_Vs_Slash", "armor_Vs_Pierce", "armor_Vs_Bludgeon",
           "armor_Vs_Cold", "armor_Vs_Fire", "armor_Vs_Acid", "armor_Vs_Electric",
           "armor_Vs_Nether"]
_SURFACE = ["b_h", "h_l_f", "m_l_f", "l_l_f", "h_r_f", "m_r_f", "l_r_f",
            "h_l_b", "m_l_b", "l_l_b", "h_r_b", "m_r_b", "l_r_b"]

BODY_PART = TableSpec(
    "weenie_properties_body_part", "Body parts",
    [OWNER_COL, Col("key", "Part", "CombatBodyPart"),
     Col("d_Type", "Damage type", "DamageType"), Col("d_Val", "Damage"),
     Col("d_Var", "Variance", FLOAT)]
    + [Col(c, c.replace("armor_Vs_", "vs ").replace("base_Armor", "Armour"))
       for c in _ARMOUR],
    dict({"key": 0, "d_Type": 0, "d_Val": 0, "d_Var": 0},
         **{c: 0 for c in _ARMOUR + _SURFACE}),
    info=body_info)

# The same rows again, as his second table: where each part is likely to be
# hit from. Its headings are plain words (`bodyinfo.plain`), the SQL column in each
# tooltip; parts are added and removed in the table above.
BODY_HITS = TableSpec(
    "weenie_properties_body_part", HIT_CHANCES,
    [Col("key", "Part", "CombatBodyPart", locked=True, tip="The part, as the table above has it")]
    + [Col(c, bodyinfo.plain(c), "AttackHeight" if c == "b_h" else FLOAT,
           bare=(c == "b_h"), tip=(f"{c}: 1 high, 2 medium, 3 low (0 on Breath). ACE stores it and never reads it." if c == "b_h" else
                f"{c}: how likely this part is the one hit when the blow comes at this height "
                "from this side. A column adds up to 1 (100%) over all the parts."))
       for c in _SURFACE],
    lower=True)

SPELL_BOOK = TableSpec(
    "weenie_properties_spell_book", "Spell book",
    [OWNER_COL, Col("spell", "Spell", "SpellId"), Col("_spell", "Name", DERIVED),
     Col("_chance", OWN_CHANCE, PERCENT, src="probability",
         tip="The chance this row is cast once the rows above it have all failed their rolls"),
     Col("_real", REAL_CHANCE, EFFECTIVE, src="probability",
         tip="The chance this row is the one cast, counting the rows above it that roll first"),
     Col("probability", "Stored", FLOAT)],
    {"spell": 0, "probability": 2.0},
    picker=("Spell library…", open_library), info=spell_info)

CREATE_LIST = TableSpec(
    "weenie_properties_create_list", "Creates",
    [OWNER_COL, Col("destination_Type", "Destination", "DestinationType"),
     Col("weenie_Class_Id", "WCID"), Col("_weenie", "Name", DERIVED),
     Col("stack_Size", "Stack"), Col("palette", "Palette"),
     Col("_drop", "Chance %", DROP, src="shade"),
     Col("shade", "Shade", FLOAT), Col("try_To_Bond", "Bond", BOOL)],
    {"destination_Type": 0, "weenie_Class_Id": 0, "stack_Size": -1,
     "palette": 0, "shade": 0, "try_To_Bond": False},
    note="on a treasure row the shade is a chance, not a shade",
    picker=("Weenie library…",
            lambda g: pick_into(g, "weenie_Class_Id", "What does it create?")),
    info=create_info)

BOOK = TableSpec(
    "weenie_properties_book", "Book",
    [OWNER_COL, Col("max_Num_Pages", "Max pages"),
     Col("max_Num_Chars_Per_Page", "Max characters per page")],
    {"max_Num_Pages": 1, "max_Num_Chars_Per_Page": 1000})

BOOK_PAGES = TableSpec(
    "weenie_properties_book_page_data", "Pages",
    [OWNER_COL, Col("page_Id", "Page"), Col("author_Id", "Author id", HEX),
     Col("author_Name", "Author", TEXT), Col("author_Account", "Account", TEXT),
     Col("ignore_Author", "Ignore author", BOOL),
     Col("page_Text", "Text", TEXT, typed=True, window=True)],
    {"page_Id": 0, "author_Id": 0xFFFFFFFF, "author_Name": "prewritten",
     "author_Account": "prewritten", "ignore_Author": False, "page_Text": ""},
    numbered="page_Id")

POSITION = TableSpec(
    "weenie_properties_position", "Positions",
    [OWNER_COL, Col("position_Type", "Where", "PositionType"),
     Col("obj_Cell_Id", "Cell", HEX),
     Col("origin_X", "X", FLOAT), Col("origin_Y", "Y", FLOAT),
     Col("origin_Z", "Z", FLOAT), Col("angles_W", "W", FLOAT),
     Col("angles_X", "aX", FLOAT), Col("angles_Y", "aY", FLOAT),
     Col("angles_Z", "aZ", FLOAT)],
    {"position_Type": 1, "obj_Cell_Id": 0, "origin_X": 0, "origin_Y": 0,
     "origin_Z": 0, "angles_W": 1, "angles_X": 0, "angles_Y": 0, "angles_Z": 0},
    picker=("Paste a loc…", paste_into), info=position_info)

# (tab title, [specs]) - the order they appear in the tab bar
TABS = [
    (ATTRIBUTES_TAB, [ATTRIBUTE, ATTRIBUTE_2ND, SKILL]),
    ("Body parts", [BODY_PART, BODY_HITS]),
    ("Spells", [SPELL_BOOK]),
    ("Creates", [CREATE_LIST]),
    ("Book", [BOOK, BOOK_PAGES]),
    ("Positions", [POSITION]),
]

HANDLED = {s.table for _title, specs in TABS for s in specs}
