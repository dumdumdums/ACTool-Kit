"""A Scripted fight tab: one spawn tree of the current project in a tab of the window's middle (step 6
of the window's rebuild, piece 1, and his answers of Dec 2 to step 6's list).

Encounters offers it as its middle part (`meta.py`, `core.panes.MIDDLE`): a double click on a top
generator in Explorer ▸ Scripted fights (`core/scriptedfights.py`) opens it as "Scripted fight:
<name>", or shows the tab already open on it (the shell finds it by `holds`); + New ▸ Scripted
fight… and File ▸ New's row open a new one, from an empty box, a saved encounter or its parts (the
shell asks which, `Frame.new_fight`; the saved encounters are today's small window until the Library,
step 14). From its parts, the middle is the form of `fightform.py` until its "Next: look it
over" has run today's steps into the draft, or Cancel; then the boxes, as for an empty box.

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

**In order and As boxes** (piece 3): while the fight's steps can be worked out
(`core/encounter/fightsteps.py`, `qualifies`) two buttons sit at the top of the tab, "In order" (the
fight in the order it happens, `fightorder.py`, the other page of the same stack) and "As boxes" (the
middle below, unchanged). Neither writes anything. "Next: look it over" and a fight opened that
qualifies show "In order"; the choice is kept while the tab shows the same tree. On "As boxes" such a fight
has two ticks after the buttons, "Signals" and "Generators and coordinator (N hidden)" (piece 8, `fightboard.py`):
the steps as boxes in the fight's order with the generators folded behind them, and the fight's signals as
named arrows; ticked, the generators give today's tree itself. Neither writes anything.
A third button, "Try it in game" (piece 9, his drawing of Dec 18), shows the third page, `fighttry.py`: the lines to
type in game for this fight, worked out from its files; it writes nothing but its test-lever tick, a step of the draft.
The place reading coming back tells it (`place_read`), so its `/teleloc` follows the Landblock editor's saves.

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
`send_open_quest`, the shell's; step 7, piece 4), any other row picks its box. Problems are, as
warnings, each box's "Needs: …" flag, a part placed in another landblock than the rest (`fightstarts.spread`; its signals
would not arrive), and this fight's broken signals (one heard that nothing in the
project sends, one sent that nothing in the project hears: `core/encounter/fightsignals.py`), what the fight's creatures' whens get wrong that ACE will not say (piece 4, `fightorder.when_problems`;), then the placeholders still to make as notes; a double click picks the box. A broken signal does
not stop Save: its question says so again in one line (`signal_line`).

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
from core.encounter import fightcount as FCT
from core.encounter import fightfile as FF
from core.encounter import fightgroups as FG
from core.fileact import FileRow
from core.encounter import fightsignals as FS
from core.encounter import fightstarts as FSTART
from core.encounter import fightsteps as FST
from core.encounter import links as lk
from core.encounter import needs as NE
from core.encounter import unseen as U
from core.problems import NOTE, WARNING, Problem
from core.projects import norm

from .fightwhen import read_weenie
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
BOX = "box"                     # a problem's `where` at a box: (BOX, WCID), a double click picks it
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

FROM_FILE_NONE = "No fight made from a fight file."

IN_ORDER, AS_BOXES, TRY_IT = "In order", "As boxes", "Try it in game"
IN_ORDER_TIP = "The fight in the order it happens: worked out from the boxes, nothing written"
AS_BOXES_TIP = "Today's boxes, the tree of who spawns whom"
TRY_IT_TIP = "Lines to copy into the game for this fight, worked out from its files: the toolkit sends nothing"
ORDER, BOXES, TRY = "order", "boxes", "try"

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
        self.last_said = ""                # the last words on the line: what a step of From its parts refused with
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
        self._build_views()
        self.form = None                  # From its parts: the form in the middle until Next or Cancel (`fightform.py`)
        if start == "parts":
            from .fightform import FightForm
            self.form = FightForm(self)
            self.pages.addWidget(self.form)
            self.pages.setCurrentWidget(self.form)
        if start == "saved" and new.get("from"):
            self._saved_once(new["from"])
        self._from_file = start == "fightfile"   # From a fight file…: asked once the folders are read (`from_fight_file`)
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

    # ---- "In order" and "As boxes" (piece 3 of the scripted fight rebuild) --------------------
    def _build_views(self):
        """The two buttons at the top of the tab, shown only while the fight has steps
        (`fightsteps.qualifies`), and the "In order" page beside the boxes in the same stack
        (`fightorder.py`). Neither writes anything: switching shows the other page."""
        from .fightboard import FightBoxes
        from .fightorder import FightOrder
        from .fighttry import FightTry
        self.view = None                  # ORDER or BOXES once chosen for this tree; None until it qualifies
        self._view_root = None            # the tree's top box the view was chosen for
        self._boxes_fitted = set()        # the trees whose boxes have been shown once, fitted then (friction 14)
        self.views = QWidget()
        row = QHBoxLayout(self.views)
        row.setContentsMargins(6, 4, 6, 0)
        row.setSpacing(0)
        self.in_order_button = QPushButton(IN_ORDER)
        self.as_boxes_button = QPushButton(AS_BOXES)
        self.try_button = QPushButton(TRY_IT)
        for b, tip, which in ((self.in_order_button, IN_ORDER_TIP, ORDER), (self.as_boxes_button, AS_BOXES_TIP, BOXES),
                              (self.try_button, TRY_IT_TIP, TRY)):
            b.setCheckable(True)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, w=which: self.show_view(w))
            row.addWidget(b)
        self.order = None
        self.boxes_view = FightBoxes(self)    # "Signals" and "Generators and coordinator" (piece 8, `fightboard.py`)
        row.addSpacing(12)
        row.addWidget(self.boxes_view.row, 1)
        row.addStretch(0)                 # the free space when the ticks' row is hidden (In order, Try it in game): the buttons stay put
        self.views.hide()
        self.layout().insertWidget(1 if self.banner is not None else 0, self.views)
        self.file_line = QLabel()          # a fight file not trusted, and why (`fightfile.kept`)
        self.file_line.setWordWrap(True)
        self.file_line.setContentsMargins(6, 2, 6, 0)
        self.file_line.hide()
        self.layout().insertWidget(2 if self.banner is not None else 1, self.file_line)
        self._kept = (None, None)          # (key, (records, lines)): `kept_records` read once a reading of the folders
        self.order = FightOrder(self)
        self.pages.addWidget(self.order)
        self.trying = FightTry(self)          # piece 9: "Try it in game" (`fighttry.py`)
        self.pages.addWidget(self.trying)
        self.pages.currentChanged.connect(lambda _i: self._mark_view())

    def made_records(self):
        """Which template made each part: the draft's records while one is open (they start as the project's
        kept ones), else the project's kept ones (`kept_records`, read, never written)."""
        d = self.builder.draft
        if d is not None:
            return d.made_by
        return self.kept_records()

    def project_entry(self):
        P = self.projects
        return P.registry.get(self.project) if P is not None and self.project else None

    def kept_records(self):
        """This machine's records (`links.load_made`) with the project's fight files laid over them, the file winning
        while its weenies' SQL is what their files hold (`fightfile.kept`); a file not trusted is said on the tab's
        line. Read again only when the folders were read again or a fight file changed."""
        made = lk.load_made(self.project) if self.project else {}
        if self.read_only or getattr(self, "file_line", None) is None:
            return made
        project = self.project_entry()
        where = FF.folder(project)
        stamp = []
        try:
            for n in sorted(os.listdir(where)) if where else ():
                st = os.stat(os.path.join(where, n))
                stamp.append((n, st.st_mtime_ns, st.st_size))
        except OSError:
            pass
        key = (id(self.enc), tuple(stamp), repr(sorted(made.items())))
        if self._kept[0] != key:
            self._kept = (key, FF.kept(project, self.enc, made))
        merged, lines = self._kept[1]
        own = [text for root, text in lines if root is not None and root == self.builder.root]   # this fight's file only
        self.file_line.setText("\n".join(own))
        self.file_line.setVisible(bool(own))
        return dict(merged)

    def fight_file_change(self, d):
        """The fight file as one more file of the draft's write (`Draft.also`, `fightfile.change`)."""
        enc = d.applied()
        return FF.change(d, enc, d.start, self.project_entry(), self.builder.project_folders(),
                         stubs=self.builder.placeholder_wcids(enc))

    def from_fight_file(self, pick=None, name=""):
        """+ New ▸ Scripted fight… ▸ From a fight file…: the file, the new name and whether its test levers come with
        it asked (`ask_fight_file`), then the fight made in the draft (`build.new_from_fight_file`), "In order".
        `pick`, `name`: a starter picked and the name typed, from the form's "Start from" (`fightform.start_from`):
        made, the form gives way to the fight; asked and cancelled, the form stays as it was."""
        got = self.ask_fight_file(pick, name) if pick else self.ask_fight_file()
        if not got:
            return None if pick else self.say(FROM_FILE_NONE)
        path, name, levers = got
        try:
            kept = FF.load(path)
        except ValueError as err:
            return self.say(str(err))
        said = self.builder.new_from_fight_file(kept, name, levers)
        if said is None:
            return None
        if getattr(self, "form", None) is not None:
            self.form_done()
        self.builder.canvas.fit()
        self._sync_views()
        return said

    def ask_fight_file(self, pick=None, name=""):
        """(path, new name, with its test levers) or None: the window of `fightfilepick.py` (a suite answers here);
        `pick` picked and `name` filled in as it opens."""
        from .fightfilepick import ask
        return ask(self, FF.folder(self.project_entry()), pick, name)

    def landblock_now(self):
        """The fight's Where, from the builder's records (`fightstarts.where_of`), or None: Place opens it."""
        root = self.builder.root
        return FSTART.where_of(self.made_records(), root) if root is not None else None

    def ask_landblock(self):
        """"Change…" beside Where on "In order": the window that asks which landblock, with the form's words. The
        number, or None when cancelled. A suite replaces it."""
        from core.landblock import landblockpick
        p = self.projects.current_project() if self.projects is not None else None
        return landblockpick.ask(self, FSTART.own_landblocks(p), says=FSTART.PICK_SAYS)

    def where_problems(self):
        """[(words, wcid)]: each part of the fight placed in another landblock than the rest (`fightstarts.spread`)."""
        b = self.builder
        if b.root is None or not b.place.read_once:
            return []
        group, states, _why = b.place.state()
        if group is None or states is None:
            return []
        return [(words, w) for w, words in FSTART.spread(group.rows, states, b.root, self.landblock_now(),
                                                        lambda w: self._label(self.enc, w))]

    def qualifies(self):
        """Whether "In order" is offered: the fight's steps can be worked out (`fightsteps.qualifies`)."""
        b = self.builder
        if getattr(self, "order", None) is None or self.enc is None or b.root is None or b.tree is None:
            return False
        return FST.qualifies(self.enc, b.root, self.made_records())

    def show_view(self, which):
        """"In order", "As boxes" or "Try it in game": another page of the same stack. Writes nothing."""
        if getattr(self, "form", None) is not None:
            return False
        if which == ORDER and not (self.qualifies() and self.order.refresh()):
            which = BOXES
        if which == TRY and not (self.qualifies() and self.trying.refresh()):
            which = BOXES
        self.view = which
        self.pages.setCurrentWidget({ORDER: self.order, TRY: self.trying}.get(which, self.builder))
        if which == BOXES and self.builder.root not in self._boxes_fitted:
            self._boxes_fitted.add(self.builder.root)       # the first time a fight's boxes show: the whole tree in view
            self.builder.canvas.fit_soon = True             # (again as the page takes its size, until his own zoom)
            self.builder.canvas.fit()
        if which == BOXES and self.builder.canvas.picked_key is not None:
            self.builder.canvas.show_box(self.builder.canvas.picked_key)
        self._mark_view()
        return which

    def show_boxes(self, wcid=None, parent=None, row=None):
        """"As boxes" with that box picked (an "Added by hand" part, or "Show them")."""
        self.show_view(BOXES)
        if wcid is not None:
            self.builder.pick(wcid, parent, row)
            self._inspect()
        return True

    def order_act(self, name, wcid, parent=None, row=None):
        """A button of the picked step: the box picked on the canvas, then the box's own button by the same
        code path as on the boxes (`build.py`'s `_pressed`): "edit" (Open weenie), "counts" (How many…),
        "flag" (Fill in…). The view stays."""
        b = self.builder
        if not b.pick(wcid, parent, row):
            return False
        b._pressed(name, b.canvas.picked_key)
        return True

    def _sync_views(self):
        """After the page changed: the buttons shown while the fight qualifies, the view chosen once (In order
        when it qualifies), and the steps worked out again while they show."""
        if getattr(self, "form", None) is not None or self.read_only or not hasattr(self, "views"):
            return
        if self.builder.root != self._view_root:       # another tree: its view is chosen afresh
            self.view, self._view_root = None, self.builder.root
        ok = self.qualifies()
        self.views.setVisible(ok)
        self.boxes_view.sync()
        if not ok:
            if self.pages.currentWidget() in (self.order, self.trying):
                self.pages.setCurrentWidget(self.builder)
            return
        if self.view is None:
            self.show_view(ORDER)
        elif self.pages.currentWidget() is self.order:
            self.order.refresh()
        elif self.pages.currentWidget() is self.trying:
            self.trying.refresh()

    def place_read(self):
        """What stands was read again: "Try it in game", while shown, takes the holder's spot from it, and Problems
        says again which parts stand in another landblock (`where_problems`)."""
        if getattr(self, "trying", None) is not None and self.pages.currentWidget() is self.trying:
            self.trying.refresh()
        if not getattr(self, "closed", True):
            self.dock_changed.emit()

    def _mark_view(self):
        on = self.pages.currentWidget() is self.order
        self.in_order_button.setChecked(on)
        self.as_boxes_button.setChecked(not on and self.pages.currentWidget() is self.builder)
        self.try_button.setChecked(self.pages.currentWidget() is self.trying)
        self.boxes_view.row.setVisible(self.as_boxes_button.isChecked())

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
        if getattr(self, "_from_file", False):
            self._from_file = False
            QTimer.singleShot(0, self.from_fight_file)
        if getattr(self, "form", None) is not None:      # what is Base ACE's, and whether the event has a file, are known now
            self.form.refresh()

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
        if box.key not in b.canvas.items_by_key and b.reveal is not None:
            b.reveal()                              # folded behind its step: every box drawn (`fightboard.py`)
        b.canvas.pick(box.key)
        b.canvas.show_box(box.key)
        if lost:
            self.say(SPAWN_LOST.format(name=box.name or box.wcid))
        return box.key

    def say(self, text):
        self.last_said = text
        super().say(text)
        self.tell_line(text)

    def form_done(self, made=False):
        """From its parts: the form gives way to the boxes, the fight drawn and fitted when it was made."""
        form, self.form = self.form, None
        self.pages.setCurrentWidget(self.builder)
        if form is not None:
            form.hide()
        if made:
            self.builder.canvas.fit()
        self._sync_views()                # "Next: look it over" opens the fight in order (it qualifies)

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
        self._sync_views()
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
        """Warnings first: each box's "Needs: …" flag in its own words, then this fight's broken
        signals, looked for across the whole project (`fightsignals.broken`), each at its box; a line no player sees, said by a weenie of the draft hidden with Visibility
        (`unseen.unseen`); then the placeholders still to make, a row each (the draft's, then those on disk)."""
        b, d = self.builder, self.builder.draft
        enc = self.enc                   # the folders' reading, the draft laid over it while one is open
        out = [Problem(WARNING, f.words, d.label(f.wcid), (BOX, f.wcid)) for f in NE.flags(d).values()]
        out += [Problem(WARNING, words, self._label(enc, wcid), (BOX, wcid))
                for _n, _sent, wcid, words in FS.broken(enc, b.root)]
        order = getattr(self, "order", None)
        if order is not None and self.qualifies():          # what the creatures' whens get wrong (piece 4)
            out += [Problem(WARNING, words, self._label(enc, wcid), (BOX, wcid)) for words, wcid in order.when_problems()]
        out += [Problem(WARNING, words, d.label(wcid), (BOX, wcid)) for wcid, words in U.unseen(d)]
        out += [Problem(WARNING, words, self._label(enc, wcid), (BOX, wcid)) for words, wcid in self.where_problems()]
        out += [Problem(WARNING, words, self._label(enc, wcid), (BOX, wcid))             # a group taken out by hand (K213)
                for _k, _letters, wcid, words in FG.missing(self.made_records(), self._weenie_there)]
        out += [Problem(WARNING, words, self._label(enc, wcid), (BOX, wcid))             # a group not counted
                for wcid, words in FCT.lacking(self.made_records(), b.root, self._weenie_there,
                                               lambda w: self._label(enc, w))]
        proj = self.project_entry()                                                    # a fight file Upload would not send (K214)
        out += [Problem(WARNING, FF.outside_words(proj, c.path), os.path.basename(c.path))
                for c in b.shown if c.kind == D.FIGHT and FF.outside_root(proj, c.path)]
        self.kept_records()
        out += [Problem(WARNING, text, "Fights") for _root, text in (self._kept[1] or ((), ()))[1]]   # every stale fight file
        lst = b.stubs_list
        return out + [Problem(NOTE, lst.item(i).text(), PLACEHOLDER, i) for i in range(lst.count())]

    def _weenie_there(self, wcid):
        """The weenie as the draft has it, else its file (`fightwhen.read_weenie`), or None."""
        return read_weenie(self.builder.draft, self.enc, wcid)

    @staticmethod
    def _label(enc, wcid):
        p = enc.part(wcid) if enc is not None else None
        return f"{wcid} {p.name}" if p is not None and p.name else str(wcid)

    def signal_line(self):
        """The one line Save's question adds while this fight has broken signals, or "": they do not
        stop the write."""
        return FS.save_line(FS.broken(self.enc, self.builder.root))

    def go_to_problem(self, where):
        if isinstance(where, tuple) and len(where) == 2 and where[0] == BOX:
            return self.builder.pick(where[1])
        lst = self.builder.stubs_list
        if not isinstance(where, int) or not 0 <= where < lst.count():
            return False
        self.builder._stub_picked(lst.item(where))
        return True

    def files_offered(self):
        return self.builder.draft_open()

    def files_to_write(self):
        """(rows of What, File, Note, why not): the draft's files, as the page's drawer lists them."""
        return [tuple(r) for r in self.builder.files.rows], ""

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
