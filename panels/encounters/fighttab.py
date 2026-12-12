"""A Scripted fight tab: one spawn tree of the current project in a tab of the window's middle (step 6
of the window's rebuild, piece 1, and his answers of Dec 2 to step 6's list).

Encounters offers it as its middle part (`meta.py`, `core.panes.MIDDLE`): a double click on a top
generator in Explorer ▸ Scripted fights (`core/scriptedfights.py`) opens it as "Scripted fight:
<name>", or shows the tab already open on it (the shell finds it by `holds`); + New ▸ Scripted
fight… and File ▸ New's row open a new one, from an empty box or a saved encounter (the shell asks
which, `Frame.new_fight`; the saved encounters are today's small window until the Library, step 14).

**Today's page, not a new one.** A Scripted fight tab is an `EncountersPanel` made with a `tab_id`
(`view.py`) and shown as its Complex Encounter page alone (`build.py`, `canvas.py`, `scriptpane.py`,
`sqlpane.py`, `core/encounter/draft.py`): the same canvas of boxes (Open weenie, Signal, Remove,
+ Add on each), the same Add window and forms, the same draft, Write and questions. What a tab does
not do, the panel's `__init__` skips: it builds no Quest builder and no AoE Hot Spots Generators
page (`_Absent` answers for them), takes no hand-off, keeps no "last folders", and offers its File
and Edit rows, registers its unsaved work and lends its draft's WCIDs (`Projects.hold`) under its
own tab id, so several tabs may hold drafts over the same project at once. The tab reads the
folders of the project current when it opened and stays on them: the Project picker changing does
not change what a tab shows. The whole Encounters panel stays in the panel
list, unchanged, until every piece of it has moved.

**The middle**: a bar with "Place in the Landblock editor…", "Fit" and "Show loot"; under it the
line saying how many must be placed; then the canvas, the green Done / Cancel bar over it while a
signal is linked. The page's "Files" drawer is not shown (the page has no status line or project
label of its own since step 14): the last step in words is on the window's status bar (`tell_line`), what the draft would
write is the dock's, and the project is "Source:". "Open weenie" opens the weenie as a weenie tab
(the frame lends `weenie_opener`).

**The right pane** ("Inspector"): the headings Emote script (with "From the weenie" and
"Load .es…"), SQL and Inspector, for the box picked: the page's own two panes, and the Inspector
the panel's Details for that weenie (`describe`).

**The bottom dock**: "Files to write" while the draft holds a change (`files_offered`), a row a file
with What, File and Note (`files_columns`); the file picked there is SQL Preview's (`pick_file`), the
first until one is picked; a quest row double-clicked opens as a Quest row tab (the hand-off's
`send_open_quest`, the shell's; step 7, piece 4), any other row picks its box. Problems are the
placeholders still to make, a double click picking the box.

**From the Library**: a top generator of another project, or of a
folder a Scripted fight tab's File ▸ Open folder… read (Other folders ▸ Folders opened, `core/librarytree.py`),
opens as this tab read-only (`new["read_only"]`, the folders its tree is read from in `new["folders"]`): a
banner "Read-only: from <whose>", the boxes greyed with no buttons, nothing drafted (`build.py`'s
`read_only`), every edit, Write, Save, Open folder… and Place greyed, the Emote script and SQL panes not
editable, Source whose it is. Make project copy stands greyed on the banner: a scripted fight is many
files, and which of them a copy takes is his to say. A saved encounter from Templates ▸ Encounter templates
opens a new tab started from it (`new["from"]` with "saved"), as File ▸ New from a saved encounter… does.

**Saving**: nothing is written until "Write the files…" (the top bar's Save), after every file is
listed and he says yes; if another Scripted fight tab's draft holds changes to some of the same files,
the question names them first (`overlap_words`). Save as… (Ctrl+Shift+S) is "Save this encounter…",
asking its name with the tree's filled in. After a write the status bar says what was written and
where. Edit: Undo and Redo (200 steps, `core/encounter/draft.py`) and Discard changes….
"""
import os
import weakref

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from core import fileact, history
from core.encounter import canvas as cv
from core.encounter import draft as D
from core.fileact import FileRow
from core.problems import NOTE, Problem
from core.projects import norm

from .view import EncountersPanel

TITLE = "Scripted fight: {name}"
NEW_NAME = "new"
HEADING = "Scripted fight"
FILE_COLUMNS = ("What", "File", "Note")
INSPECTOR = "Inspector"
NOTHING = "Pick a box on the canvas: what it is shows here."
NEW_WORDS, EXPORT_WORDS = "New ▸", "Export ▸"
NEW_TIP = "New: a weenie, a scripted fight, an EmoteScript file or a project (+ New's rows)"
EXPORT_TIP = "Export ▸ has nothing in it yet: File ▸ Save this encounter… keeps the tree to make again"
UNDO_TIP, REDO_TIP = "Undo: take back the last change to the draft", "Redo: make the last change undone again"
NO_UNDO = "Nothing to undo: the draft is as it was started"
NO_REDO = "Nothing to redo"
DISCARD_TIP, NO_DISCARD = "Forget the draft; nothing has been written", "No draft to forget"
SPAWN_LOST = "{name}: that spawn is not in the tree as drawn now, so the nearest box is picked."
NOT_FOUND = ("{file} is not in a folder of the project \"{name}\" as read now: the canvas shows the empty box. "
             "Reload from disk reads the folders again.")
PLACEHOLDER = "Placeholder still to make"
NO_SQL = "{title}: the draft writes nothing yet. The SQL heading on the right shows the box picked."
QUEST_NOT_WRITTEN = ("{file} is not written yet: it opens as a Quest row tab once the draft is "
                     "written.")
BANNER = "Read-only: from {whose}"
MAKE_COPY = "Make project copy"
NO_COPY_TIP = ("Not offered yet: a scripted fight is many files (the generators, what they spawn, their events), "
               "and which of them a project copy takes is not decided")
READ_ONLY_TIP = "Read-only: this tree is from the Library"
OVERLAP = ("{other} (another Scripted fight tab) holds changes not written to {files}: writing here first means "
           "writing that tab's draft later goes over these files again.")

OPEN_TABS = weakref.WeakSet()        # every Scripted fight tab open: whose drafts overlap


class ScriptedFightTab(EncountersPanel):
    dock_changed = Signal()               # its problems, its files or its SQL may have changed (the bottom dock)
    files_columns = FILE_COLUMNS

    def __init__(self, services, path, tab_id, opener=None, new=None):
        services = services or {}
        new = dict(new or {})
        self.read_only = bool(new.get("read_only"))     # opened from the Library: nothing changes here
        self.whose = new.get("whose") or ""
        self.library_item = new.get("library") or ""
        super().__init__(services, tab_id=tab_id)
        self.services = services
        self.weenie_opener = None         # (path, base WCID): a weenie tab opened or shown; the frame lends it
        self.opener = opener
        self.builder.canvas.tips_of = self.box_tip      # each spawn box's one line of facts
        self.path = os.path.normpath(path) if path else ""
        self._spawn = None                # a spawn line's trail to pick once the tree is drawn (`show_spawn`)
        self._want = self.path            # the top generator to start the tree at, once the folders are read
        self.closed = False
        self.refused = ""
        self.file_at = None               # the row of Files to write picked (SQL Preview's file)
        self._was = (None, None)          # (modified, title) last told to the frame
        self._side = None
        p = self.projects.current_project() if self.projects is not None else None
        self.project = p.name if p is not None else ""
        # the panel's own chrome is not shown: the Complex Encounter page alone
        self.pages.setCurrentWidget(self.builder)
        b = self.builder
        for w in (b.buttons["files"], b.drawer):
            w.hide()
        b.pane_tabs.setParent(None)       # the right pane's now (`side`)
        self.inspector = QPlainTextEdit()
        self.inspector.setReadOnly(True)
        self.inspector.setPlaceholderText(NOTHING)
        b.pane_tabs.addTab(self.inspector, INSPECTOR)
        self.side_pages = b.pane_tabs     # the right pane's headings: a tool pane (Test levers) is lent one there
        b.canvas.picked.connect(lambda _k: self._inspect())
        self.banner = None
        if self.read_only:
            self._read_only_banner()
        self._build_rows()
        OPEN_TABS.add(self)
        history.claim_keys(self)
        unsaved = services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        fileact.offer(services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        self._say_source()
        start = new.get("start")
        if self.read_only:
            folders = [f for f in new.get("folders") or () if f]
            self._want = self.path = os.path.normpath(new.get("from") or "") if new.get("from") else ""
            b.blank = not self.path
            if folders:
                self._start_read(folders)
            return
        if start == "saved" and new.get("from"):
            self._saved_once(new["from"])
        if p is not None and p.folders:
            if start == "saved":
                QTimer.singleShot(0, lambda: b.start(saved=True))   # read first, then today's saved encounters' window
            else:
                self._start_read(list(p.folders))
                b.blank = not self.path           # a new one starts at the empty box (a read clears it)
        else:
            b.blank = True
            b.refresh_gate()
            if self.path:
                self.refused = NOT_FOUND.format(file=os.path.basename(self.path), name=self.project or "(none)")

    def _read_only_banner(self):
        """The banner over a tree from the Library, its Make project copy greyed with its tip; the boxes
        greyed with no buttons, and every row that would change something greyed (`build.py`)."""
        self.banner = QWidget()
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(6, 2, 6, 2)
        self.banner_words = QLabel(BANNER.format(whose=self.whose or "the Library"))
        row.addWidget(self.banner_words, 1)
        self.banner_copy = QPushButton(MAKE_COPY)
        self.banner_copy.setEnabled(False)
        self.banner_copy.setToolTip(NO_COPY_TIP)
        row.addWidget(self.banner_copy)
        self.layout().insertWidget(0, self.banner)
        canvas = self.builder.canvas
        canvas.grey = True
        canvas.buttons_of = lambda _box: ()
        self.builder._enable()

    def _saved_once(self, path):
        """A saved encounter from the Library's Templates: the first time the page asks which saved encounter
        to start from, it is this one, and today's question asks nothing (`build.py`'s `ask_saved`)."""
        b = self.builder
        asked = b.ask_saved

        def once(pos, picking=True):
            b.ask_saved = asked
            return os.path.normpath(path)
        b.ask_saved = once

    def open_to_place(self):
        """A landblock tab's "Load ▸ What Complex Encounter has open" (the shell's `open_encounter`, step 14):
        this tab's encounter as its page gives it, or why none."""
        return self.builder.open_to_place()

    def holds_library(self, item):
        """Whether this is the read-only tab the Library opened for that item ("file:fights|<path>")."""
        return bool(self.read_only and item and item == self.library_item)

    # ---- what the frame asks of a tab of one thing ---------------------------------------
    def holds(self, path):
        if not path or self.read_only:
            return False
        mine = [self.path]
        root = self.builder.root
        part = self.enc.part(root) if self.enc is not None and root is not None else None
        if part is not None and part.path:
            mine.append(part.path)
        return any(m and norm(m) == norm(path) for m in mine)

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_wcid(self):
        """The fight's top-level WCID, the tree's root (the tab bar shows it)."""
        root = self.builder.root
        return int(root) if root is not None and self.builder.tree is not None else None

    def tab_title(self):
        root = self.builder.root
        if root is not None and self.builder.tree is not None:
            name = self.name_of(root) or str(root)
        elif self.path:
            name = os.path.splitext(os.path.basename(self.path))[0]
        else:
            name = NEW_NAME
        return TITLE.format(name=name) + (f" ({self.whose})" if self.read_only and self.whose else "")

    def side(self):
        """The right pane: Emote script, SQL and Inspector, for the box picked."""
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            v.addWidget(self.builder.pane_tabs, 1)
        return self._side

    def let_go(self):
        """The tab closed: its Undo ended, its keys and its WCIDs let go, its reader stopped."""
        self.closed = True
        OPEN_TABS.discard(self)
        history.let_go(self)
        if self.projects is not None and hasattr(self.projects, "release"):
            self.projects.release(self.builder.hold_key)
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.stop()

    def choose_folder(self):
        """File ▸ Open folder…: refused on a tree from the Library (it stays on what it was opened with)."""
        if self.read_only:
            return self.say(READ_ONLY_TIP)
        return super().choose_folder()

    # ---- the tab stays on its project and its tree ---------------------------------------
    def _project_changed(self, what):
        """The Project picker changed: a tab shows the project it opened on."""
        return None

    def _done(self, enc):
        if self._want and self.sender() is self._live:
            got = next((w for w, part in enc.parts.items() if part.path and norm(part.path) == norm(self._want)), None)
            if got is None:
                self.builder.blank = True
                self.builder.root = None
                self.say(NOT_FOUND.format(file=os.path.basename(self._want), name=self.project))
            else:
                self.builder.root, self.builder.blank = got, False
            self._want = ""
        super()._done(enc)
        self.builder.canvas.fit()
        self._pick_spawn()

    def show_spawn(self, trail):
        """A double click on a spawn line under this generator in Explorer ▸ Scripted fights:
        the box that line stands for - its place in the tree, `trail` the index of each spawn down from the
        top, not the first box of its WCID - picked, in the Inspector and scrolled into view. A tab still
        reading does it when the read is done."""
        self._spawn = list(trail)
        self._pick_spawn()

    def _pick_spawn(self):
        b = self.builder
        if self._spawn is None or self._want or self._busy or b.tree is None or b.root is None:
            return None
        trail, self._spawn = self._spawn, None
        box, lost = b.tree.root, False
        for i in trail:
            kids = [c for c in box.children if c.link == cv.SPAWN and c.kind != cv.MORE]
            if i >= len(kids):                      # folded under its "+ N more": opened, drawn again
                if box.key in b.opened or not any(c.kind == cv.MORE for c in box.children):
                    lost = True
                    break
                b.opened.add(box.key)
                b.refresh()
                self._spawn = trail
                return self._pick_spawn()
            box = kids[i]
        b.canvas.pick(box.key)
        b.canvas.show_box(box.key)
        if lost:
            self.say(SPAWN_LOST.format(name=box.name or box.wcid))
        return box.key

    def say(self, text):
        super().say(text)
        self.tell_line(text)

    def tell_line(self, text):
        """The last step in words: the window's status bar, while this tab is the one shown."""
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed and self.isVisible():
            fm.say(self.tab_id, text)

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None and self.read_only:
            fm.set_source(self.tab_id, self.whose[:1].upper() + self.whose[1:])
        elif fm is not None:
            fm.set_source_project(self.tab_id, self.project)

    def builder_changed(self):
        """The page's buttons were set again (after every step, write, discard, read): the dock,
        the Inspector, and the frame told when Modified or the title changed."""
        if getattr(self, "closed", True) or not hasattr(self, "inspector"):
            return
        self._inspect()
        changes = len(self.builder.shown)
        if self.file_at is not None and self.file_at >= changes:
            self.file_at = None
        now = (bool(self.unsaved_work()), self.tab_title())
        if now != self._was:
            self._was = now
            fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def _inspect(self):
        box = self.builder.canvas.box()
        wcid = box.wcid if box is not None else None
        text = self.describe(wcid) if wcid is not None and self.enc is not None else ""
        if self.inspector.toPlainText() != text:
            self.inspector.setPlainText(text)

    # ---- the bottom dock -----------------------------------------------------------------
    def problems(self):
        """The placeholders still to make, a row each (the draft's, then those on disk)."""
        lst = self.builder.stubs_list
        return [Problem(NOTE, lst.item(i).text(), PLACEHOLDER, i) for i in range(lst.count())]

    def go_to_problem(self, where):
        lst = self.builder.stubs_list
        if not isinstance(where, int) or not 0 <= where < lst.count():
            return False
        self.builder._stub_picked(lst.item(where))
        return True

    def files_offered(self):
        return self.builder.draft_open()

    def files_to_write(self):
        """(rows of What, File, Note, why not): the draft's files, as the page's drawer lists them."""
        return [tuple(self.builder.files.rows[i]) for i in range(len(self.builder.shown))], ""

    def _picked_change(self):
        shown = self.builder.shown
        if not shown:
            return None
        if self.file_at is not None and 0 <= self.file_at < len(shown):
            return self.file_at
        box = self.builder.canvas.box()
        wcid = box.wcid if box is not None else None
        return next((i for i, c in enumerate(shown) if wcid is not None and c.wcid == wcid), 0)

    def pick_file(self, index):
        """A row of Files to write picked: SQL Preview shows its file."""
        if 0 <= index < len(self.builder.shown):
            self.file_at = index

    def open_file_row(self, index):
        """A row of Files to write double-clicked: a quest row as a Quest row tab (the hand-off's
        `send_open_quest`, step 7), any other row's box picked."""
        shown = self.builder.shown
        if not 0 <= index < len(shown):
            return False
        c = shown[index]
        if c.kind == D.QUEST:
            if not os.path.isfile(c.path):
                return self.say(QUEST_NOT_WRITTEN.format(file=os.path.basename(c.path))) and False
            h = self.handoff
            said = h.send_open_quest(c.path) if h is not None and hasattr(h, "send_open_quest") else ""
            self.say(said or f"Opened {os.path.basename(c.path)} as a Quest row tab.")
            return True
        if c.wcid is not None:
            return self.builder.pick(c.wcid)
        return False

    def sql_preview(self):
        """The SQL of the file picked in Files to write (the box picked's, else the first), or None
        while the draft writes nothing."""
        at = self._picked_change() if self.builder.draft_open() else None
        if at is not None and self.file_at is None:
            self.file_at = at
        return self.builder.shown[at].sql if at is not None else None

    @staticmethod
    def sql_none(title):
        return NO_SQL.format(title=title)

    # ---- File and Edit ---------------------------------------------------------------------
    def _build_rows(self):
        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.save_all_row = row("Save everything not saved", enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP, enabled=False)
        self.heading_row = row(HEADING, heading=True)

    def file_rows(self):
        """File on a Scripted fight tab, laid out as a landblock tab's: New ▸, Open folder…, Reload from
        disk, Save everything not saved, Export ▸; then under "Scripted fight", Write the files…
        (Ctrl+S, the top bar's Save), Save this encounter… (Ctrl+Shift+S), Save this encounter as a
        template…, New tree, New from a saved encounter…, Saved encounters… and the script's Save .es…."""
        b, pb = self.builder.buttons, self.buttons
        self.builder.file_rows()              # the page's own tips, as its rows stand now
        pb["again"].setEnabled(bool(self.folders))
        if self.read_only:                    # nothing written, and no other folder read into it
            for w in (pb["folder"], b["write"], self.builder.script.save_button):
                w.setEnabled(False)
                w.setToolTip(READ_ONLY_TIP)
        return [(self.new_row, "new"), (pb["folder"], "open"), (pb["again"], "reload"),
                (self.save_all_row, "save_all"), self.export_row, None, self.heading_row,
                (b["write"], "save"), (b["save"], "save_as"), b["template"], b["new"], b["fromsaved"],
                b["saved"], self.builder.script.save_button]

    def edit_rows(self):
        """Undo (Ctrl+Z) and Redo (Ctrl+Y), each tip saying what it does or that there is none, and
        Discard changes…."""
        b = self.builder.buttons
        b["undo"].setToolTip(UNDO_TIP if b["undo"].isEnabled() else NO_UNDO)
        b["redo"].setToolTip(REDO_TIP if b["redo"].isEnabled() else NO_REDO)
        b["discard"].setToolTip(DISCARD_TIP if b["discard"].isEnabled() else NO_DISCARD)
        return [(b["undo"], "undo"), (b["redo"], "redo"), None, b["discard"]]

    # ---- saving ------------------------------------------------------------------------------
    def unsaved_work(self):
        if getattr(self, "closed", True):
            return []
        return super().unsaved_work()

    def overlap_words(self, changes):
        """[sentence] for each other Scripted fight tab whose draft holds changes not written to some
        of the same files as `changes`."""
        mine = {norm(c.path): os.path.basename(c.path) for c in changes}
        out = []
        for other in list(OPEN_TABS):
            if other is self or other.closed or other.builder.draft is None or other.builder.draft.empty:
                continue
            same = sorted(mine[norm(c.path)] for c in other.builder.draft.changes() if norm(c.path) in mine)
            if same:
                out.append(OVERLAP.format(other=other.tab_title(), files=", ".join(same)))
        return out


def build(services, path, tab_id, opener=None, new=None):
    tab = ScriptedFightTab(services, path, tab_id, opener, new)
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.stop)
    return tab
