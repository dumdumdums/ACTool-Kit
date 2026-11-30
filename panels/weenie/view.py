"""The weenie panel: find a weenie, edit its properties, save it.

Layout mirrors WeenieFab - a tab per property table - but the property lists and the
value choices are generated from ACE's source rather than hand-kept, and saving goes
through the round-trip-verified writer.

**Which folder is listed.** The Folders menu's "Weenie folder" (`core/places.py`, the
`places` service): listed when the panel starts and again whenever it changes there,
as the panel's own "Open folder…" button did before. A project's folders opened from Projects ("Open in the Weenie panel")
are listed instead, and remembered for the next start, without touching the place;
choosing the weenie folder in the menu again lists it again. File ▸ "Open a file…" opens one
file beside whatever is listed, as before. The panel no longer keeps a folder
setting of its own (`panel.weenie.folder` is left as it was, for the move into the
place): written on every listing, it became the place's fallback, so forgetting the
weenie folder in the menu brought the same folder straight back. Forgetting it
takes it off the list, and the line over the list always says what is listed, or
that nothing is and how to open something. The drop-down over the list offers "Project: <name>" for
every project in the registry, and shows only the files in that project's folders;
the current project's is marked "(current)", and looking at another does not make it current.

**The list says what the files hold.** A row changes when its file is written,
never for an unsaved edit: a WCID typed and thrown away once left the list showing
a number no file had. One row a file, however its path is spelled (a save dialog
gives forward slashes on Windows, a folder walk backslashes; `core.projects.norm`);
two files holding one WCID are both listed and marked as a clash.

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
panel's unsaved work (`core/unsaved.py`, the shell's question): this panel registers
the open weenie's edits there - Save all writes them as Save does, unless their WCID
was changed (Save asks how, so Save all skips them and says so) or the weenie has no
file yet; Discard all drops them and their draft. Edits left from last time
(`core/weenie/drafts.py`, kept against a crash) are offered back a row a weenie,
Restore or Discard, until each is dealt with.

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
nothing - Save, the crash drafts - can write it anywhere but through Save as. Ways
in: "Base ACE (library)" above the list (a view over the library's 43,916 names,
searched by the same box; rows `stock:<WCID>`), any request by WCID from another
panel that the list has no file for (`open_by_wcid`: a recipe's cook book, the
Landblock editor, Encounters), and Property search's `stock:<WCID>` rows
(`open_by_path`).

**A weenie is read on its own thread** (`reader.py`, his pick Nov 19: "so even the
largest weenies never hold the window"). A click on a row, File ▸ "Open a file…" and another
panel's hand-off go through `read_file` / `read_stock`: the file read and parsed, and the
Emotes tab's text and checks made, off the window thread; the weenie shown stays, inert,
under "Reading <file>…" until the new one arrives (`_hold_for_reading`), and a later
request supersedes it (`_read_arrived` takes only the job it waits for). The SQL tab's
typing is read the same way (`read_sql`). `open_file`, `open_stock` and `open_template`
still read here and now, for the panel's own steps and the suites, and drop any read on
its way.

**A picked project's folders are read** when they are not listed yet
(`_follow_project`): on the panel's worker, as a project's folders open, added to
whatever is listed - "Everything open" still shows the rest - and lent to the
registry with the others. The pick is any project (`_fill_picks`), kept by the
Project object so a rename follows it; one deleted falls back to "Everything open".

**Where the code is** (the Landblock editor's split, #446, the pattern). This file holds
`WeeniePanel` - its rows and their search, `__init__` (every widget built, every `ask_*`
hook a test replaces), and the last folder and project restored - and `build`. The
panel's other methods are in mixins beside it, each one job, moved whole and unchanged:
`header.py` (`Header`: the WCID, Name, class name and type boxes, the header line, the
open file's list row), `listing.py` (`Listing`: which library is listed, the drop-down,
the line over the list, the search, a row picked, a folder read again elsewhere, "New
weenie…", and reading folders on the panel's worker - `_IndexWorker`, `_FoldersWorker`,
`load_folder`, `load_folder_async`, `open_project_folders`, `_index_done`), `opening.py`
(`Opening`: a weenie opened by WCID, by path or from a file, on the reader's thread or
here, Reload, Discard changes, the EmoteScript copy beside it), `readonly.py`
(`ReadOnly`: ACE's own weenies and templates read-only, an edit refused or offered a
copy, Save as template, Close), `tabs.py` (`Tabs`: the tabs filled and edited, a
property added or removed, the SQL tab's typing taken, the Look tab followed, the icon
rows and the composer), `drafts.py` (`Drafts`: edits kept against a crash and offered
back, the window's closing question), `looks.py` (`Looks`: a look from the Appearance
editor applied, or a new weenie made from one) and `saving.py` (`Saving`: Save, a
changed WCID, Save as… and its Kind question, the file and its `.es` written). The
questions' dialogs are `questions.py`, and the words, constants, small helpers and
`ValueDelegate` they share `common.py`. Every name they define is imported here too, so
`panels.weenie.view` still answers for each; a test that changes one of those values for
a moment changes it where it is read (`index_folder` in `listing`; `Haystack`, read by
`_file_haystack`, here).
"""
import copy
import json
import os
import re

from PySide6.QtCore import QEvent, QFile, QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QSizePolicy, QSplitter, QStyledItemDelegate, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import baseace, emotefiles
from core import places as places_mod
from core import projectfolders, prompts, safewrite, settings, templateproject  # noqa: F401  safewrite: through emotefiles; a suite patches it here
from core.pathsay import said as path_said
from core.projects import KINDS as PROJECT_KINDS, check_wcid, norm, ranges_text, shown as kind_shown, unread_folders
from core.weenie.index import Cache, cache_path_for, index_folder, names_said
from core.propmeta import (ENUMS, PROPERTY_OWNERS, available_properties, enum_choices,
                           is_flags, value_choices, value_enum_for)
from core.flagpicker import FlagEdit
from core.search import Haystack, attach_search, resolve_combo
from core.weenie.comments import property_comment
from core.weenie import deathwords
from core.weenie.csfmt import enum_get_name
from core.weenie.identity import (clean_class_name, trim_name, filename_for, filename_matches,
                                  retarget_class_name, suggest_class_name,
                                  wcid_in_filename)
from core.dat import iconlayers
from core.dat.modelnames import COVERS
from core.weenie.model import TABLE_ORDER
from core.weenie.namelib import NameLibrary
from core.weenie.drafts import stamp
from core.weenie.sqlread import SqlParseError, parse, parse_file, say_place
from core.weenie.sqlwrite import WeenieWriter, did_is_hex

from .filelist import FileList
from . import reader
from .gentab import GeneratorTab
from core.fileact import DISCARD, RELOAD, FileRow, changed, may_reload, offer
from core import rightclick
from core.iconpics import ICON_TYPES, IconPictures
from core.look3d import LookView
from core.roomy import Flow, loose, scrolling
from .rowtab import HANDLED as ROW_TABLES, RowTab, TABS as ROW_TABS
from .scripttab import ScriptTab
from .sqltab import FROM_WEENIE, SqlTab
# The panel's other modules (this docstring says which holds what). Every name they
# define, and every name imported above, is still answered for by `panels.weenie.view`.
from .common import (TABS, TAB_TIPS, K, STRING_TABLE, TEMPLATE_TYPE, DID_TABLE, CLOTHING_BASE, default_for,
                     ValueDelegate, _show_value, _as_number, STOCK, SQL_TAB, TEMPLATES_VIEW, PCAP_KIND,
                     PCAP_MARK, WHOSE_PCAP, EDIT_TEMPLATE, LIBRARY_LABEL, NEW_WEENIE, EDIT_ICON,
                     EDIT_LOOK, ROW_BUTTON_GAP, LOCK_TEMPLATE, WHOSE_STOCK, PROJECT_VIEWS, PICK,
                     CURRENT_MARK, PICK_ORDINARY, THIS_LIST, NO_FOLDERS, NO_WEENIES, OPEN_FILE,
                     NOTHING_NO_PROJECT, FOLDER_ALTERNATIVE, NOTHING_NO_FOLDERS, NOTHING_PROJECT,
                     AS_TEMPLATE, NO_WEENIE, SAVE, SAVE_AS, TEMPLATE_PROMPT, _shown_name, _file_label,
                     first_row_line, DRAFT_DELAY_MS, DRAFTS_LISTED, _html, _name, _coerce)
from .questions import (ask_new_weenie, ask_kind, ask_keep, NO_RANGE, ask_renumber, ask_copy, _es_question,
                        ask_es_take, ask_es_over, ask)
from .header import Header
from .listing import Listing, _FoldersWorker, _IndexWorker
from .opening import Opening
from .readonly import ReadOnly
from .tabs import Tabs
from .drafts import Drafts
from .looks import Looks
from .saving import Saving



class WeeniePanel(Header, Listing, Opening, ReadOnly, Tabs, Drafts, Looks, Saving, QWidget):
    # The folder's rows, (path, wcid, name), and the file list's search prepared
    # over them. Re-normalising every row cost 240 ms a keystroke over a folder
    # the size of the author's, 50,334 rows; with the prepared search the whole
    # filter, table included, takes 27. It is made on the first search, which
    # costs what a keystroke used to, and is only right while the rows are: so
    # assigning `_rows` throws it away, a change made in place - a rename, a sort -
    # calls `_rows_changed`, and a load's batches extend it.
    @property
    def _rows(self):
        return self._row_list

    @_rows.setter
    def _rows(self, rows):
        self._row_list = rows
        self._file_hay = None
        self._rows_ver = getattr(self, "_rows_ver", 0) + 1

    def _rows_changed(self):
        # every change to the rows, in place or not, moves the version on: what
        # is worked out from them (names by WCID, duplicates) is kept against it,
        # never against their count, which a rename leaves the same (Open item 7)
        self._file_hay = None
        self._rows_ver = getattr(self, "_rows_ver", 0) + 1

    def _file_haystack(self):
        if self._file_hay is None:
            self._file_hay = Haystack(_file_label(r) for r in self._row_list)
        return self._file_hay

    def __init__(self, services):
        super().__init__()
        self.services = services
        self.lookups = services.get("lookups")
        # Preserving mode: a comment we cannot regenerate is kept as the file had it,
        # so saving never strips a spell name or treasure breakdown.
        self.writer = WeenieWriter(self.lookups, strict=False)
        self.folder = None
        self.folders = []                # every folder the list was read from (one, or a project's)
        self.scope = None                # the project's name when a project's folders are open
        self._scope_note = ""            # the folders of it that were skipped, said again when reading ends
        self.projects = services.get("projects")
        if self.projects is not None and hasattr(self.projects, "lend_index"):
            self.projects.lend_index(self._lent_index)     # what this list has read, for every panel
        if self.projects is not None and hasattr(self.projects, "listen"):
            self.projects.listen(self._project_changed)    # the drop-down's entries follow the registry and the Project menu
            if hasattr(self.projects, "watch_scans"):
                self.projects.watch_scans(self._folder_read)   # the list follows a folder read again
        # the folder listed: the Folders menu's (core/places.py), heard when it changes
        self.places = services.get("places") or places_mod.Places()
        self.places.listen(self._place_changed)
        self.path = None
        self.weenie = None
        self._saved_wcid = None          # the WCID the open file had when it was opened or last saved
        self._saved_name = ""            # its Name then, to say when a rename leaves the file's name behind
        self._gate_notes = []
        self.dirty = False
        self.last_error = None
        self._discard_armed = None
        self._rows = []
        self._shown = []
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
        if handoff is not None:
            handoff.accept_icon_layers(self.apply_icon_layers)
            handoff.provide_icon_layers(self.icon_layers)
            handoff.accept_look(self.apply_look)
            handoff.provide_weenie(self.open_wcid)
            handoff.provide_weenie_state(self.weenie_state)
            handoff.accept_open_weenie(self.open_by_wcid)
            handoff.accept_open_folders(self.open_project_folders)
            handoff.accept_open_file(self.open_by_path)
            handoff.provide_weenie_file(self.open_path)
            handoff.accept_new_weenie(self.new_from_look)
        # asking him: a test answers in his place
        self.ask_new = lambda about, name, **more: ask_new_weenie(self, about, name, **more)
        self.confirm = lambda title, text: ask(self, title, text)
        self._confirm_own = self.confirm      # so a save confirmation knows a test from him
        self.ask_save = lambda start: QFileDialog.getSaveFileName(
            self, "Save the new weenie as", start, "Weenie SQL (*.sql)")[0] or None
        self.ask_open = lambda start: QFileDialog.getOpenFileName(
            self, "Open a weenie", start, "Weenie SQL (*.sql)")[0] or None
        self._open_dir = None            # the folder "Open file…" last took a file from (this session)
        self.ask_kind = lambda guess, label_now, **more: ask_kind(self, guess, label_now, **more)
        self.ask_renumber = lambda old, new, old_file, new_file: ask_renumber(self, old, new, old_file, new_file)
        self.ask_copy = lambda text, yes: ask_copy(self, text, yes)
        self.ask_keep = lambda wcid, name: ask_keep(self, wcid, name)
        self.ask_es_take = lambda name, diff: ask_es_take(self, name, diff)
        self.ask_es_over = lambda name, diff: ask_es_over(self, name, diff)
        self.bin = lambda path: QFile.moveToTrash(path)     # where a .es goes when it goes
        self._es_said = ""               # what the last save did to its EmoteScript copy
        self.stock = None                # {wcid, name, text, newline, origin, where} while ACE's own weenie is open
        self._stock_list = None          # (rows, Haystack) of the library's weenies, made when first shown
        self._stock_class_names = None   # {WCID: class name} of the library, for the Class name column
        self._adding = None              # rows listed before a project's folders were added to them
        self._edit_controls = []         # what edits, made inert for a weenie only looked at
        self._dealt = set()              # drafts from last time restored or thrown away this run
        self._norms = {}                 # path -> norm(path), for the list's comparisons
        # reading a weenie on a thread of its own (reader.py, `read_file`)
        self._jobs = []                  # every read started and not yet waited for
        self._open_job = None            # the read a weenie is to be shown from, while it is on its way
        self._sql_job = None             # the SQL tab's typing being read
        self._held = None                # what was lit when a read began, put back when it ends
        self._prepared = None            # (weenie, its Emotes tab) the SQL tab's read made, for `sql_applied`
        self.reads_dropped = 0           # reads back after they were superseded, and dropped (for the suites)

        # ---- left: finding a weenie
        self.files = FileList()
        self.files.itemSelectionChanged.connect(self._pick)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search by name or WCID")
        self.filter.textChanged.connect(self._apply_filter)

        # New weenie…, Open a file… and Reload from disk are rows of File
        self.open_row = FileRow(OPEN_FILE, self, self.choose_file,
                                tip="Open one weenie file beside the folder listed. The folder listed is "
                                "the Folders menu's Weenie folder.")
        self.reload_row = FileRow(RELOAD, self, lambda: self.reload(), enabled=False)
        # Edit ▸ Discard changes…: with Close gone, the way out of unsaved edits
        self.discard_row = FileRow(DISCARD, self, lambda: self.discard_changes(), enabled=False)
        # everything the list holds, or only one project's files (any project's,
        # Project menu's): remembered
        # his: the drop-down offers the library of any project, not only the
        # current one, "otherwise nothing loads if I don't have a project loaded"
        self.view_pick = QComboBox()
        self.view_pick.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self._picked = None              # the Project whose files are shown, when one is picked
        self._new_flow = False           # New weenie… pressed once: the next press, with a read-only weenie open, makes the copy
        self._pre_gate = None            # the WCID question already asked before the file chooser
        self._seen_names = None          # the registry's project names when the current project last changed
        self._seen_current = None        # the current project as last seen
        self._cur_proj = None            # the current project as the entries last said it: the entry for it follows the Project menu
        self._lost = ""                  # said once on the line over the list: the project picked was deleted
        self._remember = settings.load_value(K + "show")
        self._fill_picks()
        self.view_pick.setToolTip("Show every weenie the list has read, only the files in one project's "
                                  "folders (any project; the current one is marked; read when not listed "
                                  "yet), or ACE's own weenies from the built-in library, opened read-only. "
                                  "Looking at a project does not make it the current project.")
        self.view_pick.currentIndexChanged.connect(lambda *_a: self._view_changed())
        self.new_b = FileRow(NEW_WEENIE, self, lambda: self.new_weenie(),
                             tip="Start a new weenie: pick one to start from in your templates or ACE's own library, "
                             "then File \u25b8 New weenie\u2026 again makes the copy. The weenie open is not copied "
                             "(File \u25b8 Save weenie as\u2026 does that)")
        self.library_label = QLabel(LIBRARY_LABEL)
        self.library_now = QLabel("")
        _f = self.library_now.font()
        _f.setBold(True)
        self.library_now.setFont(_f)
        # whole, wrapped inside the list's column: a line of its own under the drop-down, its least
        # height 1 so the panel's least size does not follow its words; its width is
        # ignored, so a long project's name widens nothing (`roomy.loose` added nothing)
        self.library_now.setWordWrap(True)
        self.library_now.setMinimumHeight(1)
        self.library_now.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        top = Flow()
        top.addWidget(self.library_label)
        top.addWidget(self.view_pick)

        # what the list is showing - a folder, a project's folders, or nothing and
        # how to open something: wrapped inside the column, never cut, and as the bold line
        # it sets no least width or height
        self.shown = loose(QLabel(""))
        self.shown.setWordWrap(True)
        self.shown.setMinimumHeight(1)
        self.shown.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        # what "New weenie…" asks for, over the list while the choice is being made
        # (the status line says it too): the normal text colour, it is not a hint to
        # skip; wrapped, so it asks for no width and gives up its height when short
        self.pick_hint = loose(QLabel(""))
        self.pick_hint.setWordWrap(True)
        self.pick_hint.setMinimumHeight(1)
        self.pick_hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        self.pick_hint.hide()

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addLayout(top)
        ll.addWidget(self.library_now)
        ll.addWidget(self.shown)
        ll.addWidget(self.pick_hint)
        ll.addWidget(self.filter)
        ll.addWidget(self.files)

        # ---- right: the weenie's identity, then its properties
        self.header = QLabel("No weenie open")
        self.header.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ident = self._build_identity()
        self.tabs = QTabWidget()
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
            if table == DID_TABLE:
                # room for the icon rows' pictures (iconpics.py)
                t.setIconSize(QSize(32, 32))
                t.verticalHeader().setDefaultSectionSize(36)
            t.itemChanged.connect(self._edited)
            settings.restore_header(t.horizontalHeader(), K + "cols." + table)
            t.horizontalHeader().sectionResized.connect(
                lambda *_a, tb=table, th=t.horizontalHeader():
                settings.keep_header(th, K + "cols." + tb))

            add = QComboBox()
            add.setMinimumWidth(320)
            for ty, name in available_properties(PROPERTY_OWNERS[table]):
                add.addItem(f"{ty}  {name}", ty)
            # 403 properties on the Int tab alone, so typing has to find one.
            attach_search(add, "Type to search properties, or an id")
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
                                "Spells, emotes, create lists and the other tables of the weenie")
        self.tabs.addTab(self.sqltab, SQL_TAB)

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

        # Save, Save as… and Save as template… are rows of File, lit
        # and greyed here as their buttons were
        self.save = FileRow(SAVE, self, self.save_current, enabled=False)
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
        self.pictures.changed.connect(self._picture_arrived)
        self.to_composer = None       # the button on the Icon row, while there is one
        self.cloth_to_models = None   # the button on the ClothingBase row, while there is one
        self.status = QLabel("")
        self.status.setWordWrap(True)
        loose(self.status)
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

        # Unsaved edits found from last time. Not a dialog: this panel must
        # never block, and the question can wait while the user looks.
        self.recover = QFrame()
        self.recover.setFrameShape(QFrame.StyledPanel)
        rec = QHBoxLayout(self.recover)
        rec.setContentsMargins(8, 4, 8, 4)
        self.recover_text = QLabel("")
        self.recover_text.setWordWrap(True)
        self.recover_text.linkActivated.connect(self.open_draft)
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
        # Unsaved edits left from last time, a row each with Restore and Discard;
        # stays until each is dealt with, whatever is opened meanwhile.
        self.leftover = QFrame()
        self.leftover.setFrameShape(QFrame.StyledPanel)
        self._left_lay = QVBoxLayout(self.leftover)
        self._left_lay.setContentsMargins(8, 4, 8, 4)
        self.leftover.hide()

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.leftover)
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

        # a right click on a weenie in the list: what File and Edit and the buttons under the
        # weenie do to the weenie open, which the click opens first (core/rightclick.py)
        rightclick.attach(self.files, self._list_rows)

        self.split = QSplitter()
        self.split.addWidget(left)
        self.split.addWidget(right)
        self.split.setStretchFactor(1, 1)
        # the list's side opens wide enough for the drop-down's longest entry (up to twice
        # the old 230); a width the user dragged it to, remembered, is restored over this
        self.split.setSizes([min(max(230, self.view_pick.sizeHint().width() + 12), 460), 1050])
        settings.restore_splitter(self.split, K + "split")
        self.split.splitterMoved.connect(
            lambda *_a: settings.keep_splitter(self.split, K + "split"))

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self.split)

        self._worker = self._thread = None
        self._indexing = False
        self._holding = False            # a read is under way and the rows listed are the ones from before it
        self._stale = None               # what those rows are of, when that is not what is being read
        # closing the window asks about the open weenie's edits with every other
        # panel's (core/unsaved.py)
        self._watch_edits()
        unsaved = services.get("unsaved")
        if unsaved is not None:
            unsaved.register("Weenies", self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        # File's rows for this panel, the Emotes tab's own while it is shown
        self.ask_discard = self._ask_discard       # Edit ▸ Discard changes…'s question; a test replaces it
        offer(services, "weenie", self.file_rows, self.unsaved_work, self.edit_rows)
        self.tabs.currentChanged.connect(lambda _i: changed(services, "weenie"))
        app = QApplication.instance()
        if app is not None:
            # Qt complains - loudly, and sometimes fatally - if a thread is still
            # running when it is destroyed.
            app.aboutToQuit.connect(self.stop_indexing)
            app.aboutToQuit.connect(self.stop_reading)
            app.aboutToQuit.connect(self.pictures.stop)
            # The last edit's draft may still be waiting on its timer.
            app.aboutToQuit.connect(self.flush_draft)
        # Reopening the last folder is deferred and threaded. Doing it here, inline,
        # is what made a large folder look like a hung application: the panel is
        # built during startup, so a folder that takes a while to read took the
        # window with it.
        last = self.places.get(places_mod.WEENIES)
        mine = self._remembered_project()
        if mine is not None:
            QTimer.singleShot(0, lambda: self._restore_project(mine))
        elif isinstance(last, str) and os.path.isdir(last):
            QTimer.singleShot(0, lambda: self._restore_folder(last))
        elif self._current_project() is None:
            # with a current project the line over the list names it, and the optional
            # Weenie folder is not what is missing
            self.status.setText("No weenie folder: " + places_mod.hint(places_mod.WEENIES) + ".")
        self._say_listed()
        QTimer.singleShot(0, self.offer_drafts)
        if self._which() in ("project", "base", "templates"):
            QTimer.singleShot(0, self._view_changed)     # its folders read, or the library listed

    def _restore_folder(self, folder):
        """Reopen the last folder, unless something already opened one.

        The deferred restore fires on the first turn of the event loop, which can be
        after the caller has asked for a different folder. Without this guard it
        cancelled that index and threw away its completion callback, leaving whoever
        asked waiting for a result that was never coming.
        """
        if self.folder is not None or self._indexing:
            return False
        return bool(self.load_folder_async(folder))

    def _remembered_project(self):
        """{"name", "folders"} of the project's folders open when the panel was
        last closed, or None (a single folder was open, or nothing)."""
        blob = settings.load_value(K + "project")
        if not isinstance(blob, str) or not blob:
            return None
        try:
            got = json.loads(blob)
            return {"name": str(got["name"]), "folders": [str(f) for f in got["folders"]]}
        except (ValueError, KeyError, TypeError):
            return None

    def _restore_project(self, mine):
        """Reopen the project's folders as they were, unless something already
        opened a list. The project's folders as the registry has them now win
        over the remembered ones (a folder added since is shown); a folder that
        is gone is skipped and named, and when all are gone the list stays empty
        and says so."""
        if self.folder is not None or self._indexing:
            return False
        folders = mine["folders"]
        if self.projects is not None:
            now = self.projects.registry.find(mine["name"])
            if now is not None and now.folders:
                folders = list(now.folders)
        self.open_project_folders({"name": mine["name"], "folders": folders})
        return True


def build(services):
    return WeeniePanel(services)
