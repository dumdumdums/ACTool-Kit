"""A weenie: its properties edited and saved. `WeeniePanel` is what every weenie tab is made of
(`weenietab.py`, `WeenieTab(WeeniePanel, …)`): the identity fields, a tab per property table,
the Generator, Emotes, row, SQL and Look tabs, Save, Save as…, drafts and questions.

Layout mirrors WeenieFab - a tab per property table - but the property lists and the
value choices are generated from ACE's source rather than hand-kept, and saving goes
through the round-trip-verified writer.

**No list.** Step 14 of the window's rebuild took out the whole panel's list side - the file
list, its drop-down of libraries, the folders read on its worker, "New weenie…" over it, the
hand-offs it took and the edits left from last time offered over it. A weenie
is found in Explorer ▸ Weenies, the Library or Search and opens as a tab; last time's edits are
the window's one line at start (`shell/framewords.py`, `DRAFTS_LINE`), each tab offering its own.

**Saving never renumbers a file by itself.** Changing the WCID writes nothing.
Save with a changed WCID asks: a new weenie in its own file beside the old one
(the default; the old file stays as it is), or the file renumbered (written under
its new name, the old file removed) - the file's name always the WCID inside it.
Save as… writes a copy: with a current project it goes into the project's
Weenies folder of the kind picked, under the project's next free WCID for that
kind (shown and editable in the same question), its class name
`<WCID>-<NameInCamelCase>`; the weenie open and its file are untouched until the
copy is written, and the copy is what is open after.

**Unsaved edits are not lost by closing.** Closing the window asks once about every
tab's unsaved work (`core/unsaved.py`, the shell's question): the open weenie's edits are
registered there - Save all writes them as Save does, unless their WCID was changed (Save
asks how, so Save all skips them and says so) or the weenie has no file yet; Discard all
drops them and their draft. Edits are kept against a crash (`core/weenie/drafts.py`) and
offered back when that weenie is opened again.

**ACE's own weenies open read-only, from the built-in library**. `open_stock` reads one
from the base ACE library (`core/baselib.py`, through `core/baseace.py`) and shows
it in every tab under a banner naming it and the library ("ACE's own 24859 Vincadi -
read-only, from the built-in library (ACE-World-16PY-Patches f5edf9b)"). How
read-only is enforced, and why: the controls that edit are made inert rather than
disabled - tables take no edits, Add / Remove / pickers / Load .es are off, the
identity fields are read-only - so every tab still scrolls, selects and shows its
tooltips (a disabled table cannot be scrolled or read closely); and any edit that
still reaches the weenie (another panel's "Apply to weenie", the icon composer) is
refused in one line, the library's text put back (`_touch`, `_refused`). The first
edit tried on it - any of those inert controls, or one that got through - asks once
whether to save a copy into the current project (`edit_attempted`); "Keep looking"
is not asked again until the weenie is opened again. Save is not
offered; "Save as…" writes a copy, with a current project into its Weenies folder
of the kind picked under its next free WCID, and the copy is an ordinary weenie. A
library weenie has no path (`self.path` is None; `self.stock` says which it is), so
nothing - Save, the crash drafts - can write it anywhere but through Save as.

**A weenie is read on its own thread** (`reader.py`, his pick Nov 19: "so even the
largest weenies never hold the window"). File ▸ "Open a file…" and a tab's first read go
through `read_file` / `read_stock`: the file read and parsed, and the
Emotes tab's text and checks made, off the window thread; the weenie shown stays, inert,
under "Reading <file>…" until the new one arrives (`_hold_for_reading`), and a later
request supersedes it (`_read_arrived` takes only the job it waits for). The SQL tab's
typing is read the same way (`read_sql`). `open_file`, `open_stock` and `open_template`
still read here and now, for the panel's own steps and the suites, and drop any read on
its way.

**Where the code is** (the Landblock editor's split, #446, the pattern). This file holds
`WeeniePanel` - `__init__` (every `ask_*` hook a test replaces) and the `_build_*` methods
it calls in turn (every widget built). Its other
methods are in mixins beside it, each one job: `header.py` (`Header`: the WCID, Name, class
name and type boxes, the header line), `opening.py` (`Opening`: a weenie opened from a file,
on the reader's thread or here, File ▸ Open a file…, Reload, Discard changes, the EmoteScript
copy beside it), `readonly.py` (`ReadOnly`: ACE's own weenies and templates read-only, an edit
refused or offered a copy, Save as template, Close), `tabs.py` (`Tabs`: the tabs filled and
edited, a property added or removed, the SQL tab's typing taken, the Look tab followed, the
icon rows and the composer), `drafts.py` (`Drafts`: edits kept against a crash and offered
back, the window's closing question), `looks.py` (`Looks`: a look from the Appearance editor
applied) and `saving.py` (`Saving`: Save, a changed WCID, Save as… and its Kind question, the
file and its `.es` written). The questions' dialogs are `questions.py`, and the words,
constants, small helpers and `ValueDelegate` they share `common.py`. Every name they define is
imported here too, so `panels.weenie.view` still answers for each.
"""
import copy
import json
import os

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSizePolicy,
                               QTableWidget, QVBoxLayout, QWidget)

from core import baseace
from core import places as places_mod
from core import projectfolders, prompts, safewrite, settings, templateproject  # noqa: F401  safewrite: through emotefiles; a suite patches it here
from core.projects import check_wcid, norm, ranges_text, unread_folders
from core.propmeta import ENUMS, PROPERTY_OWNERS, available_properties
from core.search import Haystack, attach_search, resolve_combo
from core.weenie.csfmt import enum_get_name
from core.dat.modelnames import COVERS
from core.weenie.namelib import NameLibrary
from core.weenie.drafts import stamp
from core.weenie.sqlread import SqlParseError, parse, parse_file
from core.weenie.namelib import LiveLookups
from core.weenie.sqlwrite import WeenieWriter

from . import reader
from .gentab import GeneratorTab
from core.fileact import DISCARD, RELOAD, FileRow, changed, may_reload, offer
from core import rightclick
from core.iconpics import IconPictures
from core.look3d import LookView
from core.roomy import Flow, ListedTabs, loose, scrolling
from .rowtab import RowTab, TABS as ROW_TABS
from .scripttab import ScriptTab
from .sqltab import FROM_WEENIE, SqlTab
# The panel's other modules (this docstring says which holds what). Every name they
# define, and every name imported above, is still answered for by `panels.weenie.view`.
from .common import (TABS, TAB_TIPS, K, STRING_TABLE, CLOTHING_BASE, ValueDelegate, STOCK, SQL_TAB, EVERY_TAB, PCAP_KIND,
                     EDIT_TEMPLATE, EDIT_ICON, EDIT_LOOK, LOCK_TEMPLATE, OPEN_FILE, AS_TEMPLATE, NO_WEENIE, SAVE,
                     SAVE_AS, TEMPLATE_PROMPT, DRAFT_DELAY_MS, _name, TAB_UNSAVED)
from .questions import ask_new_weenie, ask_kind, ask_keep, ask_copy, ask_es_take, ask_es_over, ask
from .header import Header
from .opening import Opening
from .readonly import ReadOnly
from .tabs import Tabs
from .drafts import Drafts
from .looks import Looks
from .saving import Saving
from . import holding



class WeeniePanel(Header, Opening, ReadOnly, Tabs, Drafts, Looks, Saving, QWidget):
    def __init__(self, services, tab_id=None):
        super().__init__()
        self.services = services
        # the weenie tab's id in the window's middle (`weenietab.py`); None only for a suite's
        # weenie built alone: there is no whole panel since step 14
        self.tab_id = tab_id
        self.lookups = services.get("lookups")
        # Preserving mode: a comment we cannot regenerate is kept as the file had it,
        # so saving never strips a spell name or treasure breakdown.
        # The current project's weenies name their WCIDs in the comments too (`LiveLookups`).
        self.writer = WeenieWriter(LiveLookups(self.lookups, self._project_names) if self.lookups is not None
                                   else None, strict=False)
        self.projects = services.get("projects")
        self.places = services.get("places") or places_mod.Places()
        self.path = None
        self.weenie = None
        self._saved_wcid = None          # the WCID the open file had when it was opened or last saved
        self._saved_name = ""            # its Name then, to say when a rename leaves the file's name behind
        self._gate_notes = []
        self.dirty = False
        self.last_error = None
        self._discard_armed = None
        self._loading = False
        # Unsaved edits are kept here as they are made (core/weenie/drafts.py),
        # so a crash does not lose them. Only the application hands one over:
        # a panel built by a test keeps nothing, and leaves nothing behind.
        self.drafts = services.get("drafts")
        self._source = None              # the file's stamp when it was opened
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(DRAFT_DELAY_MS)
        self._draft_timer.timeout.connect(self.keep_draft)
        handoff = services.get("handoff")
        self.handoff = handoff
        # asking him: a test answers in his place
        self.ask_new = lambda about, name, **more: ask_new_weenie(self, about, name, **more)
        self.confirm = lambda title, text: ask(self, title, text)
        self._confirm_own = self.confirm      # so a save confirmation knows a test from him
        self.ask_save = lambda start: QFileDialog.getSaveFileName(
            self, "Save the new weenie as", start, "Weenie SQL (*.sql)")[0] or None
        self.ask_open = lambda start: QFileDialog.getOpenFileName(
            self, "Open a weenie", start, "Weenie SQL (*.sql *.placeholder)")[0] or None
        self._open_dir = None            # the folder "Open file…" last took a file from (this session)
        self.ask_kind = lambda guess, label_now, **more: ask_kind(self, guess, label_now, **more)
        self.ask_copy = lambda text, yes: ask_copy(self, text, yes)
        self.ask_keep = lambda wcid, name: ask_keep(self, wcid, name)
        self.ask_es_take = lambda name, diff: ask_es_take(self, name, diff)
        self.ask_es_over = lambda name, diff: ask_es_over(self, name, diff)
        self.bin = safewrite.trash     # where a .es goes when it goes
        self._es_said = ""               # what the last save did to its EmoteScript copy
        self.stock = None                # {wcid, name, text, newline, origin, where} while ACE's own weenie is open
        self._edit_controls = []         # what edits, made inert for a weenie only looked at
        self._norms = {}                 # path -> norm(path), one key a file however it is spelled
        # reading a weenie on a thread of its own (reader.py, `read_file`)
        self._jobs = []                  # every read started and not yet waited for
        self._open_job = None            # the read a weenie is to be shown from, while it is on its way
        self._sql_job = None             # the SQL tab's typing being read
        self._held = None                # what was lit when a read began, put back when it ends
        self._prepared = None            # (weenie, its Emotes tab) the SQL tab's read made, for `sql_applied`
        self.reads_dropped = 0           # reads back after they were superseded, and dropped (for the suites)

        # Open a file… and Reload from disk are rows of File
        self.open_row = FileRow(OPEN_FILE, self, self.choose_file, tip="Open a weenie file as a tab of its own")
        self.reload_row = FileRow(RELOAD, self, lambda: self.reload(), enabled=False)
        # Edit ▸ Discard changes…: with Close gone, the way out of unsaved edits
        self.discard_row = FileRow(DISCARD, self, lambda: self.discard_changes(), enabled=False)
        self._pre_gate = None            # the WCID question already asked before the file chooser

        self._build_properties()

        self._build_look_tab()

        self._build_foot()
        self._build_banner()

        self._build_recover()
        right = self._build_right()

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(right)

        # closing the window asks about the open weenie's edits with every other
        # panel's (core/unsaved.py)
        self._watch_edits()
        unsaved = services.get("unsaved")
        if unsaved is not None:
            # a weenie tab is listed by its WCID and name as its tab reads
            unsaved.register("Weenies" if tab_id is None else getattr(self, "tab_title", TAB_UNSAVED),
                             self.unsaved_work, self.save_unsaved, self.discard_unsaved, self.unsaved_files)
        # File's rows for this panel, the Emotes tab's own while it is shown
        self.ask_discard = self._ask_discard       # Edit ▸ Discard changes…'s question; a test replaces it
        pid = tab_id or "weenie"
        offer(services, pid, self.file_rows, self.unsaved_work, self.edit_rows)
        self.tabs.currentChanged.connect(lambda _i: changed(services, pid))
        app = QApplication.instance()
        if app is not None:
            # Qt complains - loudly, and sometimes fatally - if a thread is still
            # running when it is destroyed.
            app.aboutToQuit.connect(self.stop_reading)
            app.aboutToQuit.connect(self.pictures.stop)
            # The last edit's draft may still be waiting on its timer.
            app.aboutToQuit.connect(self.flush_draft)
        holding.add(self)                # the weenie files open here and in tabs (holding.py)

    def _build_properties(self):
        """The header and identity, then the property tabs: the tables, Generator, Emotes, the row tabs, Other tables and SQL."""
        # ---- right: the weenie's identity, then its properties
        self.header = QLabel("No weenie open")
        self.header.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ident = self._build_identity()
        self.tabs = ListedTabs(EVERY_TAB)
        self.tables = {}
        self.adders = {}
        self.removers = {}               # table -> its "Remove selected" button
        for label, table in TABS:
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.setContentsMargins(0, 4, 0, 0)

            t = QTableWidget(0, 3)
            t.setHorizontalHeaderLabels(["Type", "Value", "Description"])
            t.verticalHeader().setVisible(False)
            t.horizontalHeader().setStretchLastSection(True)
            t.setItemDelegateForColumn(1, ValueDelegate(self, table))
            t.itemChanged.connect(self._edited)
            settings.restore_header(t.horizontalHeader(), K + "cols." + table)
            t.horizontalHeader().sectionResized.connect(
                lambda *_a, tb=table, th=t.horizontalHeader():
                settings.keep_header(th, K + "cols." + tb))

            add = QComboBox()
            add.setMinimumWidth(160)          # it takes the rest of its row; this is only how far it gives way
            for ty, name in available_properties(PROPERTY_OWNERS[table]):
                add.addItem(f"{ty}  {name}", ty)
            # 403 properties on the Int tab alone, so typing has to find one; what
            # matches stays in property-number order (note 21)
            attach_search(add, "Type to search properties, or an id", ordered=True)
            add.lineEdit().returnPressed.connect(
                lambda tb=table: self.add_property(tb))
            addbtn = QPushButton("Add property")
            addbtn.clicked.connect(lambda _c=False, tb=table: self.add_property(tb))
            rm = QPushButton("Remove selected")
            rm.clicked.connect(lambda _c=False, tb=table: self.remove_selected(tb))
            self._edit_controls += [add, addbtn, rm]
            self.removers[table] = rm
            # a right click on a property's row: its Remove selected (core/rightclick.py)
            rightclick.attach(t, lambda hit, b=rm: [b] if hit is not None else [])
            row = QHBoxLayout()
            row.addWidget(add, 1)
            row.addWidget(addbtn)
            row.addWidget(rm)
            row.addStretch(0)

            pl.addLayout(row)
            pl.addWidget(t)
            self._triggers = t.editTriggers()
            self.tables[table] = t
            self.adders[table] = add
            self.tabs.addTab(page, label)

        self.gentab = GeneratorTab(self)
        self.tabs.addTab(self.gentab, "Generator")
        self.scripttab = ScriptTab(self)
        self.tabs.addTab(self.scripttab, "Emotes")
        # the whole weenie as the SQL Save would write, typed into directly (sqltab.py)
        self.sqltab = SqlTab(self)
        self._sql_applying = False

        self.rowtabs = {}
        for title, specs in ROW_TABS:
            tab = RowTab(self, specs)
            self.rowtabs[title] = tab
            self.tabs.addTab(tab, title)
            self.tabs.setTabToolTip(self.tabs.indexOf(tab), TAB_TIPS.get(title, ""))

        self.other = QTableWidget(0, 2)
        self.other.setHorizontalHeaderLabels(["Table", "Rows"])
        self.other.verticalHeader().setVisible(False)
        self.other.horizontalHeader().setStretchLastSection(True)
        self.other.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabs.addTab(self.other, "Other tables")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.other),
                                "The tables that have no tab of their own: event filter, palette, texture map and anim part, "
                                "with the number of rows in each. Nothing is edited here and the rows are kept when you "
                                "Save; change them in the SQL tab")
        self.tabs.addTab(self.sqltab, SQL_TAB)

    def _build_look_tab(self):
        """The Look tab: the weenie's look in 3D, made when first shown."""
        # the weenie's look in 3D (core/look3d.py): a tab, so it costs nothing
        # until looked at - its view is made when first shown - and sets no
        # least size the tables do not already set
        self.look_page = QWidget()
        lp = QVBoxLayout(self.look_page)
        lp.setContentsMargins(0, 4, 0, 0)
        look_row = Flow()
        self.look_to_models = QPushButton(EDIT_LOOK)
        self.look_to_models.setToolTip("Open this look in the Appearance editor, as \"Edit appearance\" does")
        self.look_to_models.clicked.connect(lambda _c=False: self.edit_appearance())
        look_row.addWidget(self.look_to_models)
        lp.addLayout(look_row)
        self.look = LookView(self.places, None)       # its own look worker (core/look3d.py)
        lp.addWidget(self.look, 1)
        self.tabs.addTab(scrolling(self.look_page), "Look")

    def _build_foot(self):
        """File's Save rows, and the row under the tabs: Edit appearance, the icon's button, the status line."""
        # Save, Save as… and Save as template… are rows of File, lit
        # and greyed here as their buttons were
        self.save = FileRow(SAVE, self, lambda: self.save_row(), enabled=False)
        self.saveas = FileRow(SAVE_AS, self, lambda: self.save_as(), enabled=False)
        self.as_template = FileRow(AS_TEMPLATE + "\u2026", self, lambda: self.save_as_template(), enabled=False)
        # "Close" is gone: the ways out are opening or
        # starting another, and Edit ▸ Discard changes…
        # an item with a ClothingBase, shown on a body in the Appearance editor
        self.on_body = QPushButton("Edit appearance")
        self.on_body.setToolTip("Open this weenie's look in the Appearance editor, in its own ClothingBase, "
                                "PaletteTemplate and Shade: something worn on a body from character "
                                "creation, anything else as its own Setup. \"Apply to weenie\" there "
                                "brings a changed look back to this weenie")
        self.on_body.setEnabled(False)
        self.on_body.clicked.connect(lambda _c=False: self.edit_appearance())
        self.edit_icon = QPushButton(EDIT_ICON)
        self.edit_icon.setToolTip("Open this weenie's icon layers in the Icon Editor; \"Add to weenie\" there "
                                  "brings them back")
        self.edit_icon.setEnabled(False)
        self.edit_icon.clicked.connect(lambda _c=False: self.open_composer())
        # the icon layers, shown beside their Data ID rows and opened in the
        # icon viewer's composer
        self.pictures = IconPictures(self)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        loose(self.status)

    def _build_banner(self):
        """The read-only banner over the tables, with its button to allow edits to a template."""
        # ACE's own weenie, open from the library: said over its tables, the whole
        # time it is open (`open_stock`); cut short rather than setting a width
        self.readonly = QLabel("")
        self.readonly.setObjectName("readonly")
        self.readonly.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.readonly.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.readonly.setStyleSheet("QLabel#readonly { font-weight: bold; padding: 4px; "
                                    "border: 1px solid palette(mid); }")
        self.readonly.hide()
        # a template is read-only until he says otherwise: one button beside the banner
        self.edit_tpl = QPushButton(EDIT_TEMPLATE)
        self.edit_tpl.clicked.connect(self.toggle_template_edit)
        self.edit_tpl.hide()
        self._template_edits = set()      # template files he has unlocked, by key
        self.readonly_row = QWidget()
        _rr = QHBoxLayout(self.readonly_row)
        _rr.setContentsMargins(0, 0, 0, 0)
        _rr.addWidget(self.readonly, 1)
        _rr.addWidget(self.edit_tpl)

    def _build_recover(self):
        """The line offering last time's unsaved edits back."""
        # Unsaved edits found from last time. Not a dialog: this panel must
        # never block, and the question can wait while the user looks.
        self.recover = QFrame()
        self.recover.setFrameShape(QFrame.StyledPanel)
        rec = QHBoxLayout(self.recover)
        rec.setContentsMargins(8, 4, 8, 4)
        self.recover_text = QLabel("")
        self.recover_text.setWordWrap(True)
        self.restore = QPushButton("Restore")
        self.restore.setToolTip("Put the unsaved edits back on this weenie. "
                                "Nothing is saved until File \u25b8 Save weenie.")
        self.restore.clicked.connect(lambda _c=False: self.restore_draft())
        self.forget = QPushButton("Throw away")
        self.forget.setToolTip("Delete the unsaved edits. The file is not touched.")
        self.forget.clicked.connect(lambda _c=False: self.discard_draft())
        rec.addWidget(self.recover_text, 1)
        rec.addWidget(self.restore)
        rec.addWidget(self.forget)
        self.recover.hide()

    def _build_right(self):
        """The column every part above goes in, in order."""
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.recover)
        rl.addWidget(self.readonly_row)
        rl.addWidget(self.header)
        rl.addWidget(self.ident)
        rl.addWidget(self.tabs)
        bar = QHBoxLayout()
        bar.addWidget(self.on_body)
        bar.addWidget(self.edit_icon)
        bar.addWidget(self.status, 1)
        rl.addLayout(bar)
        self.foot = bar                   # a weenie tab adds "Lay out spawns" on a generator (`genheads.py`)
        return right
