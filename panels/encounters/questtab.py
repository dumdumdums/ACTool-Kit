"""A Quest tab: one quest of the current project in a tab of the window's middle (step 6 of the window's
rebuild, piece 3, and his answers of Dec 2 to step 6's list).

Encounters offers it as its second middle part, "Quest" (`meta.py`, `core.panes.MIDDLE`): a double
click on a quest in Explorer ▸ Quests (`core/questfolder.py`, whose rows say they open in "Quest")
opens it as "Quest: <name>", or shows the tab already open on it (the shell finds it by `holds`,
among the Quest tabs alone); + New ▸ Quest… and File ▸ New's row open a new one at once on an empty quest
(`new["empty"]`, `QuestPage.start_empty`, of the New quest window: "skipped all together"): no NPC,
no name, Bring me an item, "Quest: (new)" until it has a name, its NPC chosen on its card (Choose… or New NPC…,
where how it joins an NPC that already has a quest or other emotes is asked), shown unchanged so that closing it
untouched asks nothing; Save says what it lacks ("Choose the NPC that gives the quest.", "Give the quest a name.")
and writes nothing until it has both (`QuestPage.lacking`). A quest template double-clicked in the
Library's Templates ▸ Quest templates opens a new one and does its "Use a copy" (`new["template"]`, his
"your pick", Dec 5, (c)): the same questions, the quest not saved.

**Today's page, not a new one.** A Quest tab is an `EncountersPanel` made with a `tab_id` and
`QUEST_TAB` (`view.py`), shown as its Quest builder page alone (`quests.py`, `questform.py`,
`core/encounter/quests.py`): the same boxes (Open weenie, Remove and + Add on each, Emotes on the
NPC's), the same form, plan, questions and writing. The page's list of quests is not shown (the
Explorer's Quests folder is the list); its Templates tab is a small window from File, "Quest
templates…", until the Library (step 14). The tab reads the project current when it opened and stays
on it (`QuestPage.pinned`, as a Scripted fight tab does). It registers its unsaved
work, File and Edit rows under its own tab id, and takes the NPC Builder's answer only when its own
New NPC… is pressed (File's, or the NPC card's), and a new weenie only when a card's New… is pressed.

**The middle**: the placed line, then the quest on one page
(`questform.py`: the name, kind and timer row, the role cards, "What happens, in order" with "Place in
the Landblock editor…" and "Show as boxes", the steps and the picked step's editor, three folded
headings, "What it writes"), or with "Show as boxes" the quest as boxes as before; for an NPC whose
quest is not in the builder's format, its two lines and "Add this quest to its emotes" and "Replace
its quest with one from here…" under row 3, or under the boxes. The page has
no status line of its own (step 14): the last step in words is on the window's status bar (`tell_line`).
"Open weenie" opens the weenie as a weenie tab (the frame lends `weenie_opener`); the NPC's opens its
weenie tab on Actions and its Emotes on Outline, as on today's page.

**The right pane**: "Its emotes now" (the quest itself is the middle's).

**The bottom dock**: "Files to write" (File, What) while the plan writes something (`files_offered`);
the file picked there is SQL Preview's (`pick_file`), the first until one is picked; a quest row
double-clicked opens as a Quest row tab (the hand-off's `send_open_quest`, the shell's; step 7 of the
window's rebuild, piece 4), a weenie's row picks its box. The plan's refusal, its warnings and this quest's problems are
in Problems (`problems`), with the page's own notes.

**Saving** (the four rules): Save is "Save the quest", lit whenever an editable quest is shown, its
tip saying what is missing; it asks nothing unless it would change a file that is not the quest's own
(the NPC's file, its copy, the quest's rows), and then one question naming those files; after it the
status bar says what was written and where. Save as… (Ctrl+Shift+S) is greyed, its tip saying a quest is several files, so
there is no one to save as, and the key says so on the status bar; "Save as template…" is its
own row with no key, asking the name, the quest's filled in. Edit: Undo and Redo (`core.history.History`, 200 steps; a burst of typing in the
form is one step) and Discard changes….
"""
import copy
import os

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QWidget

from core import fileact, history
from core.encounter import quests as Q
from core.fileact import FileRow
from core.problems import ERROR, NOTE, WARNING, Problem
from core.projects import norm
from core.questfolder import QUEST_KEY, finds, quest_path

from .view import EncountersPanel

TITLE = "Quest: {name}"
NEW_NAME = "(new)"
HEADING = "Quest"
FILE_COLUMNS = ("File", "What")
LEVELS = {"error": ERROR, "warning": WARNING, "note": NOTE}
PLACE = "Quest"
NEW_WORDS, EXPORT_WORDS = "New ▸", "Export ▸"
NOTHING_WRITTEN = "Nothing is written until the Error in Problems is mended."
NEW_TIP = "New: a weenie, an NPC, a quest, a scripted fight, an EmoteScript file or a project (+ New's rows)"
SAVE_AS = "Save as…"
SAVE_AS_TIP = ("A quest is written as several files (the NPC, its quest rows and its scripts), so there is no one "
               "file to save as: use Save as template… to keep its structure")
EXPORT_TIP = "Export ▸ has nothing in it yet: File ▸ Save as template… keeps the quest to make again"
NEW_QUEST, NEW_QUEST_TIP = "New quest…", "A new quest in a tab of its own: + New ▸ Quest…"
TEMPLATES, TEMPLATES_TIP = "Quest templates…", ("Your quest templates in a small window: Use a copy starts a "
                                                 "quest from one in this tab; Rename… and Remove… as today")
TEMPLATES_TITLE = "Quest templates"
SAVE, SAVE_TIP = "Save the quest", "Write every file listed in Files to write"
NO_QUEST_TIP = "Nothing to save: open a quest from Explorer ▸ Quests, or start one with File ▸ New quest…"
NOT_FORMAT_TIP = ("Nothing to save: this quest is not in the builder's format, so nothing of it is written. "
                  "\"Add this quest to its emotes\" or \"Replace its quest with one from here…\" gives it one")
UNCHANGED_TIP = "Nothing to save yet: the quest is as its files have it. Change it first"
REFUSED_TIP = "Not saved as it is: Problems says why"
NOTHING_SAVED = "Nothing to save: the quest is as its files have it."
NO_QUEST = "There is no quest to save."
NOT_FORMAT = "Nothing to save: this quest is not in the builder's format, so nothing of it is written."
GOES_OVER = ("Saving the quest {name} also changes {files}, which {are} not the quest's own. Save the quest?")
NOT_WRITTEN = "Nothing was written."
LACKS = "Not saved: {lacks}"              # a quest started empty with no NPC or no name
UNDO_TIP, REDO_TIP = "Undo: take back the last change to the quest", "Redo: make the last change undone again"
NO_UNDO, NO_REDO = "Nothing to undo: the quest is as it was opened", "Nothing to redo"
UNDONE, REDONE = "The last change to the quest is undone.", "The last change undone is made again."
DISCARD_TIP, NO_DISCARD = "Forget the changes made to this quest since it was opened", "No changes to forget"
NOT_FOUND = ("{file} gives no quest in the project \"{name}\" as read now: nothing is shown. Reload from disk "
             "reads it again.")
NO_SQL = "{title}: the quest writes nothing yet. What it would write shows here once it is changed."
QUEST_NOT_WRITTEN = "{file} is not written yet: it opens as a Quest row tab once the quest is saved."


def _state_same(a, b):
    return a[:3] == b[:3]


class QuestTab(EncountersPanel):
    QUEST_TAB = True
    dock_changed = Signal()               # its problems, its files or its SQL may have changed (the bottom dock)
    files_columns = FILE_COLUMNS

    def __init__(self, services, path, tab_id, opener=None, new=None):
        services = services or {}
        self.closed = True                # not yet: the page's hooks wait until the tab is whole
        super().__init__(services, tab_id=tab_id)
        self.services = services
        self.quest_maker = None           # + New ▸ Quest…; the frame lends it
        self.weenie_opener = None         # (path, base WCID): a weenie tab opened or shown; the frame lends it
        self.opener = opener
        self.path = os.path.normpath(path) if path and not path.startswith(QUEST_KEY) else (path or "")
        self._want = self.path            # the quest to show, once the project is read
        self._new = dict(new) if new else None
        self.refused = ""
        self.file_at = None               # the row of Files to write picked (SQL Preview's file)
        self._was = (None, None)          # (modified, title) last told to the frame
        self._side = None
        self._templates_win = None
        self._restoring = False
        self.history = history.History(copy.deepcopy, _state_same, limit=history.LIMIT)
        q = self.quests
        p = self.projects.current_project() if self.projects is not None else None
        name = (self._new or {}).get("project") or (p.name if p is not None else "")
        self.project = name
        q.pinned = name or None
        # the panel's own chrome is not shown: the Quest builder page alone
        self.pages.setCurrentWidget(q)
        q.right.removeTab(q.right.indexOf(q.files_page))    # Files to write, SQL Preview, Problems: the dock's
        q.right.setParent(None)                             # the right pane's now (`side`)
        self._build_rows()
        history.claim_keys(self)
        unsaved = services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        fileact.offer(services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        self.closed = False
        self._say_source()                # the project is read when the tab is first shown (`QuestPage.showEvent`)

    # ---- what the frame asks of a tab of one thing ---------------------------------------
    def holds(self, path):
        if not path:
            return False
        q = self.quests
        mine = [self.path]
        if q.graph is not None and q.reading is not None:
            mine.append(quest_path(q.reading, q.graph))
            if finds(q.reading, q.graph, path):          # its second NPC's file ("A second NPC")
                return True
        return any(m and (m == path or norm(m) == norm(path)) for m in mine)

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_wcid(self):
        """The quest's top-level WCID, its NPC's (the tab bar shows it); None while there is none."""
        g = self.quests.graph
        if g is not None and g.npc:
            return int(g.npc)
        npc = (self._new or {}).get("npc") if self._new else None
        return int(npc) if npc else None

    def tab_title(self):
        g = self.quests.graph
        if g is not None and g.name:
            name = g.name
        elif self._new and self._new.get("name"):
            name = self._new["name"]
        elif self.path:
            name = self.path[len(QUEST_KEY):] if self.path.startswith(QUEST_KEY) else \
                os.path.splitext(os.path.basename(self.path))[0]
        else:
            name = NEW_NAME
        return TITLE.format(name=name)

    def side(self):
        """The right pane: Quest and Its emotes now."""
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            v.addWidget(self.quests.right, 1)
            self.side_pages = self.quests.right     # its headings: a tool pane (Test levers) is lent one there
        return self._side

    def let_go(self):
        """The tab closed: its Undo ended, its keys and WCIDs let go, its reader stopped."""
        self.closed = True
        self.history.end()
        history.let_go(self)
        if self.projects is not None and hasattr(self.projects, "release"):
            self.projects.release(self.builder.hold_key)
        if self._templates_win is not None:
            self._templates_win.close()
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.stop()

    # ---- the tab stays on its project --------------------------------------------------------
    def _project_changed(self, what):
        """The Project picker changed: a tab shows the project it opened on."""
        return None

    def tell_line(self, text):
        """The last step in words: the window's status bar, while this tab is the one shown."""
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed and self.isVisible():
            fm.say(self.tab_id, text)

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)

    def quest_changed(self):
        """The page's buttons were set again (after every change, read, save and discard): the quest
        asked for shown once read, Undo's step, the Save row, and the frame told when Modified or the
        title changed."""
        if getattr(self, "closed", True):
            return
        q = self.quests
        if (self._want or self._new) and q.reading is not None and not q.reading_wait:
            QTimer.singleShot(0, self._first_show)
        self._record()
        self._light_save()
        if self.file_at is not None and self.file_at >= len(self._changes()):
            self.file_at = None
        now = (bool(self.unsaved_work()), self.tab_title())
        if now != self._was:
            self._was = now
            fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def _first_show(self):
        """The project read: the quest double-clicked shown, an empty quest started (+ New ▸ Quest…), or a template's
        copy made."""
        q = self.quests
        if self.closed or q.reading is None or q.reading_wait:
            return
        want, new = self._want, self._new
        self._want, self._new = "", None
        if want:
            g = next((g for g in q.reading.quests if quest_path(q.reading, g) == want
                      or (not want.startswith(QUEST_KEY) and norm(quest_path(q.reading, g)) == norm(want))), None)
            if g is None:
                q.say(NOT_FOUND.format(file=os.path.basename(want), name=self.project))
            else:
                q.open_graph(g)
        elif new and new.get("template"):     # the Library's Templates ▸ Quest templates: Use a copy, as today
            q.use_template(new["template"])
        elif new and new.get("empty"):       # + New ▸ Quest…
            q.start_empty()
        fileact.changed(self.services, self.tab_id)

    # ---- Undo and Redo -------------------------------------------------------------------------
    def _state(self):
        q = self.quests
        return (q.graph, q.replace, q.adding, q.dirty, q.fresh is q.graph and q.graph is not None)

    def _record(self):
        """A step of Undo after every change; the quest opened, read again or saved starts it afresh."""
        q = self.quests
        if self._restoring:
            return
        if q.graph is None:
            self.history.end()
            return
        st = self._state()
        if not q.dirty:
            if not self.history.started() or not _state_same(st, self.history.states[self.history.at][0]):
                self.history.start(st)
            return
        self.history.record(st, "", key="form" if q.from_form else None)

    def _restore(self, got, words):
        """`got`: History's (a copy of the state stepped to, its step's words), or None."""
        q = self.quests
        if got is None:
            return None
        g, q.replace, q.adding, q.dirty, fresh = got[0]
        q.graph = g
        if fresh:
            q.fresh = g
        self._restoring = True
        try:
            q._show(fill=True)
        finally:
            self._restoring = False
        q.say(words)
        return True

    def undo(self):
        if self._restore(self.history.undo(), UNDONE) is None:
            self.quests.say(NO_UNDO + ".")

    def redo(self):
        if self._restore(self.history.redo(), REDONE) is None:
            self.quests.say(NO_REDO + ".")

    # ---- the bottom dock -----------------------------------------------------------------------
    def _changes(self):
        p = self.quests.plan
        return list(p.changes) if p is not None and not p.refused else []

    def problems(self):
        """The plan's refusal, its warnings, this quest's problems and the page's notes, a row each."""
        return [Problem(LEVELS.get(level, NOTE), text, PLACE) for level, text in self.quests.findings]

    def go_to_problem(self, _where):
        return False

    def _refused(self):
        """Whether the quest has changes and its plan is refused: an Error in Problems (friction 17)."""
        p = self.quests.plan
        return bool(self.quests.dirty and p is not None and p.refused)

    def files_offered(self):
        return self._refused() or bool(self.quests.dirty and any(c.what != Q.SKIP for c in self._changes()))

    def files_to_write(self):
        """(rows of File, What, why not): the plan's files, as the page's list has them; while the plan is
        refused, the one row that says why nothing is written."""
        if self._refused():
            return [(NOTHING_WRITTEN, "")], ""
        m = self.quests.files_model
        return [tuple(r) for r in m.rows], ""

    def pick_file(self, index):
        """A row of Files to write picked: SQL Preview shows its file."""
        if 0 <= index < len(self._changes()):
            self.file_at = index

    def open_file_row(self, index):
        """A row of Files to write double-clicked: a quest row as a Quest row tab (the hand-off's
        `send_open_quest`, step 7), a weenie's row its box picked."""
        changes = self._changes()
        if not 0 <= index < len(changes):
            return False
        c, q = changes[index], self.quests
        if c.wcid is None and not c.script:
            if not os.path.isfile(c.path):
                q.say(QUEST_NOT_WRITTEN.format(file=os.path.basename(c.path)))
                return False
            h = self.handoff
            said = h.send_open_quest(c.path) if h is not None and hasattr(h, "send_open_quest") else ""
            q.say(said or f"Opened {os.path.basename(c.path)} as a Quest row tab.")
            return True
        want = {c.wcid, c.copy_of} - {None}
        key = next((k for k, (_r, w, _l) in q.keys.items() if w in want), None)
        if key is None:
            return False
        q.canvas.pick(key)
        return True

    def sql_preview(self):
        """The SQL of the file picked in Files to write (the first until one is), or None while the
        quest writes nothing."""
        changes = self._changes()
        if not self.files_offered() or not changes:
            return None
        at = self.file_at if self.file_at is not None and 0 <= self.file_at < len(changes) else 0
        c = changes[at]
        return c.text if c.what != Q.SKIP else \
            f"-- {os.path.basename(c.path)} is already in the project's quests folder: it is left as it is.\n"

    @staticmethod
    def sql_none(title):
        return NO_SQL.format(title=title)

    # ---- File and Edit -------------------------------------------------------------------------
    def _build_rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.save_all_row = row("Save everything not saved", enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.heading_row = row(HEADING, heading=True)
        self.new_quest_row = row(NEW_QUEST, self.new_quest, tip=NEW_QUEST_TIP)
        self.save_row = row(SAVE, self.save_quest, tip=SAVE_TIP)
        self.save_as_row = row(SAVE_AS, tip=SAVE_AS_TIP, enabled=False)     # greyed: a quest is not one file
        self.templates_row = row(TEMPLATES, self.show_templates, tip=TEMPLATES_TIP)
        self.undo_row = row("Undo", self.undo, tip=UNDO_TIP)
        self.redo_row = row("Redo", self.redo, tip=REDO_TIP)

    def file_rows(self):
        """File on a Quest tab, laid out as a Scripted fight tab's: New ▸, Save everything not saved,
        Export ▸; then under "Quest", New quest…, New NPC…, Reload from disk, Save the quest (Ctrl+S,
        the top bar's Save), Save as… (Ctrl+Shift+S, greyed:, "b"), Save as template… (no key)
        and Quest templates…."""
        b = self.quests.buttons
        self.quests.file_rows()               # the page's own tips, as its rows stand now
        self._light_save()
        return [(self.new_row, "new"), (self.save_all_row, "save_all"), self.export_row, None, self.heading_row,
                self.new_quest_row, b["npc"], (b["again"], "reload"), (self.save_row, "save"),
                (self.save_as_row, "save_as"), b["template"], self.templates_row]

    def edit_rows(self):
        """Undo (Ctrl+Z) and Redo (Ctrl+Y), each tip saying what it does or that there is none, and
        Discard changes…."""
        h, d = self.history, self.quests.buttons["discard"]
        self.undo_row.setEnabled(h.at > 0)
        self.undo_row.setToolTip(UNDO_TIP if h.at > 0 else NO_UNDO)
        can = 0 <= h.at < len(h.states) - 1
        self.redo_row.setEnabled(can)
        self.redo_row.setToolTip(REDO_TIP if can else NO_REDO)
        d.setToolTip(DISCARD_TIP if d.isEnabled() else NO_DISCARD)
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), None, d]

    def new_quest(self):
        """File ▸ New quest…: + New ▸ Quest… (the frame's), a new tab."""
        if self.quest_maker is not None:
            return self.quest_maker()
        return self.quests.new_quest()          # no frame: today's page's own questions

    def show_templates(self):
        """Quest templates…: the page's Templates list in a small window of its own (until the Library)."""
        q = self.quests
        if self._templates_win is None:
            self._templates_win = QDialog(self)
            self._templates_win.setWindowTitle(TEMPLATES_TITLE)
            QVBoxLayout(self._templates_win).addWidget(q.templates_page)
            q.templates.use.connect(lambda _p: self._templates_win.hide())     # its quest is in the tab now
            self._templates_win.resize(380, 420)
        self._templates_win.show()
        self._templates_win.raise_()
        return self._templates_win

    # ---- saving --------------------------------------------------------------------------------
    def _light_save(self):
        """Save the quest: lit whenever a quest is shown, its tip saying what is missing (rule four)."""
        q = self.quests
        g, p = q.graph, q.plan
        self.save_row.setEnabled(g is not None)
        lacks = q.lacking()
        tip = (NO_QUEST_TIP if g is None else NOT_FORMAT_TIP if not g.editable else " ".join(lacks) if lacks
               else UNCHANGED_TIP if not q.dirty else REFUSED_TIP if p is None or p.refused else SAVE_TIP)
        self.save_row.setToolTip(tip)

    def _own(self, c, g):
        """Whether a file the plan writes is the quest's own: the NPC's, its copy, a quest row, a script
        kept from the NPC, and the NPC that finishes it or its copy ("A second NPC")."""
        if g.finisher and (c.wcid == g.finisher or (c.copy_of is not None and c.copy_of == g.finisher)):
            return True                              # the NPC that finishes it ("A second NPC")
        return c.wcid is None or c.script or c.wcid == g.npc or (c.copy_of is not None and c.copy_of == g.npc)

    def save_quest(self):
        """Save the quest (rule one: asks only before going over a file that is not the quest's own,
        naming it). True when written."""
        q = self.quests
        g, p = q.graph, q.plan
        if g is None:
            return q.say(NO_QUEST) and False
        if not g.editable:
            return q.say(NOT_FORMAT) and False
        lacks = q.lacking()
        if lacks:                            # a quest started empty: nothing is written until it has both
            return q.say(LACKS.format(lacks=" ".join(lacks))) and False
        if not q.dirty:
            return q.say(NOTHING_SAVED) and False
        if p is None or p.refused:
            return q.save()
        others = [c for c in p.changes if c.what == Q.CHANGE and not self._own(c, g)]
        if others:
            names = [os.path.basename(c.path) for c in others]
            files = ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]
            if not self.ask_yes(GOES_OVER.format(name=g.name, files=files, are="are" if len(names) > 1 else "is")):
                q.say(NOT_WRITTEN)
                return False
        return q.save(confirmed=True)

    def unsaved_work(self):
        if getattr(self, "closed", True):
            return []
        q = self.quests
        if not q.dirty or q.graph is None:
            return []
        return [f"the quest {q.graph.name or '(no name)'}"
                + (f" (project {self.project})" if self.project else "")]

    def save_unsaved(self):
        """Save everything: the quest saved as Save saves it; [what was not written]."""
        if not self.unsaved_work():
            return []
        if self.save_quest():
            return []
        return [f"the quest {self.quests.graph.name} was not saved: {self.quests.said}"]

    def discard_unsaved(self):
        self.quests.discard(ask=False)


def build(services, path, tab_id, opener=None, new=None):
    tab = QuestTab(services, path, tab_id, opener, new)
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.stop)
    return tab
