"""The words, constants and small helpers the Weenie panel's modules share, and
`ValueDelegate`, the editor of a property table's Value column.

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says which
module holds what).
"""
import re

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from shiboken6 import isValid
from PySide6.QtWidgets import (QAbstractItemDelegate, QAbstractItemView, QApplication, QComboBox, QStyle,
                               QStyledItemDelegate, QStyleOptionButton, QStyleOptionViewItem)

from core import choices as CH
from core import choicewindow as CW
from core.propmeta import ENUMS, PROPERTY_OWNERS, is_flags, value_choices, value_enum_for
from core.flagpicker import FlagEdit, put as put_flags
from core.search import attach_search, resolve_combo
from core.weenie.csfmt import enum_get_name
from core.weenie.sqlwrite import did_is_hex


TABS = [
    ("Int", "weenie_properties_int"),
    ("Int64", "weenie_properties_int64"),
    ("Bool", "weenie_properties_bool"),
    ("Float", "weenie_properties_float"),
    ("String", "weenie_properties_string"),
    ("Data ID", "weenie_properties_d_i_d"),
    ("Instance", "weenie_properties_i_i_d"),
]
# plain words for each tab, shown as its tooltip; the tab keeps its name
TAB_TIPS = {
    "Int": "Whole numbers",
    "Int64": "Big whole numbers",
    "Bool": "Yes or no",
    "Float": "Decimal numbers",
    "String": "Text",
    "Data ID": "Data ids: models, icons, sounds and the like",
    "Instance": "Links to other objects",
}

K = "panel.weenie."
STRING_TABLE = "weenie_properties_string"
TEMPLATE_TYPE = ENUMS["PropertyString"]["Template"]     # 5: hand label, which kinds are read from
DID_TABLE = "weenie_properties_d_i_d"          # settings key prefix
CLOTHING_BASE = 7                                # DID 7, the ClothingBase a weenie is dressed in


def default_for(table):
    if table == "weenie_properties_bool":
        return False
    if table == "weenie_properties_float":
        return 0.0
    if table == "weenie_properties_string":
        return ""
    return 0


def commit_open(*tables):
    """A cell editor still open in any of these tables is committed and closed. A button
    clicked beside a table leaves its editor open and the typed value unapplied, and every
    Add, Remove or library button fills the table again, which threw the value away. Each button runs this first, never
    `refresh` (the commit ends in one). `None`s are skipped."""
    for table in tables:
        if table is None:
            continue
        idx = table.currentIndex()
        editor = table.indexWidget(idx) if idx.isValid() else None
        if editor is not None and table.state() == QAbstractItemView.EditingState:
            table.commitData(editor)
            table.closeEditor(editor, QAbstractItemDelegate.NoHint)


DOTS_WIDTH = 24                  # the "…" drawn at the right of a value cell with a window of choices


class _Names:
    """A name library as the mapping `treasuretables.summary` reads (`get`)."""

    def __init__(self, lookup):
        self.lookup = lookup

    def get(self, wcid, default=None):
        return self.lookup(wcid) or default


class _EnterCommits(QObject):
    """Return or Enter in a drop-down's open list picks the item, and then commits the cell and closes its
    editor, as Enter does with the list shut. Qt's list takes the key itself, so the cell stayed open."""

    def __init__(self, box, delegate):
        super().__init__(box)
        self.box = box
        self.delegate = delegate

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            QTimer.singleShot(0, self.finish)       # after the list has picked and shut
        return False

    def finish(self):
        if isValid(self.box):
            self.delegate.commitData.emit(self.box)
            self.delegate.closeEditor.emit(self.box)


class ValueDelegate(QStyledItemDelegate):
    """An editable combo for values that have known options; a plain field otherwise.

    Editable on purpose. ACE's enums do not cover every value content uses - flags
    combine, and some values in circulation are declared nowhere in ACE - so the list
    suggests rather than restricts.

    The properties `core.choices` names (note 41) have no drop-down: the
    cell holds the typed number, and a "…" drawn at its right (and beside the field while
    it is edited, `core.choicewindow.ChoiceEdit`) opens the window of choices
    (`choose_for`). A value no list holds is kept as typed, as before.
    """

    def __init__(self, panel, table):
        super().__init__(panel)
        self.panel = panel
        self.table = table

    def _choices(self, row):
        rows = self.panel.rows_for(self.table)
        if row >= len(rows):
            return [], False
        ty = rows[row].get("type")
        owner = PROPERTY_OWNERS[self.table]
        if self.table == "weenie_properties_bool":
            return [(True, "True"), (False, "False")], False
        return value_choices(owner, ty), is_flags(owner, ty)

    def _spec(self, row):
        rows = self.panel.rows_for(self.table)
        if row >= len(rows):
            return None
        return CH.spec_for(PROPERTY_OWNERS[self.table], rows[row].get("type"))

    def _bits(self):
        return 64 if self.table == "weenie_properties_int64" else 32

    def editable(self):
        t = getattr(self.panel, "tables", {}).get(self.table)
        return t is not None and t.editTriggers() != QAbstractItemView.NoEditTriggers

    def rows_maker(self, spec):
        """What the window lists, made again whenever it asks (after his own is added):
        names from the panel's name library, the current project's own treasure tables
        from the scan the Project service keeps (`choices.project_tables`), never read
        from its folders here."""
        lib = self.panel.name_library() if hasattr(self.panel, "name_library") else None
        names = _Names(lib.lookup) if lib is not None else None
        project = self.panel._current_project() if hasattr(self.panel, "_current_project") else None
        survey = getattr(getattr(self.panel, "projects", None), "survey", None)
        mine = CH.project_tables(survey, project.name) if project is not None else []
        return lambda: CH.rows_of(spec, names, mine)

    def choose_for(self, row, value=None):
        """Open the window of choices for this row's property, on `value` (the cell's own
        number when None); the number chosen, or None."""
        spec = self._spec(row)
        if spec is None:
            return None
        if value is None:
            item = self.panel.tables[self.table].item(row, 1)
            value = _as_number(item.text()) if item is not None else None
            value = value if isinstance(value, int) and not isinstance(value, bool) else None
        got = CW.choose(spec, self.rows_maker(spec), value, self.panel, bits=self._bits())
        if hasattr(self.panel, "redescribe"):
            self.panel.redescribe()         # a value of his own may have been added or removed
        return got

    def choose_in_cell(self, row):
        """The "…" in the cell: the window, and what is chosen into the cell as if typed."""
        got = self.choose_for(row)
        if got is not None:
            item = self.panel.tables[self.table].item(row, 1)
            if item is not None:
                item.setText(str(got))
        return got

    def _dots(self, rect):
        return QRect(rect.right() - DOTS_WIDTH + 1, rect.top() + 1, DOTS_WIDTH - 1, rect.height() - 2)

    def paint(self, painter, option, index):
        spec = self._spec(index.row()) if self.editable() else None
        if spec is None:
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        opt.rect = option.rect.adjusted(0, 0, -DOTS_WIDTH, 0)
        super().paint(painter, opt, index)
        but = QStyleOptionButton()
        but.rect = self._dots(option.rect)
        but.text = CW.DOTS
        but.state = QStyle.State_Enabled | QStyle.State_Raised
        widget = option.widget
        style = widget.style() if widget is not None else QApplication.style()
        style.drawControl(QStyle.CE_PushButton, but, painter, widget)
        return None

    def editorEvent(self, event, model, option, index):
        if (event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton
                and self.editable() and self._spec(index.row()) is not None
                and self._dots(option.rect).contains(event.position().toPoint())):
            self.choose_in_cell(index.row())
            return True
        if (event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick)
                and self.editable() and self._spec(index.row()) is not None
                and self._dots(option.rect).contains(event.position().toPoint())):
            return True                       # the press of a click on the "…": no editor opens under it
        return super().editorEvent(event, model, option, index)

    def createEditor(self, parent, option, index):
        spec = self._spec(index.row())
        if spec is not None:
            ed = CW.ChoiceEdit(spec, lambda v, r=index.row(): self.choose_for(r, v), parent, bits=self._bits())
            ed.picked.connect(lambda _v, e=ed: (self.commitData.emit(e), self.closeEditor.emit(e)))
            return ed
        choices, flags = self._choices(index.row())
        if flags:
            # A bitfield is several choices in one number, so it gets a tick list
            # rather than a dropdown: PhysicsState's 25 flags are 33 million
            # combinations, and no list is going to hold them.
            bits = 64 if self.table == "weenie_properties_int64" else 32
            return FlagEdit(self._enum_for(index.row()), parent, bits=bits)
        if not choices:
            return super().createEditor(parent, option, index)
        box = QComboBox(parent)
        for value, label in choices:
            box.addItem(label, value)
        # Searchable for the same reason the property list is: CharacterTitleId
        # offers 895 values, and scrolling to one is not a way to find it.
        attach_search(box, "Type to search values")
        # Enter in the open drop-down list only closes the list: the editor stays open
        box.view().installEventFilter(_EnterCommits(box, self))
        return box

    def _enum_for(self, row):
        rows = self.panel.rows_for(self.table)
        if row >= len(rows):
            return None
        return value_enum_for(PROPERTY_OWNERS[self.table], rows[row].get("type"))

    def setEditorData(self, editor, index):
        if isinstance(editor, CW.ChoiceEdit):
            current = index.data(Qt.DisplayRole)
            editor.field.setText("" if current is None else str(current))
            return None
        if isinstance(editor, FlagEdit):
            editor.set_value(_as_number(index.data(Qt.DisplayRole)))
            return None
        if not isinstance(editor, QComboBox):
            return super().setEditorData(editor, index)
        current = index.data(Qt.DisplayRole)
        hit = editor.findData(_as_number(current))
        if hit >= 0:
            editor.setCurrentIndex(hit)
        else:
            editor.setEditText("" if current is None else str(current))

    def setModelData(self, editor, model, index):
        if isinstance(editor, CW.ChoiceEdit) and not editor.spec.flags:
            # the number as typed: a value no list holds is kept, as a plain cell keeps it
            model.setData(index, editor.text(), Qt.EditRole)
            return None
        if isinstance(editor, (FlagEdit, CW.ChoiceEdit)):
            note = put_flags(editor, model, index)
            if note:
                self.panel.status.setText(f"Not changed: {note}")
            return None
        if not isinstance(editor, QComboBox):
            return super().setModelData(editor, model, index)
        data, _note = resolve_combo(editor, _as_number)
        if data is None:
            # Typed something the list does not hold - a combined flag value, or a
            # value ACE never declared. Keep it: the list suggests, it does not bind.
            model.setData(index, editor.currentText().strip(), Qt.EditRole)
        else:
            model.setData(index, str(data), Qt.EditRole)


def _show_value(table, ty, value):
    """A cell shows the value the way the file writes it.

    ACE writes instance ids as 0x hex always, and data ids as hex except for the
    couple of dozen members PropertyDataId.IsHexData leaves decimal - Spell and the
    treasure types among them, which is why a spell did still reads as 171. Showing
    all of them as decimal meant the number on screen never matched the number in
    the file, and a dat id written down anywhere else is written in hex. Either form
    can be typed into the cell; this is what it comes back as.
    """
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, int):
        return str(value)
    if table == "weenie_properties_i_i_d":
        return f"0x{value:08X}"
    if table == "weenie_properties_d_i_d" and did_is_hex(ty):
        return f"0x{value:08X}"
    return str(value)


def _as_number(text):
    try:
        t = str(text).strip()
        if t.lower() in ("true", "false"):
            return t.lower() == "true"
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except (TypeError, ValueError):
        return None


STOCK = "stock:"                 # ACE's own weenie read: "stock:<WCID>", as Property search's rows
SQL_TAB = "SQL"
EVERY_TAB = "Every tab of this weenie"       # the arrow at the end of the sub tabs, while they do not all fit
PCAP_KIND = "pcap weenies"          # core/baselibbuild.py PCAP: the library's supplement
WHOSE_PCAP = "The PCAP weenie"
EDIT_TEMPLATE = "Edit this template"
EDIT_ICON, EDIT_LOOK = "Edit Icon", "Edit appearance"
LOCK_TEMPLATE = "Lock (read-only)"
WHOSE_STOCK = "ACE's own"
OPEN_FILE = "Open a file\u2026"      # File ▸ Open, once the button "Open file…"
AS_TEMPLATE = "Save as template"
NO_WEENIE = "Open a weenie first"
SAVE, SAVE_AS = "Save weenie", "Save weenie as\u2026"     # File's rows
TEMPLATE_PROMPT = "weenie.template"          # core/prompts.py: the save confirmation that can be turned off




def first_row_line(text, wcid):
    """The line (from 1) of the first row in `text` that opens with `wcid` - "(12100142,"
    after VALUES or a comma - or None. For the reader's note of rows written for another
    weenie; a row is found by its first
    value, as the file is written, not by parsing again."""
    m = re.search(r"(?:\bVALUES|,)\s*(\()\s*" + str(int(wcid)) + r"\s*,", text, re.IGNORECASE)
    return text.count("\n", 0, m.start(1)) + 1 if m else None



# How long after the last edit its draft is written. Long enough that typing a
# value does not write once per key; short enough that a crash loses a moment.
DRAFT_DELAY_MS = 800
# a weenie tab's work in the window's closing question (`weenietab.py`)
TAB_UNSAVED = "Weenie tab"


def _html(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _name(table, ty):
    return enum_get_name(PROPERTY_OWNERS[table], ty) or str(ty)
