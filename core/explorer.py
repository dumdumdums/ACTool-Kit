"""The Explorer: the left pane's tree of the current project's things, a folder a kind.

Step 2 of the window's rebuild, piece 1: "Explorer ▸ Weenies in the
left pane, above the stand-in panel list: the current project's weenies, one filter box
at the top narrowing the tree, a count on each folder, folders folded until opened. With
"No project", it says so in plain words." More's view commands on the Explorer's heading
(Collapse all, Expand all, Sort by WCID or by name, Reload) are this widget's actions
(`view_actions`), shown by the shell in its More menu.

**What fills it.** Each top folder ("Weenies") is a part a panel offers to the Content
pane (`core.panes.Part`, its `entry` in `core`, since the window builds it as it starts
and imports no panel's code then): an object answering `rows()` - `None` when it has
nothing to list (then `note()` says why in plain words), else `[(folders, wcid, name,
path)]`, `folders` the folder names from the top folder down - with a `changed` signal,
and `reload()`. The Weenie panel's is `core/weenie/explorer.py`; "EmoteScript files", the
loose `.es` files of the project's ES folder, is the window's own (`core/esfiles.py`, piece
6), its rows with no WCID, so its filter and its lines are the file's name. A part whose
`rows()` is an empty list, not None, still shows its count, "(0)", over its note. This
widget only draws what it is given.

**A shelf** (step 7 of the rebuild, piece 1; the drawing "Quest row tab"): a part that says
`shelf` (a title) is drawn as a group under a top line of that title, with every other part
that names the same shelf, whichever panel offers it - Explorer ▸ Quests holds Encounters'
"Quests" and the Quests/Events SQL Editor's "Quest rows". The shelf stands where the first of
its parts was added, its groups in their `shelf_at` order, its count theirs added up. A group
is a top folder in all else (its owner, its `opens`, its filter, the folders
it keeps open); the shelf's own fold is kept for the session only.

**Where the work happens** (decided before writing it, `CLAUDE.md`, Traps): reading a
project's folders is the part's, on a thread of its own and through the project scans'
on-disk cache. Here, on screen: the tree of nodes is made from the rows in hand (a sort
and a dict walk: about 0.1s for 50,000 rows, container), and a model hands Qt only what
it draws - `data()` reads a node's own fields and works nothing out, every row reports a
fixed height.

**The filter box**: while it
holds text a flat list of matches replaces the tree (`results`, `ResultsModel`), grouped by top folder, each
group headed by its name and count, a row its number and name with a dimmer second line where it has one (a
Base ACE weenie's class name). No folder is opened by filtering: the tree is not made again for the words,
so clearing the box shows it exactly as it was left, its folders, scroll and selection. The one matching rule
is `core/filtermatch.py` (every word in any order, against the number however written, the name, the words
under it and the folder's own words; best first), run a moment after the last key (`FILTER_MS`) on a thread
of its own (`_matcher`) over the rows each part has in hand, the newest words only; a group shows its first
GROUP_LIMIT rows and a "Show more…" row adds the next. The box's greyed words name what it searches
(`PLACEHOLDER`): the folder picked in the tree, or `everything` with none; while text is in it the scope shows
as a tag inside the box ("in Weenies ×"), whose click widens the search to everything, the words kept. Down
moves into the list, Enter opens the row picked as a double click on it in the tree does, Esc or the box's ×
clears it; a right click offers the tree's rows. A part may give `all_rows()` for what is searched where its
`rows()` lists less (the Library's Outdoor spawns and Spells), `narrow(rows, "")` for the rows it lists at all
(Recipes by skill, Landblocks without the buildings' insides), `also(text)` for the keys its own rule finds
too (a recipe by an item it uses) and `words_of(row)` for more words a row is found by (a landblock's
dungeon names).

A double click on a weenie asks for it to be opened (`open_asked(owner id, path)`); a
single click only selects it, and says so with `click_asked(owner id, path)` when it
was a plain click on an item (no Ctrl, Shift, Alt or Meta held, `_plain`), in the tree or the filter's list:
the Library previews it (`core/librarypane.py`). The same click asks `preview_asked(owner id, opens, path)`,
with the folder's `opens` part a double click would use: the window shows the Content pane's item in its one
preview tab (`shell/framepreview.py`, his "lets implement the same preview panel we did for library into
content explorerer", Dec 13). Moving with the keys asks nothing. A part that says `opens` (the title of one of
its panel's middle parts) has its items asked for in that part instead (`open_part_asked(owner id,
title, path)`; Explorer ▸ Quests opens a Quest tab, step 6, piece 3).

**Lines under a row** (step 6 of the rebuild, piece 1): a part's row may carry a fifth element,
`[(wcid, name, under)]`, drawn as lines under it (`UNDER`; a double click on one asks `line_asked` for its generator's tab and the line's place, a spawn's trail) - Scripted fights' top
generators and what each spawns. The folder counts the rows, not the lines; the filter matches the
lines' WCIDs and names as well. One file may be a row of two folders (a generator is a weenie and a
scripted fight), so `find` and `select` take the panel whose row is meant (`owner`).

**A group at the foot** (step 14's 15): a part that says `folders_last` has its folders drawn after its items and
not counted in its folder (Scripted fights' "Not spawned by anything here"); it may say `drawn()` for the rows to
draw where its `rows()` is what the frame matches a right click by; `find(…, owner=)` looks outside such a folder first.

**A row of its own** (`add_row`; step 5 of the rebuild, piece 4, his "let's pull dereth surface
out from under landblocks"): a top-level line with nothing under it, no count and no fold, standing
straight after the top folder added before it - the Landblock editor's "Dereth Surface", after
Landblocks. A double click asks for its tab (`row_asked(owner id, title)`); the filter's list does not
hold it, since it is a place to go and not a weenie. A right click asks the shell for the
rows (`menu_rows(owner id, path)`, `core/rightclick.py`).

**Lit rows** (step 6 of the rebuild, piece 4): `light(owner, wcids)` washes every row and line of those
weenies under that panel's top folder in yellow and opens the rows over them - a row picked in the
Events and signals tab lights what it names under Scripted fights. The light is kept and laid again
when the tree is made again; `light(None, ())` puts it out. A right click on a line under a row asks
the shell for that WCID's rows (`menu_rows(owner, "", wcid)`: a lever's "Show this event").

**A folder that comes later** (step 13 of the rebuild, piece 1; the Library's): a part that says `later`
(a tip) is drawn greyed, its note too, the tip on both; a row with no path is a greyed line of those words,
its folder greyed with them as its tip (another project's Landblocks in the Library). A part
may say `shown`, the words its line shows in place of its title (the title stays its key: the Library's
Other projects hold "Weenies" of their own beside Base ACE's), and `hidden()`, true while it has no
place in the tree (the Library's group of the project that is now current).

**Every tree starts closed**: when
the window starts, and when the project is switched (a part's `scope()`, the project's name, moves), every top
folder, every shelf and every folder under them is folded. A folder he opens stays open while the toolkit
runs - a tree made again after a save or a reload keeps exactly those, and opens nothing else - and which were
open is not kept for the next start (this replaces his "b" of Dec 1, which kept them per project through
`core.settings`; a value left in the settings under `explorer.open` is never read). A folder kept open that is
no longer on disk is forgotten without a word, once the part says every folder has been read (`settled()`).

a project switch folds the whole Explorer, not only the folders of the parts it moved; a tree
made again puts the weenie picked back picked without opening a folder over it;
counts are of the weenies shown; the sort is remembered; folders are always by name.

**Made once for a burst of changes** (`hold`, `release`). The window adds its ten parts and their
rows one by one as it starts, and a folder's scan kept by `core.projects.Projects.set_scan` tells
every part whose folder it is, each saying `changed`: made again for each, the tree was made 36
times before the window first showed (a 61-file project, container, Dec 4). While held, a call to
`rebuild` only notes that one is due, and the last `release` makes the tree once; the shell holds
it while it adds the parts, and the project service while it tells a scan's watchers, so the tree
is current again the moment either returns: 6 makings before the window showed, the
rest a part's own `changed` (startup 1.57 s to 1.50 s, the median of six; container, not the user's machine).

**Made once for the reads of a window's start** (`arriving`, `_asked`). A part that reads on a thread
(the Weenies, Recipes, Scripted fights and Quests) says `arriving()` while the read is under way and ends it with
`changed` (the Weenies' also `arrived`, for a read whose scan another read kept first). When the first
tree is made with such a part still reading, the Explorer is settling: a `changed`, or a hold ended with
a rebuild due, is only noted while any part is arriving, and the tree is made once when the last is in.
A `changed` for another reason, a part's scope (its project) not what the tree was made for, makes it at
once, as does the filter, a sort and a part added. A tree first made with nothing reading never waits.
Measured in the container on a 12-weenie project with a quest folder, the window's start made the tree
4 times with the scan in before the other reads and 6 with it last (Scripted fights and Quests each read
twice); it makes it twice either way and reads each once.
A project with a recipes folder made it three: the Recipes part read on a thread with no `arriving()`, and
the Weenies' scan of that folder told it to read again before its first read was in, a read begun only
by the next `rows()`, which a tree waiting for the reads never asks for. It now says `arriving()` and
starts the read it is told for at once (`core/recipe/reciperows.py`, `touched`): twice (an ACE-layout current
project of 6 weenies and a recipes folder among eleven projects, one of 2,110 files; container, Dec 5).
"""
import threading

from PySide6.QtCore import QAbstractListModel, QAbstractItemModel, QEvent, QModelIndex, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QFont, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QHBoxLayout, QLineEdit, QListView,
                               QStyledItemDelegate, QStyle, QToolButton, QTreeView, QVBoxLayout, QWidget)

from core import filtermatch, gcwindow, rightclick, settings

FILTER_TIP = ("List what matches every word typed, in any order: a number however written (58, 0058, 0x0058), "
              "a name, a class name, or a folder's own words. Down moves into the list, Enter opens, Esc clears.")
PLACEHOLDER = "Filter {scope}"          # the box's greyed words: what it searches, short enough for the pane's usual width
SCOPE_TIP = "Filter {scope} by name, WCID or class name."      # said whole at the top of the box's tip
EVERYTHING = "the project"             # the Explorer's scope with no folder picked (the Library's: "the Library")
SCOPE_TAG = "in {name} \u00d7"        # the tag inside the box while it holds text and a folder is picked
SCOPE_TAG_TIP = "The filter looks only in {name}, the folder picked in the tree: click to look everywhere"
GROUP_LIMIT = 200                      # a group of the filter's list shows this many, and Show more adds as many
SHOW_MORE = "Show more\u2026 ({n:,} more)"
NO_MATCH = "Nothing matches the filter."
MATCHING = "Looking\u2026"
COLLAPSE_ALL, EXPAND_ALL = "Collapse all", "Expand all"
SORT_WCID, SORT_NAME = "Sort by WCID", "Sort by name"
RELOAD = "Reload from disk"            # his one name for every re-read
RELOAD_TIP = "Read the current project's folders again from disk"
COLLAPSE_TIP = "Fold every folder"
EXPAND_TIP = "Open every folder"
SORT_WCID_TIP = "List the weenies in each folder by WCID"
SORT_NAME_TIP = "List the weenies in each folder by name"
SORT_KEY = "explorer.sort"
FILTER_MS = 150                        # the filter waits this long after the last key


SHELF, SHELF_KEY = "shelf", "\0shelf"  # a top line holding parts that name it (`shelf`)
UNDER = "under"                        # a line under an item (a top generator's spawns): a double click asks for its generator's tab, this box picked
UNDER_TIP = "What the generator above spawns: double-click to open the generator with this box picked"
LIT = QColor(255, 214, 102, 110)       # a weenie lit by another tab's row (the Encounters panel's tree's yellow, see-through)


class Node:
    __slots__ = ("name", "kind", "children", "parent", "row", "path", "wcid", "label", "key", "count", "tip", "lit",
                 "shelf_at", "grey")

    def __init__(self, name, kind, parent=None, key=()):
        self.name, self.kind, self.parent, self.key = name, kind, parent, key
        self.children, self.row, self.path, self.wcid, self.label, self.count = [], 0, "", 0, name, 0
        self.tip = ""
        self.lit = False
        self.shelf_at = 0
        self.grey = False


class TreeModel(QAbstractItemModel):
    """The nodes made by `Explorer.rebuild`, shown as they are."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.root = Node("", "root")
        self.height = 20

    def set_root(self, root):
        self.beginResetModel()
        self.root = root
        self.endResetModel()

    def _node(self, index):
        return index.internalPointer() if index.isValid() else self.root

    def index(self, row, column, parent=QModelIndex()):
        node = self._node(parent)
        if column != 0 or not 0 <= row < len(node.children):
            return QModelIndex()
        return self.createIndex(row, 0, node.children[row])

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()
        up = index.internalPointer().parent
        if up is None or up is self.root:
            return QModelIndex()
        return self.createIndex(up.row, 0, up)

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid() and parent.column() != 0:
            return 0
        return len(self._node(parent).children)

    def columnCount(self, parent=QModelIndex()):
        return 1

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        if index.internalPointer().kind == "note":
            return Qt.ItemIsEnabled
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        node = index.internalPointer()
        if role == Qt.DisplayRole:
            return node.label
        if role == Qt.ToolTipRole:
            return node.tip or node.path or node.label
        if role == Qt.UserRole:
            return node.path
        if role == Qt.SizeHintRole:
            return QSize(0, self.height)       # fixed: Qt measures nothing row by row
        if role == Qt.BackgroundRole and node.lit:
            return QBrush(LIT)
        if role == Qt.ForegroundRole and node.grey:
            return QApplication.palette().brush(QPalette.Disabled, QPalette.Text)
        return None

    def node_at(self, index):
        return index.internalPointer() if index.isValid() else None


def _under_words(row):
    """The words under a row the filter matches too: words after its name (a Base ACE weenie's class name) and
    the WCIDs and names of the lines under it (what a generator spawns)."""
    out = [str(row[5])] if len(row) > 5 and row[5] else []
    stack = list(row[4]) if len(row) > 4 and row[4] else []
    while stack:
        wcid, name, more = stack.pop()
        out.append(f"{wcid} {name}")
        stack.extend(more or ())
    return " ".join(out)


def _sorted(rows, sort):
    """The rows in the order they stand within a rank of the filter's list: the tree's own (`Explorer.sort`),
    by name, or by number (the numbered first, by value; then the rest by their text). Keys are plain numbers
    and words, nothing the cycle collector looks through (`core.filtermatch._keys`)."""
    if sort == "name":
        return sorted(rows, key=lambda r: str(r[2]).lower())
    numbered = sorted((r for r in rows if isinstance(r[1], int)), key=lambda r: r[1])
    return numbered + sorted((r for r in rows if not isinstance(r[1], int)), key=lambda r: str(r[1]).lower())


def match_groups(jobs, text, sort="wcid", stop=lambda: False):
    """The filter's list (no Qt; `Explorer._matcher` calls it on its thread): [(job, [row], how many)] of the
    groups with a match, each group's rows best first (`core.filtermatch`), in its tree's order within a rank.
    A job is a dict: owner, title, label (the group's heading), opens, rows (those the part lists), every (every
    row it has, for `also`), folder (the top folder's own words), also (text -> keys a part's own rule finds too
    among every row, or None) and words_of (row -> more words, or None). None when stopped."""
    out = []
    for job in jobs:
        rows = _sorted(job["rows"], sort)
        words_of = job.get("words_of")
        made = ((str(r[2] or ""), r[1], _under_words(r) + (" " + words_of(r) if words_of else ""),
                 f"{job['folder']} {' '.join(r[0])}") for r in rows)     # one at a time, none kept
        got = filtermatch.order(text, made, stop)
        if got is None:
            return None
        found = [rows[i] for i in got]
        also = job.get("also")
        keys = also(text) if also is not None else None
        if keys:                           # what the part's own rule finds too, from every row it has
            have = {r[3] for r in found}
            found += [r for r in _sorted(job.get("every", rows), sort) if r[1] in keys and r[3] not in have]
        if found:
            out.append((job, found, len(found)))
    return out


class ResultsModel(QAbstractListModel):
    """The filter's list as Qt draws it: a heading a group ("WEENIES 12"), its rows, and "Show more…" where
    it holds more than are shown. Every line is worked out when the list is given (`show`); `data` reads it."""
    HEAD, ITEM, MORE, NOTE = "head", "item", "more", "note"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.groups = []                  # [(job, rows, total)] as match_groups gave them
        self.shown = []                   # how many of each group's rows are shown
        self.lines = []                   # [(kind, text, under, group, row)]
        self.height = 20
        self.note = ""

    def show(self, groups, note=""):
        self.beginResetModel()
        self.groups = list(groups or ())
        self.shown = [min(GROUP_LIMIT, len(rows)) for _j, rows, _n in self.groups]
        self.note = note
        self._lay()
        self.endResetModel()

    def more(self, group):
        """Show the next GROUP_LIMIT of a group."""
        self.beginResetModel()
        self.shown[group] = min(len(self.groups[group][1]), self.shown[group] + GROUP_LIMIT)
        self._lay()
        self.endResetModel()

    def _lay(self):
        lines = []
        for g, (job, rows, total) in enumerate(self.groups):
            lines.append((self.HEAD, f"{job['label'].upper()}  {total:,}", "", g, None))
            for r in rows[:self.shown[g]]:
                tail = str(r[5]) if len(r) > 5 and r[5] else ""
                if tail.startswith("(") and tail.endswith(")"):
                    tail = tail[1:-1]
                lines.append((self.ITEM, f"{r[1]} {r[2]}".strip(), tail, g, r))
            if self.shown[g] < len(rows):
                lines.append((self.MORE, SHOW_MORE.format(n=len(rows) - self.shown[g]), "", g, None))
        if not lines and self.note:
            lines.append((self.NOTE, self.note, "", -1, None))
        self.lines = lines

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.lines)

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        kind = self.lines[index.row()][0]
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable if kind in (self.ITEM, self.MORE) else Qt.ItemIsEnabled

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        kind, text, under, _g, row = self.lines[index.row()]
        if role == Qt.DisplayRole:
            return text
        if role == Qt.UserRole:
            return under
        if role == Qt.ToolTipRole:
            return row[3] if row is not None else text
        if role == Qt.SizeHintRole:
            return QSize(0, self.height * 2 - 4 if under else self.height)      # fixed: nothing measured
        if role == Qt.FontRole and kind == self.HEAD:
            f = QFont()
            f.setBold(True)
            return f
        if role == Qt.ForegroundRole and kind in (self.NOTE, self.MORE):
            return QApplication.palette().brush(QPalette.Disabled, QPalette.Text)
        return None

    def line(self, index):
        return self.lines[index.row()] if index.isValid() and 0 <= index.row() < len(self.lines) else None


class TwoLines(QStyledItemDelegate):
    """A row of the filter's list: its words, and under them in the greyed text colour a second line (a class
    name) where it has one. The height is the model's fixed one."""

    def paint(self, painter, option, index):
        under = index.data(Qt.UserRole)
        if not under:
            return super().paint(painter, option, index)
        self.initStyleOption(option, index)
        option.text = ""
        style = option.widget.style() if option.widget is not None else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, option, painter, option.widget)
        r = option.rect.adjusted(4, 1, -4, -1)
        half = r.height() // 2
        selected = bool(option.state & QStyle.State_Selected)
        pal = option.palette
        painter.save()
        painter.setPen(pal.color(QPalette.HighlightedText if selected else QPalette.Text))
        painter.drawText(r.adjusted(0, 0, 0, -half), Qt.AlignLeft | Qt.AlignVCenter, str(index.data(Qt.DisplayRole)))
        painter.setPen(pal.color(QPalette.HighlightedText) if selected else pal.color(QPalette.Disabled, QPalette.Text))
        painter.drawText(r.adjusted(12, r.height() - half, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, str(under))
        painter.restore()

    def sizeHint(self, option, index):
        return index.data(Qt.SizeHintRole) or super().sizeHint(option, index)


class Explorer(QWidget):
    open_asked = Signal(str, str)          # owner id, path: a weenie double-clicked
    click_asked = Signal(str, str)         # owner id, path: an item clicked once, plainly (the Library's preview)
    preview_asked = Signal(str, str, str)  # owner id, its folder's `opens` ("" for the first), path: the same click (the window's preview)
    row_asked = Signal(str, str)           # owner id, title: a row of its own double-clicked (`add_row`)
    note_asked = Signal(str, str)          # owner id, part title: the line under an empty folder double-clicked
    # owner id, the middle part's title, path: an item of a folder that says which of its panel's tabs it opens
    # (`opens`: Explorer ▸ Quests' "Quest", where Encounters' first is "Scripted fight")
    open_part_asked = Signal(str, str, str)
    line_asked = Signal(str, str, str, object)   # owner id, part title, the generator's path, the line's trail (a spawn's place)
    matched = Signal(int, object)          # (which search, its groups), from the matching thread to the window's

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parts = []                    # (owner id, title, source)
        self.rows = []                     # (owner id, title, tip, after): rows of their own, after `after` parts
        self.menu_rows = None              # set by the shell: (owner id, path, wcid of a line) -> rows
        self.lit = None                    # (owner id, {wcid}) lit by another tab's row (`light`)
        self.sort = "name" if settings.load_value(SORT_KEY) == "name" else "wcid"
        self.opened = set()                # keys of the folders open while no filter is typed (this run's)
        self.closed_tops = set()           # top folders and shelves folded: all of them, until he opens one
        self._shelves_seen = set()         # shelves met so far: each starts folded when first drawn
        self._scopes = {}                  # (owner id, title) -> the scope its remembered folders are of now
        self._filling = False
        self.built = 0                     # times the tree was made, for the suites
        self._held = 0                     # `hold` calls not yet released: a rebuild then is only noted
        self._due = False                  # a rebuild was asked for while held, or while the window's start is read
        self._settling = False             # the first tree was made with parts still reading: arrivals wait for each other
        self._scope_key = None             # the key of the shelf, top or folder picked by hand: the filter's scope
        self.everything = EVERYTHING       # the box's words for its scope with nothing picked
        self._searches = 0                 # searches asked of the matching thread; an older answer is dropped
        self.matched_ready = threading.Event()   # set each time a search's answer is ready (a suite holds on it)
        self.matching = False              # a search is under way
        self._making = False               # the tree is being made: the selection moving then is not his
        self._press_mods = Qt.NoModifier   # the keys held at the last press in the tree or the list (`click_asked`)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.filter = QLineEdit()
        self.filter.setToolTip(FILTER_TIP)
        self.filter.setClearButtonEnabled(True)
        self.scope_tag = QToolButton(self.filter)     # "in Weenies ×", inside the box while it holds text
        self.scope_tag.setAutoRaise(True)
        self.scope_tag.setCursor(Qt.PointingHandCursor)
        self.scope_tag.setFocusPolicy(Qt.NoFocus)
        self.scope_tag.clicked.connect(self.widen)
        self.scope_tag.hide()
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_MS)
        self._filter_timer.timeout.connect(self.filter_now)
        self.filter.textChanged.connect(self._typed)
        self.filter.installEventFilter(self)
        self.filter_bar = QHBoxLayout()    # the filter, and beside it what a folder adds (the Library's skill and Buildings)
        self.filter_bar.setContentsMargins(0, 0, 0, 0)
        self.filter_bar.setSpacing(4)
        self.filter_bar.addWidget(self.filter, 1)
        lay.addLayout(self.filter_bar)
        self.model = TreeModel(self)
        self.tree = QTreeView()
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tree.setExpandsOnDoubleClick(True)
        self.tree.setModel(self.model)
        self.model.height = self.tree.fontMetrics().height() + 6
        self.tree.doubleClicked.connect(self._double)
        self.tree.clicked.connect(self._clicked)
        self.tree.viewport().installEventFilter(self)
        self.tree.expanded.connect(lambda i: self._folded(i, False))
        self.tree.collapsed.connect(lambda i: self._folded(i, True))
        rightclick.attach(self.tree, self._right_rows)
        lay.addWidget(self.tree, 1)
        self.found = ResultsModel(self)              # the filter's list, in the tree's place while the box holds text
        self.found.height = self.model.height
        self.results = QListView()
        self.results.setModel(self.found)
        self.results.setItemDelegate(TwoLines(self.results))
        self.results.setSelectionMode(QAbstractItemView.SingleSelection)
        self.results.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results.doubleClicked.connect(self.open_found)
        self.results.clicked.connect(self._found_clicked)
        self.results.installEventFilter(self)
        self.results.viewport().installEventFilter(self)
        rightclick.attach(self.results, self._found_rows)
        self.results.hide()
        lay.addWidget(self.results, 1)
        self.matched.connect(self._matched, Qt.QueuedConnection)
        self.tree.selectionModel().currentChanged.connect(self._current_moved)
        self._build_actions()
        self._say_scope()

    # ---- the More menu's view commands ----------------------------------------------
    def _build_actions(self):
        self.collapse_action = QAction(COLLAPSE_ALL, self)
        self.collapse_action.setToolTip(COLLAPSE_TIP)
        self.collapse_action.triggered.connect(lambda _c=False: self.collapse_all())
        self.expand_action = QAction(EXPAND_ALL, self)
        self.expand_action.setToolTip(EXPAND_TIP)
        self.expand_action.triggered.connect(lambda _c=False: self.expand_all())
        group = QActionGroup(self)
        group.setExclusive(True)
        self.sort_actions = {}
        for key, words, tip in (("wcid", SORT_WCID, SORT_WCID_TIP), ("name", SORT_NAME, SORT_NAME_TIP)):
            act = QAction(words, self)
            act.setCheckable(True)
            act.setChecked(self.sort == key)
            act.setToolTip(tip)
            act.triggered.connect(lambda _c=False, k=key: self.set_sort(k))
            group.addAction(act)
            self.sort_actions[key] = act
        self.reload_action = QAction(RELOAD, self)
        self.reload_action.setToolTip(RELOAD_TIP)
        self.reload_action.triggered.connect(lambda _c=False: self.reload())

    def view_actions(self):
        """More's rows, in order, None a line."""
        return [self.collapse_action, self.expand_action, None, self.sort_actions["wcid"],
                self.sort_actions["name"], None, self.reload_action]

    def collapse_all(self):
        self._fold_everything()
        self._filling = True
        self.tree.collapseAll()
        self._filling = False

    def expand_all(self):
        self._filling = True
        self.tree.expandAll()
        self._filling = False
        if not self._words():
            self.closed_tops.clear()
            self.opened = set(self._folder_keys(self.model.root))

    def set_sort(self, key):
        self.sort = "name" if key == "name" else "wcid"
        settings.save_value(SORT_KEY, self.sort)
        self.sort_actions[self.sort].setChecked(True)
        self.rebuild()

    def reload(self):
        for _o, _t, source in self.parts:
            source.reload()

    # ---- what it shows ---------------------------------------------------------------
    def add_part(self, owner, title, source):
        """A top folder: `source` answers `rows()` and `note()`, and says `changed`."""
        self.parts.append((owner, title, source))
        source.changed.connect(self._asked)
        if hasattr(source, "arrived"):
            source.arrived.connect(self._arrived)
        self.rebuild()

    def add_row(self, owner, title, tip=""):
        """A row of its own at the top level, after the top folder added last (`row_asked`)."""
        self.rows.append((owner, title, tip, len(self.parts)))
        self.rebuild()

    def _add_rows(self, root, at):
        for owner, title, tip, after in self.rows:
            if after == at:
                n = Node(title, "row", root, ("\0row", owner, title))
                n.tip, n.row = tip, len(root.children)
                root.children.append(n)

    def _words(self):
        return [w for w in self.filter.text().lower().split() if w]

    # ---- the filter's scope: the folder picked -----------------------
    @staticmethod
    def _folder_key(node):
        """The key of a picked shelf, top or folder; None for anything else (an item, a note, a row, nothing)."""
        return node.key if node is not None and node.kind in (SHELF, "top", "folder") and node.key else None

    def _current_moved(self, index, _previous=None):
        """Picked by hand (not while the tree is made) with the box empty: the folder the filter looks in."""
        if self._making or self._words():
            return
        self._scope_key = self._folder_key(self.model.node_at(index) if index.isValid() else None)
        self._say_scope()

    def set_everything(self, words):
        """The box's words for its scope with no folder picked ("the project", the Library's "the Library")."""
        self.everything = words
        self._say_scope()

    def scope_name(self):
        """The words for the folder the filter looks in ("Weenies"), or "" for everything."""
        key = self._scope_key
        if key is None:
            return ""
        node = self._node_of_key(key)
        return node.name if node is not None else (key[1] if key[0] == SHELF_KEY else key[-1])

    def _say_scope(self):
        """The box's greyed words name what it searches; with text in it, the tag names the folder."""
        name = self.scope_name()
        scope = name or self.everything
        self.filter.setPlaceholderText(PLACEHOLDER.format(scope=scope))
        self.filter.setToolTip(SCOPE_TIP.format(scope=scope) + "\n" + FILTER_TIP)
        show = bool(name) and bool(self.filter.text().strip())
        if show:
            self.scope_tag.setText(SCOPE_TAG.format(name=name))
            self.scope_tag.setToolTip(SCOPE_TAG_TIP.format(name=name))
            self.scope_tag.adjustSize()
        self.scope_tag.setVisible(show)
        self._place_tag()

    def _place_tag(self):
        """The tag at the right of the box, before its own ×, the typed words kept clear of it."""
        if self.scope_tag.isHidden():
            self.filter.setTextMargins(0, 0, 0, 0)
            return
        h = self.filter.height()
        w = self.scope_tag.sizeHint().width()
        right = h + 2                      # room for the box's own clear button
        self.scope_tag.setGeometry(self.filter.width() - right - w, 1, w, max(10, h - 2))
        self.filter.setTextMargins(0, 0, w + 2, 0)

    def widen(self):
        """The tag's ×: the filter looks everywhere, the words kept."""
        self._scope_key = None
        self._say_scope()
        if self._words():
            self.filter_now()

    def part_scope(self, title):
        """How the filter reaches the part `title`: None for all of it (nothing picked), False for none of it
        (the picked folder is elsewhere), else the picked folder's path inside the part, () for the whole part."""
        key = self._scope_key
        if key is None:
            return None
        if key[0] == SHELF_KEY:
            mine = next((s for _o, t, s in self.parts if t == title), None)
            return () if mine is not None and (getattr(mine, "shelf", "") or "") == key[1] else False
        return tuple(key[1:]) if key[0] == title else False

    # ---- the filter's list ------------------------------------------------------------
    def filtering(self):
        """Whether the list shows in the tree's place (the box holds text)."""
        return bool(self._words())

    def _typed(self, _text):
        if self._words():
            self.tree.hide()
            self.results.show()
            self._filter_timer.start()
        else:                              # cleared: the tree as it was left, nothing made again
            self._filter_timer.stop()
            self._searches += 1
            self.matching = False
            self.found.show([])
            self.results.hide()
            self.tree.show()
            self._scope_key = self._folder_key(self.model.node_at(self.tree.currentIndex()))
        self._say_scope()

    def _jobs(self):
        """What the matching thread looks through, taken on the window's thread: each top folder the scope
        reaches, its rows in hand (a part's `all_rows` where it lists less, its `narrow` with no words)."""
        parts = [(o, t, s) for o, t, s in self.parts if not getattr(s, "hidden", lambda: False)()]
        jobs = []
        for owner, title, source in parts:
            label = getattr(source, "shown", "") or title
            at = self.part_scope(title)
            if at is False or getattr(source, "later", ""):
                continue
            rows = getattr(source, "all_rows", None)
            rows = rows() if rows is not None else getattr(source, "drawn", source.rows)()
            if rows is None:
                continue
            rows = [r for r in rows if len(r) > 3 and r[3] and (not at or tuple(r[0][:len(at)]) == at)]
            narrow = getattr(source, "narrow", None)
            kept = narrow(rows, "") if narrow is not None else None
            jobs.append({"owner": owner, "title": title, "label": label, "opens": getattr(source, "opens", "") or "",
                         "rows": kept if kept is not None else rows, "every": rows, "folder": label, "also": getattr(source, "also", None),
                         "words_of": getattr(source, "words_of", None), "shelf": getattr(source, "shelf", "") or ""})
        named = [j["label"] for j in jobs]
        for j in jobs:                     # two groups of one name (Base ACE's Weenies, Templates'): each its shelf's
            if j["shelf"] and named.count(j["folder"]) > 1:
                j["label"] = f"{j['shelf']} \u25b8 {j['folder']}"
        return jobs

    def filter_now(self, on_thread=True):
        """Look for the box's words now: on the matching thread (the newest words win, an older search ends
        early), or with `on_thread` false here (a suite's direct call)."""
        self._filter_timer.stop()
        text = self.filter.text()
        if not self._words():
            return
        self._searches += 1
        asked, jobs, sort = self._searches, self._jobs(), self.sort
        self.matching = True
        self.matched_ready.clear()
        if not on_thread:
            self._matched(asked, match_groups(jobs, text, sort))
            return
        if not self.found.groups:
            self.found.show([], MATCHING)

        def run():
            got = match_groups(jobs, text, sort, stop=lambda: asked != self._searches)
            if got is None:
                return
            self.matched_ready.set()
            try:
                self.matched.emit(asked, got)
            except RuntimeError:           # the window closed meanwhile
                pass

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        threading.Thread(target=run, name="explorer filter", daemon=True).start()

    def _matched(self, asked, groups):
        if asked != self._searches or not self._words():
            return                         # overtaken by newer words, or cleared: dropped
        self.matching = False
        self.matched_ready.set()
        self.found.show(groups, NO_MATCH)
        first = next((i for i, ln in enumerate(self.found.lines) if ln[0] == ResultsModel.ITEM), None)
        if first is not None:
            self.results.setCurrentIndex(self.found.index(first, 0))

    def found_items(self):
        """Every row the filter's list shows, (label, path), top to bottom, for a suite."""
        return [(ln[1], ln[4][3]) for ln in self.found.lines if ln[0] == ResultsModel.ITEM]

    def found_heads(self):
        """The list's group headings as shown, for a suite."""
        return [ln[1] for ln in self.found.lines if ln[0] == ResultsModel.HEAD]

    def open_found(self, index):
        """A row of the list opened (Enter, a double click) as a double click on it in the tree; Show more…
        shows the next of its group."""
        line = self.found.line(index)
        if line is None:
            return
        kind, _t, _u, g, row = line
        if kind == ResultsModel.MORE:
            at = index.row()
            self.found.more(g)
            self.results.setCurrentIndex(self.found.index(at, 0))
            return
        if kind != ResultsModel.ITEM:
            return
        job = self.found.groups[g][0]
        if job["opens"]:
            self.open_part_asked.emit(job["owner"], job["opens"], row[3])
        else:
            self.open_asked.emit(job["owner"], row[3])

    def _found_rows(self, hit):
        """A right click on a row of the list: what the same item offers in the tree."""
        line = self.found.line(hit) if hit is not None else None
        if line is None or line[0] != ResultsModel.ITEM or self.menu_rows is None:
            return []
        return self.menu_rows(self.found.groups[line[3]][0]["owner"], line[4][3])

    def focus_filter(self):
        """Ctrl+F: the cursor in the box, its words picked."""
        self.filter.setFocus(Qt.ShortcutFocusReason)
        self.filter.selectAll()

    def clear_filter(self):
        """Esc, or the box's ×: the box emptied and the tree back as it was left."""
        self.filter.clear()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress:      # the keys held, for the click that follows (`_plain`)
            self._press_mods = event.modifiers()
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if key == Qt.Key_Escape and self.filter.text():
                self.clear_filter()
                self.filter.setFocus()
                return True
            if obj is self.filter and key == Qt.Key_Down and self.results.isVisible():
                self.results.setFocus()
                if not self.results.currentIndex().isValid():
                    first = next((i for i, ln in enumerate(self.found.lines) if ln[0] == ResultsModel.ITEM), None)
                    if first is not None:
                        self.results.setCurrentIndex(self.found.index(first, 0))
                return True
            if obj is self.results and key in (Qt.Key_Return, Qt.Key_Enter):
                self.open_found(self.results.currentIndex())
                return True
        elif obj is self.filter and event.type() == QEvent.Resize:
            self._place_tag()
        return super().eventFilter(obj, event)

    def hold(self):
        """Note rebuilds rather than make them, until the matching `release` (module docstring)."""
        self._held += 1

    def release(self):
        """End a `hold`; the last one makes the tree, once, if a rebuild was asked for meanwhile."""
        self._held = max(0, self._held - 1)
        if not self._held and self._due:
            self._asked()

    def _arriving(self):
        """The parts with a read on a thread under way (`arriving()`, the Weenies, Scripted fights and
        Quests): each ends its read with a `changed`."""
        return [t for _o, t, s in self.parts if getattr(s, "arriving", lambda: False)()]

    def _scope_moved(self):
        """Whether a part's scope (its project) is not what the tree was made for: a project picked, not a read arriving."""
        return any(getattr(s, "scope", lambda: None)() != self._scopes.get((o, t), self) for o, t, s in self.parts)

    def _arrived(self):
        """A part's read ended with no `changed` (its scan was kept by another's read first, while this one
        was still counted as reading): the tree it made due is made now if nothing else is arriving."""
        if self._due:
            self._asked()

    def _asked(self):
        """A part said `changed`, or the last `hold` ended with a rebuild due. While the window's first tree
        has parts still reading, their arrivals are noted and the tree made once when the last is in (module
        docstring); a part's `changed` for any other reason, a project picked, makes it at once."""
        if self._settling and not self._held and self._arriving() and not self._scope_moved():
            self._due = True
            return
        self.rebuild()

    def rebuild(self):
        """Make the tree again from what each top folder holds now (only noted while held). The filter's
        words never narrow the tree: with text in the box its list is looked for again a moment later."""
        if self._held:
            self._due = True
            return
        self._due = False
        cur = self.model.node_at(self.tree.currentIndex())
        self._making = True
        try:
            self._make(cur)
        finally:
            self._making = False
        if self._words():
            self._filter_timer.start()
        else:
            self._scope_key = self._folder_key(self.model.node_at(self.tree.currentIndex()))
            self._say_scope()

    def _make(self, cur):
        keep = cur.path if cur is not None and cur.kind == "item" else ""
        keep_owner = self.owner_of(cur) if keep else None
        keep_row = cur.key[1:] if cur is not None and cur.kind == "row" else None
        root = Node("", "root")
        shelves = {}
        for at, (owner, title, source) in enumerate(self.parts):
            self._add_rows(root, at)
            if getattr(source, "hidden", lambda: False)():
                continue                  # a part that says it has no place now (the Library's current project)
            shelf = getattr(source, "shelf", "") or ""
            up = root
            if shelf:
                up = shelves.get(shelf)
                if up is None:
                    up = shelves[shelf] = Node(shelf, SHELF, root, (SHELF_KEY, shelf))
                    if shelf not in self._shelves_seen:      # a shelf starts folded, like every top folder
                        self._shelves_seen.add(shelf)
                        self.closed_tops.add(up.key)
                    up.row = len(root.children)
                    root.children.append(up)
            top = Node(getattr(source, "shown", "") or title, "top", up, (title,))
            top.shelf_at = getattr(source, "shelf_at", 0) if shelf else 0
            top.row = len(up.children)
            up.children.append(top)
            if self._scope(owner, title, source):
                self._fold_everything()   # a project picked: the whole Explorer starts closed again
            rows = getattr(source, "drawn", source.rows)()
            later = getattr(source, "later", "")
            if later:                     # a folder that comes later: greyed, its tip saying so (the Library's)
                top.grey, top.tip = True, later
            if rows is None:
                self._note(top, source.note())
                top.children[-1].grey, top.children[-1].tip = top.grey, later
                top.label = top.name
                continue
            narrow = getattr(source, "narrow", None)
            shown = narrow(rows, "") if narrow is not None else None
            narrowed = shown is not None       # a folder that lists less by its own rules (the Library's Recipes and Landblocks)
            if shown is None:
                shown = rows
            self._fill(top, shown, owner)
            if not top.children:
                self._note(top, NO_MATCH if narrowed and rows else source.note())
            elif getattr(source, "settled", lambda: False)():
                self._forget_gone(owner, title, top)
            line = getattr(source, "line", None)
            if line is not None:          # a folder that words its own line (the Library's searched ones)
                top.label = line(top.count)
        self._add_rows(root, len(self.parts))
        for shelf in shelves.values():
            shelf.children.sort(key=lambda c: c.shelf_at)
            for i, c in enumerate(shelf.children):
                c.row = i
            shelf.count = sum(c.count for c in shelf.children)
            shelf.label = f"{shelf.name} ({shelf.count:,})"
        self.built += 1
        self._settling = (self.built == 1 or self._settling) and bool(self._arriving())
        self.model.set_root(root)
        self._show_folds()
        if self.lit:
            self.light(*self.lit, scroll=False)    # still lit after the tree is made again
        if keep:
            self.select(keep, keep_owner or None, reveal=False)      # the weenie picked stays picked, no folder opened for it
        elif keep_row:
            self.select_row(*keep_row)
        elif cur is not None and self._folder_key(cur) is not None:
            self._pick_key(cur.key)                     # the folder picked stays picked (the filter's scope)

    def _node_of_key(self, key, node=None):
        node = node or self.model.root
        for c in node.children:
            if c.key == key:
                return c
            got = self._node_of_key(key, c) if c.children else None
            if got is not None:
                return got
        return None

    def _pick_key(self, key):
        node = self._node_of_key(key)
        if node is not None:
            self.tree.setCurrentIndex(self.model.createIndex(node.row, 0, node))

    # ---- the folders left open, remembered per project --------------------
    def _scope(self, owner, title, source):
        """A part's scope (its project) as the tree is made. First met, its top folder starts folded. Moved
        (a project picked): everything is folded again, the whole Explorer; what was open is let go. Whether
        it moved."""
        now = getattr(source, "scope", lambda: None)()
        was = self._scopes.get((owner, title), self)
        if was == now:
            return False
        self._scopes[(owner, title)] = now
        if was is self:                     # first met: folded until he opens it (Library groups added later too)
            self.opened = {k for k in self.opened if k[:1] != (title,)}
            self.closed_tops.add((title,))
            return False
        return True

    def _fold_everything(self):
        """Every top folder and shelf folded, no folder under them open: the state of a start, kept as sets
        until the tree is drawn from them."""
        self.opened.clear()
        self.closed_tops = {(title,) for _o, title, _s in self.parts} | {
            (SHELF_KEY, s.shelf) for _o, _t, s in self.parts if getattr(s, "shelf", "")}
        self._shelves_seen |= {k[1] for k in self.closed_tops if k[:1] == (SHELF_KEY,)}

    def _forget_gone(self, owner, title, top):
        """A folder kept open that is no longer on disk is forgotten, without a word."""
        have = set(self._folder_keys(top))
        gone = {k for k in self.opened if k[:1] == (title,) and k not in have}
        if gone:
            self.opened -= gone

    @staticmethod
    def _note(top, words):
        n = Node(words, "note", top, top.key + ("\0note",))
        top.children.append(n)

    def _fill(self, top, rows, owner):
        folders = {(): top}
        key = (lambda r: (r[1], r[2].lower())) if self.sort == "wcid" else (lambda r: (r[2].lower(), r[1]))
        for got_row in sorted(rows, key=lambda r: (tuple(p.lower() for p in r[0]),) + key(r)):
            parts, wcid, name, path = got_row[:4]
            at = top
            for i in range(len(parts)):
                k = tuple(parts[:i + 1])
                got = folders.get(k)
                if got is None:
                    got = folders[k] = Node(parts[i], "folder", at, top.key + k)
                    at.children.append(got)
                at = got
            if not path:                  # a row with no file: a greyed line saying why, its folder greyed too
                n = Node(name, "note", at, at.key + ("\0note", name))
                n.grey, n.tip, at.grey, at.tip = True, name, True, name
                at.children.append(n)
                continue
            item = Node(name, "item", at, ())
            item.path, item.wcid, item.label = path, wcid, f"{wcid} {name}".strip()
            if len(got_row) > 5 and got_row[5]:      # words after the name (a Base ACE weenie's class name)
                item.label += f"  {got_row[5]}"
            at.children.append(item)
            if len(got_row) > 4 and got_row[4]:
                self._under(item, got_row[4])
        self._settle(top, last=bool(getattr(self.source_of(top), "folders_last", False)))

    @staticmethod
    def _under(node, under):
        """What an item holds under it (a top generator's spawns: `[(wcid, name, under)]`), each a
        line (`UNDER`), in the order given."""
        for i, (wcid, name, more) in enumerate(under):
            n = Node(name, UNDER, node, ())
            n.wcid, n.label, n.row = wcid, f"{wcid} {name}".strip(), i
            n.tip = UNDER_TIP
            node.children.append(n)
            if more:
                Explorer._under(n, more)

    def _settle(self, node, last=False):
        """Folders first, by name; each node's row; each folder's count and label. With `last` (a part's
        `folders_last`) a top's folders stand after its items and are not in its count."""
        subs = sorted((c for c in node.children if c.kind == "folder"), key=lambda c: c.name.lower())
        items = [c for c in node.children if c.kind != "folder"]
        node.children = items + subs if last else subs + items
        count = sum(1 for c in items if c.kind == "item")
        for i, c in enumerate(node.children):
            c.row = i
            if c.kind == "folder":
                n = self._settle(c)
                if not last:
                    count += n
        node.count = count
        if node.kind in ("folder", "top"):
            node.label = f"{node.name} ({count:,})"
        return count

    def _folder_keys(self, node):
        for c in node.children:
            if c.kind == "folder":
                yield c.key
                yield from self._folder_keys(c)

    def _show_folds(self):
        self._filling = True
        try:
            for top in self.model.root.children:
                if top.key not in self.closed_tops:
                    self.tree.expand(self.model.createIndex(top.row, 0, top))
                if top.kind == SHELF:
                    for group in top.children:
                        if group.key not in self.closed_tops:
                            self.tree.expand(self.model.createIndex(group.row, 0, group))
                        self._open_kept(group)
                    continue
                self._open_kept(top)
        finally:
            self._filling = False

    def _open_kept(self, node):
        for c in node.children:
            if c.kind == "folder" and c.key in self.opened:
                self.tree.expand(self.model.createIndex(c.row, 0, c))
                self._open_kept(c)

    def _folded(self, index, folded):
        """A folder opened or folded by hand is remembered while no filter is typed."""
        if self._filling or self._words():
            return
        node = self.model.node_at(index)
        if node is None:
            return
        if node.kind == SHELF:            # kept for the session only
            (self.closed_tops.add if folded else self.closed_tops.discard)(node.key)
            return
        if node.kind == "top":
            (self.closed_tops.add if folded else self.closed_tops.discard)(node.key)
        elif node.kind == "folder":
            (self.opened.discard if folded else self.opened.add)(node.key)
        else:
            return

    # ---- asked of it ----------------------------------------------------------------------
    def tops(self):
        """Every top folder, those on a shelf among them, in the order their parts were added (a
        panel's first folder first, wherever a shelf has put it)."""
        by_key = {}
        for c in self.model.root.children:
            if c.kind == "top":
                by_key[c.key] = c
            elif c.kind == SHELF:
                by_key.update((g.key, g) for g in c.children if g.kind == "top")
        for _o, title, _s in self.parts:
            if (title,) in by_key:
                yield by_key[(title,)]

    def shelf(self, title):
        """The shelf of that title, or None."""
        return next((c for c in self.model.root.children if c.kind == SHELF and c.name == title), None)

    def owner_of(self, node):
        while node is not None and node.kind != "top":
            node = node.parent
        return next((o for o, t, _s in self.parts if node is not None and (t,) == node.key), "")

    def source_of(self, node):
        """The part a node stands under (its top folder's source), or None."""
        while node is not None and node.kind != "top":
            node = node.parent
        return next((src for _o, t, src in self.parts if node is not None and (t,) == node.key), None)

    def opens_of(self, node):
        """The title of the middle part its folder's items open in (`opens`), or "" for its panel's first."""
        return getattr(self.source_of(node), "opens", "") or ""

    def _plain(self):
        """Whether the last press in the tree or the list was a plain one: no Ctrl, Shift, Alt or Meta held."""
        return not (self._press_mods & (Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier | Qt.MetaModifier))

    def _clicked(self, index):
        """One plain click on an item asks `click_asked` (the Library previews it) and `preview_asked` (the
        window previews it, `shell/framepreview.py`); a click on a folder, a
        row of its own or a line under a row, or with a key held, only picks it."""
        node = self.model.node_at(index)
        if node is not None and node.kind == "item" and self._plain():
            self.click_asked.emit(self.owner_of(node), node.path)
            self.preview_asked.emit(self.owner_of(node), self.opens_of(node), node.path)

    def _found_clicked(self, index):
        """A click in the filter's list: Show more… shows the next of its group; an item clicked plainly asks
        `click_asked` and `preview_asked`, as in the tree."""
        line = self.found.line(index)
        if line is None:
            return
        if line[0] == ResultsModel.MORE:
            self.open_found(index)
        elif line[0] == ResultsModel.ITEM and self._plain():
            job = self.found.groups[line[3]][0]
            self.click_asked.emit(job["owner"], line[4][3])
            self.preview_asked.emit(job["owner"], job["opens"] or "", line[4][3])

    def _double(self, index):
        node = self.model.node_at(index)
        opens = self.opens_of(node)
        if node is not None and node.kind == "item":
            self.open_asked.emit(self.owner_of(node), node.path) if not opens else \
                self.open_part_asked.emit(self.owner_of(node), opens, node.path)
        elif node is not None and node.kind == UNDER:      # a spawn line: its generator's tab, that box picked
            trail, top = [], node
            while top is not None and top.kind == UNDER:
                trail.insert(0, top.row)
                top = top.parent
            if top is not None and top.kind == "item":
                self.line_asked.emit(self.owner_of(top), opens, top.path, trail)
        elif node is not None and node.kind == "row":
            self.row_asked.emit(node.key[1], node.name)
        elif node is not None and node.kind == "note" and hasattr(self.source_of(node), "note_double"):
            # the line under an empty folder, where its part offers a way in (Landblocks: which to open, Dec 18)
            src = self.source_of(node)
            self.note_asked.emit(self.owner_of(node), next((t for _o, t, s_ in self.parts if s_ is src), ""))

    def _right_rows(self, hit):
        node = self.model.node_at(hit) if hit is not None else None
        if node is None or self.menu_rows is None:
            return []
        if node.kind == UNDER:            # a line under a generator: asked by its WCID (a lever's rows)
            return self.menu_rows(self.owner_of(node), "", node.wcid)
        if node.kind != "item":
            return []
        return self.menu_rows(self.owner_of(node), node.path)

    def light(self, owner, wcids, scroll=True):
        """Light every row and line of these weenies under that panel's top folder, opening the folders
        and rows over them (step 6, piece 4: the row picked in Events and signals lights the weenies it
        names in Scripted fights); the rest unlit. Kept, so a tree made again stays lit; `light(None, ())`
        lights nothing. How many were lit."""
        wcids = set(wcids or ())
        self.lit = (owner, wcids) if owner is not None and wcids else None
        top = next((c for c in self.tops() if self.owner_of(c) == owner), None)
        hits = []

        def walk(node):
            for c in node.children:
                c.lit = top is not None and c.kind in ("item", UNDER) and c.wcid in wcids and node_under(c)
                if c.lit:
                    hits.append(c)
                walk(c)

        def node_under(c):
            while c is not None and c is not top:
                c = c.parent
            return c is top

        walk(self.model.root)
        self._filling = True
        try:
            for c in hits:
                up = c.parent
                while up is not None and up is not self.model.root:
                    self.tree.expand(self.model.createIndex(up.row, 0, up))
                    up = up.parent
        finally:
            self._filling = False
        if self.model.root.children:
            first = self.model.createIndex(0, 0, self.model.root.children[0])
            self.model.dataChanged.emit(first, first)
        self.tree.viewport().update()
        if hits and scroll:
            self.tree.scrollTo(self.model.createIndex(hits[0].row, 0, hits[0]))
        return len(hits)

    def items(self, node=None):
        """Every weenie shown, (label, path), top to bottom, for a suite."""
        node = node or self.model.root
        out = []
        for c in node.children:
            if c.kind == "item":
                out.append((c.label, c.path))
            out += self.items(c)
        return out

    def find(self, path, node=None, owner=None, skip_last=False):
        """The node of a weenie by its path (as given), or None; with `owner`, under that panel's
        top folder first (one file can be a row of two: a generator is a weenie and a scripted fight).
        `skip_last`: not in the folders a part stands after its items (`folders_last`, Scripted fights'
        "Not spawned by anything here"): a quest's NPC is found under Quests first."""
        if owner is not None and node is None:
            # each of that panel's top folders in turn (Encounters has Scripted fights and Quests)
            mine = [c for c in self.tops() if self.owner_of(c) == owner]
            for top in mine:
                got = self.find(path, top, skip_last=True)
                if got is not None:
                    return got
            for top in mine:            # a row only in a part's foot group (`folders_last`): there
                got = self.find(path, top)
                if got is not None:
                    return got
        node = node or self.model.root
        last = skip_last and node.kind == "top" and getattr(self.source_of(node), "folders_last", False)
        for c in node.children:
            if last and c.kind == "folder":
                continue
            if c.kind == "item" and c.path == path:
                return c
            got = self.find(path, c, skip_last=skip_last) if c.children else None
            if got is not None:
                return got
        return None

    def select_row(self, owner, title):
        """Show a row of its own as picked (its tab shown); whether there is one."""
        node = next((c for c in self.model.root.children if c.kind == "row" and c.key[1:] == (owner, title)), None)
        if node is None:
            return False
        self.tree.setCurrentIndex(self.model.createIndex(node.row, 0, node))
        return True

    def select(self, path, owner=None, reveal=True):
        """Show a weenie as picked (its tab shown), opening the folders over it; with `owner`, its row
        under that panel's top folder when it has one. With `reveal` false (a tree made again) it is picked
        where it stands and no folder is opened over it."""
        node = self.find(path, owner=owner) if path else None
        if node is None:
            self.tree.clearSelection()
            return False
        index = self.model.createIndex(node.row, 0, node)
        if reveal:
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)
            return True
        # Qt scrolls to a current row and so opens the folders over it: put those back as they were
        self._filling = True
        try:
            self.tree.setCurrentIndex(index)
            words = bool(self._words())
            up = node.parent
            while up is not None and up is not self.model.root:
                wanted = words or (up.key in self.opened if up.kind == "folder" else up.key not in self.closed_tops)
                if not wanted:
                    self.tree.collapse(self.model.createIndex(up.row, 0, up))
                up = up.parent
        finally:
            self._filling = False
        return True
