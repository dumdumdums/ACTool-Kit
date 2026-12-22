"""AoE hot spots as a tab of its own (step 6 of the window's rebuild; S of Nov 30 and his
answers of Dec 2 to step 6's list).

The Encounters panel offers it as a `core.panes.TOOL` part (`meta.py`): a row of the Explorer and of
Tools, and + New ▸ AoE hot spots… (File ▸ New ▸ and the New tab's row too), which opens the tab, or
shows it, **on a new pattern at once, with no window first** (`new_pattern`, the shell's `new_aoe`). A
pattern there not written is never thrown away by + New: the tab is shown as it is and the line says so. This module is imported the first time.

**Today's page, not a new one.** The tab is the panel's "AoE Hot Spots Generators" page
(`patterns.py`, `PatternPage`, and its mixins), made with this tab as its host - what the page reads of
the panel (`projects`, `baseace`, `places`, `lookups`, `enc`, `base`, `weenies`, `need_weenies`,
`ask_yes`, `tell_saved`, `reread`) - and its parts moved into the window's panes, not rewritten:
- the middle is the page's shape window as it is: the drawing from above with the side view under it,
  Pause and the colour key on its left, the graphic in 3D on the right, a divider that closes either
  half, the counts line under both; the page's own line over it (the project's line left out: the top
  bar's picker names it);
- the right pane is the form under the heading "Pattern", in his three steps (`side`), and beside it "WCIDs":
  which WCID each file is given, the starting WCID and a WCID set by hand (`aoewcids.py`; his walkthrough of
  Dec 7, items 3 to 5);
- **Graphics** is a third heading of the right pane, after Pattern and WCIDs: the list, Name, Touch size, Setup,
  Shows, with "Use this graphic" and "Back to the picked graphic" under it;
- the bottom dock has one heading of the tab's own (`dock_pages`, `core/dock.py`), **Timeline**; and **Files to write** (`files_to_write`), the plan "What will be written" said,
  a row a file. Problems lists what stops the write (errors) and what to know (warnings); SQL Preview
  is the SQL of every file the write would make. "Choose from the list…" reads the list, brings the Inspector's Graphics
  heading to the front and opens the Inspector if it is folded or closed (`side_asked`, which the frame
  answers), and says where it is.
Its plan's WCIDs are held under a key of its own (`TabPattern.hold_key`; `PatternPage`'s own is the suites'
page's, `tests/encpanel.py`).

**Saving.** Nothing is written until "Write the files…": File's row, the top bar's Save and Ctrl+S all
run the page's own write - every file listed and a yes asked first, the project read again from disk
- and one line after it says what was written and where (`filemenu.say`). "Write the files as…"
(Ctrl+Shift+S) asks the pattern's name, filled in, then writes. Save is never
greyed here: while nothing can be written File's row is, its tip naming what is missing, which the top
bar's Save shows. Two lacks are said in a window with OK as well as on the line:
no starting signal, and a project with no WCID range to number the files from (`refusal`); for those
File's row stays lit, its tip still naming what is missing, so Save reaches the write that says it. **A pattern part written stays Modified**: unless every file was
written the tab keeps its unsaved mark, and the line names what was and was not written. A written
pattern is weenies under Explorer ▸ Weenies; it is not opened again as a pattern, as today.

**Undo and Redo** (`core.history.History`, `LIMIT` steps, as a weenie tab's): a state is the form - every
box, the way chosen in step 2, the graphic and the weenie picked (`read_state`); a step is every edit
of the form, worked out once the edit has settled (`_settle`), so a count and the Lasts it ties are one
step; a burst of typing in one box is one step. Something that arrives by itself (the picture measured,
the dat's touch shapes, the spot width following the shape that hurts) is no step: the state stood on
is replaced (`rebase`). Ctrl+Z and Ctrl+Y anywhere in the tab are its own (`claim_keys`). Modified is
whether the form stands anywhere but where it was last written whole (or the new pattern), so undoing
back to it clears Modified. Edit ▸ Discard changes… puts the form back there after one question, and
it and a new pattern start the history again; closing the tab ends it.

**Where the work happens.** As the page's own: the pattern worked out on the window's thread as he
types, the dat's touch shapes and the picture's measure on the page's threads. Base ACE's weenies for
the weenie list are read once, when the list first wants them, on a thread of this tab's
(`core.weenielist.base_rows`, kept on disk in the panel's cache folder).
"""
import os

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget

from core.counting import counted
from core import fileact, history, prompts, settings, weenielist
from core import gcwindow
from core import places as places_mod
from core.fileact import FileRow
from core.problems import ERROR, WARNING, Problem
from core.encounter import copies as cp
from core.encounter import patterns as PT
from core.encounter import stubs
from core.roomy import WrapPages

from . import savewords
from .aoecommon import BACK, SPOT_FIT, TOUCH_TAB
from .aoewcids import WCIDS_TAB
from .patterns import HOLD_KEY, PatternPage

TITLE = "AoE hot spots"
HEADING = "Pattern"                      # the right pane's first heading (the second, WCIDS_TAB)
TIMELINE = "Timeline"
HOLD_KEY_TAB = HOLD_KEY + ".tab"         # its own: the suites' page (tests/encpanel.py) holds under HOLD_KEY
NEW_WORDS, WRITE, WRITE_AS = "New ▸", "Write the files…", "Write the files as…"
SAVE_ALL_WORDS = "Save everything not saved"
UNDO_WORDS, REDO_WORDS = "Undo", "Redo"
NEW_TIP = "New: a weenie, an NPC, a pattern of hot spots, an EmoteScript file or a project (+ New's rows)"
WRITE_TIP = ("Write every file under the bottom dock's Files to write into project {project}: each listed "
             "and your yes asked first")
WRITE_AS_TIP = "Asks the pattern's name, filled in, then writes its files as Write the files… does"
NOT_READY = "Nothing to write yet: {why}"
NOTHING_YET = "the pattern is not worked out yet"
DISCARD_TIP = "Put the form back as it was last written whole, or as a new pattern; nothing on disk is touched"
DISCARD_CLEAN = "Nothing to discard: the pattern is as it was last written, or new"
DISCARD_ASK = "Throw away the changes to the pattern {name}? Nothing on disk is touched."
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the pattern is as it was started or last discarded"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
BURST = 2.0
UNSAVED = "AoE hot spots: {what}"
NEW_SAID = "A new pattern on the AoE hot spots tab"
KEPT = ("The AoE hot spots tab holds a pattern not written ({name}): it is shown as it is. Write it (File ▸ "
        + WRITE + ") or Edit ▸ Discard changes… first")
NO_NAME = "no name"
NAME_ASK = "The pattern's name: its weenies are named after it, and its signals begin with it"
TIMELINE_TIP = "Timeline: what the pattern does, second by second"
GRAPHICS_WHERE = ("The Graphics list is under the Inspector's Graphics heading: pick a row, then Use this graphic")
FROM_LIST_TIP = ("Read the Graphics list: every Setup of the portal dat that can touch, by size, under the "
                 "Inspector's Graphics heading")
BACK_TIP = "Show the graphic picked on the form again in the 3D view"
BACK_NONE = "The 3D view shows the graphic picked on the form already"
FILES_HEAD = "{n} for {name}"
FILES_WHERE = "Project {project}"
NOT_READY_HEAD = "Not ready to write"
SQL_NONE = "{title} has nothing to write yet, so no SQL: {why}"
PLACE = "Pattern"
# Save refused for a lack he must put right elsewhere: a window with OK, as well as the line
REFUSED_TITLE = "Nothing was written"
NO_SIGNAL_TELL = ("Nothing was written: this pattern has no starting signal, so nothing would start it.\n\n"
                  "Write the signal's name in the right pane's Pattern heading, step 1 (Damage and how it starts), "
                  "in the Signal box under How it starts.")
STOP_TELL = ("Nothing was written: {what}\n\nPut it right on the form in the right pane's Pattern heading, then "
             "Save again.")
STOPS_TELL = ("Nothing was written. Each of these stops it:\n\n{what}\n\nPut them right on the form in the right "
              "pane's Pattern heading, then Save again.")
NO_RANGE_TELL = ("Nothing was written: project \"{project}\" has no WCID range, so its files have no numbers to "
                 "take.\n\nGive it a range on the Project tab, under Ranges (Project ▸ Project tab…, then Add a "
                 "range…), or pick another project in the top bar.")
NO_RANGE_FOLDER = " It has no folder either: assign it one on the Project tab as well."

# the form, as a state of Undo: (the page's attribute, how it is read, its words in a step)
FIELDS = (("name", "text", "Name"), ("damage_type", "data", "Damage type"),
          ("damage", "value", "Most damage a tick"), ("spread", "value", "Damage varies by"),
          ("seconds", "value", "Seconds a tick"), ("message", "text", "Message"),
          ("monsters", "checked", "Hurts monsters too"), ("start", "data", "How it starts"),
          ("signal", "text", "Signal"), ("runs", "data", "How it runs"), ("shape", "data", "Shape"),
          ("rings", "value", "rings_label"), ("arms", "value", "Arms"), ("blades", "value", "Blades"),
          ("turn", "value", "Seconds a turn"), ("direction", "data", "Turns"), ("turned", "value", "Turned by"),
          ("spot_width", "value", "Spot width"), ("spacing_kind", "data", "Spacing"), ("overlap", "value", "Overlap"),
          ("centre", "checked", "A spot in the middle too"), ("step", "value", "step_label"),
          ("lasts", "value", "lasts_label"), ("behaviour", "data", "behaviour_label"),
          ("wcid_start", "value", "Starting WCID"))
PICKED = (("mode", "What each spot is"), ("graphic", "The graphic"), ("hot_picked", "The weenie"),
          ("wcid_hand", "A WCID set by hand"))


def read_state(page):
    """The form as a plain dict: every box, the way of step 2, the graphic and weenie picked."""
    st = {}
    for attr, how, _w in FIELDS:
        w = getattr(page, attr)
        st[attr] = (w.text() if how == "text" else w.value() if how == "value" else
                    w.currentData() if how == "data" else w.isChecked())
    st["mode"], st["graphic"], st["hot_picked"] = page.mode(), page.graphic, page.hot_picked
    st["wcid_hand"] = dict(page.wcid_hand)
    st["width_auto"], st["width_for"] = page.width_auto, page._width_for
    return st


def put_state(page, st):
    """The form set to `st` with nothing tied or marked changed (the page's `_filling`)."""
    was, page._filling = page._filling, True
    try:
        for attr, how, _w in FIELDS:
            w, v = getattr(page, attr), st[attr]
            if how == "text":
                w.setText(v)
            elif how == "value":
                w.setValue(v)
            elif how == "data":
                w.setCurrentIndex(max(w.findData(v), 0))
            else:
                w.setChecked(bool(v))
        page.graphic, page.hot_picked = st["graphic"], st["hot_picked"]
        page.wcid_hand = dict(st.get("wcid_hand") or {})
        page.set_mode(st["mode"])
        page.width_auto, page._width_for = st["width_auto"], st["width_for"]
        page.showing = None
    finally:
        page._filling = was


def changed_fields(before, after, page=None):
    """The words of what differs between two states, in the form's order; nothing for what the page
    follows by itself."""
    out = []
    for attr, _how, words in FIELDS:
        if before.get(attr) != after.get(attr):
            label = getattr(page, words, None) if page is not None and words.endswith("_label") else None
            out.append(label.text() if label is not None else words)
    out += [words for attr, words in PICKED if before.get(attr) != after.get(attr)]
    return out


def step_words(names):
    return names[0] if len(names) == 1 else f"{names[0]} and {len(names) - 1} more"


class TabPattern(PatternPage):
    """Today's page, told of its edits and refreshes so the tab keeps its Undo, Modified and dock."""
    hold_key = HOLD_KEY_TAB

    def changed(self):
        if self._filling:
            return
        super().changed()
        tab = getattr(self, "tab", None)
        if tab is not None:
            tab.page_changed()

    def refresh(self):
        super().refresh()
        tab = getattr(self, "tab", None)
        if tab is not None:
            tab.page_refreshed()

    def _read(self, wcid):
        """A weenie picked: the current project's own file first (no folder is read on this tab, where the
        panel's page finds it in the folder it read), then Base ACE's, as the page reads them."""
        folders = stubs.folders_of(self.panel.projects, self.project_name())
        path = cp.source(None, wcid, folders) if folders else None
        if path is None:
            return super()._read(wcid)
        try:
            w, _kind = cp.read_source(path)
        except (OSError, ValueError) as err:
            return None, f"{wcid} cannot be read: {getattr(err, 'said', None) or err}"
        return PT.picked(w), ""

    def show_list(self):
        """"Choose from the list…": the list read if it is not yet, the Inspector opened on its Graphics
        heading, and where it is said."""
        if not self._touch_started:
            self.load_touch()
        tab = getattr(self, "tab", None)
        if tab is not None:
            tab.show_graphics()
        self.say(GRAPHICS_WHERE)

    def _show_graphic(self, now=False):
        super()._show_graphic(now)
        self.back_link.setVisible(False)       # "Back to the picked graphic" is the dock's, under Graphics
        tab = getattr(self, "tab", None)
        if tab is not None:
            tab.light_back()


class _Shelver(QThread):
    """Base ACE's weenies with their kinds, for the weenie list, read off the window's thread."""
    got = Signal(object)

    def __init__(self, stock):
        super().__init__()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.stock = dict(stock or {})
        self.cancel = False

    def run(self):
        try:
            rows = weenielist.base_rows(self.stock, should_stop=lambda: self.cancel,
                                        cache_root=settings.cache_dir("encounters"))
        except Exception:                   # a library that will not read: the names alone
            rows = sorted((int(w), str(n), "", weenielist.BASE) for w, n in self.stock.items())
        if not self.cancel:
            self.got.emit(rows)


class AoeTab(QWidget):
    dock_changed = Signal()               # its problems and files may have changed (the bottom dock)
    side_open = True                      # the Inspector, where the form is, opens by itself while this tab is shown
    side_asked = Signal()                 # the right pane (Inspector) is wanted open, on the heading set

    path = ""                             # it holds no file

    def __init__(self, services, tab_id, opener=None):
        super().__init__()
        self.services = services or {}
        self.tab_id = tab_id
        self.opener = opener
        self.closed = False
        # what the page reads of its panel
        self.projects = self.services.get("projects")
        self.baseace = self.services.get("baseace")
        self.places = self.services.get("places") or places_mod.Places(self.baseace)
        self.lookups = self.services.get("lookups")
        self.enc = self.base = None           # no folder is read here: the weenie list reads the project's
        self.weenies = None
        self._shelver = None
        self._ended = False                   # its threads stopped for good (`stop`)
        self.confirm = self._ask              # a suite answers for him by replacing these
        self.ask_name = self._ask_name
        self.tell_refused = self._tell_refused
        self.history = history.History(dict, lambda a, b: a == b, burst=BURST)
        self._due = self._step = self._restoring = False
        self._side = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        page = self.page = TabPattern(self)
        page.tab = self
        lay.addWidget(page, 1)
        self._rearrange()
        self._rows()
        self.fresh = read_state(page)         # a new pattern
        self.saved_state = dict(self.fresh)
        self.history.start(self.fresh, saved=True)
        page.dirty = False
        history.claim_keys(self)
        unsaved = self.services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        fileact.offer(self.services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        if self.projects is not None and hasattr(self.projects, "listen"):
            self.projects.listen(self._project_heard)
        self._lights()

    # ---- the page's parts moved into the window's panes -----------------------------------
    def _rearrange(self):
        p = self.page
        p.project_label.parentWidget().hide()     # the top bar's picker names the project
        area = p.split.widget(0)                  # the form, in its scroll area: the right pane's
        self.form = area.takeWidget()
        area.setParent(None)
        area.deleteLater()
        p.form_layout.setContentsMargins(2, 2, 2, 2)    # the right pane is narrow: its room goes to the fields
        side = self._side = self.side_pages = WrapPages()     # a tool pane (Test levers) is lent a heading here
        side.addTab(self.form, HEADING)
        # the WCIDs each file is given, the starting WCID and a WCID set by hand: a heading of their own beside
        # the form
        w = p.wcid_page
        area = w.parentWidget().parentWidget() if w.parentWidget() is not None else None
        if isinstance(area, QScrollArea) and area.widget() is w:
            area.takeWidget()
        w.setParent(None)
        side.addTab(w, WCIDS_TAB)
        # the Graphics list: a heading of this pane, after WCIDs; the
        # Timeline is a heading of the bottom dock; "What will be written" is Files to write, its text kept
        # (unshown) as the page writes it
        for w in (p.touch_page, p.timeline):
            area = w.parentWidget().parentWidget() if w.parentWidget() is not None else None
            if isinstance(area, QScrollArea) and area.widget() is w:
                area.takeWidget()                 # else the page's scroll area goes on sizing it
            w.setParent(None)
        side.addTab(p.touch_page, TOUCH_TAB)
        p.tabs.hide()
        p.from_list.setToolTip(FROM_LIST_TIP)
        self.back_button = QPushButton(BACK)
        self.back_button.clicked.connect(lambda _=False: self.page.back_to_graphic())
        p.use_graphic.parentWidget().layout().addWidget(self.back_button)
        self.light_back()

    def light_back(self):
        on = self.page.showing is not None
        self.back_button.setEnabled(on)
        self.back_button.setToolTip(BACK_TIP if on else BACK_NONE)

    # ---- what the frame asks of a tab -------------------------------------------------------
    def holds(self, _path):
        return False

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_wcid(self):
        """The pattern's starting WCID (the tab bar shows it): the typed one, or at 0 the lowest the pattern
        is given from the project's next free (`aoewcids.Wcids.start_wcid`)."""
        return self.page.start_wcid()

    def tab_title(self):
        return TITLE

    def side(self):
        return self._side

    def dock_pages(self):
        return [(TIMELINE, self.page.timeline, TIMELINE_TIP)]

    def show_graphics(self):
        """The right pane on its Graphics heading, and the frame asked to open the pane (`side_asked`)."""
        self._side.setCurrentWidget(self.page.touch_page)
        self.side_asked.emit()

    def problems(self):
        """What stops the write (errors), then what to know (warnings), as the page says them."""
        p = self.page
        out = [Problem(ERROR, s, PLACE) for s in p.stop]
        if not p.stop and not p.changes and self.missing():
            out.append(Problem(ERROR, self.missing(), PLACE))
        out += [Problem(WARNING, w, PLACE) for w in p.warn]
        return out

    @staticmethod
    def go_to_problem(_where):
        return False

    def missing(self):
        """Why nothing can be written, in the page's words ("" when something can)."""
        p = self.page
        if p.changes:
            return ""
        if p.stop:
            return p.stop[0]
        return p.files.toPlainText().split("\n")[0] or NOTHING_YET

    def sql_preview(self):
        """The SQL of every file the write would make, each under its path; None when there is none."""
        ch = self.page.changes
        if not ch:
            return None
        return "\n".join(f"-- {c.path}\n{c.sql}" for c in ch)

    def sql_none(self, title):
        return SQL_NONE.format(title=title, why=self.missing())

    @staticmethod
    def files_offered():
        return True

    def files_to_write(self):
        """[(head, where, [(what, note)])]: the new files, a row each with its folder, or what stops the
        write; then the page's other words under their own heads ("To know:", how it starts)."""
        p = self.page
        blocks = [b.split("\n") for b in p.files.toPlainText().split("\n\n") if b.strip()]
        out = []
        copies = savewords.copies_of(p.changes) if p.changes else 0
        if p.changes:
            roles = {w: role for role, w in p.made.new} if p.made is not None else {}
            out.append((FILES_HEAD.format(n=counted(len(p.changes), "new file"), name=p.name.text().strip() or NO_NAME),
                        FILES_WHERE.format(project=p.project_name()),
                        [(f"{os.path.basename(c.path)} ({roles.get(c.wcid, 'weenie')})", os.path.dirname(c.path))
                         for c in p.changes] + ([(savewords.copy_row_words(copies), "EmoteScript copies")] if copies else [])))
            blocks = blocks[1:]
        elif p.stop:
            out.append((NOT_READY_HEAD, "", [(s, "") for s in p.stop]))
            blocks = blocks[1:]
        for b in blocks:
            head, rest = (b[0].rstrip(":"), b[1:]) if b[0].endswith(":") else ("", b)
            out.append((head, "", [(line.strip(), "") for line in rest if line.strip()]))
        return out, ""

    def let_go(self):
        """The tab closed: its Undo ended, its keys, threads and held WCIDs let go."""
        self.closed = True
        self.history.end()
        history.let_go(self)
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.stop()
        if self.projects is not None and hasattr(self.projects, "release"):
            self.projects.release(HOLD_KEY_TAB)
        for w in (self.page.touch_page, self.page.timeline):   # the dock showed them; they are the tab's
            w.deleteLater()

    def stop(self):
        """Its threads stopped and waited for: the page's readers and Base ACE's weenies. At the
        tab's close, and at the program's quit with the tab open (`build`): a QThread still running
        when the program ends takes it down on Windows (Traps.md). None is started after it. Safe
        to call again."""
        self._ended = True
        self.page.stop_reading()
        if self._shelver is not None:
            self._shelver.cancel = True
            self._shelver.wait()
            self._shelver = None

    # ---- what the page reads of its panel ---------------------------------------------------
    def ask_yes(self, question):
        return QMessageBox.question(self, TITLE, question) == QMessageBox.Yes

    def tell_saved(self, paths, by=None):
        if self.projects is not None and paths:
            self.projects.wrote(*paths)

    def reread(self, name):
        if self.projects is None or not hasattr(self.projects, "reread"):
            return []
        return self.projects.reread(name)

    def need_weenies(self):
        """Base ACE's weenies for the weenie list, once, on a thread of the tab's."""
        if self.weenies is not None or self._shelver is not None or self.closed or self._ended:
            return
        self._shelver = _Shelver(getattr(self.lookups, "weenie_names", {}) or {})
        self._shelver.got.connect(self._shelved)
        self._shelver.start()

    def _shelved(self, rows):
        if self.closed:
            return
        self.weenies = rows
        self.page.weenies_arrived(rows)

    def _project_heard(self, _what):
        if not self.closed and self.page.isVisible():
            self.page.changed_view()          # its WCIDs and files for the project current now

    # ---- the pattern's state: Undo, Modified -------------------------------------------------
    def page_changed(self):
        """An edit of the form: a step, once it has settled."""
        self._step = True
        self._settle_soon()

    def page_refreshed(self):
        if not self._restoring:
            self._settle_soon()

    def _settle_soon(self):
        if not self._due:
            self._due = True
            QTimer.singleShot(0, self._settle)

    def _settle(self):
        """The form after an edit, or after something arrived by itself: a step of Undo (a burst of
        typing in one box one step), or the state stood on replaced."""
        self._due = False
        if self.closed or not self.history.started():
            return
        st = read_state(self.page)
        names = changed_fields(self.history.states[self.history.at][0], st, self.page) if self._step else []
        if names:
            self.history.record(st, step_words(names), tuple(names))
        else:
            self.history.rebase(st)
        self._step = False
        self._sync()

    def settle_now(self):
        """What is waiting to settle, settled now (before Undo, Redo, a write)."""
        if self._due:
            self._settle()

    def modified(self):
        return self.history.modified()

    def _sync(self):
        self.page.dirty = self.modified()
        self._lights()
        fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def _put(self, st):
        self._restoring = True
        try:
            put_state(self.page, st)
            self.page.refresh()
        finally:
            self._restoring = False

    def undo(self):
        self.settle_now()
        got = self.history.undo()
        if got is None:
            return self._said(NO_UNDO)
        self._put(got[0])
        self._sync()
        return self._said(UNDONE.format(words=got[1]))

    def redo(self):
        self.settle_now()
        got = self.history.redo()
        if got is None:
            return self._said(NO_REDO)
        self._put(got[0])
        self._sync()
        return self._said(REDONE.format(words=got[1]))

    def _said(self, said):
        self.page.say(said)
        self._lights()
        return said

    def _begin(self, st):
        """The form set to `st` and the history started again on it, unmodified."""
        self._put(st)
        self.saved_state = read_state(self.page)
        self.history.start(self.saved_state, saved=True)
        self._sync()

    def new_pattern(self):
        """+ New ▸ AoE hot spots…: a new pattern, unless one here is not written (then it is kept, shown,
        and the line says so). What it did, in words."""
        self.settle_now()
        if self.modified():
            return KEPT.format(name=self.page.name.text().strip() or NO_NAME)
        self._begin(self.fresh)
        self.page.set_mode(SPOT_FIT)
        return NEW_SAID                       # the window's status line says it

    def discard_changes(self):
        """Edit ▸ Discard changes…: the form back as it was last written whole, or new, after one question."""
        self.settle_now()
        if not self.modified():
            return False
        if not self.confirm(DISCARD_ASK.format(name=self.page.name.text().strip() or NO_NAME)):
            return False
        self._begin(self.saved_state)
        return True

    # ---- writing -------------------------------------------------------------------------
    def write(self):
        """Write the files: the page's own write (every file listed, a yes asked first). Modified only
        clears when every file was written. Whether they all were."""
        self.settle_now()
        ok = self.page.write()
        why = "" if ok else self.refusal()
        if why:                               # a lack he puts right elsewhere: a window too
            self.tell_refused(why)
        if ok:                                # a part written is not written: Modified stays
            self.history.mark_saved()
            self.saved_state = read_state(self.page)
        self._sync()
        fm = self.services.get("filemenu")
        if fm is not None and self.page.said:
            fm.say(self.tab_id, self.page.said)
        return ok

    def write_as(self):
        """Write the files as…: the pattern's name asked, filled in, then written."""
        self.settle_now()
        name = self.ask_name(self.page.name.text().strip())
        if not name:
            return False
        if name != self.page.name.text().strip():
            self.page.name.setText(name)       # a step of Undo, as typing it is
            self.settle_now()
        return self.write()

    def refusal(self):
        """What the window says when Save cannot write, as the page stands now: the lack alone for a missing signal, else each
        stop as the page words it; "" when nothing stops it."""
        p = self.page
        if p.stop:
            if p.stop == [PT.NO_SIGNAL]:
                return NO_SIGNAL_TELL
            if len(p.stop) == 1:
                return STOP_TELL.format(what=p.stop[0])
            return STOPS_TELL.format(what="\n".join("- " + s for s in p.stop))
        for name, lack in (stubs.current_gate(self.projects).unready or {}).items():
            if "a WCID range" in lack:
                return NO_RANGE_TELL.format(project=name) + (NO_RANGE_FOLDER if "a folder" in lack else "")
        return ""

    def _tell_refused(self, text):
        prompts.warn(self, REFUSED_TITLE, text)

    def _ask(self, text):
        return QMessageBox.question(self, fileact.DISCARD.rstrip("…"), text) == QMessageBox.Yes

    def _ask_name(self, now):
        text, ok = QInputDialog.getText(self, WRITE_AS.rstrip("…"), NAME_ASK, text=now)
        return text.strip() if ok and text.strip() else None

    # ---- File and Edit ----------------------------------------------------------------------
    def _rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.write_row = row(WRITE, self.write)
        self.write_as_row = row(WRITE_AS, self.write_as, WRITE_AS_TIP)
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)     # the shell's own row goes here
        self.undo_row = row(UNDO_WORDS, self.undo, NO_UNDO, enabled=False)
        self.redo_row = row(REDO_WORDS, self.redo, NO_REDO, enabled=False)
        self.discard_row = row(fileact.DISCARD, self.discard_changes, DISCARD_TIP, enabled=False)

    def file_rows(self):
        p = self.page
        ready = bool(p.changes)
        # lit for a lack Save tells in a window (`refusal`): pressed, it says it; the tip says it already
        self.write_row.setEnabled(ready or bool(self.refusal()))
        self.write_row.setToolTip(WRITE_TIP.format(project=p.project_name()) if ready
                                  else NOT_READY.format(why=self.missing()))
        # always lit: a new name is how a pattern whose signals are taken is written (it then says why not)
        self.write_as_row.setToolTip(WRITE_AS_TIP)
        return [(self.new_row, "new"), (self.write_row, "save"), (self.write_as_row, "save_as"),
                (self.save_all_row, "save_all")]

    def edit_rows(self):
        self._lights()
        on = self.modified()
        self.discard_row.setEnabled(on)
        self.discard_row.setToolTip(DISCARD_TIP if on else DISCARD_CLEAN)
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), self.discard_row]

    def _lights(self):
        u, r = self.history.undo_words(), self.history.redo_words()
        self.undo_row.setEnabled(u is not None)
        self.undo_row.setToolTip(UNDO_TIP.format(words=u) if u is not None else NO_UNDO)
        self.redo_row.setEnabled(r is not None)
        self.redo_row.setToolTip(REDO_TIP.format(words=r) if r is not None else NO_REDO)

    # ---- the unsaved service -----------------------------------------------------------------
    def unsaved_work(self):
        return [UNSAVED.format(what=w) for w in self.page.unsaved_work()] if self.modified() else []

    def save_unsaved(self):
        if not self.modified() or self.write():
            return []
        return [self.page.said or NOT_READY.format(why=self.missing())]

    def discard_unsaved(self):
        if self.modified():
            self._begin(self.saved_state)


def build(services, tab_id, opener=None):
    tab = AoeTab(services, tab_id, opener)
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.stop)   # quitting with the tab open: its threads stopped too
    return tab
