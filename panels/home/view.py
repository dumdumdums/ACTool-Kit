"""The Home tab ("Home and Plan", piece 7, on the mock-up): a start here, and at a glance
where the current project is.

**Every button here is one
the toolkit already has**, and runs the same thing through the hand-off (`core.handoff`): New weenie… the New weenie
window (`send_new_weenie_window`), New project… the Project menu's (`send_new_project`), Open project ▾ the top bar's
list (`Projects.set_current`, the same rows), Open the plan the Plan tab (`open_panel`), Make all not made (N) the
Plan's own Make all with its warning (`send_make_all`, the Plan tab's `make_all`), Manage projects… the Projects tab.
No panel imports another: what is shared with the Plan lives in core.

Opened by the icon bar's Home (first, above Plan) as one tab in the middle (`shell/framewords.py`, `ICON_TABS`).

**With a project open**, top to bottom: its name; one line (`summary_line`): the plan's rows and how many are made,
the project's ranges with the WCIDs held and free (the Ranges page's own figures, `Projects.fill`: held is a range's
`used`, files anywhere and planned WCIDs, free its size less that) and the next free WCID (`Projects.next_free`); the
search ("Go to a weenie…", `search.py`) and the buttons; then two columns of cards: "The plan" (`PlanCard`) on the
left, "Start here", "Opened recently" and "Your projects" on the right. **With none open**: "AC Toolkit", its line,
and the cards "Start a project", "Open a project" and "Go to a weenie".

**Where the work happens.** Nothing here walks a folder. The plan is read on the window's thread (`Projects.plan`,
a small file, as the Plan tab reads it); which rows are made comes from the scans in hand
(`core.planstatus.made_items`); a row's status from `core.planstatus.status_of`, the Plan tab's own, over what
`core.planfacts.work_out` works out from the project index (`core.references.shared()`, the Plan tab's, each file
read on its own thread, again only when it changed) and the sources reader (`planfacts.shared_sources()`); the range
figures from the survey (`Projects.fill`, sums of what the scans hold). Until the index has read the project the card
says "Reading the project…". The search looks only at what is in hand: this project's scanned weenies
(`Projects.items_of`) and Base ACE's library (`newweenie.base_matches`, the New weenie window's search).

**It follows** the current project and the registry (`Projects.listen`), every folder read again
(`watch_scans`: a weenie saved or made), every plan saved (`watch_plans`: the Plan's edits), the index's reads
coming in, and the weenies opened (`core.recentweenies.watch`). Hidden, it only marks itself stale and reads again
when it is shown.
"""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QActionGroup, QFont, QPainter
from PySide6.QtWidgets import (QBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from core import planfacts, planstatus, recentweenies, references, theme
from core.encounter import stubs
from core.planstatus import COMPLETED, ORDER, PLACEHOLDER, PLANNED, PROGRESS, STATUS_WORDS, dot_colour
from core.projectmodel import ProjectError
from core.roomy import Elided, Flow, loose, scrolling
from core.sharedpanes import paint_card

from .search import GoTo

PID = "home"
# his words, on the mock-up
TITLE_NONE = "AC Toolkit"
LINE_NONE = "No project is open. Start one, open one, or go straight to a weenie."
SEARCH_HINT = "Go to a weenie: a WCID or a name, this project's first, then Base ACE's"
SEARCH_HINT_NONE = "1629 or Tusker Guard"
NEW_PROJECT_TAIL = "Plan its weenies: Plan."          # said after the Project panel's line when New project… came from Home
NEW_WEENIE, NEW_PROJECT, OPEN_PROJECT = "New weenie…", "New project…", "Open project ▾"
PLAN_CARD, START_CARD, RECENT_CARD, PROJECTS_CARD = "The plan", "Start here", "Opened recently", "Your projects"
START_LINES = ("Plan the weenies this project needs", "Make them as placeholders",
               "Open each one and give it its look, icon and script")
OPEN_PLAN, MAKE_ALL = "Open the plan", "Make all not made ({n})"
MANAGE = "Manage projects…"
OPEN_MARK = " (open)"
START_A, START_A_LINE = "Start a project", "A name, a folder and a range of WCIDs. Then plan its weenies."
OPEN_A = "Open a project"
GO_TO, GO_TO_LINE = "Go to a weenie", "A WCID or a name from Base ACE"
READING = planfacts.READING                       # "Reading the project…", the Plan's own words
# the line under the name, his example "8 weenies in the plan, 6 made · WCIDs 26,000,000 to 26,000,999: 8 held,
# 992 free · next free 26000009"; the forms for several ranges, none, and none free
IN_PLAN = "{weenies} in the plan, {made} made"
RANGES = "WCIDs {spans}: {held:,} held, {free:,} free"
NO_RANGES = "no WCID range yet"
NEXT_FREE, NONE_FREE = "next free {n}", "no free WCID left"
# the plan's sentence, his example "8 weenies planned. 2 still to make, 2 placeholders waiting to be edited, 2 in
# progress, 2 completed (1 tested in game)."
SENTENCE = "{weenies} planned. {parts}."
PARTS = {PLANNED: "{n} still to make", PLACEHOLDER: "{n} {placeholders} waiting to be edited",
         PROGRESS: "{n} in progress", COMPLETED: "{n} completed"}
TESTED = " ({n} tested in game)"
# the words the mock-up did not draw
EMPTY_PLAN = "Nothing is planned yet. Open the plan to lay out the weenies this project needs."
NO_RECENT = "No weenie opened yet."
NO_PROJECTS = "No project yet: New project… makes one."
NO_PROJECT_ROW = "No project"
OPEN_PLAN_TIP = "Show this project's plan in its tab (the icon bar's Plan)"
MAKE_ALL_TIP = "The Plan's Make all not made: write every row not made yet as a weenie file, each from what it starts from"
MAKE_NONE_TIP = "Every row of the plan is made"
NEW_WEENIE_TIP = "A new weenie: start from a template or a Base ACE weenie (File ▸ New ▸ Weenie…)"
NEW_PROJECT_TIP = "Make a project: a name, a folder and a range of WCIDs (Project ▸ New project…)"
OPEN_PROJECT_TIP = "Pick the project every tab works in (the top bar's project list)"
MANAGE_TIP = "Show the Project tab: folders, ranges and every project"
RECENT_TIP = "Open this weenie"
PROJECT_TIP = "Make {name} the current project (as the top bar's list does)"
COLUMNS_AT = 560          # narrower than this, the two columns of cards go one under the other


def build(services):
    return HomeTab(services)


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def _spans(fills):
    spans = [f"{f.range.first:,} to {f.range.last:,}" for f in fills]
    return spans[0] if len(spans) == 1 else ", ".join(spans[:-1]) + " and " + spans[-1]


def summary_line(rows, made, fills, next_free):
    """The line under the project's name: the plan's rows and how many are made · the ranges, the WCIDs held and
    free (summed over the ranges, `Projects.fill`'s `used` and `size`) · the next free WCID."""
    parts = [IN_PLAN.format(weenies=plural(rows, "weenie"), made=f"{made:,}")]
    if fills:
        held = sum(f.used for f in fills)
        parts.append(RANGES.format(spans=_spans(fills), held=held, free=sum(f.size for f in fills) - held))
        parts.append(NEXT_FREE.format(n=next_free) if next_free is not None else NONE_FREE)
    else:
        parts.append(NO_RANGES)
    return " · ".join(parts)


def plan_sentence(t):
    """"8 weenies planned. 2 still to make, 2 placeholders waiting to be edited, 2 in progress, 2 completed (1 tested
    in game)." from a `core.planstatus.Tally`; the tested part only with a row completed."""
    c = t.counts
    parts = [PARTS[k].format(n=f"{c[k]:,}", placeholders="placeholder" if c[k] == 1 else "placeholders")
             for k in ORDER]
    if c[COMPLETED]:
        parts[-1] += TESTED.format(n=t.tested)
    return SENTENCE.format(weenies=plural(t.rows, "weenie"), parts=", ".join(parts))


class HomeCard(QWidget):
    """One of Home's cards: painted as the window's cards are (`core.sharedpanes.paint_card`), a bold heading and
    what is put in `body`."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        self.title = QLabel(title)
        f = QFont(self.title.font())
        f.setBold(True)
        self.title.setFont(f)
        lay.addWidget(self.title)
        self.body = lay
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

    def paintEvent(self, _event):
        paint_card(self, self.rect())


class PlanBar(QWidget):
    """The thin bar in four parts, each as long as its count, in the statuses' order and dots' colours."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.counts = dict.fromkeys(ORDER, 0)
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_counts(self, counts):
        self.counts = dict(counts)
        self.update()

    def parts(self, width=None):
        """[(key, x, w)] of the parts drawn, in pixels across `width` (the bar's own by default)."""
        width = self.width() if width is None else width
        total = sum(self.counts.values())
        out, x = [], 0.0
        for k in ORDER:
            n = self.counts.get(k, 0)
            if n and total:
                w = width * n / total
                out.append((k, x, w))
                x += w
        return out

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for k, x, w in self.parts():
            p.setBrush(dot_colour(k, self.palette()))
            p.drawRect(QRectF(x, 0, w, self.height()))
        p.end()

    def sizeHint(self):
        return QSize(200, 8)


class PlanCard(HomeCard):
    """The card "The plan": the bar, the four statuses with their dots and counts, the sentence, Open the plan and
    Make all not made (N). Filled from a `core.planstatus.Tally` (`show`), or a line alone (`say`)."""

    def __init__(self, home):
        super().__init__(PLAN_CARD)
        self.bar = PlanBar()
        self.body.addWidget(self.bar)
        legend = QWidget()
        self.legend = Flow(legend, gap=14)
        self.dots = {}
        for k in ORDER:
            lab = QLabel()
            self.dots[k] = lab
            self.legend.addWidget(lab)
        self.legend_box = legend
        self.body.addWidget(legend)
        self.sentence = loose(QLabel())
        self.sentence.setWordWrap(True)
        self.body.addWidget(self.sentence)
        row = QWidget()
        flow = Flow(row)
        self.open_b = QPushButton(OPEN_PLAN)
        self.open_b.setToolTip(OPEN_PLAN_TIP)
        self.open_b.setDefault(True)                  # the card's primary button
        self.open_b.clicked.connect(lambda _c=False: home.open_plan())
        self.make_b = QPushButton(MAKE_ALL.format(n=0))
        self.make_b.clicked.connect(lambda _c=False: home.make_all())
        flow.addWidget(self.open_b)
        flow.addWidget(self.make_b)
        self.body.addWidget(row)
        self.body.addStretch(1)
        self.tally = None

    def show_tally(self, t):
        self.tally = t
        self.bar.set_counts(t.counts)
        for k in ORDER:
            colour = dot_colour(k, self.palette()).name()
            self.dots[k].setText(f'<span style="color:{colour}">●</span> {STATUS_WORDS[k]} {t.counts[k]:,}')
        self.sentence.setText(plan_sentence(t))
        self.bar.show()
        self.legend_box.show()
        self.make_b.show()
        self.make_b.setText(MAKE_ALL.format(n=t.not_made))
        self.make_b.setEnabled(t.not_made > 0)
        self.make_b.setToolTip(MAKE_ALL_TIP if t.not_made else MAKE_NONE_TIP)

    def say(self, text, make=False):
        """A line alone (an empty plan, a plan that cannot be read, the project still being read): the bar and
        the statuses hidden; Make all only with `make` (still being read: the count is the files', known)."""
        self.tally = None
        self.sentence.setText(text)
        self.bar.hide()
        self.legend_box.hide()
        self.make_b.setVisible(bool(make))


class Columns(QWidget):
    """Columns side by side, each `(widget, stretch)` and held at its top, or one under the other when narrower
    than COLUMNS_AT."""

    def __init__(self, *columns, parent=None):
        super().__init__(parent)
        self.box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(12)
        for w, stretch in columns:
            self.box.addWidget(w, stretch, Qt.AlignTop)

    def resizeEvent(self, event):
        want = QBoxLayout.LeftToRight if event.size().width() >= COLUMNS_AT else QBoxLayout.TopToBottom
        if self.box.direction() != want:
            self.box.setDirection(want)
        super().resizeEvent(event)


def _column(*cards):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    for c in cards:
        lay.addWidget(c)
    lay.addStretch(1)
    return w


def _clickable_list():
    lst = QListWidget()
    lst.setFrameShape(QListWidget.NoFrame)
    lst.setUniformItemSizes(True)
    lst.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    lst.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lst.setTextElideMode(Qt.ElideRight)
    lst.setStyleSheet("QListWidget { background: transparent; }")
    lst.setCursor(Qt.PointingHandCursor)
    return lst


def _fit(lst):
    """A list as tall as its rows (it never scrolls: the tab does)."""
    rows = max(1, lst.count())
    h = lst.sizeHintForRow(0) if lst.count() else lst.fontMetrics().height() + 4
    lst.setFixedHeight(rows * h + 2 * lst.frameWidth() + 2)


class HomeTab(QWidget):
    def __init__(self, services):
        super().__init__()
        self.projects = services.get("projects")
        self.handoff = services.get("handoff")
        self.lookups = services.get("lookups")
        self.filemenu = services.get("filemenu")
        self.name, self.plan, self.said = None, None, ""
        self.made, self.worked, self.tally = {}, {}, None
        self.stale = False
        self.refs = references.shared()                 # the project index, the Plan tab's: its own thread
        self.refs.hold(self)                            # held for the program's life, as the Plan holds it
        self.refs.changed.connect(self._facts_in)
        self.sources = planfacts.shared_sources()       # what rows start from outside the project
        self.sources.changed.connect(self._facts_in)
        self._build()
        self.projects.listen(self._heard)
        self.projects.watch_scans(self._scanned)
        if hasattr(self.projects, "watch_plans"):
            self.projects.watch_plans(self._planned)
        recentweenies.watch(self._recent_changed)
        theme.listen(self._themed)
        self.reload()

    # ---- the screen --------------------------------------------------------------------------
    def _heading(self):
        h = Elided()
        f = QFont(h.font())
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * 1.6)
        h.setFont(f)
        return h

    def _button(self, words, tip, run):
        b = QPushButton(words)
        b.setToolTip(tip)
        b.clicked.connect(lambda _c=False: run())
        return b

    def _project_button(self):
        b = QPushButton(OPEN_PROJECT)
        b.setToolTip(OPEN_PROJECT_TIP)
        b.setStyleSheet("QPushButton::menu-indicator { image: none; width: 0px; }")    # his ▾ is in the words
        m = QMenu(b)
        m.aboutToShow.connect(lambda menu=m: self.fill_project_menu(menu))
        b.setMenu(m)
        return b

    def _build(self):
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)
        self.pages = {}

        # with a project open
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(10)
        self.heading = self._heading()
        pl.addWidget(self.heading)
        self.summary = loose(theme.secondary(QLabel()))
        self.summary.setWordWrap(True)
        pl.addWidget(self.summary)
        row = QWidget()
        flow = Flow(row)
        self.search = GoTo(self, SEARCH_HINT, with_project=True)
        flow.add_filling(self.search.box)            # as wide as the buttons beside it leave it
        self.new_weenie_b = self._button(NEW_WEENIE, NEW_WEENIE_TIP, self.new_weenie)
        self.new_project_b = self._button(NEW_PROJECT, NEW_PROJECT_TIP, self.new_project)
        self.open_project_b = self._project_button()
        for b in (self.new_weenie_b, self.new_project_b, self.open_project_b):
            flow.addWidget(b)
        pl.addWidget(row)
        pl.addWidget(self.search.list)
        self.plan_card = PlanCard(self)
        self.start_card = HomeCard(START_CARD)
        self.start_lines = []
        for i, words in enumerate(START_LINES, 1):
            lab = loose(QLabel(f"{i}. {words}"))
            lab.setWordWrap(True)
            self.start_lines.append(lab)
            self.start_card.body.addWidget(lab)
        self.recent_card = HomeCard(RECENT_CARD)
        self.recent = _clickable_list()
        self.recent.itemClicked.connect(self._recent_clicked)
        self.recent_card.body.addWidget(self.recent)
        self.no_recent = theme.secondary(QLabel(NO_RECENT))
        self.recent_card.body.addWidget(self.no_recent)
        self.projects_card = HomeCard(PROJECTS_CARD)
        self.project_list = _clickable_list()
        self.project_list.itemClicked.connect(self._project_clicked)
        self.projects_card.body.addWidget(self.project_list)
        self.manage_b = self._button(MANAGE, MANAGE_TIP, self.manage)
        self.projects_card.body.addWidget(self.manage_b, 0, Qt.AlignLeft)
        self.columns = Columns((_column(self.plan_card), 3),
                               (_column(self.start_card, self.recent_card, self.projects_card), 2))
        pl.addWidget(self.columns)
        pl.addStretch(1)
        self.pages["project"] = page
        lay.addWidget(page)

        # with no project open
        page = QWidget()
        nl = QVBoxLayout(page)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(10)
        self.heading_none = self._heading()
        self.heading_none.setText(TITLE_NONE)
        nl.addWidget(self.heading_none)
        self.line_none = loose(theme.secondary(QLabel(LINE_NONE)))
        self.line_none.setWordWrap(True)
        nl.addWidget(self.line_none)
        self.start_a = HomeCard(START_A)
        lab = loose(QLabel(START_A_LINE))
        lab.setWordWrap(True)
        self.start_a.body.addWidget(lab)
        self.new_project_none_b = self._button(NEW_PROJECT, NEW_PROJECT_TIP, self.new_project)
        self.start_a.body.addWidget(self.new_project_none_b, 0, Qt.AlignLeft)
        self.open_a = HomeCard(OPEN_A)
        self.project_list_none = _clickable_list()
        self.project_list_none.itemClicked.connect(self._project_clicked)
        self.open_a.body.addWidget(self.project_list_none)
        self.no_projects = theme.secondary(QLabel(NO_PROJECTS))
        self.open_a.body.addWidget(self.no_projects)
        self.open_project_none_b = self._project_button()
        self.open_a.body.addWidget(self.open_project_none_b, 0, Qt.AlignLeft)
        self.go_to = HomeCard(GO_TO)
        lab = loose(QLabel(GO_TO_LINE))
        lab.setWordWrap(True)
        self.go_to.body.addWidget(lab)
        self.search_none = GoTo(self, SEARCH_HINT_NONE, with_project=False)
        self.go_to.body.addWidget(self.search_none.box)
        self.go_to.body.addWidget(self.search_none.list)
        cards = Columns(*((c, 1) for c in (self.start_a, self.open_a, self.go_to)))
        self.none_cards = cards
        nl.addWidget(cards)
        nl.addStretch(1)
        self.pages["none"] = page
        lay.addWidget(page)
        lay.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolling(inner))     # the whole tab scrolls when the window is small

    # ---- reading -------------------------------------------------------------------------------
    def _heard(self, _what):
        self._maybe_reload()

    def _scanned(self, _scan):
        self._maybe_reload()

    def _planned(self, _name):
        self._maybe_reload()

    def _recent_changed(self):
        self.fill_recent()

    def _themed(self, *_a):
        self.refill()

    def _maybe_reload(self):
        """Read again now if shown, else when next shown (`showEvent`)."""
        if self.isVisible():
            self.reload()
        else:
            self.stale = True

    def showEvent(self, event):
        super().showEvent(event)
        if self.stale:
            self.reload()

    def reload(self):
        """The current project's plan read again, its files asked of the index (only what changed is read, on its
        thread), and everything shown again from what is in hand."""
        self.stale = False
        self.name = self.projects.current()
        self.plan = self.projects.plan(self.name) if self.name else None
        folders = planstatus.folders_of(self.projects, self.name)
        if folders:
            self.refs.ask(folders)
        self.refill()

    def _facts_in(self):
        """A reader's read came in: the statuses worked out again (no plan read)."""
        if self.name and self.plan is not None:
            self.refill()

    def name_of(self, wcid):
        """A Starts from weenie's name, as the Plan names it: the corpus index's, else a project's file of it."""
        names = getattr(self.lookups, "weenie_names", None) or {}
        if wcid in names:
            return names[wcid]
        item = next(iter(self.projects.who_has(wcid)), None)
        return item.found.name if item is not None else ""

    def reading(self):
        """Whether the statuses are still being read (a suite waits for this to be False)."""
        if not self.name or self.plan is None or self.plan.broken or not self.plan.weenies:
            return False
        folders = planstatus.folders_of(self.projects, self.name)
        kept = self.refs.kept
        return (self.refs.busy or self.sources.busy or (bool(folders) and not kept.has_read(folders))
                or any(w.state == "reading" for w in self.worked.values()))

    def refill(self):
        """Everything shown again from what is in hand: which page, the heading and line, the plan's card, the
        lists."""
        has = bool(self.name)
        self.pages["project"].setVisible(has)
        self.pages["none"].setVisible(not has)
        self.fill_projects()
        self.fill_recent()
        if not has:
            note = getattr(getattr(self.projects, "registry", None), "load_note", "")    # why the list is empty, when it could not be read
            self.line_none.setText(note or LINE_NONE)
            self.made, self.worked, self.tally = {}, {}, None
            return
        self.heading.setText(self.name)
        rows = self.plan.weenies if self.plan is not None and not self.plan.broken else []
        self.made = planstatus.made_items(self.projects, self.name, self.plan)
        folders = planstatus.folders_of(self.projects, self.name)
        self.worked = (planfacts.work_out(rows, self.made, self.projects, self.name, folders, self.refs,
                                          self.sources, self.lookups, self.name_of, stubs.recorded())
                       if rows else {})
        self.tally = planstatus.tally(rows, self.made, self.worked)
        self.summary.setText(self.summary_words())
        if self.plan is not None and self.plan.broken:
            self.plan_card.say(self.plan.broken)
        elif not rows:
            self.plan_card.say(EMPTY_PLAN)
        elif self.reading():
            self.plan_card.say(READING, make=True)
            self.plan_card.make_b.setText(MAKE_ALL.format(n=self.tally.not_made))
            self.plan_card.make_b.setEnabled(self.tally.not_made > 0)
        else:
            self.plan_card.show_tally(self.tally)

    def summary_words(self):
        try:
            fills = self.projects.fill(self.name)
            nxt = self.projects.next_free(self.name) if fills else None
        except ProjectError:
            fills, nxt = [], None
        t = self.tally
        return summary_line(t.rows if t else 0, t.made if t else 0, fills, nxt)

    def fill_projects(self):
        """"Your projects" (the open one marked "(open)") and, with none open, "Open a project"'s list."""
        names = [p.name for p in self.projects.registry.projects]
        for lst in (self.project_list, self.project_list_none):
            lst.clear()
            for n in names:
                it = QListWidgetItem(n + (OPEN_MARK if n == self.name else ""))
                it.setData(Qt.UserRole, n)
                it.setToolTip(PROJECT_TIP.format(name=n))
                lst.addItem(it)
            _fit(lst)
            lst.setVisible(bool(names))
        self.no_projects.setVisible(not names)

    def fill_recent(self):
        """"Opened recently": the weenies opened lately, latest first (`core.recentweenies`)."""
        got = recentweenies.recent()
        self.recent.clear()
        for e in got:
            it = QListWidgetItem(f"{e['wcid']} {e['name']}".strip())
            it.setData(Qt.UserRole, e)
            it.setToolTip(e["path"] or RECENT_TIP)
            self.recent.addItem(it)
        _fit(self.recent)
        self.recent.setVisible(bool(got))
        self.no_recent.setVisible(not got)

    def fill_project_menu(self, menu):
        """Open project ▾: the top bar's list, the same rows (each project, ticked the current one; a line; No
        project), each doing what the top bar's does (`Projects.set_current`)."""
        menu.clear()
        group = QActionGroup(menu)
        group.setExclusive(True)
        for p in self.projects.registry.projects:
            act = menu.addAction(p.name.replace("&", "&&"))
            act.setCheckable(True)
            act.setChecked(p.name == self.name)
            act.setToolTip(f"Every tab saves new things into {p.name}: its folders and its ranges")
            act.triggered.connect(lambda _c=False, n=p.name: self.switch_to(n))
            group.addAction(act)
        if self.projects.registry.projects:
            menu.addSeparator()
        none = menu.addAction(NO_PROJECT_ROW)
        none.setCheckable(True)
        none.setChecked(not self.name)
        none.setToolTip("No tab saves into a project: each asks where")
        none.triggered.connect(lambda _c=False: self.switch_to(None))
        group.addAction(none)
        return menu

    # ---- what the buttons do: each the toolkit's own, through the hand-off --------------------
    def say(self, text):
        self.said = text or ""
        if text and self.filemenu is not None:
            self.filemenu.say(PID, text)
        return text

    def _handoff(self, method, *args):
        fn = getattr(self.handoff, method, None) if self.handoff is not None else None
        if fn is None:
            return self.say("This window has no hand-off to do that")
        return fn(*args)

    def new_weenie(self):
        said = self._handoff("send_new_weenie_window")
        return self.say(said) if isinstance(said, str) else said

    def new_project(self):
        said = self._handoff("send_new_project", NEW_PROJECT_TAIL)
        return self.say(said) if isinstance(said, str) else said

    def open_plan(self):
        said = self._handoff("open_panel", "plan")
        return self.say(said) if said else said

    def manage(self):
        said = self._handoff("open_panel", "projects")
        return self.say(said) if said else said

    def make_all(self):
        """The Plan's own Make all not made (N), its warning and what it says included (`send_make_all`)."""
        got = self._handoff("send_make_all")
        if isinstance(got, str):
            self.say(got)
        return got

    def switch_to(self, name):
        """Make a project the current one, as the top bar's list does."""
        try:
            self.projects.set_current(name)
        except ProjectError as exc:
            self.say(str(exc))

    def _project_clicked(self, item):
        self.switch_to(item.data(Qt.UserRole))

    def _recent_clicked(self, item):
        self.open_recent(item.data(Qt.UserRole))

    def open_recent(self, e):
        """A recent weenie opened: its file, else by its WCID (the current project's file, else Base ACE's)."""
        import os
        if e.get("path") and os.path.isfile(e["path"]):
            return self.say(self._handoff("send_open_file", e["path"]))
        return self.say(self._handoff("send_open_weenie", e["wcid"]))
