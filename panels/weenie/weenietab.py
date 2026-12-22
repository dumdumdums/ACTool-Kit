"""A weenie tab: one weenie in a tab of the window's middle (step 2 of the window's
rebuild, piece 1; his "go", Dec 1).

The Weenie panel offers it as its middle part (`meta.py`, `core.panes.MIDDLE`): a double
click on a weenie in Explorer ▸ Weenies, or File ▸ "Open a file…" on a weenie tab, opens
one, named for the weenie; opening one already open switches to its tab (the shell finds
it by `holds`). The shell imports this module the first time a weenie tab is opened, as
it imports a panel the first time it is opened.

**Today's widgets, not new ones.** A weenie tab is a `WeeniePanel` made with a `tab_id`
(`view.py`): the same identity fields, the same property tables in tabs by type (Int,
Int64, Bool… SQL, Look), the same Generator, Emotes and row tabs, the same Save, Save
as…, drafts, questions and checks. Since step 14 there is no whole panel and no list beside
it: a tab takes none of the hand-offs at once (`claim_round_trip` takes the four that come
back when its Edit appearance or Edit Icon is pressed), and offers its File and Edit rows and
registers its unsaved work under its own tab id, so its × asks the frame's single-tab
question about it alone. A tab's File ▸ New ▸ is the window's + New menu (piece 4).

**A new weenie** (piece 4, his "go", Dec 2): the New weenie window (`core/weenie/
newweenie.py`, the shell's) answers what to start from, the WCID, the name and the kind's
folder, and the shell opens a weenie tab with that answer (`new`). The tab reads what to start
from - a template, one of Base ACE's or a weenie's file (Duplicate) - here and now, with no
file of its own, gives it the name and its class name, and writes it with today's Save as…
(`save_as(direct=True, answer=…)`): into the current project's folder for that kind, under
that WCID, asked first only when a file is already there; the WCID question is not asked
twice when the window asked it with the same problems (`_pre_gate`). A tab that could not make
it is refused, the shell saying why. Edit ▸ Duplicate and Edit ▸ Rename… ask the shell for its
windows through the hand-off (`send_new_weenie_window`, `send_rename_weenie`); a renamed
weenie's tab reads its new file (`moved_to`).

What a tab adds: the property tabs' bar in bold, so it stands out; the weenie's
icon beside its name (the Icon, DID 8, through the panel's own `IconPictures`); the right
pane's part, the weenie's Inspector (`inspector.py`, the notes' "Decided", passes 1 and 2): its
icon (the underlay, Icon and overlay stacked, `core.iconstack.overlay_all`, no glow) beside
its name, the look in 3D (`core.look3d.LookView`, following the weenie as the Look tab does),
an item's or a creature's rows (`core.weenie.inspectrows`, worked out on the window's thread
whenever the weenie is shown, read again or edited, `_inspect`; what a creature's need from
the dat, its vital table and its Setup's Height, asked of the look worker's thread and kept a
dat, `_dat_facts`), and at the pane's foot "Edit
appearance" and "Edit Icon", moved there from the foot of Properties ("Lay out spawns" stays
there); "Source:" on the top bar, saying where the weenie comes from
(`core.filemenu.set_source`); and after every save one line on the window's status bar naming
the file and its folder. Beside the Inspector, the heading
References (step 7, piece 3): what the weenie names and what in the project names it (`references.py`,
`core/references.py`).

File and Edit on a tab are laid out as the design says (`file_rows`, `edit_rows`, and
`core/filemenu.py`'s note on a panel's own layout): File's fixed rows - New \u25b8, Open a file\u2026,
Reload from disk, Save, Save as\u2026, Save as template\u2026, Save everything not saved, Export \u25b8 -
then, under a small heading "Weenie", the weenie's own rows (today only the Emotes tab's
Save .es\u2026); Edit's - Undo, Redo, Duplicate, Delete, Rename\u2026, Discard changes\u2026. A fixed row
is today's row where today's panel does that job (Open, Reload, Save, Save as, Save as
template, Discard changes, and Duplicate as Save as\u2026, which writes a copy); one with nothing
behind it is greyed, its tip saying when it comes or where the job is done today. New ▸ is
the window's + New menu (piece 4), and Duplicate and Rename… open the shell's windows.
Undo and Redo (piece 5) are the tab's own history, `undo.py` (the `Undoing` mixed in here):
every change in the tab a step, lit only when there is one, the tip naming it, with Ctrl+Z
and Ctrl+Y (Ctrl+Shift+Z too) bound to them and kept from the tab's text boxes.

The bottom dock (piece 2, `core/dock.py`): a tab answers `problems()` - what the toolkit
already says of the weenie, gathered by `core/weenie/problems.py` - and `sql_preview()`,
what Save writes, by Save's own writer (`self.writer.write`, as `_put_file` and the SQL tab
call it), so the two can never differ; `go_to_problem` shows the property's tab with its
row picked, the Generator tab with its row, or the Emotes tab. `dock_changed` is said after
every edit (`_touch`) and whenever the tabs are filled again (opened, read again, the SQL
tab's text applied, a draft back), and the frame asks again a moment later.

The Emotes tab's two views (piece 3, his "go", Dec 2): a switch at its head reads "Script"
and "Outline" (`scripttab.py`, `add_outline`); the tab opens on Script. Outline is the
advanced emote editor's outline (`core.emoteoutline.EmoteOutline`, moved into core so a
weenie tab may show it) over this tab's own weenie: each edit there is put on the weenie
at once and marks it changed, the script written again from it; an edit in the script
that reads is on the weenie as it is typed. One weenie, one unsaved state, one Save:
"Advanced editor…" and "Save its emotes" are not on a weenie tab. Outline is shown again
from the weenie whenever the emotes were replaced elsewhere (the script, the SQL tab, a
reload); it is not shown while the script has lines that do not read, which the bottom
dock's Problems list (`problems`), a double click going to that line in Script.

The Quest builder's NPC box and the Quests/Events SQL Editor send a weenie here to be
opened on Outline (`core.handoff.send_outline`; the shell opens its tab, `show_outline`).
One of Base ACE's not in the project opens as a tab with no file (`base`): "Source:" says
it is Base ACE's and that Save writes it into the current project under the same WCID,
and Save does that (`_save_base`), asking only if a file is already there.
One of Base ACE's opened from the Library (step 13, piece 1; `show_library`, the shell's
`library_sent`) is the same tab held read-only: a banner "Read-only: from Base ACE" with "Make project
copy", nothing editable, Save greyed with its tip saying why, a look or a table offered to the open
weenies refused; Make project copy (`make_project_copy`) is `_save_base` - the current project's
weenies folder, the same WCID and name - after which the tab is an ordinary one, editable.
A file from the Library's Other projects, Other folders or Templates (pieces 3 to 5; `show_library(whose=…)`)
is held read-only the same way once read, under "Read-only: from <whose>": Make project copy is Save as…'s
own question (`_copy_file`: the kind and a WCID, the current project's next free offered) written straight
into the kind's folder; a template's banner has Edit this template too (`edit_template`: the template's own
file unlocked here). Such a tab is never the Explorer's tab of its file (`holds`), only the Library's
(`holds_library`).

**A weenie not saved, handed over**: the hand-off's Outline with text (`core.handoff.send_outline`; the shell's
`open_draft_tab`) makes a tab on that SQL over the file it would be saved as (`draft`, `_open_draft`), which
need not exist yet: the weenie shown on its Emotes tab's Outline, marked Modified, nothing written. Its Save
is the ordinary Save into that file; its crash copy is kept under that file's path, with no file stamp
(`core/weenie/drafts.py`'s `source` None), which the window's "Open them" at the next start opens the same
way. While the file is not there, Reload from disk, Duplicate and Rename… are greyed and Discard changes…
closes the weenie (there is no file to go back to). A tab already holding the file takes the text only with
no changes of its own (`take_draft`).

Kept apart from another tab holding the same file: `holding.py`.
"""
import copy
import os
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from shiboken6 import isValid

from core import freshview
from core import places as places_mod
from core import projectfolders as PF
from core.emoteoutline import EmoteOutline
from core.fileact import FileRow
from core.look3d import LookView, shared as look_service
from core.pathsay import said as path_said
from core.problems import ERROR, WARNING, Problem, in_order
from core.projects import norm
from core.iconstack import overlay_all
from core.weenie.identity import filename_for, suggest_class_name, trim_name
from core.weenie import backslash
from core.weenie import inspectrows as IR
from core.weenie.inspectrows import rows_of
from core.weenie.problems import of_weenie
from core.weenie.drafts import stamp
from core.weenie.sqlread import SqlParseError, parse

from core import history
from . import holding
from .common import DID_TABLE, NO_WEENIE, STRING_TABLE, TEMPLATE_TYPE
from .scripttab import OUTLINE_VIEW, SCRIPT_VIEW
from .batchheads import BatchHeadings
from .genheads import GenHeadings
from .iconheads import EXPORT_TIP as ICON_EXPORT_TIP, IconHeadings
from .inspector import ICON_SHOWN, WeenieInspector
from .npcheads import NpcHeadings
from .references import RefHeadings
from .undo import Undoing
from .view import WeeniePanel
from .weeniepicker import WeeniePicker

# Edit appearance and Edit Icon at the Inspector's foot: bigger, brighter and easier to see than a
# plain button. Built from the palette, so Light and Night both
# get their own accent; the greyed state stays plain.
FOOT_BUTTON_SHEET = (
    "QPushButton { font-size: 11pt; font-weight: bold; min-height: 30px; padding: 6px 14px; "
    "border: 2px solid palette(highlight); border-radius: 5px; "
    "background-color: palette(highlight); color: palette(highlighted-text); } "
    "QPushButton:hover { background-color: palette(link); border-color: palette(link); } "
    "QPushButton:disabled { font-weight: normal; border: 1px solid palette(mid); "
    "background-color: palette(button); color: palette(mid); }")

ICON_TYPE = 8                         # PropertyDataId Icon
ICON_SIZE = 32
# two files holding one WCID, a warning in the dock's Problems (step 14, his item 10; the old list's words)
SHARED_WCID = "WCID {wcid} is also in {file} (project {project})"
SHARED_WCID_PLACE = "WCID"
# the Inspector's icon, bottom to top: IconUnderlay, Icon, IconOverlay (core/dat/iconlayers.py;
# the secondary overlay ACE never sends)
ICON_LAYERS = (52, ICON_TYPE, 50)
ICON_WORDS = {52: "Underlay", ICON_TYPE: "Icon", 50: "Overlay"}
# File and Edit on a weenie tab, laid out as the design says: the fixed rows
# in order, a row with nothing behind it yet greyed with a tip saying why or when
HEADING = "Weenie"
NEW_WORDS, EXPORT_WORDS = "New \u25b8", "Export \u25b8"
NEW_TIP = "New: a weenie from a template or a Base ACE weenie (the New weenie window), or a project"
ICON_SAVE_TIP = "Put the Icon Editor's layers on this weenie, then write it into its file"
NPC_EXPORT_TIP = "Export: the NPC's 3D view as a PNG (and the Icon Editor's PNGs while it is shown)"
EXPORT_TIP = ("Export \u25b8 has nothing in it yet: File \u25b8 Save weenie as\u2026 writes a copy of the "
              "weenie into a file you choose")
DUPLICATE_WORDS, DELETE_WORDS, RENAME_WORDS = "Duplicate", "Delete", "Rename\u2026"
DUPLICATE_TIP = "The New weenie window, starting from this weenie: a new WCID and name, into the current project"
DUPLICATE_NO_FILE = "Duplicate starts from a weenie's file: save this one first"
DELETE_TIP = "Delete is in the Explorer: right-click this weenie there, Delete, moves its file to the bin"
RENAME_TIP = "A new name and a new WCID for this weenie and its file, and the references to its old WCID"
RENAME_NO_FILE = "Rename\u2026 renames a weenie's file: save this one first"
RENAME_UNSAVED = "Rename\u2026 waits for this weenie's changes: save them, or Edit \u25b8 Discard changes\u2026, first"
NEW_NO_PROJECT = "Not made: pick a project in the Project menu first; the new weenie goes into its folder"
NEW_NO_FOLDER = "Not made: project {name} has no folder yet: assign one on the Project tab"
NEW_NOT_READ = "Not made: what to start from could not be read: {why}"
SAVED = "Saved {file} in {folder}{es}."
READING_TITLE = "Reading {file}…"
STILL_READ = "{file} is still being read: its problems are listed here once it is open."
NOT_READ = "{file} is not open, so nothing in it was looked at."
# a weenie not saved, handed over: `_open_draft`, `take_draft`
DRAFT_SAID = "Not saved: handed over unsaved. Save writes {file} in {folder}"
DRAFT_UNREAD = "{file} could not be opened: the weenie handed over does not read ({why})"
DRAFT_BUSY = ("Not opened: {file} is open in a weenie tab with changes not saved. Save or discard them there "
              "first, then try again")
NOT_WRITTEN = "{file} is not written yet: Save writes it"
DISCARD_UNWRITTEN = "Throw away {what}? It was handed over unsaved and its file is not written, so nothing is kept."
HEADING_FRESH = "New Generator"       # a new generator's tab, in no file yet, with no name (`genheads.py`)
# the Emotes tab's Outline (piece 3; the words mine)
SCRIPT_LINE = "Emotes script, line {line}"
SQL_LINE, SQL_TAB = "SQL tab, line {line}", "SQL tab"
NOT_OUTLINE = ("The script has {n} line{s} that {do} not read (Problems lists them): the Outline shows the weenie's "
               "emotes, so fix {them} first, or press \"From weenie\" to put back what the weenie holds")
ON_OUTLINE = "{title}: its emotes on Outline."
OUTLINE_SOON = "{title}: its emotes show on Outline once it is read."
SOURCE_BASE = "Base ACE"
BASE_NO_PROJECT = ("Not saved: Base ACE's {wcid} is saved into the current project under the same WCID: pick a project "
                   "in the Project menu first")
BASE_NO_FOLDER = "Not saved: project {name} has no folder yet: assign one on the Project tab"
BASE_SAVE_TIP = "Write Base ACE's {wcid} into project {name}, same WCID: once imported it replaces Base ACE's"
# one of Base ACE's opened from the Library (step 13, piece 1; his "go", Dec 4): read-only until copied
LIBRARY_BANNER = "Read-only: from Base ACE"
MAKE_COPY = "Make project copy"
MAKE_COPY_TIP = ("Write Base ACE's {wcid} into project {name}'s weenies folder under the project's next free WCID "
                 "for its kind, its class name made from that WCID and its name (the same WCID where the project has "
                 "no range or no free number left), then edit it there")
MAKE_COPY_NO_PROJECT = "Pick a project in the Project menu first: a project copy is written into its weenies folder"
LIBRARY_SAVE = "Read-only: from Base ACE. Make project copy first"
LIBRARY_LOOK = "Base ACE's {wcid} is read-only here: Make project copy first"
# a file from the Library's Other projects, Other folders or Templates (step 13, pieces 3 to 5)
FILE_BANNER = "Read-only: from {whose}"
FILE_COPY_TIP = ("Copy it into project {name}: you are asked its kind and a WCID, the project's next free one "
                 "offered (its own number is {whose}'s). The file it came from is not changed")
FILE_SAVE = "Read-only: from {whose}. Make project copy first"
FILE_LOOK = "This weenie is {whose}'s and read-only here: Make project copy first"
EDIT_TEMPLATE = "Edit this template"
EDIT_TEMPLATE_TIP = ("Open the template's own file to edit it here: Save then writes the template in your "
                     "templates folder")


class WeenieTab(WeeniePanel, Undoing, NpcHeadings, GenHeadings, IconHeadings, BatchHeadings, RefHeadings):
    dock_changed = Signal()               # its problems or its SQL may have changed (the bottom dock)
    side_heading_changed = Signal()       # the right pane's title follows the heading shown (`iconheads.py`)
    # "Put on this weenie" on the Icon Editor heading (`iconheads.py`): the tab's own words
    ICON_SET_WORDS = "{words} put on {who} - not saved."
    inspector = None                      # the right pane's Inspector, once the pane is made (`side`)
    library = False                       # opened from the Library, read-only (`show_library`)
    handed = False                        # a weenie not saved, handed over (`_open_draft`, item 33)
    lib_banner = None
    lib_whose = ""                        # a file's from the Library: whose it is ("project MyProject", "Templates")
    library_item = ""                     # and its Library item ("file:weenies|<path>")
    lib_template = False                  # and it is one of the templates'
    _lib_pending = None                   # (whose, item) asked while the file was still being read
    _copy_heard = False                   # `_sync_copy` told of the projects (`show_library`)
    inspect_ms = None                     # the last working-out of its rows, in ms (the suite reads it)
    facts_ms = None                       # the window thread's part of asking the dat for them, in ms (likewise)

    def __init__(self, services, path, tab_id, opener=None, base=None, new=None, fresh=None, draft=None):
        super().__init__(services, tab_id=tab_id)
        self.opener = opener              # (path): the shell opens that file's tab, or shows it
        self.closed = False
        self._overtaken = None
        self.base_wcid = int(base) if base is not None and not path else None    # one of Base ACE's, no file yet
        self.library = False              # opened from the Library: read-only until Make project copy
        self.lib_banner = None
        self._first = os.path.normpath(path) if path else ""
        self._side = None
        self._want_outline = False
        self.places.listen(self._dat_changed)     # the Inspector's vitals and height follow the dat (`_dat_facts`)
        # the Emotes tab: Script and Outline over this one weenie (piece 3)
        self.outline = EmoteOutline(self.lookups, self.projects, confirm=lambda t, x: self.confirm(t, x),
                                    choose_item=lambda title: self.choose_item(title), unsaved=lambda: bool(self.dirty))
        self.outline.history_rows = lambda: [(r, role) for r, role in zip(self._history_rows(), ("undo", "redo"))]
        self.outline.edited.connect(self._outline_edited)
        self.scripttab.add_outline(self.outline, self._may_show_view)
        self.scripttab.edit.edited.connect(self.dock_changed.emit)      # its lines that do not read: Problems
        self.sqltab.rebuild.clicked.connect(self.dock_changed.emit)     # "From weenie" drops text that did not read
        self.tabs.currentChanged.connect(lambda _i: self._sync_outline())
        f = self.tabs.tabBar().font()
        f.setBold(True)
        self.tabs.tabBar().setFont(f)     # the property tabs' bar stands out
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(ICON_SIZE, ICON_SIZE)
        self.icon_label.setAlignment(Qt.AlignCenter)
        lay = self.header.parentWidget().layout()
        at = lay.indexOf(self.header)
        lay.removeWidget(self.header)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.icon_label)
        rl.addWidget(self.header, 1)
        lay.insertWidget(at, row)
        self.pictures.changed.connect(lambda _oid: self._show_icon())
        # Ctrl+Z and Ctrl+Y anywhere in the tab are its Undo and Redo: the
        # boxes whose own undo would compete have it off (piece 5, `undo.py`)
        history.claim_keys(self)
        self.scripttab.editor.setUndoRedoEnabled(False)
        self.sqltab.editor.setUndoRedoEnabled(False)
        self.history_start()
        if fresh is not None:                 # Tools ▸ Relative placement generator: a new one, no file yet
            self.base_wcid = None
            self.refused = self.gen_fresh()
            return
        if new is not None:
            self.base_wcid = None
            self.refused = self._make_new(new)
            return
        if self.base_wcid is not None:
            self.refused = self._open_base(self.base_wcid)
            return
        if draft is not None:                 # a weenie not saved, handed over (item 33)
            self.refused = holding.refusal(self, self._first) or self._open_draft(draft)
            return
        # open with changes not saved in another tab: the shell says so and makes no tab
        self.refused = holding.refusal(self, self._first)
        if not self.refused:
            self.read_file(self._first)

    # ---- what the frame asks of it -----------------------------------------------
    def holds(self, path):
        """Whether this tab holds that file (as opened, or as saved since); not while it is a file shown
        read-only from the Library (`holds_library`): the file opened from the Explorer is a tab of its own."""
        if self.library and self.lib_whose:
            return False
        mine = self.path or self._first
        return bool(path) and bool(mine) and norm(mine) == norm(path)

    def holds_base(self, wcid):
        """Whether this tab holds Base ACE's `wcid`, not yet saved into the project."""
        return self.base_wcid is not None and not self.path and wcid is not None and int(wcid) == self.base_wcid

    def _file_said(self):
        return os.path.basename(self._first) or str(self.base_wcid or "")

    def tab_title(self):
        w = self.weenie
        if self.fresh and w is not None and not self.path:
            return w.name or HEADING_FRESH
        if w is None:
            return READING_TITLE.format(file=self._file_said())
        return f"{w.class_id} {w.name or ''}".strip()

    def tab_wcid(self):
        """The WCID the top bar's tab shows (the frame adds it when the title lacks it)."""
        w = self.weenie
        return (w.class_id if w is not None else self.base_wcid) or None

    def side(self):
        """The right pane's part for this weenie: its Inspector, with Edit appearance and Edit
        Icon at the pane's foot, and References beside it (`references.py`, step 7)."""
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            self.preview = LookView(self.places, None)
            self.preview.setMinimumHeight(120)
            self.inspector = WeenieInspector(self.preview)
            self.inspector.shown.connect(self._inspect)     # what it needs from the dat, asked once it is seen
            self._preview_head = self.inspector.head
            foot_box = QWidget()
            foot = QHBoxLayout(foot_box)      # Edit appearance and Edit Icon, moved here from the foot of Properties
            foot.setContentsMargins(0, 0, 0, 0)
            for b in (self.on_body, self.edit_icon):
                b.setObjectName("inspectorfoot")      # bigger, brighter, easier to see
                b.setStyleSheet(FOOT_BUTTON_SHEET)
                foot.addWidget(b, 1)
            v.addWidget(self.refs_build(self.inspector, foot_box), 1)    # Inspector and References (`references.py`)
            v.addWidget(foot_box)
            self.on_body.show()
            self.edit_icon.show()
            self._follow_look()
            self._inspect()
            self._show_icon()
            if self.npc is not None:
                self._npc_side()              # a saved NPC's Preview and Roll in its place
            self._gen_side()                  # a generator's heading's pane while it is shown (`genheads.py`)
            self._icon_side()                 # the Icon Editor's Layers and Details while it is shown (`iconheads.py`)
        return self._side

    def side_add(self, part, stretch=1):
        """A companion's part of the right pane (a saved NPC's, a generator heading's): above
        the foot's Edit appearance and Edit Icon, which stay in sight."""
        lay = self._side.layout()
        lay.insertWidget(lay.count() - 1, part, stretch)

    def _inspect(self):
        """The Inspector's rows from the weenie as it is now, unsaved edits and all: worked
        out here, on the window's thread, and drawn again only where they changed. A
        creature's vitals and physics height want the dat: what it gave is passed in with the
        lookups (`_dat_facts`), asked of the look worker's thread when not yet had."""
        if self.inspector is None:
            return
        t0 = time.perf_counter()
        facts = self._dat_facts()
        t1 = time.perf_counter()
        rows = rows_of(self.weenie, facts)
        self.facts_ms = (t1 - t0) * 1000.0
        self.inspect_ms = (time.perf_counter() - t1) * 1000.0
        self.inspector.show_rows(rows)
        self.refs_fill()                      # This weenie names follows the same edits, while shown

    def _dat_facts(self):
        """The lookups with the dat's vital formulas and the Setup's Height (`IR.Lookups`).
        Nothing is read here: what is not had yet is asked of the look worker (core.look3d,
        `ask_facts`, its own thread and its own open dat) and the rows are worked out again
        when it answers (`_facts_came`). Only a creature's Inspector asks, and only while it is
        shown (`WeenieInspector.shown` asks again when it is), as the 3D view asks only while
        shown: a tab never seen - a saved NPC's, whose own Preview stands in its place - starts
        no worker. An item asks nothing and reads no place. The dat's path is read from the
        Folders menu once and again only when it changes (`_dat_changed`): reading it looks at the
        disk, about half a millisecond on every edit otherwise."""
        if IR.kind_of(self.weenie) != IR.CREATURE:
            return IR.Lookups(self.lookups)
        if getattr(self, "_dat_key", None) is None:
            self._dat_key = (self.places.get(places_mod.DAT) or "", self.places.get(places_mod.HIGHDAT) or "")
        dat, high = self._dat_key
        if (dat, high) != getattr(self, "_facts_for", None):
            self._facts_for = (dat, high)
            self._facts_vitals, self._facts_from, self._facts_setups = None, IR.READING, {}
            self._facts_asked, self._facts_pending = set(), set()
        if not dat:
            return IR.Lookups(self.lookups, None, IR.NO_DAT)
        if self.inspector.isVisible():
            sid = next((r.get("value") for r in self.weenie.rows(DID_TABLE) if r.get("type") == 1), None) or 0
            if sid not in self._facts_asked:
                self._facts_asked.add(sid)
                svc = look_service()
                if not getattr(self, "_facts_wired", False):
                    svc.facts_answered.connect(self._facts_came)
                    self._facts_wired = True
                self._facts_pending.add(svc.ask_facts({"dat": dat, "high": high, "setup": sid}))
        return IR.Lookups(self.lookups, self._facts_vitals, self._facts_from, self._facts_setups)

    def _facts_came(self, got):
        """The look worker's answer (`LookWorker.dat_facts`): kept for this dat, and the rows
        worked out again. Another tab's, or one asked of a dat no longer set, is dropped."""
        if not isValid(self) or self.closed or got.get("number") not in getattr(self, "_facts_pending", ()):
            return
        self._facts_pending.discard(got["number"])   # emptied when the dat changes: an older dat's is dropped above
        if got.get("vitals") is not None:
            self._facts_vitals, self._facts_from = got["vitals"], IR.FROM_DAT
        else:
            self._facts_from = IR.UNREADABLE if got.get("said") else IR.NOT_IN_DAT
        if got.get("height") is not None:
            self._facts_setups[got["setup"]] = got["height"]
        self._inspect()

    def _dat_changed(self, key):
        """The Folders menu changed (heard from `__init__`): another dat, or none."""
        if key in (places_mod.DAT, places_mod.HIGHDAT) and isValid(self) and not self.closed:
            self._dat_key = None              # read again at the next working-out
            self._inspect()                   # the vitals and the height from the new dat, or the built-in ones

    # ---- the bottom dock: Problems and SQL Preview (piece 2) ---------------------------
    def problems_wait(self):
        """Why Problems has nothing to look at yet, or "": the weenie is still being read."""
        if self.weenie is not None:
            return ""
        return (STILL_READ if self._open_job is not None else NOT_READ).format(file=self._file_said() or "This weenie")

    def problems(self):
        """What the toolkit says of this weenie, worst first (`core/weenie/problems.py`),
        and every line of the Emotes script that does not read (piece 3): an error each,
        going to its line in Script. While the Batch maker heading is shown, its notes instead
        (`batchheads.py`, step 12)."""
        batch = self.batch_problems()
        if batch is not None:
            return in_order(batch)
        got = of_weenie(self.weenie) + self.shared_wcid()
        got += [Problem(ERROR, f"Save is held: {said}", "Weenie") for said in backslash.of_weenie(self.weenie)]
        last = self.scripttab.edit.last if self.weenie is not None else None
        for err in (last.errors if last is not None else ()):
            got.append(Problem(ERROR, err.detail, SCRIPT_LINE.format(line=err.line), ("script", err.line)))
        broken = self.sqltab.broken if self.weenie is not None else None
        if broken is not None:
            # the SQL tab's text that does not read: what stops Save is listed
            line = getattr(broken, "line", None)
            got.append(Problem(ERROR, f"Not on the weenie, and Save is held: {getattr(broken, 'detail', None) or broken}",
                               SQL_LINE.format(line=line) if line else SQL_TAB, ("sql", line)))
        return in_order(got)

    def shared_wcid(self):
        """A warning for each other file in the projects' folders holding this weenie's WCID (step 14,
        his item 10: "two files sharing one WCID - a warning in the dock's Problems"; the old whole
        panel's list marked such rows). From the project scans (`Projects.who_has`),
        so a file is counted as last read or saved; none for a weenie in no file (Base ACE's)."""
        w, projects = self.weenie, self.projects
        if w is None or not self.path or projects is None or not hasattr(projects, "who_has"):
            return []
        try:
            others = [i for i in projects.who_has(w.class_id) if norm(i.found.path) != norm(self.path)]
        except Exception:   # noqa: BLE001 - scans it cannot read: nothing said
            return []
        return [Problem(WARNING, SHARED_WCID.format(wcid=w.class_id, file=i.found.path, project=i.project),
                        SHARED_WCID_PLACE) for i in others]

    def sql_preview(self):
        """What Save would write now, by Save's own writer; "" while the weenie is read."""
        return "" if self.weenie is None else self.writer.write(self.weenie)

    def go_to_problem(self, where):
        """A problem double-clicked in the dock: its property's tab with its row picked, the
        Generator tab with its row, or the Emotes tab. Whether it went anywhere."""
        if not where or self.weenie is None:
            return False
        kind = where[0]
        if kind == "table":
            _k, table, row = where
            t = self.tables.get(table)
            if t is None:
                return False
            page = next((self.tabs.widget(i) for i in range(self.tabs.count())
                         if self.tabs.widget(i).isAncestorOf(t)), None)
            if page is None:
                return False
            self.tabs.setCurrentWidget(page)
            if isinstance(row, int) and 0 <= row < t.rowCount():
                t.selectRow(row)
                t.scrollToItem(t.item(row, 0))
            return True
        if kind == "generator":
            self.tabs.setCurrentWidget(self.gentab)
            row = where[1]
            if isinstance(row, int) and 0 <= row < self.gentab.table.rowCount():
                self.gentab.table.selectRow(row)
            return True
        if kind == "emotes":
            self.tabs.setCurrentWidget(self.scripttab)
            return True
        if kind == "sql":
            self.tabs.setCurrentWidget(self.sqltab)
            self.sqltab.goto_problem()          # the line, in the box or in the docked VS Code
            return True
        if kind == "script":
            self.tabs.setCurrentWidget(self.scripttab)
            if not self.scripttab.show_view(SCRIPT_VIEW):
                return False
            line = where[1]
            for i in range(self.scripttab.problems.count()):
                it = self.scripttab.problems.item(i)
                if it.data(Qt.UserRole) == line:
                    self.scripttab.problems.setCurrentItem(it)
                    self.scripttab.edit.goto(it)
                    return True
            return False
        return False

    def _touch(self):
        super()._touch()
        self._inspect()                       # the Inspector follows unsaved edits
        self.npc_follow()                     # a saved NPC's headings read what changed (`npcheads.py`)
        self.gen_follow()                     # a generator's heading lays its rows out again (`genheads.py`)
        self._record()                        # a step of Undo (`undo.py`)
        self.dock_changed.emit()

    def _fill_tabs(self):
        super()._fill_tabs()
        self._inspect()                       # shown, read again, undone, a draft back
        if self.npc is None:
            self.npc_check()                  # an NPC: the NPC Builder's headings beside these (`npcheads.py`)
        else:
            self.npc_follow()
        if self.gen is None:
            self.gen_check()                  # a generator: the Relative placement generator heading (`genheads.py`)
        else:
            self.gen_follow()
        self._sync_outline()
        if getattr(self, "_want_outline", False) and self.weenie is not None:      # sent to Outline while read
            self._want_outline = False
            QTimer.singleShot(0, self._outline_now)
        if getattr(self, "_look_waiting", None) is not None and self.weenie is not None:
            QTimer.singleShot(0, self._look_now_read)     # a look kept while it was read: on it now, one Undo step
        self.icon_read()                      # Edit Icon asked while it was read: its layers now (`iconheads.py`)
        self.batch_read()                     # the Batch maker asked while it was read: its file now (`batchheads.py`)
        self.dock_changed.emit()

    def _outline_now(self):
        if not self.closed:
            self.show_outline()

    # ---- a look put on it while it is still being read (the Appearance editor's Save) ---------------
    def apply_look(self, look):
        """A look sent "when read" (the Appearance editor's Save, this weenie opened again for it; his,
        Dec 4) while the weenie is still being read is kept and put on it once it is (`_fill_tabs`)."""
        if look.get("when_read") and self.reading() is not None:
            self._look_waiting = dict(look)
            said = f"The look from {look.get('source') or 'the Appearance editor'} goes on it once it is read"
            self.status.setText(said)
            return said
        if self.library:
            said = FILE_LOOK.format(whose=self.lib_whose) if self.lib_whose else LIBRARY_LOOK.format(wcid=self.base_wcid)
            self.status.setText(said)
            return said
        return super().apply_look(look)

    def weenie_state(self):
        """As the panel's, but read-only while it is one of Base ACE's opened from the Library."""
        state = super().weenie_state()
        if state is not None and self.library:
            state = dict(state, read_only=True, whose=f"{self.lib_whose}'s {self.weenie.class_id}" if self.lib_whose
                         else f"Base ACE's {self.base_wcid}")
        return state

    def _look_now_read(self):
        """The look kept while it was read put on it now; with "save_after" (the Appearance editor's Save;
       ) then saved with its own Save: a tab just
        read holds no edits of its own (a crash copy is put back only by its own button), so the look's
        edit is its only one."""
        waiting, self._look_waiting = getattr(self, "_look_waiting", None), None
        if waiting is not None and not self.closed and self.weenie is not None:
            waiting.pop("when_read", None)
            save_after = waiting.pop("save_after", False)
            said = self.apply_look(waiting)
            if save_after and said.startswith("Set "):
                self.save_current()

    # ---- the Emotes tab's Outline (piece 3) -----------------------------------------
    def _may_show_view(self, name):
        """Whether the Emotes tab may show that view: Outline not while the script has
        lines that do not read (what it shows is the weenie's emotes, not the text), said
        on the tab's line and the window's. The outline made current as it is shown."""
        if name != OUTLINE_VIEW:
            return True
        last = self.scripttab.edit.last
        if self.weenie is not None and last is not None and last.errors:
            n = len(last.errors)
            said = NOT_OUTLINE.format(n=n, s="" if n == 1 else "s", do="does" if n == 1 else "do",
                                      them="it" if n == 1 else "them")
            self.scripttab.status.setText(said if len(said) <= 60 else said[:59] + "\u2026")
            self.scripttab.status.setToolTip(said)
            fm = self.services.get("filemenu")
            if fm is not None:
                fm.say(self.tab_id, said)
            return False
        self._sync_outline(force=True)
        return True

    def _sync_outline(self, force=False):
        """Outline shown again from the weenie when its emotes were replaced elsewhere:
        when it is shown (or `force`, as it is about to be), and only then."""
        if not hasattr(self, "outline"):
            return
        shown = self.tabs.currentWidget() is self.scripttab and self.scripttab.view() == OUTLINE_VIEW
        if not (force or shown):
            return
        if self.weenie is None:
            if self.outline.adv_tree is not None or self.outline.weenie is not None:
                self.outline.hold(None)
        elif not self.outline.current(self.weenie):
            self.outline.hold(self.weenie, self.path or "")

    def _outline_edited(self):
        """An edit on Outline is on the weenie (`EmoteOutline` put it there): the tab writes
        the script again from it and marks it changed, a step of Undo (a burst of typing in
        one of Outline's boxes one step, as Outline's own Undo had it)."""
        key = self.outline.adv_last_key
        said = (self.outline.adv_tree.said or "").rstrip(".") if self.outline.adv_tree is not None else ""
        words = "Outline: " + said if said else "Outline"
        self.next_step(words if len(words) <= 50 else words[:49] + "\u2026",
                       ("outline", key) if key is not None else None)
        self.scripttab.refresh(force=True)
        self._touch()

    def show_outline(self):
        """The hand-off's (`core.handoff.send_outline`, from the Quest builder and the
        Quests/Events SQL Editor): the Emotes tab shown on Outline, once the weenie is read.
        What it did, in words."""
        self.tabs.setCurrentWidget(self.scripttab)
        if self.weenie is None:
            self._want_outline = True
            return OUTLINE_SOON.format(title=self.tab_title())
        self.scripttab.show_view(OUTLINE_VIEW)
        if self.scripttab.view() != OUTLINE_VIEW:
            return self.scripttab.status.toolTip()
        return ON_OUTLINE.format(title=self.tab_title())

    def choose_item(self, title):
        """The Outline's "Choose…" for an item: the weenie library, a WCID or None."""
        dlg = WeeniePicker(self, self.name_library(), title=title)
        dlg.exec()
        return dlg.picked

    # ---- a new weenie, from the New weenie window (piece 4) ---------------------------
    def _make_new(self, new):
        """Make the weenie the New weenie window answered (`new`: "start", "wcid", "name",
        "kind", "checked", and "look", a template's properties to set first, from its New weenie…,
        step 14) with today's Save as…: "" once it is written and shown here, else why not."""
        kind, key = new["start"]
        if kind == "base":
            found = self._stock_place(int(key))
            if isinstance(found, str):
                return NEW_NOT_READ.format(why=found)
            got = self._read_here({"kind": "stock", "where": found["where"]})
        else:
            got = self._read_here({"kind": "template" if kind == "template" else "file", "path": key})
        if "error" in got:
            return NEW_NOT_READ.format(why=got["error"])
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return NEW_NO_PROJECT
        _n, root = PF.for_current(self.projects, PF.WEENIES)
        if not root:
            return NEW_NO_FOLDER.format(name=project.name)
        w = got["weenie"]
        w.newline = got["newline"]
        w.set_name(trim_name(new["name"]))
        wcid = int(new["wcid"])
        if wcid != w.class_id:
            w.retarget(wcid)
        w.class_name = suggest_class_name("", wcid, w.name)
        for table, ty, value in new.get("look") or ():     # a template's New weenie…: its look, as the panel set it
            self._set_property(table, ty, value, w)
        self.weenie, self.path, self.dirty, self.stock = w, None, False, None
        self._saved_wcid = w.class_id
        self._saved_name = w.name or ""
        self._source = None
        self.scripttab.reset(got["script"])
        now = next((str(r.get("value") or "") for r in w.tables.get(STRING_TABLE, ())
                    if r.get("type") == TEMPLATE_TYPE), "")
        folder_kind = new.get("kind") or PF.kind_of_sql(self.writer.write(w), w.type)
        _n, folder = PF.for_current(self.projects, PF.WEENIES, folder_kind)
        target = os.path.join(folder, filename_for(wcid, w.name))
        if new.get("checked") is not None:
            # the window asked the WCID question with these problems: not asked twice
            self._pre_gate = (self._key(os.path.dirname(target)), wcid, tuple(new["checked"]))
        if not self.save_as(direct=True, answer=(folder_kind, PF.label_ticked(folder_kind, now), wcid)):
            return self.status.text() or "Not made"
        self._first = self.path
        self._say_source()
        return ""

    def moved_to(self, path):
        """Its file renamed (Rename…, the shell's): the tab reads the new file and holds it."""
        self._first = os.path.normpath(path)
        self.path = None
        done = self.open_file(self._first)
        self._say_source()
        return done

    def _windows(self):
        return self.services.get("handoff")

    def _duplicate(self):
        h = self._windows()
        start = self.path
        said = h.send_new_weenie_window(start) if h is not None and start else DUPLICATE_NO_FILE
        if said:
            self.status.setText(said)

    def _rename(self):
        h = self._windows()
        said = h.send_rename_weenie(self.path) if h is not None and self.path else RENAME_NO_FILE
        if said:
            self.status.setText(said)

    def _new_window(self):
        h = self._windows()
        if h is not None:
            said = h.send_new_weenie_window()
            if said:
                self.status.setText(said)

    # ---- a weenie not saved, handed over ------------------
    def _open_draft(self, text):
        """`text`, the SQL of a weenie not saved, held here over `self._first` (the file its Save writes, which
        need not exist yet): shown, marked changed, its crash copy kept, nothing written. "" or why not."""
        path = self._first
        try:
            weenie = parse(text, path)
        except SqlParseError as exc:
            return DRAFT_UNREAD.format(file=os.path.basename(path), why=exc)
        weenie.newline = "\r\n" if "\r\n" in text else "\n"
        if self.weenie is None or self._source is None or not self.path:
            self._source = stamp(path)       # the file as it is now: None while it is not written
        self.weenie, self.path, self.stock = weenie, path, None
        self.handed = True
        self._saved_wcid = weenie.class_id
        self._saved_name = weenie.name or ""
        self.recover.hide()
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        self.saveas.setEnabled(True)
        self.history_start()
        self.dirty = True                    # Modified: nothing of it is in the file
        self.save.setEnabled(True)
        self._reload_said()
        self.keep_draft()                    # the crash copy at once, under the file's path
        self._say_source()
        self.status.setText(DRAFT_SAID.format(file=os.path.basename(path), folder=os.path.dirname(path)))
        self.dock_changed.emit()
        return ""

    def take_draft(self, text):
        """The hand-off's weenie not saved, sent to the tab already holding its file: shown as it is when it
        holds exactly that; else taken over the weenie shown when this tab has no changes of its own. "" when
        done, else why not (the shell says it)."""
        if self.weenie is not None and self.dirty:
            try:
                same = self.writer.write(self.weenie).replace("\r\n", "\n") == text.replace("\r\n", "\n")
            except Exception:                # noqa: BLE001 - a weenie that will not write is not the same
                same = False
            if same:
                return ""
        if self.weenie is not None and self.dirty or self.library or self._open_job is not None:
            return DRAFT_BUSY.format(file=os.path.basename(self.path or self._first))
        return self._open_draft(text)

    def unwritten(self):
        """Whether the weenie shown is held over a file not written yet (handed over unsaved, item 33)."""
        return self.weenie is not None and bool(self.path) and not os.path.isfile(self.path)

    def _reload_said(self):
        super()._reload_said()
        if self.unwritten():
            self.reload_row.setEnabled(False)
            self.reload_row.setToolTip(NOT_WRITTEN.format(file=os.path.basename(self.path)))

    def discard_changes(self):
        """Edit ▸ Discard changes…; on a weenie handed over unsaved whose file is not written, the weenie is
        closed after the question, its crash copy with it (there is no file to go back to)."""
        if not (self.unwritten() and self.dirty and self._open_job is None):
            return super().discard_changes()
        what = os.path.basename(self.path)
        if not self.ask_discard(DISCARD_UNWRITTEN.format(what=what)):
            return "Kept"
        return self.close_weenie()

    # ---- one of Base ACE's, sent to Outline (piece 3; mine) ----------------------------
    def _open_base(self, wcid):
        """Base ACE's `wcid` read into this tab with no file: editable, and saved into the
        current project under the same WCID (`_save_base`). "" when it opened, else why not."""
        found = self._stock_place(wcid)
        if isinstance(found, str):
            return found
        got = self._read_here({"kind": "stock", "where": found["where"]})
        if "error" in got:
            return f"Base ACE's {wcid} could not be read from the library: {got['error']}"
        weenie = got["weenie"]
        weenie.newline = got["newline"]
        self.weenie, self.path, self.dirty, self.stock = weenie, None, False, None
        self._saved_wcid = weenie.class_id
        self._saved_name = weenie.name or ""
        self._source = None
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset(got["script"])
        self.sqltab.reset()
        self.save.setEnabled(True)
        self._base_tip()
        self.history_start()
        return ""

    def _base_tip(self):
        project = self.projects.current_project() if self.projects is not None else None
        self.save.setToolTip(BASE_SAVE_TIP.format(wcid=self.base_wcid, name=project.name) if project else
                             BASE_NO_PROJECT.format(wcid=self.base_wcid).replace("Not saved: ", ""))

    def _base_target(self):
        """(path, "") where Base ACE's weenie is saved in the current project, under the
        same WCID - its kind's Weenies folder, its usual name - or (None, why not)."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return None, BASE_NO_PROJECT.format(wcid=self.base_wcid)
        kind = PF.kind_of_sql(self.writer.write(self.weenie), self.weenie.type)
        folder = PF.folder_for(project, PF.WEENIES, kind)
        if folder is None:
            return None, BASE_NO_FOLDER.format(name=project.name)
        return os.path.join(folder, filename_for(self.weenie.class_id, self.weenie.name)), ""

    def save_row(self):
        """The Save row (File ▸ Save, Ctrl+S): Save, the Icon Editor's layers put on first while its heading is shown."""
        return self.icon_save_row()

    def save_current(self):
        if self.library:
            said = FILE_SAVE.format(whose=self.lib_whose) if self.lib_whose else LIBRARY_SAVE
            self.status.setText(said)
            fm = self.services.get("filemenu")
            if fm is not None:
                fm.say(self.tab_id, said + ".")
            return False
        if self.fresh and not self.path and self.weenie is not None:
            return self._save_fresh()           # a new generator: into the project's Generators folder
        if self.base_wcid is not None and not self.path and self.weenie is not None:
            return self._save_base()
        return super().save_current()

    def _base_next(self):
        """The current project's next free WCID for Base ACE's weenie's kind (its band where the
        project is split into bands: `_next_for_kind`, Save as…'s own), or None: no project, no
        range or no free number left."""
        kind = PF.kind_of_sql(self.writer.write(self.weenie), self.weenie.type)
        free, _why = self._next_for_kind(kind)
        return free if isinstance(free, int) and free > 0 else None

    def _save_base(self, renumber=False):
        """Save on one of Base ACE's: written into the current project under the same WCID,
        asked first only when that file is there already.

        `renumber` is Make project copy's: the copy takes the project's next
        free WCID for its kind (`_base_next`) and the standard class name made from it and the name
        (`_save_as`'s `new_id`: `identity.class_name_for`, `33060-DarkMonolith` for 33060 Dark
        Monolith); with no number to give it is written under the same WCID, as before."""
        if not self.commit_header():
            return False
        target, why = self._base_target()
        new_id = self._base_next() if renumber and target is not None else None
        if new_id is not None:
            target = os.path.join(os.path.dirname(target), filename_for(new_id, self.weenie.name))
        if target is None:
            self.status.setText(why)
            fm = self.services.get("filemenu")
            if fm is not None:
                fm.say(self.tab_id, why)
            return False
        if os.path.exists(target) and not self.confirm("Write over a file?", f"{path_said(target)} is already "
                                                       "there.\n\nWrite Base ACE's weenie over it? What the file "
                                                       "holds now is lost."):
            self.status.setText(f"Not saved: {path_said(target)} is already there and was left as it is")
            return False
        made = PF.make_for_dialog(os.path.dirname(target))
        try:
            ok = self._save_as(target, None, new_id)
        finally:
            PF.unmake(made)
        if ok:
            self.base_wcid = None
            self._say_source()
        return ok

    # ---- one of Base ACE's opened from the Library (step 13, piece 1) ----------------------------
    def show_library(self, whose=None, item=""):
        """Opened from the Library (`core.handoff.send_open_library`): read-only, under a banner "Read-only:
        from Base ACE" with "Make project copy"; Save greyed, its tip saying why. Only one of Base ACE's
        with no file yet and no change. True when it took it.

        `whose` (pieces 3 to 5): a file of another project, a folder of the Folders menu or the templates,
        shown the same way under "Read-only: from <whose>"; a template's banner has "Edit this template"
        too. Asked while the file is still being read, it is done once it is read (`_show_read`)."""
        if whose is not None:
            if self.weenie is None and self.reading() is not None:
                self._lib_pending = (whose, item)
                return True
            return self._show_file_library(whose, item)
        if self.base_wcid is None or self.path or self.weenie is None or self.dirty:
            return False
        self.library = True
        self._lib_banner()
        self.lib_words.setText(LIBRARY_BANNER)
        self.lib_edit.hide()
        self.lib_banner.show()
        self._set_editable(False)            # Save hidden, so greyed on the top bar (`readonly.py`)
        self._sync_copy()
        if self.projects is not None and hasattr(self.projects, "listen") and not self._copy_heard:
            self.projects.listen(self._sync_copy)   # once: the preview tab is shown here again for each weenie given it
            self._copy_heard = True
        return True

    def take_preview(self, wcid):
        """The Library's preview tab given the next Base ACE weenie clicked (`shell/framepreview.py`, his
        "build the reuse", Dec 12): that weenie read into these widgets as `_open_base` reads it and shown
        read-only as `show_library` shows it, the tab left as a tab freshly opened on it shows (`_as_fresh`),
        so building the tab's widgets again is not paid. True when it took it; False, with nothing changed,
        when this tab is not one that can (`_may_take`): the shell then opens a tab of its own as before.
        A path in place of the WCID is the Explorer's preview tab given the project's next weenie file
        (`_take_file`)."""
        if isinstance(wcid, str):
            return self._take_file(wcid)
        if not self._may_take():
            return False
        was = self.base_wcid
        self.base_wcid = int(wcid)
        found = self._stock_place(self.base_wcid)
        if isinstance(found, str):
            self.base_wcid = was
            return False
        self._drop_asked()
        why = self._open_base(self.base_wcid)       # `library` stays set: it is a look throughout
        if why:                                # nothing was changed before the read
            self.base_wcid = was
            return False
        took = self.show_library()
        self._as_fresh()
        return took

    def _may_take(self):
        """Whether this tab may be given another of Base ACE's weenies (`take_preview`): one of Base ACE's
        shown read-only from the Library, with no file, no change, no read on its way and none of the
        headings another panel lends a tab (a saved NPC's, a generator's, Edit Icon's, the Batch maker's),
        which are made once a tab and never taken away."""
        return bool(self.library and not self.lib_whose and self.base_wcid is not None and not self.path
                    and self._untouched())

    def _untouched(self):
        """What a tab given the next item must be, whichever pane gave it (`_may_take`, `_may_take_file`): a
        weenie shown with no change, no read on its way, and none of the headings another panel lends a tab
        (a saved NPC's, a generator's, Edit Icon's, the Batch maker's), which are made once a tab and never
        taken away."""
        return bool(self.weenie is not None and not self.dirty and not self.closed and not self.fresh
                    and not self.handed and self.reading() is None and self.npc is None and self.gen is None
                    and self.icon is None and self.batch is None and not self._npc_soon)

    def _drop_asked(self):
        """Nothing read, drafted or asked for the weenie shown before lands once the tab is given the next
        (`take_preview`, `_take_file`): its read on its way dropped, its draft written now, the dat's facts
        and the 3D look asked for it forgotten."""
        self._cancel_open()                   # nothing read for the weenie before lands now
        self.flush_draft()
        self._facts_asked, self._facts_pending = set(), set()     # nor the dat's facts asked for it (`_facts_came`)
        for view in (self.look, getattr(self, "preview", None)):  # nor its look in 3D (`LookView.forget_asked`)
            if view is not None:
                view.forget_asked()

    def _take_file(self, path):
        """The Explorer's preview tab given the project's next weenie file clicked: the file read into these widgets as `moved_to` reads a
        renamed one (`open_file`: the path, the stamp Save checks the disk by, the .es copy, the drafts
        offered, the Script and SQL tabs all of the new file), what was asked for the weenie before dropped as
        `take_preview` drops it, the tab left as a fresh one (`_as_fresh`). True when it took it; False,
        with the weenie before still shown, when this tab is not one that can (`_may_take_file`) or the file
        is a template, held unsaved elsewhere, or does not read."""
        path = os.path.normpath(path)
        if not self._may_take_file() or self.holds(path) or self._file_kind(path) != ("file", False):
            return False
        if holding.refusal(self, path):
            return False
        self._drop_asked()
        was = self._first
        self._first = path
        if not self.open_file(path):
            self._first = was
            return False
        self._say_source()
        self._as_fresh()
        return True

    def _may_take_file(self):
        """Whether this tab may be given another of the project's weenie files (`_take_file`): a file of
        the project's shown as it is, editable (one of Base ACE's or a template has no `path`) - not a file of
        the Library - and untouched (`_untouched`), as `_may_take` asks."""
        return bool(self.path and not self.lib_whose and self.base_wcid is None
                    and self.stock is None and self._lib_pending is None and self._untouched()
                    and self._file_kind(self.path) == ("file", False))

    def _as_fresh(self):
        """What the weenie shown before left in the widgets, put back as a tab freshly opened has it
        (`take_preview`, once the new weenie is shown): the first property tab shown, the Emotes tab on
        Script with its Outline holding nothing (a fresh tab fills it when first shown), the right pane on
        Inspector; every table's and list's pick and current cell gone, every box and list scrolled to its
        start (`core.freshview`); each Add box showing its first property, as filled; the
        Emotes tab's Reference and Snippets with their search empty and their first row picked, as made."""
        self.scripttab.show_view(SCRIPT_VIEW)
        if self.outline.weenie is not None or self.outline.adv_tree is not None:
            self.outline.hold(None)
        if self.side_stack is not None:
            self.refs_heading(0)
        self.tabs.setCurrentIndex(0)
        lib = self.scripttab.library
        for browser in (lib.reference, lib.snippets):
            if browser.filter.text():
                browser.filter.setText("")    # the list made again, its first row picked
            elif browser.list.count() and browser.list.currentRow() != 0:
                browser.list.setCurrentRow(0)
            browser.list.scrollToTop()
            browser.preview.verticalScrollBar().setValue(0)
        lib.setCurrentIndex(0)
        for box in self.findChildren(QComboBox):
            if box.isEditable() and box.lineEdit() is not None:
                first = box.itemText(box.currentIndex()) if box.currentIndex() >= 0 else ""
                if box.lineEdit().text() != first:
                    box.setEditText(first)        # an Add box shows its first property, as filled
        freshview.reset([self, self._side], keep=(lib,))

    def _show_read(self, kind, target, got, ctx):
        ok = super()._show_read(kind, target, got, ctx)
        pending, self._lib_pending = self._lib_pending, None
        if ok and pending is not None and not self.closed:
            self._show_file_library(*pending)
        return ok

    def _show_file_library(self, whose, item):
        """A file from the Library shown read-only (`show_library`): its own file's tab, or a template's
        read-only view (`readonly.py`), under the banner. True when it took it."""
        template = bool(self.stock is not None and self.stock.get("template"))
        if self.weenie is None or self.dirty or not (self.path or template):
            return False
        self.library, self.lib_whose, self.library_item, self.lib_template = True, whose, item, template
        self._lib_banner()
        self.lib_words.setText(FILE_BANNER.format(whose=whose))
        self.lib_edit.setVisible(template)
        self.readonly.hide()                 # the banner says it, with its buttons
        self.edit_tpl.hide()
        self.lib_banner.show()
        self._set_editable(False)
        self._sync_copy()
        if self.projects is not None and hasattr(self.projects, "listen"):
            self.projects.listen(self._sync_copy)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source(self.tab_id, whose[:1].upper() + whose[1:])
        return True

    def holds_library(self, item):
        """Whether this tab shows that Library item read-only (a file's, pieces 3 to 5)."""
        return bool(self.library and self.lib_whose and item and item == self.library_item)

    def _lib_banner(self):
        """The banner over a weenie from the Library: its words, Edit this template and Make project copy."""
        if self.lib_banner is None:
            self.lib_banner = QWidget()
            row = QHBoxLayout(self.lib_banner)
            row.setContentsMargins(6, 4, 6, 4)
            self.lib_words = QLabel(LIBRARY_BANNER)
            f = self.lib_words.font()
            f.setBold(True)
            self.lib_words.setFont(f)
            row.addWidget(self.lib_words, 1)
            self.lib_edit = QPushButton(EDIT_TEMPLATE)
            self.lib_edit.setToolTip(EDIT_TEMPLATE_TIP)
            self.lib_edit.clicked.connect(lambda _c=False: self.edit_template())
            row.addWidget(self.lib_edit)
            self.lib_copy = QPushButton(MAKE_COPY)
            self.lib_copy.clicked.connect(self.make_project_copy)
            row.addWidget(self.lib_copy)
            lay = self.header.parentWidget().parentWidget().layout()
            lay.insertWidget(0, self.lib_banner)

    def _sync_copy(self, _what=None):
        """Make project copy lit while there is a current project to write into, else greyed saying why."""
        if self.lib_banner is None or self.closed:
            return
        project = self.projects.current_project() if self.projects is not None else None
        self.lib_copy.setEnabled(project is not None)
        if project is None:
            self.lib_copy.setToolTip(MAKE_COPY_NO_PROJECT)
        elif self.lib_whose:
            self.lib_copy.setToolTip(FILE_COPY_TIP.format(name=project.name, whose=self.lib_whose))
        else:
            self.lib_copy.setToolTip(MAKE_COPY_TIP.format(wcid=self.base_wcid, name=project.name))

    def make_project_copy(self):
        """Base ACE's weenie written into the current project's weenies folder under the project's next
        free WCID for its kind and a class name made from it and the name, through Save's own path (`_save_base`:
        the canonical writer, `core/safewrite`), asking only when that file is already there; the tab
        then holds that file, editable. True when written."""
        if not self.library:
            return False
        if self.lib_whose:
            return self._copy_file()
        self.library = False
        if not self._save_base(renumber=True):
            self.library = True
            return False
        self.lib_banner.hide()
        self._set_editable(True)
        self.history_start()
        return True

    def _copy_file(self):
        """Make project copy on a file from the Library: Save as…'s own question (`saving.py`, `save_as`):
        the kind and a WCID, the current project's next free one offered, the copy written straight into
        its folder for the kind (`direct`, as New weenie writes: asked only when a file is there already);
        the tab then holds the copy, editable. The file it came from is not changed."""
        if self.projects is None or self.projects.current_project() is None:
            self.status.setText(MAKE_COPY_NO_PROJECT)
            return False
        self.library = False
        if not self.save_as(direct=True):        # into its kind's folder, no file chooser (as Base ACE's copy)
            self.library = True
            return False
        self._lib_done()
        return True

    def edit_template(self):
        """Edit this template, on a template from the Library: the template's own file opened here to be
        edited (`readonly.py`, `toggle_template_edit`); Save then writes the template. True when it is."""
        if not (self.library and self.lib_template):
            return False
        self.library = False
        self.toggle_template_edit()
        if self.stock is not None or self.path is None:
            self.library = True
            return False
        self._lib_done()
        return True

    def _lib_done(self):
        self.lib_whose, self.library_item, self.lib_template = "", "", False
        self.lib_banner.hide()
        self._set_editable(True)
        self.history_start()
        self._say_source()

    def _write(self, quiet=False):
        self._saved_line = ""
        stop = self.npc_before_save()           # an NPC's Save asks first where it would go over another's
        if stop:
            self.status.setText(stop)
            fm = self.services.get("filemenu")
            if fm is not None:
                fm.say(self.tab_id, stop + ".")
            return False
        done = super()._write(quiet)
        if done:
            self.mark_saved()                   # a save does not clear Undo: it marks what the file holds
            extra = self.npc_after_save()       # a saved NPC's look file and quest files (`npcheads.py`)
            fm = self.services.get("filemenu")
            if extra and fm is not None:
                fm.say(self.tab_id, (self._saved_line or "").rstrip(".") + "; " + extra.rstrip(".") + ".")
        if done and self.outline.adv_tree is not None:
            self.outline._adv_state()           # "changed, not saved" no longer
        return done

    # ---- Undo starts again where the weenie shown is another file's (`undo.py`) ---------
    def _show_file(self, path, got, unlocked):
        ok = super()._show_file(path, got, unlocked)
        if ok:
            self.history_start()                # opened, read again, renamed, its changes discarded
        return ok

    def _save_as(self, path, *args, **kw):
        was = copy.deepcopy(self.weenie) if self.weenie is not None else None
        ok = super()._save_as(path, *args, **kw)
        if ok:
            if self.weenie == was:
                self.mark_saved()               # the same weenie, now in that file
            else:
                self.history_start()            # a copy under another WCID: a weenie of its own
        return ok

    def close_weenie(self):
        said = super().close_weenie()
        self.history_start()
        return said

    def restore_draft(self, path=None):
        self.next_step("Restored unsaved edits")
        try:
            return super().restore_draft(path)
        finally:
            self._step_note = None

    def sql_unread(self):
        super().sql_unread()
        self.dock_changed.emit()                # Problems lists what does not read

    def sql_applied(self, weenie):
        self.next_step("SQL tab", "sql")
        try:
            return super().sql_applied(weenie)
        finally:
            self._step_note = None

    # ---- File and Edit, laid out as the design says ---------------
    def _fixed(self):
        """The rows this tab adds to today's: made on first use, since the panel offers its
        rows while it is still being built."""
        got = getattr(self, "_fixed_rows", None)
        if got is None:
            def row(words, tip, **kw):
                return FileRow(words, self, tip=tip, enabled=kw.pop("enabled", False), layout=True, **kw)
            got = self._fixed_rows = {
                "new": row(NEW_WORDS, NEW_TIP, enabled=True, submenu="new", slot=self._new_window),
                "save_all": row("Save everything not saved", ""),     # the shell's own row goes here
                "export": row(EXPORT_WORDS, EXPORT_TIP),
                "heading": row(HEADING, "", heading=True),
                "duplicate": row(DUPLICATE_WORDS, DUPLICATE_TIP, slot=self._duplicate),
                "delete": row(DELETE_WORDS, DELETE_TIP), "rename": row(RENAME_WORDS, RENAME_TIP, slot=self._rename)}
        for a in (self.open_row, self.reload_row, self.save, self.saveas, self.as_template,
                  self.scripttab.load_es, self.scripttab.save_es, self.discard_row):
            a.layout = True                  # File keeps the order given (`core/filemenu.py`)
        return got

    def file_rows(self):
        """File on a weenie tab: the fixed rows in order, then the weenie's own rows under
        their heading."""
        super().file_rows()                  # today's greying and tips, which the rows read
        r = self._fixed()
        if self.icon_shown() and self.weenie is not None and self.path and not self.library \
                and self.icon.panel.composer.add.isEnabled():
            if getattr(self, "_save_unlit", None) is None:
                self._save_unlit = self.save.isEnabled()      # what Save was before the layers lit it
            self.save.setEnabled(True)               # layers composed: Save puts them on, then saves (`iconheads.py`)
            self.save.setToolTip(ICON_SAVE_TIP)
        elif getattr(self, "_save_unlit", None) is not None:
            self.save.setEnabled(self._save_unlit or self.dirty)   # no layers to put on now: as it was
            self._save_unlit = None
        export = self.icon_export_rows()         # the Icon Editor's PNG rows (step 11, piece 2: `iconheads.py`)
        npc_png = self.npc_export_rows()         # a saved NPC's "Save picture as PNG…" (`npcheads.py`, step 14)
        if npc_png:
            export = npc_png + tuple(export or ())     # before the Icon Editor's own heading and rows
        r["export"].submenu = export
        r["export"].setToolTip(NPC_EXPORT_TIP if npc_png else (ICON_EXPORT_TIP if export else EXPORT_TIP))
        rows = [(r["new"], "new"), (self.open_row, "open"), (self.reload_row, "reload"), (self.save, "save"),
                (self.saveas, "save_as"), self.as_template, (r["save_all"], "save_all"), r["export"]]
        if self.tabs.currentWidget() is self.scripttab:
            rows += [None, r["heading"], self.scripttab.load_es, self.scripttab.save_es]
        rows += self.npc_file_rows()             # a saved NPC: the NPC Builder's own rows (`npcheads.py`)
        rows += self.batch_file_rows()           # the Batch maker's "Write the files" (`batchheads.py`, step 12)
        if self.library:                         # opened from the Library: nothing to save until copied
            self.save.setToolTip(FILE_SAVE.format(whose=self.lib_whose) if self.lib_whose else LIBRARY_SAVE)
            self._sync_copy()
        elif (self.base_wcid is not None or self.fresh) and not self.path and self.weenie is not None:
            self.save.setEnabled(True)           # never greyed: Save writes it into the project
            if not self.fresh:
                self._base_tip()
        return rows

    def edit_rows(self):
        """Edit on a weenie tab: Undo, Redo, Duplicate, Delete, Rename\u2026, Discard changes\u2026."""
        super().edit_rows()
        r = self._fixed()
        has = self.weenie is not None and bool(self.path) and not self.unwritten()
        r["duplicate"].setEnabled(has)
        r["duplicate"].setToolTip(DUPLICATE_TIP if has else (DUPLICATE_NO_FILE if self.weenie is not None else NO_WEENIE))
        r["rename"].setEnabled(has and not self.dirty)
        r["rename"].setToolTip((RENAME_UNSAVED if self.dirty else RENAME_TIP) if has else
                               (RENAME_NO_FILE if self.weenie is not None else NO_WEENIE))
        undo, redo = self._history_rows()
        self._lights()
        return [(undo, "undo"), (redo, "redo"), r["duplicate"], r["delete"], r["rename"], self.discard_row] + \
            self.gen_edit_rows() + self.npc_edit_rows()      # the heading's Duplicate and Delete, while it is shown

    def open_composer(self):
        """Edit Icon on a tab: the Icon Editor on this tab, as a heading (`iconheads.py`); with no
        Icon Editor lent, the hand-off's answer (`Tabs.open_composer`)."""
        if self.icon_maker is None:
            return super().open_composer()
        said = self.icon_show()
        self.status.setText(said)
        return said

    def let_go(self):
        """The tab closed: out of the holders, its threads stopped."""
        self.closed = True
        self.npc_let_go()
        self.gen_let_go()
        self.icon_let_go()                    # the Icon Editor's reader stopped (`iconheads.py`)
        self.batch_let_go()                   # the Batch maker's folder reader stopped (`batchheads.py`)
        self.refs_let_go()
        for look in (self.look, getattr(self, "preview", None)):
            if look is not None:
                look.release()                # the Look tab's view and the Inspector's: their GL objects freed (core/view3d.py)
        self.history_end()                    # closing the tab ends its Undo
        holding.remove(self)
        self.stop_reading()
        self.pictures.stop()
        self._draft_timer.stop()

    # ---- today's panel, with a tab's own ends --------------------------------------
    def read_single(self, path):
        """File ▸ Open a file… on a weenie tab opens that weenie as a tab of its own."""
        if self.opener is not None:
            return self.opener(path)
        return self.read_file(path)

    def _sync_header(self):
        super()._sync_header()
        if hasattr(self, "icon_label"):
            self._show_icon()
            self._inspect()
            self._say_source()                # and the tab's title with it (the frame reads it then)

    def _follow_look(self):
        super()._follow_look()
        if getattr(self, "preview", None) is not None:
            self.preview.set_look(self._look_now())

    def _look_now(self):
        look = self.appearance()
        if look is None and self.weenie is not None:
            look = {}
        elif look is not None:
            look["scale"] = next((r.get("value") for r in self.weenie.rows("weenie_properties_float")
                                  if r.get("type") == 39), None)
        return look

    def _show_icon(self):
        w = self.weenie
        oid = next((r.get("value") for r in w.rows(DID_TABLE) if r.get("type") == ICON_TYPE), 0) if w else 0
        icon = self.pictures.icon(oid) if isinstance(oid, int) and oid > 0 else None
        if icon is None:
            self.icon_label.clear()
            self.icon_label.setToolTip(self.pictures.tooltip(oid) if oid else "")
        else:
            self.icon_label.setPixmap(icon.pixmap(ICON_SIZE, ICON_SIZE))
            self.icon_label.setToolTip(f"Icon 0x{oid:08X}")
        if self.inspector is not None:
            self._show_big_icon()

    def _show_big_icon(self):
        """The Inspector's icon: the underlay, the Icon and the overlay, stacked as the game
        stacks them (no glow), each as it arrives."""
        w = self.weenie
        dids = {r.get("type"): r.get("value") for r in w.rows(DID_TABLE)} if w else {}
        images, said = [], []
        for t in ICON_LAYERS:
            oid = dids.get(t)
            if not isinstance(oid, int) or oid <= 0:
                continue
            said.append(f"{ICON_WORDS[t]} 0x{oid:08X}")
            got = self.pictures.icon(oid)
            if got is not None:
                images.append(got.pixmap(ICON_SIZE, ICON_SIZE).toImage())
        img = overlay_all(images)
        pix = QPixmap.fromImage(img).scaled(ICON_SHOWN, ICON_SHOWN, Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation) if img is not None else None
        self.inspector.set_icon(pix, ", ".join(said))

    def source_words(self):
        """The words of Source for a weenie that is not a project's: "Base ACE" for one of Base
        ACE's not yet saved, else nothing (a loose file's path is never said; a new generator and
        a weenie of a project's folders are the project's line, `source_project`)."""
        if self.base_wcid is not None and not self.path and not self.fresh:
            return SOURCE_BASE
        return ""

    def source_project(self):
        """The name of the project whose folders hold the weenie's file, "" for a weenie not in one."""
        if (self.fresh and not self.path) or (self.base_wcid is not None and not self.path):
            return ""
        if self.projects is not None:
            try:
                p, _folder = self.projects.registry.project_of(self.path or self._first)
            except Exception:
                p = None
            if p is not None:
                return p.name
        return ""

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None:
            if self.fresh and not self.path:
                fm.set_source_current(self.tab_id)
                return
            name = self.source_project()
            if name:
                fm.set_source_project(self.tab_id, name)
            else:
                fm.set_source(self.tab_id, self.source_words())

    def _put_file(self, weenie, path):
        why = super()._put_file(weenie, path)
        if why is None:
            fm = self.services.get("filemenu")
            self._saved_line = SAVED.format(file=os.path.basename(path), folder=os.path.dirname(os.path.normpath(path)),
                                            es=self._es_said)
            if fm is not None:
                fm.say(self.tab_id, self._saved_line)
        return why


def build(services, path, tab_id, opener=None, base=None, new=None, fresh=None, draft=None):
    return WeenieTab(services, path, tab_id, opener, base, new, fresh, draft)
