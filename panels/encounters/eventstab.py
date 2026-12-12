"""Events and signals as a tab of its own (step 6 of the window's rebuild, piece 4; S of
Nov 30 and his answers of Dec 2 to step 6's list).

The Encounters panel offers it as a `core.panes.TOOL` part (`meta.py`): a row of Tools, under the line
with the other tabs of their own (Dereth Surface), and a row of the Explorer, as every tab of its own
is; either opens its one tab, or shows it. A right click on a lever under Explorer
▸ Scripted fights opens it on the row the lever works (`show_row`). This module is imported the first
time.

**Today's pages, not new ones.** The tab is an `EncountersPanel` made with a tab id (`view.py`), as a
Scripted fight tab is, shown as its Events and Signals pages alone: the same two tables (Event, Started
by, Stopped by, Generators following it, Asked by, Event file; Signal, Sent by, Heard by), filled by the
same code from the same read. No Quest builder page is built.

**Read-only, over the current project**: its folders are read on the panel's reader thread when the tab
is first shown and again when the Project picker changes (the panel's own `follow_project`), so the
figures never stand under another project's name; the head of the middle names the project. Nothing is
saved here: Save is greyed, its tip saying so (`save_words`); File holds Reload from disk alone.

**The middle**: the line naming the project, then two headings, Events and Signals, one showing, with
"Show notes" at their right (today's tick, moved off the Problems page, remembered as before).
- **A row picked** lights the weenies it names in Explorer ▸ Scripted fights (`explorer_lighter`, lent
  by the frame) and lists them under the right pane's "Inspector" heading.
- **A double click** on an event that has a file opens that file as an Event tab (the hand-off's
  `send_open_event`, the shell's; step 7 of the window's rebuild, piece 4); on any other row it does nothing
  more than the click.
- **A right click** on a row offers its test lever, which shows the window's Test levers pane set for
  it (`lever_opener`; `shell/toolpanes.py`, `levertool.py`); greyed, saying why, when the project
  already has a lever doing that for it (today's rule, `levers.new_names`).

**The right pane** ("Inspector", `side_pages`, where a tool pane is lent its heading): the weenies the
row names, a line each; under them the one picked in today's Details words (`describe`); "Open this
weenie" and a double click open it as a weenie tab (`weenie_opener`, lent by the frame; one Base ACE
has and the project does not opens as Base ACE's).

**The bottom dock**: Problems is today's wiring check, a row a finding (Level, Where = its kind,
Problem), the notes only while "Show notes" is ticked; a double click on one lists its weenies in the
Inspector and lights them, or opens a file that could not be read as a weenie tab.
"""
import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QSplitter, QTabBar, QVBoxLayout, QWidget)

from core import fileact
from core.encounter import levers as lv
from core.encounter import wiring
from core.fileact import RELOAD, FileRow
from core.problems import Problem
from core.roomy import Pages, loose

from .view import EncountersPanel

TITLE = "Events and signals"
EVENTS, SIGNALS = "Events", "Signals"
INSPECTOR = "Inspector"
NO_PROJECT_LINE = "No project: pick one with the Project picker on the top bar."
PROJECT_LINE = "Events and signals of project {name}"
NOTHING_TO_SAVE = "Nothing to save: Events and signals only reads the project"
RELOAD_TIP = "Read the current project's folders again from disk"
NAMED_HINT = "Pick a row of Events or Signals: the weenies it names are listed here."
DETAILS_HINT = "Pick a weenie above to see what it is."
OPEN_WEENIE = "Open this weenie"
OPEN_TIP = "Open the weenie picked above as a weenie tab (a double click does the same)"
OPEN_NONE = "Pick a weenie above first"
LEVER_EVENT = "Test lever for this event…"
LEVER_SIGNAL = "Test lever for this signal…"
LEVER_TIP = ("Show the Test levers pane set to make a lever that will {action} \"{name}\". Nothing is "
             "written until File ▸ Generate the test levers.")
NO_FILE = "{name} has no event file in the project's folders: there is nothing to open."
NO_LEVERS = "The Test levers pane cannot be shown from here."


class EventsTab(EncountersPanel):
    """The Events and signals tab: the panel's two pages, and a right pane listing what a row names."""
    dock_changed = Signal()

    save_words = NOTHING_TO_SAVE
    path = ""                              # it holds no file

    def __init__(self, services, tab_id, opener=None):
        services = services or {}
        super().__init__(services, tab_id=tab_id)
        self.services = services
        self.opener = opener
        self.weenie_opener = None          # (path, base WCID): a weenie tab; the frame lends it
        self.lever_opener = None           # (is_signal, name): the Test levers pane set for it; lent
        self.explorer_lighter = None       # ([wcid]): lit under Explorer ▸ Scripted fights; lent
        self.closed = False
        self._want = None                  # (is_signal, name) to show once the project is read
        self.named = []                    # the weenies the row picked names
        self._side = None
        # the panel's own chrome is not shown: the Events and Signals pages alone
        self.event_page, self.signal_page = self.eview.parentWidget(), self.sview.parentWidget()
        head = QWidget()
        col = QVBoxLayout(head)
        col.setContentsMargins(0, 0, 0, 0)
        self.project_line = loose(QLabel(""))
        col.addWidget(self.project_line)
        row = QHBoxLayout()
        self.heads = QTabBar()
        self.heads.setDrawBase(False)
        self.heads.addTab(EVENTS)
        self.heads.addTab(SIGNALS)
        self.heads.currentChanged.connect(self._heading)
        row.addWidget(self.heads)
        row.addStretch(1)
        row.addWidget(self.show_notes)     # today's tick, off the Problems page
        self.show_notes.toggled.connect(lambda _on: self.dock_changed.emit())
        col.addLayout(row)
        self.layout().insertWidget(0, head)
        self.pages.currentChanged.connect(lambda _i: self._sync_heads())
        self.pages.setCurrentWidget(self.event_page)
        # the lever rows of a right click: the window's Test levers pane, not the hidden page
        self.lever_for_event.setText(LEVER_EVENT)
        self.lever_for_signal.setText(LEVER_SIGNAL)
        self.eview.doubleClicked.connect(self._event_opened)
        # a row picked: the weenies it names, in the right pane
        self.sview.selectionModel().currentChanged.connect(lambda cur, _p: self._signal_picked(cur))
        self.eview.selectionModel().currentChanged.connect(lambda cur, _p: self._event_picked(cur))
        self._build_side()
        self.reload_row = FileRow(RELOAD, self, self.reload, tip=RELOAD_TIP, section="open")
        fileact.offer(services, tab_id, self.file_rows)
        self.follow_due = True             # the current project's folders are read when first shown
        self._say_project()

    # ---- what the frame asks of a tab ------------------------------------------------------
    @staticmethod
    def tab_title():
        return TITLE

    @staticmethod
    def holds(_path):
        return False

    @staticmethod
    def holds_base(_wcid):
        return False

    def side(self):
        return self._side

    def let_go(self):
        """The tab closed: its reader stopped, the Explorer no longer lit."""
        self.closed = True
        self._light([])
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.stop()

    def file_rows(self):
        self.reload_row.setEnabled(self.projects is not None and bool(self.projects.current()))
        return [(self.reload_row, "reload")]

    def reload(self):
        """File ▸ Reload from disk: the current project's folders read again."""
        if self.folders:
            return self.read(self.folders)
        self.follow_due = True
        return self.follow_project()

    # ---- the middle --------------------------------------------------------------------------
    def _heading(self, index):
        self.pages.setCurrentWidget(self.event_page if index == 0 else self.signal_page)

    def _sync_heads(self):
        page = self.pages.currentWidget()
        want = 1 if page is self.signal_page else 0
        if self.heads.currentIndex() != want:
            self.heads.blockSignals(True)
            self.heads.setCurrentIndex(want)
            self.heads.blockSignals(False)

    def _say_project(self):
        name = self.projects.current() if self.projects is not None else None
        self.project_line.setText(PROJECT_LINE.format(name=name) if name else NO_PROJECT_LINE)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, name)

    def _project_changed(self, what):
        super()._project_changed(what)
        if what == "current":
            self._say_project()
            self._name_row([])
            self.dock_changed.emit()

    def say(self, text):
        super().say(text)
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed and self.isVisible():
            fm.say(self.tab_id, text)

    def show_encounter(self, enc):
        super().show_encounter(enc)
        for view in (self.eview, self.sview):
            fit_columns(view)
        self._say_project()
        self._name_row([])
        self.dock_changed.emit()
        if self._want is not None:
            want, self._want = self._want, None
            self.show_row(*want)

    def show_row(self, is_signal, name):
        """Show the Signals or Events heading with that row picked (a lever's right click in the
        Explorer); kept until the project is read when it is not yet."""
        if self.enc is None or self._busy or self.follow_due:
            self._want = (is_signal, name)
            return False
        if not self.show_thing(is_signal, name):
            return False
        view = self.sview if is_signal else self.eview
        (self._signal_picked if is_signal else self._event_picked)(view.currentIndex())
        return True

    def _signal_picked(self, idx):
        if not idx.isValid() or self.enc is None:
            return
        s = self.enc.signals[self.smodel.keys[idx.row()]]
        self._name_row([u.wcid for u in s.senders + s.hearers])

    def _event_picked(self, idx):
        if not idx.isValid() or self.enc is None:
            return
        e = self.enc.events[self.emodel.keys[idx.row()]]
        self._name_row(list(e.bound) + [u.wcid for u in e.starts + e.stops + e.asks])

    def _event_opened(self, idx):
        """A double click on an event: its file opened as an Event tab (the hand-off's `send_open_event`,
        step 7)."""
        if not idx.isValid() or self.enc is None:
            return False
        e = self.enc.events[self.emodel.keys[idx.row()]]
        if not e.defined:
            self.say(NO_FILE.format(name=e.name))
            return False
        path = e.defined[0].path
        h = self.handoff
        said = h.send_open_event(path) if h is not None and hasattr(h, "send_open_event") else ""
        said = said or f"Opened {os.path.basename(path)} as an Event tab."
        super().say(said)
        fm = self.services.get("filemenu")
        if fm is not None and not self.closed:
            fm.say(self.tab_id, said)          # on the window's line, the editor now the tab shown
        return True

    # ---- a test lever for the row right-clicked -----------------------------------------------
    def _lever_row(self, view, kind, hit):
        rows = super()._lever_row(view, kind, hit)
        name = self._row_thing(view, hit)
        for act in rows:
            if act.isEnabled() and name is not None:
                act.setToolTip(LEVER_TIP.format(action=lv.KIND_LABEL[self._lever_kind_for(kind == lv.SIGNAL)]
                                                .lower(), name=name))
        return rows

    def lever_for_row(self, view, kind):
        """The right click's row: the window's Test levers pane, set for the signal or event picked."""
        name = self._row_thing(view, view.currentIndex())
        if name is None:
            return False
        if self.lever_opener is None:
            self.say(NO_LEVERS)
            return False
        self.lever_opener(kind == lv.SIGNAL, name)
        return True

    # ---- the right pane: what the row names ----------------------------------------------------
    def _build_side(self):
        self.side_pages = Pages()
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(2, 2, 2, 2)
        split = QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)
        self.named_list = QListWidget()
        self.named_list.setToolTip(NAMED_HINT)
        self.named_list.currentRowChanged.connect(lambda _r: self._weenie_picked())
        self.named_list.itemDoubleClicked.connect(lambda _i: self.open_weenie())
        split.addWidget(self.named_list)
        self.weenie_words = QPlainTextEdit()
        self.weenie_words.setReadOnly(True)
        self.weenie_words.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.weenie_words.setPlaceholderText(DETAILS_HINT)
        split.addWidget(self.weenie_words)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 2)       # the list is short: its Details get the room
        v.addWidget(split, 1)
        self.open_button = QPushButton(OPEN_WEENIE)
        self.open_button.clicked.connect(lambda _=False: self.open_weenie())
        v.addWidget(self.open_button)
        self.side_pages.addTab(page, INSPECTOR)
        self._side = QWidget()
        lay = QVBoxLayout(self._side)
        lay.setContentsMargins(4, 2, 4, 4)
        lay.addWidget(self.side_pages, 1)
        self._name_row([])

    def _name_row(self, wcids):
        """The weenies a row names, once each in its order: listed in the Inspector, lit in the Explorer."""
        seen, named = set(), []
        for w in wcids:
            if w not in seen:
                seen.add(w)
                named.append(w)
        self.named = named
        self.named_list.blockSignals(True)
        self.named_list.clear()
        for w in named:
            item = QListWidgetItem(self.label(w))
            item.setData(Qt.UserRole, w)
            self.named_list.addItem(item)
        self.named_list.blockSignals(False)
        if named:
            self.named_list.setCurrentRow(0)
        self._weenie_picked()
        self._light(named)

    def _light(self, wcids):
        if self.explorer_lighter is not None:
            try:
                self.explorer_lighter(list(wcids))
            except RuntimeError:              # the window is gone
                pass

    def picked_weenie(self):
        item = self.named_list.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def _weenie_picked(self):
        w = self.picked_weenie()
        self.weenie_words.setPlainText(self.describe(w) if w is not None and self.enc is not None else "")
        self.open_button.setEnabled(w is not None)
        self.open_button.setToolTip(OPEN_TIP if w is not None else OPEN_NONE)

    def open_weenie(self):
        """The weenie picked opened as a weenie tab: its file, or Base ACE's by its WCID."""
        w = self.picked_weenie()
        if w is None:
            return None
        if self.weenie_opener is None:
            return self.say("The Weenie panel cannot be reached from here.")
        part = self.enc.part(w) if self.enc is not None else None
        path = part.path if part is not None and part.path else ""
        return self.weenie_opener(path, None if path else w)

    # ---- the bottom dock: the wiring check -----------------------------------------------------
    def problems(self):
        """Today's wiring check, a row a finding; the notes while "Show notes" is ticked."""
        show = self.show_notes.isChecked()
        return [Problem(f.level, f.text, f.kind, i, f.tip) for i, f in enumerate(self.findings)
                if show or f.level != wiring.NOTE]

    def go_to_problem(self, where):
        if not isinstance(where, int) or not 0 <= where < len(self.findings):
            return False
        f = self.findings[where]
        if f.wcids:
            self._name_row(list(f.wcids))
            return True
        if f.files and self.weenie_opener is not None:
            self.weenie_opener(f.files[0])
            return True
        return False


def fit_columns(view, most=360):
    """Each column but the last as wide as its widest words (heading included), at most `most`: the
    model answers every size with one fixed width, so Qt's own fit would give that (as `view._table`
    measures its `whole` columns). Measured over the first 400 rows."""
    model = view.model()
    fm = view.fontMetrics()
    for col in range(model.columnCount() - 1):
        head = str(model.headerData(col, Qt.Horizontal) or "")
        widest = max([fm.horizontalAdvance(head) + 24]
                     + [fm.horizontalAdvance(str(r[col])) + 16 for r in model.rows[:400]])
        view.setColumnWidth(col, min(widest, most))


def build(services, tab_id, opener=None):
    tab = EventsTab(services, tab_id, opener)
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.stop)
    QTimer.singleShot(0, tab.catch_up)     # read once shown
    return tab

