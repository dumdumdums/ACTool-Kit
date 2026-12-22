"""The window that asks which landblock to open. No panel's code.

Scripted fight testing found "Place in the Landblock editor…" saying only that no landblock tab
was open, with no way to open one from where he stood. So with no landblock tab open the shell
asks here (`shell/frameleft.py`, `choose_landblock`), opens the landblock chosen as a landblock tab,
and carries on with the placing as if the tab had been open; Cancel changes nothing. The empty
Explorer ▸ Landblocks line's double click asks the same (`core/landblock/landblockfolder.py`).

**What it lists**: the current project's own landblock files first ("project
file"), then every landblock Base ACE has a file for - the same rows, names and find box as Library
▸ Base ACE ▸ Landblocks (`core/librarytree.landblock_given`, `core/dungeonnames.py`,
`core/landblock/landblocklist.py`), so a dungeon is found by its id or any of its names. Dereth's
surface is there as its landblocks: those Base ACE places something on by name or id, and any other
typed in full as four hex digits (the A9B4 of Holtburg), offered as open land. No cell dat is read:
the buildings' insides the Library lists with a cell dat set are not here.

**Where the work happens**: on screen, as the window opens. Base ACE's landblock rows and the names
are read once a run (0.28 s in the container, Dec 18) and kept; the list is at most 4,521 rows of
text, filtered as typed.

A suite replaces `run` (the one place a window is shown) and never sees a modal loop.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QVBoxLayout)

from core.landblock import landblocklist as LB

TITLE = "Open which landblock?"
SAYS = ("No landblock tab is open. Choose the landblock to open: a dungeon by its name or number, or any "
        "landblock of Dereth's surface by its four-digit number (A9B4). The project's own files come first.")
FIND = "Type a name or a landblock's number"
OPEN = "Open"
NONE_READ = "Base ACE's landblocks could not be read ({why}): the project's own files and a number typed are offered"
_kept = {}          # "base": [(landblock, kind, n)], "names": dungeonnames.Names, read once a run


def run(window):
    """Show the window and wait for it; a suite replaces this."""
    return window.exec()


def base_given():
    """([(landblock, BASE_ONLY, rows)] of Base ACE's landblocks, the names), read once and kept; [] and why
    when the base library cannot be read."""
    if "base" not in _kept:
        from core import baselib, dungeonnames, librarytree
        try:
            _kept["base"], _kept["why"] = librarytree.landblock_given(baselib.open()), ""
        except Exception as exc:     # noqa: BLE001 - the project's files and a typed number still work
            _kept["base"], _kept["why"] = [], f"{type(exc).__name__}: {exc}"
        _kept["names"] = dungeonnames.Names()
    return _kept["base"], _kept["names"]


def rows(own, given, names):
    """[(landblock, kind, n, text)]: the project's own landblocks (`own`, numbers) first, then `given`'s."""
    own = sorted(set(own))
    mine = [(lb, LB.OWN_ONLY, 0) for lb in own]
    return LB.full_rows(mine + [g for g in given if g[0] not in set(own)], names)


def shown(all_rows, text):
    """The rows the find box leaves, a full id typed that no row holds offered first as open land."""
    query = LB.clean(text)
    listed, exact = LB.filter_rows(all_rows, query, False)
    if exact is not None and not any(r[0] == exact for r in listed):
        listed.insert(0, (exact, LB.LAND_ONLY, 0, f"0x{exact:04X}"))
    return listed


class LandblockPick(QDialog):
    """The window: what it says, a find box, the list, Open and Cancel. `chosen` once Open is pressed."""

    def __init__(self, own=(), parent=None, says=SAYS):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        given, self.names = base_given()
        self.all = rows(own, given, self.names)
        self.chosen = None
        lay = QVBoxLayout(self)
        self.says = QLabel(says + ("\n\n" + NONE_READ.format(why=_kept["why"]) if _kept.get("why") else ""))
        self.says.setWordWrap(True)
        lay.addWidget(self.says)
        self.find = QLineEdit()
        self.find.setPlaceholderText(FIND)
        self.find.setClearButtonEnabled(True)
        lay.addWidget(self.find)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        lay.addWidget(self.list, 1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Open | QDialogButtonBox.Cancel)
        self.open_button = self.buttons.button(QDialogButtonBox.Open)
        self.open_button.setText(OPEN)
        self.buttons.accepted.connect(self.use)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.find.textChanged.connect(self.fill)
        self.find.returnPressed.connect(self.use)
        self.list.itemDoubleClicked.connect(lambda _i: self.use())
        self.list.currentItemChanged.connect(lambda *_a: self.open_button.setEnabled(self.current() is not None))
        self.resize(520, 560)
        self.fill()

    def fill(self, *_a):
        self.list.clear()
        for lb, kind, n, _t in shown(self.all, self.find.text()):
            name = self.names.best(lb)
            tail = {LB.OWN_ONLY: "the project's file", LB.LAND_ONLY: "open land"}.get(kind, f"Base ACE, {n:,} rows")
            item = QListWidgetItem(f"0x{lb:04X}  {name}  ·  {tail}" if name else f"0x{lb:04X}  ·  {tail}")
            item.setData(Qt.UserRole, lb)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.open_button.setEnabled(self.current() is not None)

    def current(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def use(self):
        lb = self.current()
        if lb is None:
            return
        self.chosen = lb
        self.accept()


def ask(parent=None, own=(), says=SAYS):
    """The landblock chosen (a number), or None when cancelled. `says`: the words over the list (the Scripted fight
    form's "Where" asks with its own)."""
    w = LandblockPick(own, parent, says)
    run(w)
    return w.chosen
