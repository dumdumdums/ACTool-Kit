"""The read-only Outdoor spawns and Spell tabs (step 13 of the window's rebuild, of the
drawings "Outdoor spawns" and "Spell": "mock ups for outdoor spawns and spell tab looks good"). The shell
holds each as a tab of one thing (`shell/framees.py`, `open_server`); it imports only `core`. A double
click in Explorer ▸ Outdoor spawns or ▸ Spells (`core/server/serverfolders.py`) opens a project's file; one of
Base ACE's opens through `open_base_spawns(host, landblock)` and `open_base_spell(host, spell id)`, the
one door the Library's rows use (step 14). One already open is shown.

**Read-only.** There is no editor for either yet, so nothing is saved here and no project copy is made:
a banner says where the file is from ("Read-only: from <project> ..." or "... from Base ACE ..."); Save
and Save as… are greyed with a tip saying why, Undo and Redo the same. The file's SQL is SQL Preview's,
as written; what could not be read is in Problems (`core/server/serverrows.py`), never an error box.

**An Outdoor spawns tab**: "Outdoor spawns: <landblock>", the sentence under the banner as drawn, a
table of its rows - Weenie (WCID and the name the row's comment gives), Cell X, Cell Y - the row count
and "A double click on a row opens that weenie as a tab" (the project's file for that WCID when the
current project has one, else Base ACE's, through the frame's `weenie_opener`, as a recipe tab's open
does). Its right pane is "Cells": the rows as the landblock's 8 by 8 cells, north at the top and west
at the left, as ACE's source says (`core/server/serverrows.py`'s docstring: Cell X runs west to east, Cell Y
south to north); a cell outside 0-7 is drawn where the server puts it, at the edge. "Open this
landblock" opens the landblock's tab through the frame's `item_opener`: the current project's file for
it when there is one, else a landblock tab with no file (Dereth Surface's way, `panels/placement/
surftab.py`).

**A Spell tab**: "Spell: <id> <name>", the sentence as drawn, each column the file sets, in the file's
order, as a labelled row, the file's own comment for a value in grey beside it, as written. It has
nothing for the right pane, which is folded while it is shown (`side_folded`, `Frame._give_room`).
"""
import os

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QToolButton,
                               QVBoxLayout, QWidget)

from core import fileact, theme
from core import projectfolders as PF
from core.server import serverrows as R
from core.fileact import FileRow
from core.projects import norm
from core.server.serverfolders import SPAWNS, SPELLS

BASE_ACE = "Base ACE"
BANNER = "Read-only: from {where}. There is no editor for {what} yet, so no project copy."
NOT_OPENED = "{file} could not be opened: {why}"
NO_LIBRARY = "Base ACE's library cannot be read"
NOT_IN_BASE = "Base ACE has no {what} {key}"
NO_PROJECT_FILE = "a file in no project"
SAVE_WORDS, SAVE_AS_WORDS, SAVE_ALL_WORDS = "Save", "Save as…", "Save everything not saved"
NEW_WORDS, EXPORT_WORDS, UNDO_WORDS, REDO_WORDS = "New ▸", "Export ▸", "Undo", "Redo"
NEW_TIP = "New: a weenie, an EmoteScript file or a project (+ New's rows)"
SAVE_TIP = "Nothing is saved here: there is no editor for {what} yet, so this tab is read-only"
EXPORT_TIP = "Export ▸ has nothing in it for {what}"
UNDO_TIP = "Nothing to undo: this tab is read-only"
REDO_TIP = "Nothing to redo: this tab is read-only"
NO_OPENER = "A weenie cannot be opened as a tab from here."
NO_LANDBLOCK_OPENER = "A landblock cannot be opened as a tab from here."
WEENIE_NOT_FOUND = "WCID {wcid} is in no project and not in Base ACE: nothing to open."

SPAWNS_TITLE = "Outdoor spawns: {lb}"
SPAWNS_WHAT = "outdoor spawns"
SPAWNS_NOTE = ("What the server spawns outdoors on landblock {lb}: one row a spot. A cell is one square of the "
               "landblock's 8 by 8 grid, 24 metres a side.")
COLUMNS = ("Weenie", "Cell X", "Cell Y")
ROWS = "{n} row{s}. A double click on a row opens that weenie as a tab."
CELLS = "Cells"
CELLS_LINE = ("Cell X runs west to east, Cell Y south to north, north at the top: the server puts each "
              "spawn at its cell's south-west corner (ACE, Landblock.cs).")
OPEN_LB = "Open this landblock"
OPEN_LB_TIP = "Open landblock {lb} as a tab: the current project's file for it, else Base ACE's rows"
OPEN_LB_NONE = "No landblock to open: no row of this file could be read"

SPELL_TITLE = "Spell: {words}"
SPELL_WHAT = "spells"
SPELL_NOTE = "The server's own row for this spell: only the columns its file sets, in the file's order."
SPELL_GREY = "The grey words beside a number are the file's own comments, shown as written."

LANDBLOCK_OWNER = "placement"          # the Landblock editor's id (`core/landblock/landblockfolder.py`, OWNER)


def _read_file(path):
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
        return fh.read().replace("\r\n", "\n")


def base_text(kind, key):
    """(Base ACE's file of that kind and key, why not or ""). `kind` "encounters" or "spells"."""
    from core import baseace
    lib = baseace.library()
    if lib is None:
        return None, NO_LIBRARY
    try:
        text = lib.text(kind, key)
    except Exception as exc:              # noqa: BLE001 - a damaged library, said
        return None, f"{NO_LIBRARY}: {exc}"
    if text is None:
        return None, NOT_IN_BASE.format(what="outdoor spawns for landblock" if kind == "encounters" else "spell",
                                        key=f"{key:04X}" if kind == "encounters" else key)
    return text, ""


def open_base_spawns(host, landblock):
    """Base ACE's outdoor spawns for a landblock (an int) as a read-only tab, opened or shown: its tab id,
    or None with the window's line saying why. `host`: the window (`Frame.open_item`)."""
    return host.open_item(SPAWNS, "", base=int(landblock))


def open_base_spell(host, spell):
    """Base ACE's spell (its id) as a read-only tab, opened or shown: its tab id, or None with the line
    saying why."""
    return host.open_item(SPELLS, "", base=int(spell))


def _project_of(services, path, kind):
    """The name of the current project when `path` is in its folder for `kind`, of another project when that
    project holds it (one opened from the Library's Other projects), else ""."""
    projects = (services or {}).get("projects")
    p = projects.current_project() if projects is not None else None
    other = projects.project_of(path)[0] if projects is not None and hasattr(projects, "project_of") else None
    if other is not None and (p is None or other.name != p.name):
        return other.name                  # another project's, from the Library (step 13, piece 3)
    if p is None:
        return ""
    try:
        folder = PF.folder_for(p, kind)
    except Exception:
        folder = None
    if folder and norm(os.path.dirname(path)).startswith(norm(folder)):
        return p.name
    return ""


def _banner_sheet():
    dark = theme.frame_colours().get("gap") == theme.frame_colours(theme.DARK)["gap"]
    if dark:                               # the drawing's
        return "QLabel { background: #33280f; border: 1px solid #8a6a1c; color: #f3dfa6; border-radius: 4px; " \
               "padding: 6px 10px; }"
    return "QLabel { background: #fff4d6; border: 1px solid #c9a03a; color: #4a3a10; border-radius: 4px; " \
           "padding: 6px 10px; }"     # Light:


class ServerTab(QWidget):
    """What both tabs share: the file read (a project's, or Base ACE's by `base`), the heading, the banner,
    File and Edit greyed, Source, SQL Preview and Problems."""
    dock_changed = Signal()               # never emitted: nothing changes here

    owner = kind = library_kind = what = ""
    no_side = False

    def __init__(self, services, path, tab_id, opener=None, base=None):
        super().__init__()
        self.services = services or {}
        self.tab_id = tab_id
        self.path = os.path.normpath(path) if path else ""
        self.base = int(base) if base is not None and not path else None
        self.opener = opener
        self.weenie_opener = None         # (path, base WCID): lent by the frame
        self.item_opener = None           # (owner, path, new=...): lent by the frame
        self.refused = ""
        self.closed = False
        self.text = ""
        if self.path:
            try:
                self.text = _read_file(self.path)
            except OSError as exc:
                self.refused = NOT_OPENED.format(file=os.path.basename(self.path),
                                                 why=getattr(exc, "strerror", None) or exc)
                return
            self.project = _project_of(self.services, self.path, self.kind)
        else:
            text, why = base_text(self.library_kind, self.base)
            if text is None:
                self.refused = NOT_OPENED.format(file=self._base_words(), why=why)
                return
            self.text, self.project = text, ""
        self.read()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(8)
        self.banner = QLabel(BANNER.format(where=self.where(), what=self.what))
        self.banner.setWordWrap(True)
        self.banner.setStyleSheet(_banner_sheet())
        lay.addWidget(self.banner)
        self.build(lay)
        self._rows()
        fileact.offer(self.services, tab_id, self.file_rows, None, self.edit_rows)
        fm = self.services.get("filemenu")
        if fm is not None:
            if self.base is not None:
                fm.set_source(tab_id, BASE_ACE)
            elif self.project:
                fm.set_source_project(tab_id, self.project)
            else:
                fm.set_source(tab_id, "")             # a loose file says nothing: never its path

    def _base_words(self):
        return str(self.base)

    def where(self):
        if self.base is not None:
            return BASE_ACE
        return self.project or NO_PROJECT_FILE

    @staticmethod
    def _note(words):
        got = QLabel(words)
        got.setWordWrap(True)
        return theme.secondary(got)

    # ---- what the frame asks of a tab of one thing -----------------------------------------
    def holds(self, path):
        return bool(path) and bool(self.path) and norm(path) == norm(self.path)

    def holds_base(self, key):
        return self.base is not None and key is not None and int(key) == self.base

    def problems(self):
        return list(self.read_problems)

    def sql_preview(self):
        """The file's SQL as it is: nothing here writes it."""
        return self.text

    def let_go(self):
        self.closed = True

    # ---- File and Edit: greyed, saying why --------------------------------------------------
    def _rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        why = SAVE_TIP.format(what=self.what)
        self.new_row = row(NEW_WORDS, lambda: None, NEW_TIP, submenu="new")
        self.save_row = row(SAVE_WORDS, tip=why, enabled=False)
        self.save_as_row = row(SAVE_AS_WORDS, tip=why, enabled=False)
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)     # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP.format(what=self.what), enabled=False)
        self.undo_row = row(UNDO_WORDS, tip=UNDO_TIP, enabled=False)
        self.redo_row = row(REDO_WORDS, tip=REDO_TIP, enabled=False)

    @property
    def save_words(self):
        """The top bar's Save, greyed, says this (`shell/frame.py`, `SaveBar.show_bar`): File's Save and
        Save as… are offered greyed with no role, so Ctrl+S and the top bar find nothing to run."""
        return SAVE_TIP.format(what=self.what)

    def file_rows(self):
        return [(self.new_row, "new"), self.save_row, self.save_as_row, (self.save_all_row, "save_all"),
                self.export_row]

    def edit_rows(self):
        return [(self.undo_row, "undo"), (self.redo_row, "redo")]


class _CellsPicture(QWidget):
    """The landblock's 8 by 8 cells, north at the top: a cell with a spawn filled (the drawing's 26 pixel
    squares, 2 apart)."""
    SIDE, GAP = 26, 2

    def __init__(self, spawns):
        super().__init__()
        self.on = {s.cell() for s in spawns}
        n = R.GRID * self.SIDE + (R.GRID - 1) * self.GAP
        self.setFixedSize(n, n)
        self.setToolTip("\n".join(sorted({f"Cell {x}, {y}" for x, y in self.on})))

    def sizeHint(self):
        return self.minimumSize()

    def square(self, x, y):
        """The square drawn for cell (x, y): x from the left (west), y from the bottom (south)."""
        step = self.SIDE + self.GAP
        return QRectF(x * step, (R.GRID - 1 - y) * step, self.SIDE, self.SIDE)

    def paintEvent(self, _e):
        c = theme.frame_colours()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for x in range(R.GRID):
            for y in range(R.GRID):
                lit = (x, y) in self.on
                p.setPen(QPen(QColor(c["accent"] if lit else c["border"]), 1))
                p.setBrush(QColor(c["head_line"] if lit else c["gap"]))
                p.drawRoundedRect(self.square(x, y).adjusted(0.5, 0.5, -0.5, -0.5), 2, 2)
        p.end()


class SpawnsTab(ServerTab):
    owner, kind, library_kind, what = SPAWNS, PF.ENCOUNTERS, "encounters", SPAWNS_WHAT

    def _base_words(self):
        return f"Outdoor spawns {self.base:04X}"

    def read(self):
        self.read_spawns = R.read_spawns(self.text, os.path.basename(self.path))
        if self.read_spawns.landblock is None and self.base is not None:
            self.read_spawns.landblock = self.base
        self.read_problems = self.read_spawns.problems
        self.landblock = self.read_spawns.landblock

    def tab_title(self):
        return SPAWNS_TITLE.format(lb=self.read_spawns.landblock_words())

    def build(self, lay):
        lb = self.read_spawns.landblock_words()
        lay.addWidget(self._note(SPAWNS_NOTE.format(lb=lb)))
        spawns = self.read_spawns.spawns
        self.table = QTableWidget(len(spawns), len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        for i, s in enumerate(spawns):
            for j, words in enumerate((f"{s.wcid} {s.name}".strip(), str(s.x), str(s.y))):
                item = QTableWidgetItem(words)
                item.setData(Qt.UserRole, s.wcid)
                self.table.setItem(i, j, item)
        head = self.table.horizontalHeader()
        head.setStretchLastSection(False)
        head.setSectionResizeMode(0, head.ResizeMode.Stretch)
        for j in (1, 2):
            head.setSectionResizeMode(j, head.ResizeMode.Fixed)
            self.table.setColumnWidth(j, 90)       # the drawing's
        self.table.cellDoubleClicked.connect(lambda r, _c: self.open_weenie(r))
        lay.addWidget(self.table, 1)
        n = len(spawns)
        self.count = self._note(ROWS.format(n=n, s="" if n == 1 else "s"))
        lay.addWidget(self.count)
        self._side = None

    def side(self):
        """The right pane: "Cells", the picture, the line under it and "Open this landblock"."""
        if self._side is None:
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(10, 8, 10, 8)
            v.setSpacing(8)
            head = QHBoxLayout()
            word = QToolButton()
            word.setText(CELLS)
            word.setCheckable(True)
            word.setChecked(True)
            word.setStyleSheet(theme.words_sheet())
            head.addWidget(word)
            head.addStretch(1)
            v.addLayout(head)
            self.picture = _CellsPicture(self.read_spawns.spawns)
            v.addWidget(self.picture, 0, Qt.AlignLeft)
            line = self._note(CELLS_LINE)
            v.addWidget(line)
            self.open_lb = QPushButton(OPEN_LB)
            lb = self.read_spawns.landblock
            self.open_lb.setEnabled(lb is not None)
            self.open_lb.setToolTip(OPEN_LB_TIP.format(lb=f"{lb:04X}") if lb is not None else OPEN_LB_NONE)
            self.open_lb.clicked.connect(self.open_landblock)
            v.addWidget(self.open_lb, 0, Qt.AlignLeft)
            v.addStretch(1)
            self._side = w
        return self._side

    def _say(self, words):
        say = getattr(self.window(), "say", None)
        if callable(say):
            say(words)
        return None

    def open_weenie(self, row):
        """The row's weenie as a weenie tab: the current project's file for it, else Base ACE's."""
        item = self.table.item(row, 0)
        wcid = item.data(Qt.UserRole) if item is not None else None
        if wcid is None:
            return None
        if self.weenie_opener is None:
            return self._say(NO_OPENER)
        from core.recipe import recipenew as RN
        path = RN.weenie_path(wcid, self.services.get("projects"))
        if path:
            return self.weenie_opener(path, None)
        if RN.in_base(wcid):
            return self.weenie_opener("", wcid)
        return self._say(WEENIE_NOT_FOUND.format(wcid=wcid))

    def open_landblock(self):
        """The landblock's tab: the current project's file for it, else a landblock tab with no file."""
        lb = self.read_spawns.landblock
        if lb is None:
            return None
        if self.item_opener is None:
            return self._say(NO_LANDBLOCK_OPENER)
        from core.landblock import landblockfiles
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None else None
        got = None
        if p is not None:
            try:
                got = landblockfiles.project_version(p, lb)
            except Exception:              # noqa: BLE001 - an unreadable file: Base ACE's rows instead
                got = None
        if got is not None and got.path:
            return self.item_opener(LANDBLOCK_OWNER, got.path)
        return self.item_opener(LANDBLOCK_OWNER, "", new={"landblock": lb})


class SpellTab(ServerTab):
    owner, kind, library_kind, what = SPELLS, PF.SPELLS, "spells", SPELL_WHAT
    side_folded = True                     # nothing of its own for the right pane: folded while shown

    def _base_words(self):
        return f"Spell {self.base}"

    def read(self):
        self.spell = R.read_spell(self.text)
        if self.spell.id is None and self.base is not None:
            self.spell.id = self.base
        self.read_problems = self.spell.problems

    def tab_title(self):
        return SPELL_TITLE.format(words=self.spell.title_words())

    def build(self, lay):
        lay.addWidget(self._note(SPELL_NOTE))
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        c = theme.frame_colours()
        grey = theme.secondary_colour(self.palette()).name()
        self.values = []
        for i, (column, value, note) in enumerate(self.spell.columns):
            lab = theme.secondary(QLabel(column))
            lab.setMinimumWidth(170)
            val = QLabel()
            val.setTextFormat(Qt.RichText)
            words = _escape(value) + (f"&nbsp;&nbsp;<span style='color:{grey}'>{_escape(note)}</span>" if note else "")
            val.setText(words)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setWordWrap(True)
            val.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            val.setStyleSheet(f"QLabel {{ background: {c['gap']}; border: 1px solid {c['border']}; "
                              f"border-radius: 3px; padding: 5px 8px; }}")
            grid.addWidget(lab, i, 0)
            grid.addWidget(val, i, 1)
            self.values.append((column, value, note, val))
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(len(self.spell.columns), 1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        lay.addWidget(scroll, 1)
        lay.addWidget(self._note(SPELL_GREY))


def _escape(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\n", "<br>"))


def build(owner, services, path, tab_id, opener=None, base=None):
    """The tab for a part's owner id (SPAWNS or SPELLS)."""
    return (SpawnsTab if owner == SPAWNS else SpellTab)(services, path, tab_id, opener, base)
