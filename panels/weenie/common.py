"""The words, constants and small helpers the Weenie panel's modules share, and
`ValueDelegate`, the editor of a property table's Value column.

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says which
module holds what).
"""
import os
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QStyledItemDelegate

from core.propmeta import ENUMS, PROPERTY_OWNERS, is_flags, value_choices, value_enum_for
from core.flagpicker import FlagEdit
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


class ValueDelegate(QStyledItemDelegate):
    """An editable combo for values that have known options; a plain field otherwise.

    Editable on purpose. ACE's enums do not cover every value content uses - flags
    combine, and some values in circulation are declared nowhere in ACE - so the list
    suggests rather than restricts.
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

    def createEditor(self, parent, option, index):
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
        return box

    def _enum_for(self, row):
        rows = self.panel.rows_for(self.table)
        if row >= len(rows):
            return None
        return value_enum_for(PROPERTY_OWNERS[self.table], rows[row].get("type"))

    def setEditorData(self, editor, index):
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
        if isinstance(editor, FlagEdit):
            v = editor.value()
            model.setData(index, "" if v is None else str(v), Qt.EditRole)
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


STOCK = "stock:"                 # a list row of ACE's own weenie: "stock:<WCID>", as Property search's
SQL_TAB = "SQL"
TEMPLATES_VIEW = "Templates"
PCAP_KIND = "pcap weenies"          # core/baselibbuild.py PCAP: the library's supplement
PCAP_MARK = "  [PCAP]"               # after such a weenie's name in the Base ACE (library) list
WHOSE_PCAP = "The PCAP weenie"
EDIT_TEMPLATE = "Edit this template"
LIBRARY_LABEL, NEW_WEENIE = "Current library:", "New weenie…"
EDIT_ICON, EDIT_LOOK = "Edit Icon", "Edit appearance"
ROW_BUTTON_GAP = 14              # between a row's description and its button
LOCK_TEMPLATE = "Lock (read-only)"
WHOSE_STOCK = "ACE's own"
PROJECT_VIEWS = ("project", "templates")     # the list choices that show one project's folders
PICK = "project:"                # a drop-down entry's data for a project: PICK + its name
CURRENT_MARK = " (current)"
PICK_ORDINARY = 12                # letters of a project's name the drop-down's least width has room for, whole, with "Project: " and "(current)"
THIS_LIST = "This list: "          # the bold line beside the drop-down says what the list is, not the weenie open
NO_FOLDERS = "project {} has no folders yet: assign one in the Project panel"
NO_WEENIES = "Project {} has no weenies yet"
# his: with a current project the empty list's hint names it, not the optional Weenie folder
OPEN_FILE = "Open a file\u2026"      # File ▸ Open, once the button "Open file…"
NOTHING_NO_PROJECT = "Nothing open: pick a project in the Project menu, or use File \u25b8 Open a file\u2026"
FOLDER_ALTERNATIVE = "(Folders ▸ Weenie folder lists a folder of weenies without a project.)"
NOTHING_NO_FOLDERS = ("Nothing open: project {} has no folders yet: assign one in the Project panel, "
                      "or use File \u25b8 Open a file\u2026")
NOTHING_PROJECT = ("Nothing listed yet: choose \"{entry}\" in {label} to list {name}'s weenies, "
                   "or File \u25b8 {new} to start one")
AS_TEMPLATE = "Save as template"
NO_WEENIE = "Open a weenie first"
SAVE, SAVE_AS = "Save weenie", "Save weenie as\u2026"     # File's rows
TEMPLATE_PROMPT = "weenie.template"          # core/prompts.py: the save confirmation that can be turned off


def _shown_name(path):
    return path if path.startswith(STOCK) else os.path.basename(path)


def _file_label(row):
    """What the file list's search reads for a (path, wcid, name) row."""
    return f"{row[1]} {row[2] or ''}"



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
# How many weenies with unsaved edits the startup notice names
DRAFTS_LISTED = 5


def _html(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _name(table, ty):
    return enum_get_name(PROPERTY_OWNERS[table], ty) or str(ty)


def _coerce(text, previous, table):
    """Keep a cell's value in the type its table holds."""
    t = (text or "").strip()
    if table == "weenie_properties_string":
        return text
    if t == "" or t.lower() == "null":
        return None if previous is None else default_for(table)
    if table == "weenie_properties_bool":
        return t.lower() in ("true", "1", "yes")
    if table == "weenie_properties_float":
        try:
            return float(t)
        except ValueError:
            return previous
    try:
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except ValueError:
        return previous

