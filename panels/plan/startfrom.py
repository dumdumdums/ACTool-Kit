"""The Plan tab's "Start from…" window ("Home and Plan", piece 3, on the mock-up: "we need a good
simple way for the user to find the weenie they want to base the weenie on from the plan").

Opened by a double click on a row's Starts from cell, or by the button Start from… for every row picked (the
one choice goes on all of them). As drawn, top to bottom: the title "Start 26000007 Harbour Master from…";
one search box (the New weenie window's search, by WCID or name) with a "Kind" list beside it, set to the
row's Kind, and three ticks, "Base ACE" on, "Your templates" and "This project" off (every opening); the matches as a table
(WCID, Name, Kind, Where), its first row always "A blank placeholder" (no WCID, the row's Kind, "Made new,
to fill in later"); one line about the match picked and what comes with it; "Started from lately:" and up
to three buttons; "Start from this" and Cancel.

**The search is the New weenie window's** (`core.weenie.newweenie`: `words_of`, `hits`, `template_rows`,
`base_matches`, `base_kind`), with this project's own weenies added (`Projects.items_of`), which that window
does not search. **Where the work happens**: on screen. This project's weenies come from the scans in hand
and his templates are read once, when the window opens (the folder index's cache makes it quick); Base ACE
is searched 200 ms after the last key, and with nothing typed it lists its first matches too (`listing`; the New
weenie window lists none), its first `BASE_LIMIT` matches by WCID, each one's Kind told from its file's bytes (about 100 ms for 200, measured in
the container) and kept for the window's life. A Kind picked filters those 200, so a broad word with a Kind
may list fewer: type more to narrow.

**Creatures and Items under headings** (note 42; only those two Kinds, creatures by CreatureType,
items by WeenieType; "can we create these groupings once on original startup so it doesn't slow down future uses
of the toolkit?"). With Kind Creatures or Items, the list is "A blank placeholder", then a folding heading a group
(the enum's own name, `core.basegroups.NO_TYPE` for none, an unknown number as the number), with its count, in
name order (numbers after the names, "(no type)" last), the weenies under it in the window's
order (this project's, his templates, Base ACE's, each by WCID). Base ACE's side is the whole Kind, read from
`core.basegroups`' table (made once on its own thread and kept on disk; that module says where and when); this
project's and his templates' group is read from their own files, once a window (they are few).
headings start folded; a click or the arrow keys open one, and the open ones are remembered while the window is
open; a heading's rows are made only when it is first opened (Items' Generic holds 4,041); a search keeps the
headings, shows only those with matches and opens them all when they hold at most `OPEN_ALL` rows. Until the table
is in, the window lists as before (flat, Base ACE's first 200) with a dim line saying the groups are being read,
asks for the table and looks again every `WAIT_MS`, then groups, keeping the pick. Every other Kind and "Any kind"
list as before.

What it answers (`choice`): `core.projectplan.BLANK` or a WCID (a `Chosen`, which carries the weenie's Kind, the row's Kind following it:); the tab writes it into each row's Starts
from. "Started from lately" is the last three WCIDs he started rows from, newest first, kept in the
toolkit's settings (`LATELY_KEY`).
"""
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from core import basegroups as BG, settings, theme
from core import windowfit
from core.projectmodel import KINDS, ONE, kind_name, shown
from core.projectplan import BLANK
from core.roomy import Flow, button_row, narrow
from core.weenie import newweenie as NW

from . import tablelook
from .rows import FOLDED, UNFOLDED

TITLE_ONE = "Start {wcid} {name} from…"
TITLE_MANY = "Start {rows} from…"
KIND = "Kind"
THIS, TEMPLATES, BASE = "This project", "Your templates", "Base ACE"
COLUMNS = ("WCID", "Name", "Kind", "Where")
BLANK_NAME, BLANK_WHERE = "A blank placeholder", "Made new, to fill in later"
COMES = "Its look, icon and emotes come with it. The copy takes WCID {wcid} and the name {name}."
LATELY = "Started from lately:"
CANCEL, GO = "Cancel", "Start from this"
# the words the mock-up did not draw
SEARCH_HINT = "Search Base ACE, your templates and this project by WCID or name"
ANY_KIND = "Any kind"
COMES_MANY = "Its look, icon and emotes come with it. Each copy takes its own row's WCID and name."
BLANK_COMES = ("Made as the encounter builder makes a placeholder ({stub}), a weenie the server can load, with "
               "WCID {wcid} and the name {name}: save the real weenie over it later.")
BLANK_COMES_MANY = ("Made as the encounter builder makes a placeholder, a weenie the server can load, each with "
                    "its own row's WCID and name: save the real weenie over it later.")
KIND_FOLLOWS = ("This is {one}; the row says {row}: the row's Kind becomes {new}.")      #; the wording mine
KIND_FOLLOWS_MANY = "This is {one}; the rows that say another Kind take {new}."
NOTHING_UNDER = "Nothing under {kind}; {n} under other kinds: Any kind."
PICK = "Pick a weenie to start from, or a blank placeholder."
FIRST_ONLY = "Base ACE's first {n} matches are listed: type more to narrow them."
READING_GROUPS = "Base ACE's groups are being read: the list goes under headings once they are in."     # mine
HEAD_COUNT_ONE, HEAD_COUNT = "1 weenie", "{n:,} weenies"       # a heading's count, in lighter words
HEAD_ROLE = Qt.UserRole + 1          # a heading's name, on its row; None on a weenie's
OPEN_ALL = 300                       # a search opens every heading with matches when they hold at most this many
WAIT_MS = 150                        # how often the window looks for the groups while they are read
LATELY_KEY = "plan/started lately"
LATELY_MAX = 3
WCID_C, NAME_C, KIND_C, WHERE_C = range(len(COLUMNS))


def lately():
    """The WCIDs rows were started from lately, newest first (at most `LATELY_MAX`)."""
    out = []
    for part in str(settings.load_value(LATELY_KEY, "") or "").split(","):
        part = part.strip()
        if part.isdigit() and int(part) not in out:
            out.append(int(part))
    return out[:LATELY_MAX]


def remember(wcid):
    """Put `wcid` first among those started from lately."""
    keep = [int(wcid)] + [w for w in lately() if w != int(wcid)]       # lately() keeps three: four at most
    settings.save_value(LATELY_KEY, ",".join(str(w) for w in keep))


class StartFrom(QDialog):
    """`rows`: the plan rows it is for; `name_of(wcid)` a weenie's name (the tab's)."""

    def __init__(self, projects, project, rows, name_of=None, parent=None):
        super().__init__(parent)
        self.projects, self.project, self.rows = projects, project, list(rows)
        self.name_of = name_of or (lambda _w: "")
        self.choice = None                  # BLANK or a WCID, once picked
        self.picked = None                  # the match picked: (wcid or None, name, kind, where)
        self._templates = None
        self._own = None
        self._kinds = {}                    # Base ACE WCID -> its kind, told once
        self.base_hits = []
        self._paths = {}                    # this project's WCID -> its file, for its group
        self._keys = {}                     # (kind, file) -> its group key, read once a window
        self._groups = {}                   # heading name -> [(wcid, name, kind, where)] under it
        self._open = set()                  # the headings opened, remembered while the window is open
        self.waiting = False                # grouping wanted, Base ACE's table not in yet
        one = self.rows[0] if len(self.rows) == 1 else None
        self.setWindowTitle(TITLE_ONE.format(wcid=one.wcid, name=one.name).replace("  ", " ") if one is not None
                            else TITLE_MANY.format(rows=f"{len(self.rows)} rows"))
        kinds = {r.kind for r in self.rows}
        self.row_kind = kinds.pop() if len(kinds) == 1 else ""
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        self.kind = narrow(QComboBox(), 12)
        self.kind.addItems([ANY_KIND] + [shown(k) for k in KINDS])
        self.kind.setCurrentText(shown(self.row_kind) if self.row_kind else ANY_KIND)
        self.ticks = {w: QCheckBox(w) for w in (THIS, TEMPLATES, BASE)}
        # the mock-up's two lines: the search box takes the whole first row with Kind beside it, the ticks
        # sit on a line of their own (a Flow, so they wrap in big words)
        first = QHBoxLayout()
        first.addWidget(self.search)
        first.addWidget(QLabel(KIND))
        first.addWidget(self.kind)
        ticks = Flow()
        for w, t in self.ticks.items():
            t.setChecked(w == BASE)          # Base ACE on, the other two off: never kept between openings
            ticks.addWidget(t)
        self.table = QTreeWidget()
        self.table.setHeader(tablelook.Header(Qt.Horizontal, self.table))
        self.table.setItemDelegate(HeadingDelegate(self.table))
        self.table.setUniformRowHeights(True)
        self.table.setHeaderLabels(list(COLUMNS))
        self.table.setRootIsDecorated(False)
        self.table.setIndentation(0)          # a heading's rows under the columns, as the Plan's table has them
        self.table.setExpandsOnDoubleClick(False)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setMinimumHeight(220)
        head = self.table.header()
        head.setStretchLastSection(True)
        for c, mode in enumerate((QHeaderView.ResizeToContents, QHeaderView.Stretch,
                                  QHeaderView.ResizeToContents, QHeaderView.ResizeToContents)):
            head.setSectionResizeMode(c, mode)
        self.more = theme.secondary(QLabel(""))
        self.about = QLabel("")
        f = self.about.font()
        f.setBold(True)
        self.about.setFont(f)
        self.comes = QLabel("")
        self.comes.setWordWrap(True)
        self.comes.setMinimumHeight(QFontMetrics(self.comes.font()).height() * 3)     # three lines: the card does not jump
        self.card = tablelook.Card()
        card_lay = QVBoxLayout(self.card)
        card_lay.setContentsMargins(12, 10, 12, 10)
        card_lay.addWidget(self.comes)
        self.lately_row = Flow()
        self.lately_row.addWidget(QLabel(LATELY))
        self.lately_b = []
        for w in lately():
            name = self.name_of(w)
            b = QPushButton(f"{w} {name}" if name else str(w))
            b.clicked.connect(lambda _c=False, w=w: self.pick_wcid(w))
            self.lately_b.append(b)
            self.lately_row.addWidget(b)
        self.cancel = QPushButton(CANCEL)
        self.go = QPushButton(GO)
        self.go.setDefault(True)
        buttons = button_row(self.go, self.cancel)
        v = QVBoxLayout(self)
        v.addLayout(first)
        v.addLayout(ticks)
        v.addWidget(self.table, 1)
        v.addWidget(self.more)
        v.addWidget(self.about)
        v.addWidget(self.card)
        if self.lately_b:
            v.addLayout(self.lately_row)
        v.addLayout(buttons)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.fill)
        self._wait = QTimer(self)
        self._wait.setInterval(WAIT_MS)
        self._wait.timeout.connect(self._look_for_groups)
        self.table.itemClicked.connect(self._clicked)
        self.table.itemExpanded.connect(self._expanded)
        self.table.itemCollapsed.connect(lambda it: self._open.discard(it.data(0, HEAD_ROLE)))
        self.search.textChanged.connect(lambda _t: self._timer.start())
        self.kind.currentIndexChanged.connect(lambda _i: self.fill())
        for t in self.ticks.values():
            t.toggled.connect(lambda _on: self.fill())
        self.table.currentItemChanged.connect(lambda cur, _old: self._picked(cur))
        self.table.itemDoubleClicked.connect(lambda _it, _c: self.accept_choice())
        self.cancel.clicked.connect(self.reject)
        self.go.clicked.connect(self.accept_choice)
        windowfit.keep_room(self)
        self.resize(760, 560)
        self.fill()

    # ---- the matches -----------------------------------------------------------------------
    def own(self):
        if self._own is None:
            try:
                items = self.projects.items_of(self.project) if self.project else []
            except Exception:                # noqa: BLE001  a project gone: nothing of its own
                items = []
            self._own = sorted((i.found.wcid, i.found.name or i.found.class_name or "", i.found.kind)
                               for i in items)
            self._paths = {i.found.wcid: i.found.path for i in items}
        return self._own

    def templates(self):
        if self._templates is None:
            self._templates = NW.template_rows(self.projects)
        return self._templates

    def base_kind(self, wcid):
        if wcid not in self._kinds:
            self._kinds[wcid] = NW.base_kind(wcid) or ""
        return self._kinds[wcid]

    def want_kind(self):
        text = self.kind.currentText()
        return "" if text == ANY_KIND else kind_name(text)

    def matches(self):
        """[(wcid, name, kind, where)] for what is typed, ticked and picked in Kind, in the window's order:
        this project's, his templates, Base ACE's (its first matches by WCID when nothing is typed)."""
        words = NW.words_of(self.search.text())
        want = self.want_kind()
        out = []
        if self.ticks[THIS].isChecked():
            out += [(w, n, k, THIS) for w, n, k in self.own() if NW.hits(words, w, n)]
        if self.ticks[TEMPLATES].isChecked():
            out += [(w, n, k, TEMPLATES) for w, n, _p, k in self.templates() if NW.hits(words, w, n)]
        self.base_hits = NW.base_matches(words, listing=True) if self.ticks[BASE].isChecked() else []
        out += [(w, n, self.base_kind(w), BASE) for w, n in self.base_hits]
        return [m for m in out if not want or m[2] == want]

    def nothing_line(self):
        """"Nothing under <Kind>; <N> under other kinds: Any kind." for an empty list of a Kind with matches under
        others, else ""."""
        want = self.want_kind()
        if not want or not NW.words_of(self.search.text()):
            return ""
        words = NW.words_of(self.search.text())
        out = []
        if self.ticks[THIS].isChecked():
            out += [k for w, n, k in self.own() if NW.hits(words, w, n)]
        if self.ticks[TEMPLATES].isChecked():
            out += [k for w, n, _p, k in self.templates() if NW.hits(words, w, n)]
        if self.ticks[BASE].isChecked():
            out += [self.base_kind(w) for w, _n in NW.base_matches(words, listing=True)]
        n = sum(1 for k in out if k != want)
        return NOTHING_UNDER.format(kind=shown(want), n=f"{n:,}") if n else ""

    def fill(self):
        if self.want_kind() in BG.GROUPED:
            ready = not self.ticks[BASE].isChecked() or BG.table() is not None
            self.waiting = not ready
            if ready:
                self._wait.stop()
                return self.fill_grouped()
            BG.prepare()
            self._wait.start()
        else:
            self.waiting = False
            self._wait.stop()
        keep = self.picked
        got = self.matches()
        blocked = self.table.blockSignals(True)
        self.table.clear()
        blank = QTreeWidgetItem(["", BLANK_NAME, shown(self.row_kind) if self.row_kind else "", BLANK_WHERE])
        blank.setData(0, Qt.UserRole, (None, BLANK_NAME, self.row_kind, BLANK_WHERE))
        self.table.addTopLevelItem(blank)
        for wcid, name, kind, where in got:
            it = QTreeWidgetItem([str(wcid), name, shown(kind) if kind else "", where])
            it.setData(0, Qt.UserRole, (wcid, name, kind, where))
            self.table.addTopLevelItem(it)
        again = None
        for i in range(self.table.topLevelItemCount()):
            if keep is not None and self.table.topLevelItem(i).data(0, Qt.UserRole) == keep:
                again = self.table.topLevelItem(i)
        if again is not None:
            self.table.setCurrentItem(again)
        self.table.blockSignals(blocked)
        words = self.search.text().strip()
        self.more.setText(FIRST_ONLY.format(n=NW.BASE_LIMIT) if len(self.base_hits) >= NW.BASE_LIMIT else "")
        if not got and not self.waiting:
            self.more.setText(self.nothing_line() or self.more.text())
        if self.waiting:
            self.more.setText(" ".join(t for t in (READING_GROUPS, self.more.text()) if t))
        self.more.setVisible(bool(self.more.text()))
        self._picked(self.table.currentItem())

    def _look_for_groups(self):
        if BG.table() is not None:
            self._wait.stop()
            self.fill()

    def group_key(self, kind, path):
        """The group of one of this project's or his templates' files, read from the file once a window."""
        if (kind, path) not in self._keys:
            self._keys[(kind, path)] = BG.key_of_file(kind, path)[1] if path else None
        return self._keys[(kind, path)]

    def grouped_matches(self):
        """{heading name: [(wcid, name, kind, where)]} of the Kind picked (Creatures or Items), in the window's
        order: this project's, his templates, Base ACE's (the whole Kind, `core.basegroups`)."""
        words = NW.words_of(self.search.text())
        want = self.want_kind()
        out = {}

        def put(key, row):
            out.setdefault(BG.group_name(want, key), []).append(row)
        if self.ticks[THIS].isChecked():
            for w, n, k in self.own():
                if k == want and NW.hits(words, w, n):
                    put(self.group_key(want, self._paths.get(w)), (w, n, k, THIS))
        if self.ticks[TEMPLATES].isChecked():
            for w, n, path, k in self.templates():
                if k == want and NW.hits(words, w, n):
                    put(self.group_key(want, path), (w, n, k, TEMPLATES))
        table = BG.table() if self.ticks[BASE].isChecked() else None
        self.base_hits = []
        if table is not None:
            members = table.keys.get(want, {})
            if words:
                self.base_hits = [(w, n) for w, n in NW.base_matches(words, limit=0) if w in members]
            else:
                self.base_hits = [(w, table.names.get(w, "")) for w in sorted(members)]
            for w, n in self.base_hits:
                put(members[w], (w, n, want, BASE))
        return out

    @staticmethod
    def _heading_order(name):
        """Names first, by name; numbers the enum has not got after them; "(no type)" last."""
        return (name == BG.NO_TYPE, name.isdigit(), int(name) if name.isdigit() else 0, name.casefold())

    def fill_grouped(self):
        keep = self.picked
        self._groups = self.grouped_matches()
        total = sum(len(v) for v in self._groups.values())
        searching = bool(NW.words_of(self.search.text()))
        blocked = self.table.blockSignals(True)
        self.table.clear()
        blank = QTreeWidgetItem(["", BLANK_NAME, shown(self.row_kind) if self.row_kind else "", BLANK_WHERE])
        blank.setData(0, Qt.UserRole, (None, BLANK_NAME, self.row_kind, BLANK_WHERE))
        self.table.addTopLevelItem(blank)
        again = blank if keep is not None and keep[0] is None else None
        for name in sorted(self._groups, key=self._heading_order):
            rows = self._groups[name]
            head = QTreeWidgetItem([name])
            head.setData(0, HEAD_ROLE, name)
            head.setData(0, Qt.UserRole, None)
            head.setText(1, HEAD_COUNT_ONE if len(rows) == 1 else HEAD_COUNT.format(n=len(rows)))
            head.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
            self.table.addTopLevelItem(head)
            head.setFirstColumnSpanned(True)
            holds = keep is not None and keep in rows
            if name in self._open or (searching and total <= OPEN_ALL) or holds:
                self._fill_heading(head)
                head.setExpanded(True)          # a search's opening is not remembered: emptied, his own again
            if holds:
                self._open.add(name)
            if holds:
                again = next(head.child(i) for i in range(head.childCount())
                             if head.child(i).data(0, Qt.UserRole) == keep)
        if again is not None:
            self.table.setCurrentItem(again)
        self.table.blockSignals(blocked)
        self.more.setText("" if total else self.nothing_line())
        self.more.setVisible(bool(self.more.text()))
        self._picked(self.table.currentItem())

    def _fill_heading(self, head):
        """A heading's rows, made the first time it is opened."""
        if head.childCount():
            return
        items = []
        for wcid, name, kind, where in self._groups.get(head.data(0, HEAD_ROLE), ()):
            it = QTreeWidgetItem([str(wcid), name, shown(kind) if kind else "", where])
            it.setData(0, Qt.UserRole, (wcid, name, kind, where))
            items.append(it)
        head.addChildren(items)

    def _expanded(self, head):
        name = head.data(0, HEAD_ROLE)
        if name is not None:
            self._fill_heading(head)
            self._open.add(name)

    def _clicked(self, item, _column=0):
        """A click on a heading folds or opens it."""
        if item.data(0, HEAD_ROLE) is not None:
            item.setExpanded(not item.isExpanded())

    def _heading_items(self):
        return [self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount())
                if self.table.topLevelItem(i).data(0, HEAD_ROLE) is not None]

    def headings(self):
        """[(name, how many, open)] of the headings, as the table shows them."""
        return [(h.data(0, HEAD_ROLE), len(self._groups.get(h.data(0, HEAD_ROLE), ())), h.isExpanded())
                for h in self._heading_items()]

    def open_heading(self, name, on=True):
        """Open (or fold) the heading `name`, as a click does; False when there is none."""
        for h in self._heading_items():
            if h.data(0, HEAD_ROLE) == name:
                h.setExpanded(on)
                return True
        return False

    def _rows(self):
        """Every weenie's row the table holds, a heading's under it once made."""
        for i in range(self.table.topLevelItemCount()):
            top = self.table.topLevelItem(i)
            if top.data(0, HEAD_ROLE) is None:
                yield top
            for c in range(top.childCount()):
                yield top.child(c)

    def listed(self):
        """[(wcid or None, name, kind, where)] as the table shows them: the rows of the headings made so far
        under them, never the headings."""
        return [it.data(0, Qt.UserRole) for it in self._rows()]

    # ---- picking -----------------------------------------------------------------------------
    def _picked(self, item):
        self.picked = item.data(0, Qt.UserRole) if item is not None else None
        self.choice = None if self.picked is None else (BLANK if self.picked[0] is None else self.picked[0])
        self.go.setEnabled(self.choice is not None)
        one = self.rows[0] if len(self.rows) == 1 else None
        if self.picked is None:
            self.about.setText(PICK)
            self.comes.setText("")
            return
        wcid, name, kind, where = self.picked
        bits = [f"{wcid} {name}" if wcid is not None else name] + ([shown(kind)] if kind else []) + [where]
        self.about.setText(" · ".join(bits))
        if wcid is None:
            from core.planmake import stub_kind
            if one is None:
                self.comes.setText(BLANK_COMES_MANY)
            else:
                stub = "a creature" if stub_kind(one) == "creature" else "an item"
                self.comes.setText(BLANK_COMES.format(stub=stub, wcid=one.wcid, name=one.name))
        else:
            self.comes.setText(COMES.format(wcid=one.wcid, name=one.name or name) if one is not None else COMES_MANY)
            said = self.kind_line(kind)
            if said:
                self.comes.setText(self.comes.text() + "\n" + said)

    def kind_line(self, kind):
        """What the row's Kind becomes when the weenie picked is of another Kind than a row's ("" when none
        differs): Start from… writes it (`PlanTab.start_from`), so the folder Make writes to and the Plan agree."""
        if not kind:
            return ""
        other = [r for r in self.rows if r.kind and r.kind != kind]
        if not other:
            return ""
        one = ONE.get(kind, "of no listed kind")
        if len(self.rows) == 1:
            return KIND_FOLLOWS.format(one=one, row=shown(other[0].kind),
                                       new=shown(kind))
        return KIND_FOLLOWS_MANY.format(one=one, new=shown(kind))

    def pick_wcid(self, wcid):
        """A "Started from lately" button: that weenie searched for and picked."""
        self.search.setText(str(wcid))
        self._timer.stop()
        self.fill()
        for it in self._rows():
            if it.data(0, Qt.UserRole)[0] == wcid:
                self.table.setCurrentItem(it)
                return True
        return False

    def accept_choice(self):
        if self.choice is None:
            return False
        if self.choice != BLANK:
            remember(self.choice)
        self.accept()
        return True


class HeadingDelegate(tablelook.RowDelegate):
    """A roomy row with its faint line; a heading drawn as the Plan table's group headings are: the band across
    the whole width, its fold mark and bold name, its count in lighter words."""

    def __init__(self, view):
        super().__init__(view, roomy=True)
        self.view = view

    def paint(self, painter, option, index):
        name = index.data(HEAD_ROLE)
        if name is None:
            return super().paint(painter, option, index)
        painter.save()
        tablelook.heading_band(painter, self.view, option.rect)
        pal = option.palette
        rect = QRect(self.view.viewport().rect().left() + 6, option.rect.top(),
                     self.view.viewport().width() - 12, option.rect.height())
        if self.view.currentIndex() == index:
            painter.fillRect(QRect(0, option.rect.top(), self.view.viewport().width(), option.rect.height()),
                             pal.highlight())
        bold = QFont(option.font)
        bold.setBold(True)
        words = f"{UNFOLDED if self.view.isExpanded(index) else FOLDED} {name}"
        painter.setFont(bold)
        painter.setPen(pal.color(QPalette.Text))
        painter.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft, words)
        after = QFontMetrics(bold).horizontalAdvance(words) + 14
        painter.setFont(option.font)
        painter.setPen(theme.secondary_colour(pal))
        painter.drawText(rect.adjusted(after, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft,
                         index.sibling(index.row(), 1).data(Qt.DisplayRole) or "")
        painter.restore()


def ask(parent, projects, project, rows, name_of=None):
    """Show the window: BLANK, a WCID, or None when he backs out."""
    box = StartFrom(projects, project, rows, name_of, parent)
    if box.exec() != QDialog.Accepted:
        return None
    if box.choice == BLANK:
        return box.choice
    return Chosen(box.choice, box.picked[2] if box.picked else "")


class Chosen(int):
    """A WCID chosen, with the Kind of the weenie picked (`.kind`, "" when not told): the plan's row takes it."""

    def __new__(cls, wcid, kind=""):
        one = super().__new__(cls, wcid)
        one.kind = kind
        return one
